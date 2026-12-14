"""Client side of the paired capacity protocol. Operates only on caller-provided text."""
import base64
import hashlib
import json
import re

from . import contract as wire
from .errors import ClientError, require

PROTOCOL = "wb.python.remote.v2"
REQUEST_SCHEMA = "wb.python.v2"
MAX_LOGICAL = 4194304
CHUNK_BYTES = 32768
RESULT_CHUNK_BYTES = 524288
OPERATIONS = frozenset({"session.capacity","request.prepare","request.chunk","request.commit","request.lookup",
                         "request.discard","request.result_page","request.activity"})
LIMITS = ("message_bytes","fragment_bytes","fragment_count","logical_request_bytes","attachment_bytes",
          "logical_result_bytes","returned_source_bytes")
TOKEN_SETTINGS = ('model_window_tokens', 'max_input_tokens', 'reserve_output_tokens')


def fingerprint(data):
    return hashlib.sha256(data).hexdigest()


def scope(session):
    return {"profile":session.profile,"thread_id":session.thread_id,"session_id":session.session_id}


def validate_quote(value, session):
    expected = scope(session)
    wire.fields(value, (*expected, *LIMITS, 'role','protocol','policy_revision','frame_bytes','model_window_tokens',
                        'available_input_tokens','reserve_output_tokens','max_input_tokens','maximum_token_bytes'))
    require(all(value[k] == v for k,v in expected.items()) and value['protocol'] == PROTOCOL
            and value['role'] in ('Admin','Ordinary') and value['frame_bytes'] == wire.MAX_REQUEST,
            'protocol_error','Capacity reply differs from selected destination or protocol.')
    wire.handle(value['policy_revision'])
    for k in LIMITS:
        require(type(value[k]) is int and 0 < value[k] <= (8192 if k == 'fragment_count' else MAX_LOGICAL),
                'protocol_error','Invalid endpoint capacity.')
    for k in ('model_window_tokens','available_input_tokens','max_input_tokens','maximum_token_bytes'):
        require(value[k] is None or type(value[k]) is int and 0 <= value[k] < 2**31,
                'protocol_error','Invalid endpoint token capacity.')
    require(type(value['reserve_output_tokens']) is int and 0 <= value['reserve_output_tokens'] < 2**31,
            'protocol_error','Invalid endpoint output reserve.')
    return dict(value)


def validate_configuration(value, session):
    wire.fields(value, ('capacity', 'model_settings'))
    quote = validate_quote(value['capacity'], session)
    settings = value['model_settings']
    wire.fields(settings, ('model', 'reasoning_effort', 'source', 'capability_source', 'model_limits',
                           'requested', 'effective', 'sources', 'adjustments'))
    for key in ('model', 'reasoning_effort'):
        identity = settings[key]
        require(identity is None or type(identity) is str and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._:/-]{0,199}', identity),
                'protocol_error', 'Invalid projected native setting.')
    require(settings['source'] == ('native_thread' if settings['model'] or settings['reasoning_effort'] else 'unavailable')
            and settings['capability_source'] in ('unavailable', 'operator_model_context'), 'protocol_error',
            'Invalid setting provenance.')
    wire.fields(settings['effective'], TOKEN_SETTINGS)
    limits = settings['model_limits']
    wire.fields(limits, ('window_tokens', 'max_input_tokens', 'max_output_tokens'))
    window = limits['window_tokens']
    require((window is None) == (settings['capability_source'] == 'unavailable') and
            all(v is None or type(v) is int and type(window) is int and 0 < v <= window < 2**31 for v in limits.values()),
            'protocol_error', 'Invalid per-model capabilities.')
    wire.fields(settings['requested'], TOKEN_SETTINGS)
    wire.fields(settings['sources'], (*TOKEN_SETTINGS, *LIMITS, 'maximum_token_bytes'))
    require(all(v in ('unavailable', 'role_default', 'operator_preference', 'operator_model_context', 'effective_window')
                for v in settings['sources'].values()), 'protocol_error', 'Unknown capacity source.')
    expected_adjustments = []
    for key in TOKEN_SETTINGS:
        requested = settings['requested'][key]
        effective = settings['effective'][key]
        require((requested is None or type(requested) is int and 0 <= requested < 2**31)
                and type(effective) is type(quote[key]) and effective == quote[key],
                'protocol_error', 'Inconsistent token limits.')
        if requested is not None and requested != effective:
            expected_adjustments.append(key)
    require(settings['adjustments'] == expected_adjustments, 'protocol_error', 'Inconsistent capacity adjustments.')
    return {'capacity': quote, 'model_settings': settings}


def exact(value, expected):
    require(value == expected, 'protocol_error','Transfer acknowledgement does not match the selected action.')
    return value


def selected(message, context, caps):
    wire.text(message, caps['message_bytes'])
    require(type(context) in (tuple,list) and len(context) <= caps['fragment_count'],'too_many_fragments',
            f"Selected context exceeds {caps['fragment_count']} fragments.")
    total = len(message.encode())
    for item in context:
        wire.text(item, caps['fragment_bytes'])
        total += len(item.encode())
        require(total <= caps['logical_request_bytes'], 'request_too_large', 'Logical text exceeds the negotiated request limit.')
    value = {'schema':REQUEST_SCHEMA, 'message':message, 'context':list(context)}
    raw = wire.encode(value)
    require(len(raw) <= caps['logical_request_bytes'], 'request_too_large',
            f"Prepared request is {len(raw)} bytes; endpoint permits {caps['logical_request_bytes']} bytes.")
    return value, raw


def submit(session, message, context, action_id, resume, caps):
    require(type(resume) is bool, 'invalid_contract', 'Resume must be explicit.')
    wire.native_id(action_id)
    caps = validate_quote(caps, session) if caps is not None else session.capacity()
    value, raw = selected(message, context, caps)
    digest = fingerprint(raw)
    args = {**scope(session), 'action_id':action_id,'policy_revision':caps['policy_revision']}
    invoke = session._client._expanded

    def preparation(reply):
        wire.fields(reply, ('action_id','state'))
        require(reply['action_id'] == action_id and reply['state'] in ('staging','accepted','committing','refused'),
                'protocol_error','Unexpected stage acknowledgement.')
        return reply['state']
    known = {'native':{**scope(session),'request_sha256':digest}}
    state = invoke('request.prepare',{**args,'bytes':len(raw),'sha256':digest,'resume':resume},preparation)
    check_ack = lambda reply: session._check_ack(reply, digest)
    if state in ('accepted','committing'):
        reply = invoke('request.lookup',args,check_ack,known=known)
    else:
        require(state == 'staging','action_consumed','Previous request action was consumed.')
        commit_args = {**args,'resume':resume}
        if len(raw) + len(wire.encode(commit_args)) + 256 < wire.MAX_REQUEST:
            commit_args['inline'] = value
        else:
            for offset in range(0,len(raw),CHUNK_BYTES):
                block = raw[offset:offset+CHUNK_BYTES]
                part_hash = fingerprint(block)
                expected = {'action_id':action_id,'offset':offset,'sha256':part_hash}
                invoke('request.chunk',{**args,'offset':offset,'data':base64.b64encode(block).decode('ascii'),'sha256':part_hash},
                       lambda reply: exact(reply,expected))
        reply = invoke('request.commit',commit_args,check_ack,known=known)
    return session._accepted(reply, digest)


def result(request):
    digest = None
    size = None
    raw = bytearray()

    def validate(page):
        wire.fields(page,('request_handle','sha256','bytes','offset','chunk_sha256','data','thread_status','active_flags'))
        require(page['request_handle'] == request.handle and type(page['offset']) is int and page['offset'] == len(raw)
                and type(page['bytes']) is int and len(raw) < page['bytes'] <= MAX_LOGICAL,
                'protocol_error','Unexpected result page extent.')
        wire.handle(page['sha256'])
        require(digest is None or (digest,size) == (page['sha256'],page['bytes']), 'protocol_error','Result pages changed identity.')
        expected_bytes = min(RESULT_CHUNK_BYTES,page['bytes'] - len(raw))
        require(type(page['data']) is str and len(page['data']) == (expected_bytes+2)//3*4,'protocol_error','Invalid result chunk.')
        try:
            block = base64.b64decode(page['data'], validate=True)
        except (ValueError,TypeError):
            raise ClientError('protocol_error','Invalid result encoding.') from None
        require(len(block) == expected_bytes and fingerprint(block) == wire.handle(page['chunk_sha256']),
                'protocol_error','Result chunk failed integrity validation.')
        return page, block

    while size is None or len(raw) < size:
        page, block = request._client._expanded('request.result_page',{'request_handle':request.handle,'offset':len(raw),'digest':digest},
                                                 validate,known=request._known())
        size, digest = page['bytes'],page['sha256']
        raw.extend(block)
    require(fingerprint(raw) == digest,'result_integrity','Complete result digest differs.')
    try:
        value = json.loads(raw.decode('utf-8'),object_pairs_hook=wire._pairs,parse_float=wire.finite_number,
                           parse_constant=lambda _: (_ for _ in ()).throw(ValueError()))
    except (ValueError,UnicodeError,RecursionError):
        raise ClientError('protocol_error','Invalid complete terminal result.') from None
    require(type(value) is dict and 'active_flags' not in value and 'thread_status' not in value,
            'protocol_error','Unexpected terminal result fields.')
    value.update(active_flags=page['active_flags'],thread_status=page['thread_status'])
    return request._validate_result(value, max_text=MAX_LOGICAL)

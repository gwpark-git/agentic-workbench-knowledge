"""Independent client realization of the published wb.python.remote.v1 wire.

Normative endpoint owner: wb-python docs/REMOTE.org and wb_python/wire.py.
This module intentionally imports no Sandbox implementation or private state.
"""
import json
import hashlib
import math
import re
import uuid

from .errors import ClientError, require

SCHEMA = "wb.python.remote.v1"
REQUEST_SCHEMA = "wb.python.v1"
MAX_REQUEST = 65_536
MAX_RESPONSE = 2_097_152
MAX_ARTIFACT = 1_048_576
OPERATIONS = frozenset({"profile.list", "profile.inspect", "session.list", "session.attach", "session.resume",
                        "request.submit", "request.start", "request.status", "request.events", "request.result", "request.artifact"})
MUTATIONS = frozenset({"session.resume", "request.submit", "request.start"})
OPAQUE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,199}\Z")
PROFILE = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,79}\Z")


def fields(value, required, optional=()):
    require(type(value) is dict and set(required) <= set(value)
            and not set(value) - set(required) - set(optional),
            "invalid_contract", "Fields do not match the closed client contract.")


def token(value):
    require(type(value) is str and OPAQUE.fullmatch(value), "invalid_identifier", "A bounded opaque ID is required.")
    return value


def profile(value):
    require(type(value) is str and PROFILE.fullmatch(value), "invalid_profile", "An explicit Profile name is required.")
    return value


def native_id(value):
    require(type(value) is str, "invalid_identifier", "A canonical native UUID is required.")
    try:
        valid = str(uuid.UUID(value)) == value
    except ValueError:
        valid = False
    require(valid, "invalid_identifier", "A canonical native UUID is required.")
    return value


def handle(value):
    require(type(value) is str and re.fullmatch(r"[0-9a-f]{64}", value),
            "invalid_identifier", "Use the published application handle, not a native queue/Turn ID.")
    return value


def text(value, limit=32_768):
    require(type(value) is str, "invalid_text", "Explicit UTF8 text is required.")
    try:
        valid = bool(value.strip()) and "\x00" not in value and len(value.encode("utf-8")) <= limit
    except UnicodeError:
        valid = False
    require(valid, "invalid_text", "Selected text must be nonblank bounded UTF8.")
    return value


def encode(value):
    try:
        return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    except (ValueError, TypeError, UnicodeError, OverflowError, RecursionError):
        raise ClientError("invalid_contract", "Finite bounded UTF8 JSON is required.") from None


def selected_request(message, context=()):
    text(message)
    require(type(context) in (tuple, list) and len(context) <= 8,
            "invalid_context", "Supply at most eight explicit text fragments; no objects/files are collected.")
    for fragment in context:
        text(fragment, 16_384)
    result = {"message": message, "context": list(context)}
    require(len(encode(result)) <= MAX_REQUEST, "request_too_large", "Selected request/context exceeds its byte bound.")
    return result


def request_sha256(selected):
    """Match the published Sandbox RequestSpec hash, without importing it."""
    fields(selected, ("message", "context"))
    normalized = selected_request(selected["message"], selected["context"])
    return hashlib.sha256(encode({"schema": REQUEST_SCHEMA, **normalized})).hexdigest()


def request(identity, operation, arguments, *, schema=SCHEMA, operations=OPERATIONS):
    token(identity)
    require(len(identity) <= 128 and operation in operations, "unsupported_operation", "Unsupported closed endpoint operation.")
    require(type(arguments) is dict, "invalid_contract", "Explicit operation arguments are required.")
    raw = encode({"schema": schema, "id": identity, "operation": operation, "arguments": arguments})
    require(len(raw) <= MAX_REQUEST, "request_too_large", "Wire request exceeds its byte bound.")
    return raw


def _pairs(items):
    value = {}
    for key, item in items:
        require(key not in value, "protocol_error", "Duplicate response fields are not supported.")
        value[key] = item
    return value


def finite_number(text):
    value = float(text)
    if not math.isfinite(value):
        raise ValueError("Nonfinite JSON number")
    return value


def response(raw, identity, *, schema=SCHEMA):
    require(type(raw) is bytes and len(raw) <= MAX_RESPONSE, "protocol_error", "Endpoint response exceeds its byte bound.")
    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs, parse_float=finite_number,
                           parse_constant=lambda _: (_ for _ in ()).throw(ValueError()))
    except (ValueError, UnicodeError, TypeError, RecursionError):
        raise ClientError("protocol_error", "Endpoint must return one bounded finite UTF8 JSON document.") from None
    require(type(value) is dict, "protocol_error", "Endpoint response must be an object.")
    if (schema != SCHEMA and value.get("schema") == SCHEMA and value.get("id") == identity
            and type(value.get("error")) is dict and value["error"].get("code") == "unsupported_schema"):
        return value
    require(value.get("schema") == schema, "protocol_error" if schema != SCHEMA else "unsupported_schema",
            "Endpoint wire version is unsupported.")
    require(value.get("id") == identity, "protocol_error", "Endpoint response correlation does not match this call.")
    require((set(value) == {"schema", "id", "result"} and type(value["result"]) is dict)
            or (set(value) == {"schema", "id", "error"} and type(value["error"]) is dict),
            "protocol_error", "Endpoint response must contain exactly one result or error.")
    return value


def native_reference(value, *, expected_profile=None, expected_thread=None):
    fields(value, ("profile", "thread_id", "session_id", "queued_submission_id", "client_user_message_id", "turn_id", "correlation_item_id"))
    profile(value["profile"])
    for key in ("thread_id", "session_id", "client_user_message_id"):
        native_id(value[key])
    token(value["queued_submission_id"])
    if value["turn_id"] is not None:
        native_id(value["turn_id"])
    if value["correlation_item_id"] is not None:
        token(value["correlation_item_id"])
        require(value["turn_id"] is not None, "protocol_error", "Correlation items need an exact native Turn.")
    require(expected_profile is None or value["profile"] == expected_profile, "protocol_error", "Endpoint returned a different Profile.")
    require(expected_thread is None or value["thread_id"] == expected_thread, "protocol_error", "Endpoint returned a different native Thread.")
    return dict(value)

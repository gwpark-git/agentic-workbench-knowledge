"""Local control-plane adapter for an authenticated Notebook principal.

The operator owns the script directory, pins, routes and check evidence. A browser
supplies choices and research records. It never supplies a command or credentials.
"""
from dataclasses import dataclass, field
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

from .editing import InterfaceError, fields, uuid_text


@dataclass(frozen=True)
class ConfinedConnection:
    policy_path: str
    native_socket: str
    session_id: str


@dataclass(frozen=True)
class ProfileRoute:
    actions: tuple[str, ...]
    children: dict[str, tuple[str, ...]] = field(default_factory=dict)
    selectors: tuple[str, ...] = ()
    review_branches: tuple[str, ...] = ()
    targets: tuple[str, ...] = ()
    park_checks: dict[str, str] = field(default_factory=dict)
    context_budget: int = 16384
    kind: str = "ordinary"
    native: ConfinedConnection | None = None


_COMMANDS = {"preview": "derived-preview", "create": "derived-create", "lookup": "derived-lookup",
             "status": "startup", "context": "derived-context", "park": "park",
             "finalize": "branch-finalize", "propose": "branch-propose", "review": "branch-review",
             "integrate": "branch-integrate", "disposition": "branch-disposition"}


def _choice(value, admitted):
    if not isinstance(value, str) or value not in admitted:
        raise InterfaceError("The selected operation or destination is outside this Profile action grant.")
    return value


def _digest(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-f0-9]{64}", value):
        raise InterfaceError("Use the exact SHA-256 from the reviewed edition.")
    return value


def _selections(values, admitted):
    if not isinstance(values, list) or len(values) > 64:
        raise InterfaceError("Choose a bounded list of reference IDs.")
    chosen = [_choice(value, admitted) for value in values]
    if len(set(chosen)) != len(chosen):
        raise InterfaceError("Choose each reference once.")
    return chosen


def _public(result, keys):
    return {key: result[key] for key in keys.split() if key in result}


class LocalProfileActions:
    def __init__(self, workspace, helper, *, principal, routes, scripts_sha256):
        self.workspace = Path(workspace)
        self.helper = Path(helper)
        self.principal = principal
        self.routes = dict(routes)
        self.pins = dict(scripts_sha256)
        self._available = None
        if (not self.workspace.is_absolute() or not self.helper.is_absolute() or
                self.helper.name != 'session_protocols.py' or self.helper.name not in self.pins or
                not isinstance(principal, str) or not principal):
            raise ValueError("Configure a pinned Session Protocols installation and authenticated principal.")
        for (profile, thread), route in self.routes.items():
            if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,79}", profile):
                raise ValueError("Configure an exact Profile name.")
            uuid_text(thread)
            if not set(route.actions) <= _COMMANDS.keys() or route.kind not in ('ordinary','duplicate','branch'):
                raise ValueError("Select supported Profile actions and the actual Profile kind.")
            if type(route.context_budget) is not int or not 1 <= route.context_budget <= 65536:
                raise ValueError("Configure a bounded context budget.")

    def _checked(self):
        directory = self.helper.parent
        if (not (self.workspace / '.codex/session-protocols.json').is_file() or
                directory.resolve() != directory):
            raise InterfaceError("The installed Profile helper or configured workspace is unavailable.")
        for name, digest in self.pins.items():
            if not re.fullmatch(r'[A-Za-z0-9_]+\.py', name):
                raise InterfaceError('Invalid installed Profile helper pin.')
            path = directory / name
            if path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
                raise InterfaceError("The installed Profile helper changed. Review the operator pins.")

    def _call(self, command, *args, record=None):
        self._checked()
        try:
            proc = subprocess.run([sys.executable, '-I', '-S', '-B', str(self.helper), '--workspace', str(self.workspace),
                                   command, *args], input=json.dumps(record) if record is not None else '',
                                  capture_output=True, text=True, timeout=30, cwd=self.helper.parent)
        except subprocess.TimeoutExpired:
            raise InterfaceError("The Profile action did not acknowledge. Check the original operation before retrying.") from None
        if proc.returncode:
            # Canonical error messages may contain private paths or scientific text.
            if 'fingerprint' in proc.stderr.lower() or 'stale' in proc.stderr.lower():
                raise InterfaceError("The reviewed edition or request changed. Refresh its preview.")
            if 'confine' in proc.stderr.lower() or 'admission' in proc.stderr.lower():
                raise InterfaceError("Branch research requires a current, independently confined destination.")
            raise InterfaceError("Session Protocols refused the action. Check the active binding, edition and operator grant.")
        if len(proc.stdout.encode()) > 512 * 1024:
            raise InterfaceError("The Profile result exceeds the Notebook receipt limit.")
        data = json.loads(proc.stdout)
        if type(data) is not dict:
            raise InterfaceError("The installed helper returned an incompatible receipt.")
        return data

    def options(self, principal):
        if principal != self.principal:
            return []
        self._checked()
        if self._available is None:
            probe = subprocess.run([sys.executable, '-I', '-S', '-B', str(self.helper), '--help'],
                                   cwd=self.helper.parent, capture_output=True, text=True, timeout=5)
            if probe.returncode:
                raise InterfaceError('Cannot negotiate the installed Profile controller.')
            self._available = {name for name, cmd in _COMMANDS.items() if cmd in probe.stdout}
        return [{"profile": profile, "thread": thread, "kind": route.kind,
                 "actions": sorted(set(route.actions) & self._available),
                 "children": route.children, "selectors": route.selectors, "review_branches": route.review_branches,
                 "targets": route.targets} for (profile, thread), route in self.routes.items()]

    def _branch_route(self, profile, thread):
        route = self.routes.get((profile, thread))
        if route and route.kind == 'branch':
            return route
        for (name, _), other in self.routes.items():
            if (name == profile and other.kind == 'branch') or 'branch' in other.children.get(profile, ()):
                raise InterfaceError('This Branch requires its own admitted Profile and Thread.')
        return None

    def native_visible(self, profile, thread, principal):
        try:
            route = self._branch_route(profile, thread)
        except InterfaceError:
            return False
        return route is None or (principal == self.principal and route.native is not None)

    def admit_native(self, principal, client, profile, thread, session_id=None):
        route = self._branch_route(profile, thread)
        if route is None:
            return None
        pin = route.native
        if (principal != self.principal or pin is None or
                (session_id is not None and session_id != pin.session_id)):
            raise InterfaceError('Use the dedicated confined Notebook and native Branch destination.')
        from wb_python.endpoint import OperatorPolicy
        from wb_python.local import LocalTransport
        transport = getattr(client, '_transport', None)
        if (type(transport) is not LocalTransport or transport._policy_path != pin.policy_path or
                getattr(transport, '_branch_research', False) is not True):
            raise InterfaceError('Branch research requires the dedicated local endpoint.')
        policy = OperatorPolicy.load(pin.policy_path)
        policy.thread(profile, thread)
        if (policy.principal != principal or policy.native_socket != pin.native_socket
                or policy.helper_path != str(self.helper) or policy.helper_sha256 != self.pins[self.helper.name]
                or policy.workspace != str(self.workspace)):
            raise InterfaceError('The dedicated endpoint identity or helper has changed.')
        result = self._call('derived-admission', '--profile', profile, '--thread', thread, '--principal', principal,
                            '--contents-pid', str(os.getpid()), '--native-socket', pin.native_socket,
                            '--session-id', pin.session_id)
        if result.get('state') != 'ADMITTED':
            raise InterfaceError('The running Notebook and native worker lack current Branch admission.')
        return route

    def context(self, profile, thread, request, selectors, budget):
        args = ['--thread', thread, '--principal', self.principal, '--profile', profile,
                '--request', uuid_text(request), '--budget', str(budget)]
        for selector in selectors:
            args.extend(['--select', selector])
        result = self._call('derived-context', *args)
        return {**_public(result, 'state profile thread request complete budget receipt changed_editions fresh_context_required'),
                'items': [_public(row, 'selector status sha256 bytes section text reason') for row in result['items']]}

    def run(self, principal, profile, thread, action, data, client=None):
        if principal != self.principal:
            raise InterfaceError("This account has no local Profile actions.")
        if not isinstance(profile, str) or not isinstance(thread, str) or type(data) is not dict:
            raise InterfaceError('Select a Profile, its Thread and a structured action.')
        route = self.routes.get((profile, thread))
        if route is None:
            raise InterfaceError("The selected Profile and Thread are unavailable here.")
        _choice(action, route.actions)
        if route.kind == 'branch' and action in ('context','park','finalize','propose'):
            self.admit_native(principal, client, profile, thread)
        if action == 'lookup':
            fields(data, ['child', 'operation', 'fingerprint'])
            child = _choice(data['child'], route.children)
            fingerprint = _digest(data['fingerprint'])
            result = self._call('derived-lookup', '--principal', principal, '--operation', uuid_text(data['operation']))
            if result.get('state') != 'UNKNOWN' and (result.get('source') != profile or result.get('profile') != child
                                                     or result.get('fingerprint') != fingerprint):
                raise InterfaceError("The operation does not match this reviewed destination and fingerprint.")
            return _public(result, 'state operation fingerprint kind source profile')
        if action == 'status' and (route.kind == 'branch' or 'branch' in data):
            fields(data, [], ['branch'])
            target = _choice(data.get('branch', profile), (profile,) if route.kind == 'branch' else route.review_branches)
            result = self._call('derived-status', '--profile', target, '--thread', thread, '--principal', principal)
            return {'state': 'PROFILE_METADATA', **_public(result, 'kind source child status work_root selectors record_state')}
        current = self._call('startup', '--thread', thread)
        if current.get('profile') != profile or current.get('state') != 'READY':
            raise InterfaceError("This Thread no longer has the selected confirmed Profile. Reconnect before using it.")
        relation = current.get('relation') or {}
        if relation.get('kind', 'ordinary') != route.kind:
            raise InterfaceError("The configured Profile kind changed. Ask the operator to refresh this destination.")
        caller = ['--thread', thread, '--principal', self.principal]
        if action == 'status':
            fields(data, [])
            return {**_public(current, 'state profile thread_id record_state handoff_sha256'),
                    'relation': _public(relation, 'kind source child status work_root selectors')}
        if action in ('preview', 'create'):
            fields(data, ['kind', 'child', 'selectors'] + (['operation','fingerprint'] if action == 'create' else []))
            child = _choice(data['child'], route.children)
            kind = _choice(data['kind'], route.children[child])
            selectors = _selections(data['selectors'], route.selectors)
            args = [*caller, '--source', profile, '--child', child, '--kind', kind]
            for selected in selectors:
                args.extend(['--select', selected])
            if action == 'create':
                args.extend(['--operation', uuid_text(data['operation']), '--fingerprint', _digest(data['fingerprint'])])
            result = self._call(_COMMANDS[action], *args)
            public = _public(result, 'state operation fingerprint kind source profile')
            if action == 'preview':
                public['cutoff'] = _public(result.get('cutoff', {}), 'owner_sha256 handoff_sha256')
                public['items'] = [_public(row, 'selector action sha256 copy_sha256 section bytes reason dependencies') for row in result['items']]
            return public
        if action == 'context':
            fields(data, ['request', 'selectors'])
            return self.context(profile, thread, data['request'], _selections(data['selectors'], route.selectors), route.context_budget)
        if action == 'park':
            fields(data, [])
            checks = route.park_checks.get(current.get('receipt_path'))
            if not checks or current.get('record_state') != 'SAVED':
                raise InterfaceError("Park requires a current SAVED handoff and operator-verified checks for this Thread.")
            result = self._call('park', '--thread', thread, '--receipt', current['receipt_path'], '--checks-file', checks)
            return _public(result, 'state profile thread_id')
        return self._reconcile(route, action, data, profile, thread)

    def _reconcile(self, route, action, data, profile, thread):
        required = {'finalize': ['items'], 'propose': ['cut','items'], 'review': ['proposal','item'],
                    'integrate': ['operation','reviews'], 'disposition': ['choice','reason']}[action]
        if action == 'propose' and 'proposal' in data:
            required = ['proposal']
        optional = {'review':['fingerprint','decision','reason','acknowledge_changed_base'], 'disposition':['operation']}.get(action, [])
        fields(data, [*required, 'branch'], optional)
        allowed = route.review_branches
        if action in ('finalize','propose'):
            allowed = (profile,) if route.kind == 'branch' else ()
        branch = _choice(data['branch'], allowed)
        record = {key:value for key,value in data.items() if key != 'branch'}
        if action == 'finalize':
            if not isinstance(record['items'], list) or not 1 <= len(record['items']) <= 32:
                raise InterfaceError("Select the bounded local findings to finalize.")
            for item in record['items']:
                fields(item, ['id','local_file','local_sha256','target','base','classification','assumptions',
                              'applicability','evidence_sha256','author'])
                _choice(item['target'], route.targets)
        record['principal'] = self.principal
        result = self._call(_COMMANDS[action], '--thread', thread, '--branch', branch, record=record)
        public = _public(result, 'state cut proposal review item fingerprint classification base current proposed '
                         'base_basis selector base_changed before base_sha256 effect proposed_sha256 evidence_sha256 assumptions '
                         'applicability author decision reason items operation choice inventory_sha256 disposition scope accepted_effects')
        if 'destination' in result:
            public['destination'] = _public(result['destination'], 'parent heading')
        return public

"""Principal-owned, serialized Notebook actions; the underlying backends own execution."""
import hashlib
import json
import re
import threading
import time
from dataclasses import dataclass, field, replace
from uuid import uuid4

from wb_client import ClientError
from wb_client.contract import encode as wire_encode, request_sha256, selected_request

from .capacity import ADMIN_HTTP_LIMIT, LEGACY, Capacity, probe
from .cell_response import RESULT_SCHEMA, compose_cell, present_cell
from .context import ContextGrants, ROUTING, UNKNOWN_ROLE, grants_for, prepare
from .editing import TARGET, InterfaceError, bounded, cell_access_instruction, compose, fields, present, strict_json, uuid_text

LIFETIME = 12 * 3600


@dataclass
class Ticket:
    fingerprint: str
    created: float
    kind: str
    target: dict | None = None
    request: object = None
    reference: str | None = None
    error: str | None = None
    discarded: bool = False
    state: str = "queued"
    mode: str | None = None
    references: list = field(default_factory=list)
    metrics: dict = field(default_factory=dict)
    role: str = UNKNOWN_ROLE
    request_sha256: str | None = None
    reference_delivery: str = "not supplied"
    capacity: Capacity = LEGACY
    preference: str | None = None
    placement: str | None = None
    session: object = None


class Workbench:
    """Construct separately for every authenticated user in the server factory."""
    def __init__(self, client=None, runner=None, *, single_writer=False, context_for=None,
                 destination_admin=None, http_limit=ADMIN_HTTP_LIMIT, profile_actions=None, studies=None,
                 application_link=None):
        if type(http_limit) is not int or http_limit <= 0:
            raise ValueError("Configure a positive HTTP request-body budget.")
        self.http_limit = http_limit
        self.application_link = application_link
        self.studies = studies
        self.profile_actions = profile_actions
        self.context_for = context_for
        self.destination_admin = destination_admin
        self.client, self.runner = client, runner
        self.account = None
        self.native_tasks = False
        self._validate_binding = None
        self.single_writer = single_writer is True
        self.epoch = str(uuid4())
        self.lock = threading.Lock()
        self.connections = {}
        self.tickets = {}
        self.branch_shares = {}

    @property
    def body_limit(self):
        if self._validate_binding is not None:
            self._validate_binding()
        if (self.account or {}).get("role") == "Admin":
            return self.http_limit
        return min(self.http_limit, LEGACY.http_body_bytes)

    @property
    def can_register_destination(self):
        return (self.destination_admin is not None and
                (self.account or {}).get("role") == "Admin")

    def options(self, principal=None):
        if self._validate_binding is not None:
            self._validate_binding()
        result = {"notebook_protocol": 2, "receipt_recovery": True, "generation": True, "templates": ContextGrants(()).options(), "routing": ROUTING, "role": UNKNOWN_ROLE,
                  "epoch": self.epoch, "single_writer": self.single_writer, "destinations": [], "presets": [],
                  "account": self.account, "native_tasks": self.native_tasks,
                  "destination_registration": self.can_register_destination,
                  "agent_note": "No Agent connection has been configured.",
                  "runner_note": "No sandbox preset runner is configured."}
        if self.application_link is not None and self.studies is None and principal == self.application_link.principal:
            result["linked_notebook"] = self.application_link.notebook
        result["managed_studies"] = self.studies is not None and principal == self.studies.principal
        if result["managed_studies"]:
            result["study_cell_instructions"] = True
            result["notebook_rule_path"] = getattr(self.studies, "notebook_path", None)
            result["agent_visit_origin"] = self.studies.visit_origin
            result["working_copy"] = callable(getattr(self.studies, "workspace_request", None))
            result["visit_release"] = callable(getattr(self.studies, "visit_release", None))
        if result["managed_studies"] and self.studies.cell_capacity is not None:
            result["study_cell_capacity"] = self.studies.cell_capacity.public()
        result["profile_actions"] = []
        if self.profile_actions is not None:
            try:
                result["profile_actions"] = self.profile_actions.options(principal)
            except (OSError, ValueError, InterfaceError):
                result["profile_actions_note"] = "The installed local Profile controller is unavailable."
        if self.client is not None:
            try:
                if self.can_register_destination:
                    result["destinations"] = self.destination_admin.list_destinations()
                else:
                    profiles = {p.name for p in self.client.profiles()}
                    result["destinations"] = [{"profile": s.profile, "thread": s.thread_id}
                                              for s in self.client.sessions() if s.profile in profiles]
                if self.profile_actions is not None:
                    result["destinations"] = [row for row in result["destinations"]
                                              if self.profile_actions.native_visible(row["profile"], row["thread"], principal)]
                result["agent_note"] = "Choose an admitted conversation." if result["destinations"] else "No conversations are admitted."
            except (ValueError, OSError):
                result["agent_note"] = "Cannot list admitted conversations. Check the operator connection."
        if self.runner is not None:
            try:
                result["presets"] = self.runner.capabilities()
                result["runner_note"] = "Sandbox runner"
            except (ValueError, OSError):
                result["runner_note"] = "The configured sandbox runner is unavailable."
        return result

    def dispatch(self, operation, body, *, principal=None):
        if operation != "options" and self._validate_binding is not None:
            self._validate_binding()
        if operation == "study":
            fields(body, ["epoch", "action", "data"])
            if body["epoch"] != self.epoch or self.studies is None:
                raise InterfaceError("The study connection changed or is unavailable. Refresh its status.")
            return self.studies.run(principal, body["action"], body["data"])
        if operation == "profile-action":
            fields(body, ["epoch", "profile", "thread", "action", "data"])
            if body["epoch"] != self.epoch or self.profile_actions is None:
                raise InterfaceError("The local Profile controller is unavailable. Refresh the connection.")
            return self.profile_actions.run(principal, body["profile"], body["thread"], body["action"], body["data"], self.client)
        if operation == "register-destination":
            return self._register_destination(body)
        if operation == "activity":
            return self._activity(body, principal)
        if operation == "send":
            if type(body) is not dict or body.get("epoch") != self.epoch:
                raise InterfaceError("The server connection changed. Reconnect before sending.")
            return self._send({k: v for k, v in body.items() if k != "epoch"}, principal)
        with self.lock:
            if operation == "options":
                fields(body, [])
                return self.options(principal)
            if type(body) is not dict or body.get("epoch") != self.epoch:
                raise InterfaceError("The server connection changed. Reconnect and check the original request before sending again.")
            data = {k: v for k, v in body.items() if k != "epoch"}
            if operation == 'share-once':
                fields(data, ['connection','sha256'])
                connection = uuid_text(data['connection'])
                if not self._branch(principal, self.connections.get(connection)):
                    raise InterfaceError('Select the admitted Branch connection before sharing data.')
                if not isinstance(data['sha256'], str) or not re.fullmatch('[a-f0-9]{64}', data['sha256']):
                    raise InterfaceError('Review the exact attachment before sharing.')
                self._expire()
                if len(self.branch_shares) >= 128:
                    raise InterfaceError('The pending attachment approval limit has been reached.')
                grant = str(uuid4())
                self.branch_shares[grant] = (principal, connection, data['sha256'], time.monotonic() + 900)
                return {'approval': grant}
            if operation == "connect":
                fields(data, ["profile", "thread"])
                if self.client is None:
                    raise InterfaceError("No Agent connection has been configured.")
                if self.profile_actions is not None:
                    self.profile_actions.admit_native(principal, self.client, data['profile'], data['thread'])
                session = self.client.attach(data["profile"], data["thread"])
                branch = self._branch(principal, session)
                grants = self._grants(session, branch)
                capacity = probe(session, self.account, self.body_limit)
                details = {"templates": grants.options(), "resources": grants.resources(),
                           "role": grants.role_label(), "routing": ROUTING,
                           "notebook_protocol": 2, "capacity": capacity.public()}
                if branch:
                    details['branch_selectors'] = list(branch.selectors)
                for identity, other in self.connections.items():
                    if (other.profile, other.thread_id, other.session_id) == (session.profile, session.thread_id, session.session_id):
                        return {"connection": identity, **details}
                if len(self.connections) >= 128:
                    raise InterfaceError("Connection capacity reached. Contact the operator.")
                identity = str(uuid4())
                self.connections[identity] = session
                return {"connection": identity, **details}
            self._expire()
            if operation == "recover":
                return self._recover(data, principal)
            fields(data, ["ticket"], ["include_receipt"] if operation == "status" else [])
            if "include_receipt" in data and type(data["include_receipt"]) is not bool:
                raise InterfaceError("The receipt selection must be a boolean.")
            ticket = self.tickets.get(data["ticket"])
            if ticket is None or ticket.discarded:
                raise InterfaceError("This result is no longer tracked. Recover an Agent request with its original handle.")
            if operation == "discard":
                ticket.discarded = True
                ticket.request = ticket.target = None
                return {"discarded": True}
            self._branch(principal, ticket.session)
            if ticket.state == "preparing":
                if operation == "status":
                    return {"state": "preparing"}
                raise InterfaceError("Preparing the submitted request. Check its status.")
            if (operation == "status" and ticket.state == "unresolved" and ticket.capacity.expanded
                    and ticket.request_sha256 and hasattr(ticket.session, "recover_expanded")):
                # A lookup reads only the first commit record. A missing ACK never authorizes another mutation.
                try:
                    recovered = ticket.session.recover_expanded(data["ticket"], ticket.request_sha256,
                                                                capacity=ticket.capacity.quote)
                except ClientError:
                    pass
                else:
                    ticket.request, ticket.reference = recovered, recovered.handle
                    ticket.state, ticket.error = "queued", None
                    if ticket.references:
                        ticket.reference_delivery = "supplied"
            if ticket.error:
                if operation == "status":
                    return {"state": ticket.state, "message": ticket.error, "reference": ticket.reference}
                raise InterfaceError(ticket.error)
            if ticket.kind == "preset":
                if operation == "status":
                    return {"state": self.runner.status(ticket.reference)}
                if operation == "receive":
                    return self.runner.receive(ticket.reference)
            elif operation == "status":
                snap = ticket.request.status()
                result = {"state": snap["state"], "flags": snap["active_flags"]}
                if data.get("include_receipt"):
                    result["receipt"] = self._ack(data["ticket"], ticket)
                return result
            elif operation == "receive":
                try:
                    result = (ticket.request.result_expanded() if ticket.capacity.expanded else ticket.request.result())
                except ClientError as exc:
                    if exc.code not in {"protocol_error", "native_identity_mismatch"}:
                        raise
                    raise InterfaceError("The returned result failed identity or integrity checks. Open the original conversation.") from None
                return self._present(ticket, result)
            raise InterfaceError("Unknown Notebook action.")

    def _register_destination(self, body):
        if not self.can_register_destination:
            raise InterfaceError("This account cannot register Agent destinations.")
        fields(body, ["epoch", "profile", "thread"])
        if body["epoch"] != self.epoch:
            raise InterfaceError("The server connection changed. Refresh destinations before registering.")
        profile = bounded(body["profile"], 80).strip()
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,79}", profile):
            raise InterfaceError("Enter the exact Session Profile name.")
        thread = bounded(body["thread"], 64).strip().lower().removeprefix("codex://threads/")
        try:
            uuid_text(thread)
        except InterfaceError:
            raise InterfaceError("Enter the Codex Thread ID or its codex://threads/ link.") from None
        if self.profile_actions is not None and not self.profile_actions.native_visible(profile, thread, self.account["user_id"]):
            raise InterfaceError("Use the confined Branch destination for research.")
        return self.destination_admin.register(self.account["user_id"], profile, thread)

    def _activity(self, body, principal=None):
        fields(body, ["epoch", "ticket", "after", "limit"])
        if body["epoch"] != self.epoch or type(body["ticket"]) is not str:
            raise InterfaceError("This request belongs to a different Notebook connection.")
        after, limit = body["after"], body["limit"]
        if ((after is not None and (type(after) is not str or len(after) > 1024))
                or type(limit) is not int or not 1 <= limit <= 32):
            raise InterfaceError("Invalid public activity cursor or page limit.")
        with self.lock:
            self._expire()
            ticket = self.tickets.get(body["ticket"])
            if ticket is None or ticket.discarded:
                raise InterfaceError("This request is no longer tracked.")
            self._branch(principal, ticket.session)
            request, state = ticket.request, ticket.state
        page = {"coverage": "unavailable", "reason": "unsupported",
                "items": [], "next": None, "more": False, "sealed": False}
        if state == "preparing" and request is None:
            page.update(coverage="pending_turn", reason=None)
        if request is not None and hasattr(request, "activity"):
            try:
                received = request.activity(after=after, limit=limit)
            except ClientError as error:
                if error.code not in ("unsupported_schema", "unsupported_operation"):
                    raise
            else:
                if received.get("request_handle") != request.handle:
                    raise InterfaceError("The activity page belongs to another request.")
                page = {k: received[k] for k in page}
        with self.lock:
            self._expire()
            if self.tickets.get(body["ticket"]) is not ticket or ticket.discarded:
                raise InterfaceError("This request is no longer tracked.")
        return {"epoch": self.epoch, "ticket": body["ticket"], **page}

    @staticmethod
    def _present(ticket, result):
        cap = ticket.capacity
        # A recovered native handle has no live Notebook write authority.
        if ticket.preference or ticket.kind == "recover":
            finals = [item["text"] for item in result["messages"] if item.get("phase") == "final_answer"]
            if result["state"] != "completed" or len(finals) != 1:
                raise InterfaceError("The request has no unique complete final answer.")
            if ticket.preference:
                return present_cell(finals[0], ticket.target, ticket.preference, ticket.mode,
                                    cap, placement=ticket.placement)
            if finals[0].lstrip().startswith("{"):
                bounded(finals[0], cap.answer_bytes)
                try:
                    value = strict_json(finals[0])
                except InterfaceError:
                    value = None
                if isinstance(value, dict) and value.get("schema") == RESULT_SCHEMA:
                    fields(value, ["schema", *TARGET, "result"])
                    return present_cell(finals[0], {k: value[k] for k in TARGET}, "auto", None, cap, recovery=True)
        return present(result, ticket.target, recovery=ticket.kind == "recover", mode=ticket.mode,
                       workspace=ticket.kind == "workspace", answer_bytes=cap.answer_bytes,
                       final_bytes=cap.logical_result_bytes, source_bytes=cap.returned_source_bytes,
                       note_bytes=cap.note_bytes)

    def _expire(self):
        now = time.monotonic()
        for grant in [k for k, v in self.branch_shares.items() if v[3] <= now]:
            del self.branch_shares[grant]
        cutoff = time.time() - LIFETIME
        for key in [k for k, t in self.tickets.items() if t.created < cutoff]:
            del self.tickets[key]

    def _recover(self, data, principal=None):
        fields(data, ["connection", "handle"])
        session = self.connections.get(data["connection"])
        handle = data["handle"]
        if session is None or type(handle) is not str or not re.fullmatch("[0-9a-f]{64}", handle):
            raise InterfaceError("Connect to the original conversation and enter its complete request handle.")
        self._branch(principal, session)
        request = self.client.request(handle)
        snapshot = request.status()
        native = snapshot["native"]
        if (native["profile"], native["thread_id"], native["session_id"]) != (session.profile, session.thread_id, session.session_id):
            raise InterfaceError("This handle belongs to another connection.")
        if len(self.tickets) >= 1024:
            raise InterfaceError("Action capacity reached.")
        key = str(uuid4())
        self.tickets[key] = Ticket("", time.time(), "recover", request=request, reference=handle, session=session,
                                   capacity=probe(session, self.account, self.body_limit))
        return {"ticket": key, "reference": handle}

    def _branch(self, principal, session):
        if self.profile_actions is not None and session is not None:
            return self.profile_actions.admit_native(principal, self.client, session.profile, session.thread_id, session.session_id)
        return None

    def _grants(self, session, branch):
        if branch:
            return ContextGrants((session.profile, session.thread_id, session.session_id), packaged_styles=False,
                                 resource_scope="Branch", resource_status="Current admitted parent references",
                                 destination_guides=branch.selectors)
        return grants_for(self.context_for, session)

    def _send(self, data, principal=None):
        fields(data, ["action", "issued", "payload"])
        action, issued, payload = uuid_text(data["action"]), data["issued"], data["payload"]
        now = time.time()
        if type(issued) not in (int, float) or not now - LIFETIME <= issued <= now + 60:
            raise InterfaceError("The request has expired. Review it again before sending.")
        if type(payload) is not dict:
            raise InterfaceError("Invalid request.")
        raw = json.dumps([issued, payload], ensure_ascii=False, sort_keys=True, allow_nan=False, separators=(",", ":"))
        fingerprint = hashlib.sha256(raw.encode("utf-8")).hexdigest()
        kind = payload.get("kind")
        if kind == "workspace" and not self.native_tasks:
            raise InterfaceError("This account has no Workbench workspace task grant.")
        session = branch = None
        selected_branch_refs = []
        capacity = LEGACY
        with self.lock:
            self._expire()
            ticket = self.tickets.get(action)
            if ticket is not None:
                if ticket.fingerprint != fingerprint or ticket.discarded:
                    raise InterfaceError("This action ID was already used. Review a new request.")
                self._branch(principal, ticket.session)
                return self._ack(action, ticket)
            if len(self.tickets) >= 1024:
                raise InterfaceError("Action capacity reached for the current tracking window.")
            if kind == "preset":
                fields(payload, ["kind", "operation", "parameters"])
                if self.runner is None:
                    raise InterfaceError("No sandbox preset runner is configured.")
                if type(payload["operation"]) is not str or type(payload["parameters"]) is not dict:
                    raise InterfaceError("Invalid preset or parameters.")
                target, message, context, resume = None, None, [], False
            else:
                session = self.connections.get(payload.get("connection"))
                if session is None:
                    raise InterfaceError("Choose a destination and connect before sending.")
                payload = dict(payload)
                branch = self._branch(principal, session)
                if branch:
                    if 'share' in payload:
                        share_approval = uuid_text(payload.pop('share_approval', None))
                    selected_branch_refs = payload.pop('branch_selectors', list(branch.selectors))
                    if (type(selected_branch_refs) is not list or any(type(v) is not str or v not in branch.selectors
                            for v in selected_branch_refs) or len(set(selected_branch_refs)) != len(selected_branch_refs)):
                        raise InterfaceError('Select the current references admitted for this Branch.')
                resume = payload.pop("resume", False)
                if type(resume) is not bool:
                    raise InterfaceError("Resume must be an explicit connection choice.")
                capacity = probe(session, self.account, self.body_limit)
                if "response_format" in payload:
                    message, context, target = compose_cell(action, payload, capacity)
                else:
                    message, context, target = compose(action, payload, message_bytes=capacity.message_bytes,
                                                      fragment_bytes=capacity.fragment_bytes,
                                                      attachment_bytes=capacity.attachment_bytes)
            if branch and 'share' in payload:
                grant = self.branch_shares.get(share_approval)
                if (not grant or grant[:3] != (principal, payload['connection'], payload['share']['sha256'])
                        or grant[3] <= time.monotonic()):
                    raise InterfaceError('Review the attachment and choose Include once for this Branch request.')
                del self.branch_shares[share_approval]
            ticket = Ticket(fingerprint, issued, kind, target=target, mode=payload.get("mode"), state="preparing",
                            capacity=capacity, preference=payload.get("response_format"), placement=payload.get("placement"),
                            session=session)
            self.tickets[action] = ticket

        supplied, references, metrics = [], [], {}
        grants = None
        try:
            if session is not None and (self.context_for or kind == "generate" or "template" in payload):
                grants = self._grants(session, branch)
            if grants and (kind == "generate" or "template" in payload or grants.template_routes or grants.project_routes):
                if capacity.expanded:
                    supplied, references, metrics = prepare(grants, payload, capacity=capacity)
                else:
                    supplied, references, metrics = prepare(grants, payload)
            with self.lock:
                if self.tickets.get(action) is not ticket or ticket.discarded:
                    raise InterfaceError("This request is no longer being tracked.")
                if grants is not None:
                    if grants != self._grants(session, branch):
                        raise InterfaceError("The destination grant changed. Review the request before sending.")
                    ticket.role = grants.role_label()
                ticket.metrics = metrics
                if kind in ("edit", "generate") or ticket.preference:
                    message += "\n" + cell_access_instruction(metrics.get("template_route_count", 0),
                                                             metrics.get("project_route_count", 0))
                if ticket.preference:
                    scope = payload.get("scope", {})
                    metrics.update(source_scope=scope.get("kind", "current"),
                                   source_cells=1 + len(scope.get("cells", [])),
                                   source_bytes=len(payload["cell"]["source"].encode()) + sum(
                                       len(row["source"].encode()) for row in scope.get("cells", [])),
                                   diagnostic="diagnostic" in payload, text_attachment="share" in payload)
                # The immutable action is now authorized for dispatch. Release the
                # principal lock while a remote stage/commit is in flight so other
                # cards can poll, complete, or detach. Replays see the reservation.
                sending = replace(ticket)
            if branch:
                self._branch(principal, session)
                branch_budget = min(branch.context_budget, capacity.logical_request_bytes)
                disclosure = self.profile_actions.context(session.profile, session.thread_id, action,
                                                          selected_branch_refs, branch_budget)
                if not disclosure['complete'] or disclosure.get('fresh_context_required'):
                    raise InterfaceError('The selected Branch context is unavailable or requires a fresh Thread. No Agent turn was submitted.')
                for row in disclosure['items']:
                    supplied.append(row['text'])
                    references.append({'id':row['selector'], 'edition':row['sha256'], 'section':row.get('section'),
                                       'bytes':row['bytes']})
                metrics.update(branch_receipt=disclosure['receipt'], changed_editions=disclosure.get('changed_editions', []))
                self._branch(principal, session)
            self._submit(action, sending, session, payload, message, context + supplied, resume)
            with self.lock:
                if self.tickets.get(action) is not ticket or ticket.discarded:
                    raise InterfaceError("This request was removed. Its native submission may already have occurred.")
                ticket.state, ticket.error = sending.state, sending.error
                ticket.request, ticket.reference = sending.request, sending.reference
                ticket.request_sha256 = sending.request_sha256
                if ticket.state in ("queued", "unresolved") and references:
                    ticket.references = references
                    ticket.reference_delivery = "supplied" if ticket.request is not None else "delivery unconfirmed"
                return self._ack(action, ticket)
        except Exception as exc:
            with self.lock:
                if ticket.discarded:
                    raise InterfaceError("This request was removed. Check its original destination for any in-flight submission.") from None
                ticket.state = "refused"
                ticket.error = str(exc) if isinstance(exc, InterfaceError) else (
                    "The approved context could not be prepared. Review the guide or choose No templates."
                )
                return self._ack(action, ticket)

    def _submit(self, action, ticket, session, payload, message, context, resume):
        kind = ticket.kind
        try:
            if kind == "preset":
                ticket.reference = self.runner.run(payload["operation"], payload["parameters"])
            else:
                cap = ticket.capacity
                message_size = len(message.encode())
                fragment_size = max((len(fragment.encode()) for fragment in context), default=0)
                dimensions = (("message bytes", message_size, cap.message_bytes),
                              ("context fragment bytes", fragment_size, cap.fragment_bytes),
                              ("context fragments", len(context), cap.fragment_count))
                for label, amount, budget in dimensions:
                    if amount > budget:
                        raise InterfaceError(f"Prepared request exceeds the endpoint limit for {label} "
                                             f"({amount:,} required, {budget:,} available). No Agent turn submitted.")
                schema = "wb.python.v2" if cap.expanded else "wb.python.v1"
                raw = wire_encode({"schema": schema, "message": message, "context": context})
                if len(raw) > cap.logical_request_bytes:
                    raise InterfaceError(f"Prepared action needs {len(raw):,} encoded bytes. This route admits "
                                         f"{cap.logical_request_bytes:,}. No content was sent to the Agent endpoint.")
                ticket.metrics["logical_request_bytes"] = len(raw)
                if cap.expanded:
                    ticket.request_sha256 = hashlib.sha256(raw).hexdigest()
                    ticket.request = session.submit_expanded(message, context=context, action_id=action,
                                                             resume=resume, capacity=cap.quote)
                    ticket.request_sha256 = ticket.request.request_sha256
                else:
                    ticket.request_sha256 = request_sha256(selected_request(message, context))
                    ticket.request = session.submit(message, context=context, resume=resume)
                ticket.reference = ticket.request.handle
            ticket.state = "queued"
        except InterfaceError:
            raise
        except ClientError as exc:
            ticket.reference = exc.request_handle
            ticket.state = "unresolved" if exc.acceptance_unknown or exc.native_acknowledged else "refused"
            if exc.acceptance_unknown or exc.native_acknowledged:
                ticket.error = "Submission is unresolved. Check the original conversation or recover the known handle before another send."
            else:
                ticket.error = f"Request refused ({exc.code}). No Agent turn was acknowledged. Check the effective limits and destination."
                if ticket.capacity.expanded:
                    if exc.code == "model_context_limit":
                        ticket.error = ("The prepared request exceeds the configured model input budget after output "
                                        "reserve. Review the selected context. No Agent turn submitted.")
                    ticket.error += " Approved bytes may already have reached the sandbox."
        except Exception as exc:
            code = getattr(exc, "code", None)
            if code in {"invalid_parameter", "invalid_contract", "permission_denied", "unsupported_operation", "capacity_exceeded"}:
                ticket.state = "refused"
                ticket.error = "The runner refused the parameters, permissions or available capacity."
            else:
                ticket.state = "unresolved"
                ticket.error = "Submission could not be confirmed. Check the original destination before retrying."

    @staticmethod
    def _ack(key, ticket):
        return {"ticket": key, "reference": ticket.reference, "message": ticket.error, "state": ticket.state,
                "mode": ticket.mode, "references": ticket.references, "role": ticket.role,
                "routing": ROUTING, "preparation": ticket.metrics, "request_sha256": ticket.request_sha256,
                "reference_delivery": ticket.reference_delivery}


def sandbox_workbench(policy_path, task_root=None, *, context_for=None, expected_principal=None, authenticated_user=None,
                      profile_actions=None, branch_research=False, studies=None):
    """Bind the sandbox backend and, for an explicit identity mapping, its capacity role."""
    from wb_client import Client
    from wb_python import LocalTransport
    from wb_python.endpoint import OperatorPolicy
    from .presets import local_decay
    if authenticated_user is not None and (
        not isinstance(authenticated_user, str) or not authenticated_user or expected_principal is None
    ):
        raise InterfaceError("Bind the authenticated Jupyter user to a Workbench policy principal.")
    policy = OperatorPolicy.load(policy_path)
    if expected_principal is not None and policy.principal != expected_principal:
        raise InterfaceError("The configured Workbench policy is for a different principal.")
    if branch_research and (profile_actions is None or authenticated_user is None or expected_principal != authenticated_user
                            or profile_actions.principal != expected_principal or task_root is not None):
        raise InterfaceError("A dedicated Branch needs a bound principal, a local controller and no preset runner.")
    transport = LocalTransport(policy, branch_research=True) if branch_research else LocalTransport(policy)
    workbench = Workbench(Client(transport), local_decay(task_root) if task_root else None,
                          context_for=context_for, profile_actions=profile_actions, studies=studies)
    if studies is not None:
        if not authenticated_user or expected_principal != authenticated_user:
            raise InterfaceError("Bind the study policy to the authenticated Notebook identity.")
        if studies.principal != authenticated_user:
            raise InterfaceError("The study route belongs to another account.")
    role = (getattr(policy, "capacity", None) or {}).get("role")
    if authenticated_user is not None and role is not None:
        workbench.account = {"user_id": authenticated_user, "role": role}
    if expected_principal is not None:
        def validate_binding():
            try:
                current = OperatorPolicy.load(policy_path)
            except (OSError, ValueError):
                raise InterfaceError("The configured Workbench policy is unavailable.") from None
            if current.principal != expected_principal:
                raise InterfaceError("The configured Workbench policy is for a different principal.")
            if authenticated_user is not None and (getattr(current, "capacity", None) or {}).get("role") != role:
                raise InterfaceError("The Workbench capacity role changed. Restart the server with the reviewed binding.")

        workbench._validate_binding = validate_binding
    return workbench

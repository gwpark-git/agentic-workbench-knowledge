"""One operator-configured managed study route for a dedicated Notebook account."""
from dataclasses import replace

from .capacity import LEGACY
from .cell_response import compose_cell, present_cell
from .comments import instructions
from .editing import QUICK_REQUEST, TARGET, InterfaceError, bounded, encode, fields, uuid_text


_STUDY_TARGET = ("profile", "activation", "thread", "session", "operation")


def _cell_action(request, action, data, capacity):
    fields(data, [*_STUDY_TARGET, "cell"], ["kind", "mode", "response_format", "placement"] +
           (["instruction", "scope", "diagnostic", "share"] if action == "cell-submit" else []))
    operation = uuid_text(data["operation"])
    mode = data.get("mode")
    kind = data.get("kind", "generate")
    response_format = data.get("response_format", "auto")
    placement = data.get("placement", "below")
    if kind not in ("generate", "edit", "explain") or (
            kind == "generate" and mode not in ("quick", "deep")) or (
            kind != "generate" and mode is not None):
        raise InterfaceError("Choose a supported cell action.")
    if placement not in ("below", "replace", "card") or response_format not in (
            "auto", "code", "markdown", "commentary"):
        raise InterfaceError("Choose a supported cell response and placement.")
    if kind == "explain" and (placement != "card" or response_format != "commentary"):
        raise InterfaceError("Choose a read-only explanation or a Markdown proposal.")
    target = {key: data[key] for key in _STUDY_TARGET}
    if action == "cell-submit":
        body = {
            "kind": kind, "connection": data["thread"],
            "instruction": data.get("instruction"), "cell": data["cell"],
            "response_format": response_format, "placement": placement,
            **{key: data[key] for key in ("mode", "scope", "diagnostic", "share") if key in data},
        }
        message, context, _ = compose_cell(operation, body, capacity or LEGACY)
        if kind == "generate" and mode == "deep":
            message += "\nCheck the assumptions and relevant edge cases. Include a short verification note where useful."
        excerpt = "\n\n".join(context)
        if capacity is None and len(excerpt.encode("utf-8")) > LEGACY.fragment_bytes:
            raise InterfaceError("The study accepts up to 16 KiB of combined source and attachments. Shorten the reviewed selection.")
        if capacity is not None:
            bounded(excerpt, capacity.logical_request_bytes)
        return request("submit", {
            **target,
            "message": bounded(message, capacity.message_bytes if capacity and capacity.expanded else LEGACY.fragment_bytes),
            ("cell_context" if capacity is not None else "excerpt"): excerpt,
        })
    fields(data["cell"], [key for key in TARGET if key != "edit_id"])
    found = request("result", target)
    if found["state"] != "completed":
        return {"state": found["state"]}
    input_evidence = found.get("input_evidence", {})
    if found.get("operation", operation) != operation or input_evidence.get("operation", operation) != operation:
        raise InterfaceError("The reported input belongs to a different request.")
    if capacity is not None and input_evidence.get("state") != "native_input_verified":
        raise InterfaceError("The study did not verify the original Notebook input. Check Recent requests.")
    messages = found.get("messages", [])
    if not messages:
        raise InterfaceError("The study returned no cell proposal. Check the original request in Recent requests.")
    cell_target = {"edit_id": operation, **data["cell"]}
    value = present_cell(messages[-1]["text"], cell_target, response_format, mode, capacity or LEGACY, placement=placement)
    from wb_python.errors import WorkbenchError

    connectable = True
    try:
        request("attach", {key: data[key] for key in _STUDY_TARGET if key != "operation"})
    except (OSError, WorkbenchError):
        # A retired or unavailable runtime can still have an authorized, settled result.
        if request("result", target) != found:
            raise InterfaceError("The study result changed during retrieval. Check the original request.")
        connectable = False
    response = {"state": "completed", "value": value, "connectable": connectable}
    if input_evidence.get("state") == "native_input_verified":
        response["input_evidence"] = input_evidence
    return response


class LocalStudies:
    def __init__(self, principal, request, *, cell_capacity=None, visit_request=None, visit_origin=None,
                 notebook_path=None, require_notebook_origin=True, forward_saved_rule_rows=False, visit_release=None, workspace_request=None):
        if not isinstance(principal, str) or not principal:
            raise ValueError("A trusted Notebook principal is required.")
        self.notebook_path = notebook_path
        self.require_notebook_origin = require_notebook_origin
        self.forward_saved_rule_rows = forward_saved_rule_rows
        self.principal = principal
        if (visit_request is None) != (visit_origin is None):
            raise ValueError("Configure both the visiting agent channel and its commissioned Sub.")
        self.visit_origin = dict(visit_origin) if visit_origin else None
        if visit_release is not None and (not callable(visit_release) or not visit_origin or
                                          not notebook_path or not require_notebook_origin):
            raise ValueError("A visitor release needs a commissioned notebook, origin and owner check.")
        if workspace_request is not None and (not callable(workspace_request) or not notebook_path
                                              or not require_notebook_origin):
            raise ValueError("A working copy needs a commissioned notebook and a task owner.")
        self.workspace_request = workspace_request
        self.visit_release = visit_release
        self.visit_request = visit_request
        self.request = request
        self.cell_capacity = cell_capacity

    @property
    def rule_paths(self):
        return self.notebook_path if isinstance(self.notebook_path, list) else [self.notebook_path]

    @classmethod
    def from_peer(cls, path, broker_uid, principal, *, notebook_cells=False, capacity_profile=None, visit_socket_path=None,
                  visit_broker_uid=None, notebook_path=None, require_notebook_origin=True, forward_saved_rule_rows=False, visit_release=None, workspace_request=None):
        from wb_python.managed_broker import ManagedPeer
        if (visit_socket_path is None) != (visit_broker_uid is None):
            raise ValueError("Configure both the visit socket and its broker UID.")
        visit_request = None
        visit_origin = None
        if visit_socket_path is not None:
            if visit_socket_path == path:
                raise ValueError("Use a dedicated visiting agent socket.")
            visit_request = ManagedPeer(visit_socket_path, visit_broker_uid, principal, notebook_cells=True).request
            visit_origin = visit_request("visit-origin", {})
        if notebook_path and not notebook_cells:
            raise ValueError("Enable Notebook cell transport for a commissioned rule-aware study.")
        if (visit_release is not None or workspace_request is not None) and not notebook_path:
            raise ValueError("Configure the saved notebook for visitor releases.")
        if capacity_profile and not notebook_cells:
            raise ValueError("A capacity Profile requires a commissioned Notebook cell connection.")
        if not notebook_cells:
            return cls(principal, ManagedPeer(path, broker_uid, principal).request, visit_request=visit_request, visit_origin=visit_origin)
        from wb_python.managed_broker import NOTEBOOK_CELL_CONTEXT_BYTES, NOTEBOOK_CELL_FRAME_BYTES

        capacity = replace(LEGACY, fragment_count=128, fragment_bytes=NOTEBOOK_CELL_CONTEXT_BYTES,
                           logical_request_bytes=NOTEBOOK_CELL_CONTEXT_BYTES,
                           http_body_bytes=NOTEBOOK_CELL_FRAME_BYTES)
        peer = ManagedPeer(path, broker_uid, principal, notebook_cells=True)
        if capacity_profile:
            from .capacity import managed_admin_capacity
            from .managed_cells import PROTOCOL
            result = peer.capabilities(capacity_profile)
            transport = result.get("transport", {})
            capacity = managed_admin_capacity()
            if (result.get("profile") != capacity_profile or transport.get("principal") != principal
                    or transport.get("protocol") != PROTOCOL or transport.get("cell_capacity") != capacity.public()):
                raise ValueError("The commissioned Notebook capacity and broker identities differ.")
            peer.max_input = capacity.http_body_bytes
        return cls(principal, peer.request, cell_capacity=capacity, visit_request=visit_request,
                   visit_origin=visit_origin, notebook_path=notebook_path, require_notebook_origin=require_notebook_origin,
                   forward_saved_rule_rows=forward_saved_rule_rows, visit_release=visit_release, workspace_request=workspace_request)

    def run(self, principal, action, data):
        if principal != self.principal:
            raise InterfaceError("This account cannot access the study route.")
        from wb_python.errors import WorkbenchError
        try:
            generating = action in ("submit", "cell-submit", "visit-cell", "workspace") or (
                action == "visit" and data.get("action") in ("invite", "ask"))
            if generating or action in ("visit", "result", "cell-result", "records"):
                data = dict(data)
                origin = data.pop("notebook", None)
                if origin is not None or (self.notebook_path and self.require_notebook_origin):
                    if not self.notebook_path or not isinstance(origin, dict) or origin.get("path") not in self.rule_paths:
                        raise InterfaceError("Send from the commissioned saved notebook.")
            else:
                origin = None
            if action == "workspace":
                from .workspace import workspace_task
                return workspace_task(self.workspace_request, self.request, principal, data, origin,
                                      self.cell_capacity or LEGACY)
            if action in ("visit", "visit-cell"):
                if self.visit_request is None:
                    raise InterfaceError("This Notebook has no configured visiting agent connection.")
                required = list(_STUDY_TARGET[:-1])
                fields(data, required + (["action", "data"] if action == "visit" else ["invitation", "cell_request"]), ["discussion"])
                target = {key: data[key] for key in required}
                if target != self.visit_origin or type(target["activation"]) is not int:
                    raise InterfaceError("This agent connection belongs to another study.")
                attached = self.request("attach", target)
                if any(attached.get(key) != target[key] for key in ("thread", "session", "activation")):
                    raise InterfaceError("Reconnect the original active study before invoking an agent.")
                discussion = data.get("discussion", [])
                if type(discussion) is not list:
                    raise InterfaceError("Select study discussion records to include.")
                data = {key: value for key, value in data.items() if key != "discussion"}
                if action == "visit-cell":
                    invitation = data["invitation"]
                    fields(invitation, ["operation", "source", "individuals"], ["settings"])
                    body = data["cell_request"]
                    if not isinstance(body, dict) or body.get("connection") != target["thread"]:
                        raise InterfaceError("The reviewed cell belongs to a different study.")
                    _, fragments, _ = compose_cell(uuid_text(invitation["operation"]), body, self.cell_capacity or LEGACY)
                    question = body["instruction"]
                    if body.get("mode") == "quick":
                        question += "\n" + QUICK_REQUEST
                    elif body.get("mode") == "deep":
                        question += "\nCheck the assumptions and relevant edge cases."
                    data = {**target, "action": "invite", "data": {**invitation, "question": question,
                            "context": "\n\n".join(fragments)}}
                if data["action"] == "transcript" or (data["action"] == "ask" and
                                                       isinstance(data["data"], dict) and "quote" in data["data"]):
                    from .exchange import release_answers
                    try:
                        if (attached.get("profile", target["profile"]) != target["profile"]
                                or attached.get("role") != "Sub" or attached.get("state") != "ACTIVE"):
                            raise InterfaceError("Reconnect the original active Notebook Sub.")
                        if discussion:
                            raise InterfaceError("Review each disclosure separately.")
                        resolved = release_answers(self.visit_request, self.visit_release, principal,
                                                   target, origin, data, self.cell_capacity or LEGACY)
                    except (InterfaceError, WorkbenchError, OSError) as err:
                        reason = str(err) if isinstance(err, InterfaceError) else "The visit owner could not verify release."
                        raise InterfaceError("Notebook preflight refused: " + reason) from None
                    if data["action"] == "transcript":
                        return resolved
                    return self.visit_request("visit", resolved)
                if discussion:
                    if data["action"] not in ("invite", "ask") or type(data["data"]) is not dict:
                        raise InterfaceError("A discussion selection requires a visiting agent question.")
                    parts = [data["data"].get("context", "")]
                    seen = set()
                    for value in discussion:
                        operation = uuid_text(value)
                        if operation in seen:
                            raise InterfaceError("Choose each discussion record once.")
                        seen.add(operation)
                        record = self.request("result", {**target, "operation":operation, **({"notebook": origin} if origin else {})})
                        if record.get("operation") != operation or str(record.get("state")).lower() != "completed":
                            raise InterfaceError("Choose a completed answer from the connected study.")
                        parts.append(encode({"source":"selected study answer", "operation":operation,
                                             "messages":[m["text"] for m in record["messages"]]}))
                    content = bounded("\n\n".join(filter(None,parts)), (self.cell_capacity or LEGACY).logical_request_bytes)
                    data = {**data, "data":{**data["data"], "context":content}}
                if origin is not None:
                    data = {**data, "data": {**data["data"], "notebook": origin}}
                return self.visit_request("visit", data)
            if action == "cell-instructions":
                fields(data, ["cell"])
                return instructions(data["cell"], source_limit=(self.cell_capacity or LEGACY).fragment_bytes)
            if action in ("cell-submit", "cell-result"):
                def request(op, body):
                    return self.request(op, {**body, "notebook": origin} if op in ("submit", "result") and origin else body)
                return _cell_action(request, action, data, self.cell_capacity)
            if action == "submit" and isinstance(data, dict) and "cell_context" in data:
                raise InterfaceError("Review the cell source selection before sending Notebook context.")
            return self.request(action, {**data, "notebook": origin} if origin else data)
        except WorkbenchError as error:
            if action == "capabilities" and error.code in ("invalid_contract", "unsupported_capability"):
                # Only optional discovery may use the older broker's contract.
                return {"schema": "wb.managed-study-capabilities.v1", "reported": False}
            if action in ("register-affiliated", "set-membership", "set-affiliation-preferences") and error.code == "invalid_contract":
                # The broker rejected the shape before entering either owner.
                return {"operation": data.get("operation"), "state": "REFUSED", "code": error.code}
            if error.code == "notebook_preflight":
                raise InterfaceError(f"Notebook preflight refused: {error.message}") from None
            if error.code.startswith("notebook_"):
                raise InterfaceError(str(error)) from None
            raise InterfaceError(f"Study operation refused ({error.code}). Check the original operation and Profile status.") from None
        except OSError:
            raise InterfaceError("The study broker is unavailable. Reconcile the original operation before retrying.") from None


def configure_study_server(config, *, principal, socket_path, broker_uid, notebook_cells=False, capacity_profile=None,
                           visit_socket_path=None, visit_broker_uid=None, notebook_path=None,
                           require_notebook_origin=True, forward_saved_rule_rows=False, visit_release=None, workspace_request=None):
    """Connect one authenticated Notebook account to its dedicated local study broker."""
    from .authority import DedicatedTokenIdentityProvider
    from .bridge import Workbench

    studies = LocalStudies.from_peer(socket_path, broker_uid, principal, notebook_cells=notebook_cells,
                                     capacity_profile=capacity_profile,
                                     visit_socket_path=visit_socket_path, visit_broker_uid=visit_broker_uid,
                                     notebook_path=notebook_path, require_notebook_origin=require_notebook_origin,
                                     forward_saved_rule_rows=forward_saved_rule_rows, visit_release=visit_release, workspace_request=workspace_request)

    def factory(authenticated):
        if authenticated != principal:
            raise InterfaceError("This Notebook belongs to a different account.")
        workbench = Workbench(studies=studies)
        workbench.account = {"user_id": principal, "role": "Admin" if capacity_profile else "Researcher"}
        return workbench

    config.ServerApp.identity_provider_class = DedicatedTokenIdentityProvider
    config.DedicatedTokenIdentityProvider.user_id = principal
    config.ServerApp.tornado_settings = {"wb_jupyter_factory": factory}
    config.ServerApp.jpserver_extensions = {"wb_jupyter": True}

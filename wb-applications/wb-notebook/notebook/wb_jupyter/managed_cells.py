"""Authenticated managed Notebook text transport. One principal per StudyServer.

Only the final submit can dispatch. Blocks carry no grant, operation or Rule
authority. The existing receiver authorizes each submit and each result read.
"""
from base64 import b64decode, b64encode
from hashlib import sha256
from threading import Lock
from time import monotonic

from wb_python.errors import WorkbenchError
from wb_python.managed_broker import MAX_REPLY, TARGET, dispatch

from .capacity import ADMIN_HTTP_LIMIT, managed_admin_capacity
from .comments import instructions
from .cell_response import AnswerFormatError, history_preview, legacy_sequence
from .editing import InterfaceError, bounded, encode, fields, strict_json, uuid_text
from .studies import _cell_action

PROTOCOL = "wb.notebook.review.v1"
BLOCK = 128 * 1024
PAGE = 2 * 1024 * 1024


class Blocks:
    """Short-lived UTF-8 staging for receivers with small HTTP and IPC frames."""

    def __init__(self):
        self.lock = Lock()
        self.pending = {}

    def add(self, data):
        fields(data, ["id", "offset", "content"])
        key = uuid_text(data["id"])
        try:
            chunk = b64decode(data["content"], validate=True)
        except (ValueError, TypeError):
            raise InterfaceError("Invalid Notebook block encoding.") from None
        with self.lock:
            now = monotonic()
            self.pending = {k: v for k, v in self.pending.items() if v[0] > now}
            _, content = self.pending.get(key, (0, bytearray()))
            if (not 0 < len(chunk) <= BLOCK or type(data["offset"]) is not int or data["offset"] != len(content)
                    or len(content) + len(chunk) > ADMIN_HTTP_LIMIT
                    or (key not in self.pending and len(self.pending) >= 8)
                    or sum(len(v[1]) for v in self.pending.values()) + len(chunk) > 2 * ADMIN_HTTP_LIMIT):
                raise InterfaceError("Notebook upload is incomplete or too large. No turn submitted.")
            content.extend(chunk)
            self.pending[key] = (now + 120, content)
            return {"id": key, "offset": len(content)}

    def read(self, ref):
        fields(ref, ["id", "sha256", "size"])
        with self.lock:
            expires, content = self.pending.pop(uuid_text(ref["id"]), (0, b""))
        if (expires <= monotonic() or ref["size"] != len(content) or
                sha256(content).hexdigest() != ref["sha256"]):
            raise InterfaceError("Notebook upload expired or changed. No turn submitted.")
        return strict_json(content.decode("utf-8"))


def page(value, offset):
    """Re-authorize by re-reading the original on every page, without a result cache."""
    raw = encode(value).encode()
    if type(offset) is not int or not 0 <= offset < len(raw) or offset % PAGE:
        raise InterfaceError("Invalid Notebook result position.")
    if len(raw) < MAX_REPLY // 2 and not offset:
        return value
    return {"protocol": PROTOCOL, "offset": offset, "size": len(raw), "sha256": sha256(raw).hexdigest(),
            "content": b64encode(raw[offset:offset+PAGE]).decode("ascii")}


class ManagedCells:
    """Opt in from a dedicated operator-owned Sub broker after principal verification."""

    def __init__(self, principal, profile, verify):
        self.principal, self.profile, self.verify = principal, profile, verify
        self.capacity = managed_admin_capacity()
        self.blocks = Blocks()

    def __call__(self, studies, action, data, *, notebook_cells=False):
        if not notebook_cells or studies.principal != self.principal or not self.verify():
            raise WorkbenchError("permission_denied", "Recheck the commissioned Notebook principal.")
        if type(data) is not dict:
            raise WorkbenchError("invalid_contract", "Expected a Notebook request.")
        if action == "capabilities":
            value = dispatch(studies, action, data, notebook_cells=True)
            if data["profile"] == self.profile:
                cap = self.capacity
                value["transport"].update(protocol=PROTOCOL, principal=self.principal, cell_capacity=cap.public(),
                    answer_review="wb.notebook.answer-review.v1",
                    block_bytes=BLOCK, message_bytes=cap.message_bytes, excerpt_bytes=cap.fragment_bytes,
                    cell_context_bytes=cap.logical_request_bytes)
            return value
        try:
            if action == "notebook-block":
                return self.blocks.add(data)
            if action in ("submit", "result", "notebook-instructions") and "review" in data:
                return self.review(studies, action, data)
            if action == "submit" and data.get("profile") == self.profile:
                return self.submit(studies, data)
            return dispatch(studies, action, data, notebook_cells=True)
        except InterfaceError as error:
            code = "notebook_preflight" if action != "result" else "notebook_presentation"
            raise WorkbenchError(code, str(error)) from None

    def submit(self, studies, data):
        fields(data, [*TARGET, "operation", "message"], ["cell_context", "excerpt", "notebook"])
        if (data["profile"] != self.profile or type(data["activation"]) is not int or data["activation"] <= 0
                or {"excerpt", "cell_context"} <= data.keys()):
            raise InterfaceError("Select one Notebook context for the active Profile.")
        args = (self.profile, data["activation"], uuid_text(data["thread"]), uuid_text(data["session"]),
                uuid_text(data["operation"]))
        message = bounded(data["message"], self.capacity.message_bytes)
        context = None
        for key in ("cell_context", "excerpt"):
            if key in data:
                context = bounded(data[key], self.capacity.logical_request_bytes)
        if "notebook" in data:
            keys = ["path", "revision"]
            if studies.uses_saved_rule_rows:
                keys.append("saved_rule_rows")
            fields(data["notebook"], keys)
            return studies.submit_notebook(*args, message, context, data["notebook"])
        if "cell_context" in data:
            return studies.submit_selected_cells(*args, message, context)
        return studies.submit(*args, {"message": message, "context": [context] if context else []})

    def review(self, studies, action, data):
        fields(data, ["review"], ["notebook", "offset"])
        body = data["review"]
        if isinstance(body, dict) and "upload" in body:
            fields(body, ["upload"])
            if action == "result":
                raise InterfaceError("Read a result by its original target.")
            body = self.blocks.read(body["upload"])
        fields(body, ["action", "data"])
        kind, payload = body["action"], body["data"]
        if type(payload) is not dict or "notebook" in payload:
            raise InterfaceError("Use the saved Notebook origin from the authenticated receiver.")
        offset = data.get("offset", 0)
        if action == "notebook-instructions" and kind == "cell-instructions":
            fields(payload, ["cell"])
            return page(instructions(payload["cell"], self.capacity.fragment_bytes), offset)
        if (payload.get("profile") != self.profile or (action, kind) not in (
                ("submit", "cell-submit"), ("submit", "submit"), ("result", "cell-result"), ("result", "result"))):
            raise InterfaceError("This review is for another action or Profile.")
        if action == "submit" and "offset" in data:
            raise InterfaceError("Only a settled read may select a page.")

        receipt = None

        def request(op, params):
            nonlocal receipt
            if op in ("submit", "result") and "notebook" in data:
                params = {**params, "notebook": data["notebook"]}
            if op == "submit":
                return self.submit(studies, params)
            response = dispatch(studies, op, params, notebook_cells=True)
            if op == "result":
                receipt = response
            return response

        # Negotiated display options are read-only and never enter a submit
        # identity. A tab still open during an update retains its old reader.
        enhanced = False
        if action == "result" and "answer_review" in payload:
            if payload["answer_review"] != "wb.notebook.answer-review.v1":
                raise InterfaceError("Check the Notebook answer reader version.")
            payload = dict(payload)
            del payload["answer_review"]
            enhanced = True
        inspect = False
        if enhanced and kind == "cell-result" and "answer_inspect" in payload:
            if payload.pop("answer_inspect") is not True:
                raise InterfaceError("Review the current answer without submitting a new request.")
            inspect = True

        def verified(item):
            evidence = item.get("input_evidence") or {}
            return (item.get("state") == "completed" and item.get("operation") == payload.get("operation")
                    and evidence.get("state") == "native_input_verified"
                    and evidence.get("operation") == payload.get("operation")
                    and all(item.get(k) == payload[k] for k in ("activation", "thread", "session"))
                    and bool(item.get("messages")))

        try:
            value = (_cell_action(request, kind, payload, self.capacity)
                     if kind.startswith("cell-") else request(kind, payload))
        except AnswerFormatError as problem:
            # Only a settled, authorized read can return a diagnostic. In particular
            # never turn a stale target, refusal or failed submission into a preview.
            if not (enhanced and kind == "cell-result" and receipt and verified(receipt)):
                raise
            notice = problem.reason
            if not inspect:
                notice += " Choose Check answer to inspect the saved text."
            issue = dict(state="completed", operation=payload["operation"], answer_issue=notice)
            if inspect:
                issue["original_text"] = receipt["messages"][-1]["text"]
            return page(issue, offset)
        if kind == "cell-result" and not enhanced and value.get("state") == "completed":
            value = dict(value, value=legacy_sequence(value["value"], self.capacity))
        if kind == "result" and enhanced and verified(value):
            # History can display a verified sequence without creating any edit
            # target. Retain the original messages even if the answer is malformed.
            try:
                view = history_preview(value["messages"][-1]["text"], payload["operation"], self.capacity)
            except (InterfaceError, UnicodeError, KeyError, TypeError, RecursionError):
                pass
            else:
                viewed = dict(value, history_preview=view)
                if len(encode(viewed).encode()) <= self.capacity.http_body_bytes:
                    value = viewed
        return value if action == "submit" else page(value, offset)

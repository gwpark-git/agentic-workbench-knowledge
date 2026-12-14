"""Notebook interaction only; all wb operations use the existing Client.

"""
import argparse
import base64
from importlib import metadata
import json
import os
import shlex

from IPython.core.error import UsageError
from IPython.core.magic import Magics, line_cell_magic, magics_class, no_var_expand
from IPython.display import display
from wb_client import Client, ClientError, Request


from .context import named_style_excerpts

HELP = """%wb help | doctor | status [HANDLE]
%wb profile list | use NAME | inspect [NAME] [--thread THREAD]
%wb session list | attach THREAD [--resume]
%wb ask --async [--resume] [--context TEXT] MESSAGE
%%wb ask --async [--resume] [--context TEXT]
<explicit request body; no variable expansion>
%wb request status|events|result [HANDLE]
%wb request generated [HANDLE] [--item-id ITEM]
%wb request code|generatedcode [HANDLE] [--item-id ITEM] [--code-id ID] [--insert]
%wb request artifact HANDLE ARTIFACT_ID
%wb template list | show ID  (only a separately configured exact local catalog)
create/approval/input/cancel are unsupported; use the established native terminal
or operator source-free bootstrap and exact scope admission. No code autoexecutes.
"""


class Parser(argparse.ArgumentParser):
    def __init__(self, name):
        super().__init__(prog="wb " + name, add_help=False, allow_abbrev=False)

    def error(self, message):
        raise UsageError(message)


def _version(name):
    try:
        return metadata.version(name)
    except metadata.PackageNotFoundError:
        return None


def _zmq_shell(shell):
    return any(cls.__name__ == "ZMQInteractiveShell" and cls.__module__ == "ipykernel.zmqshell"
               for cls in type(shell).__mro__)


class _DisplayedResult(dict):
    """Structured data whose cell output has already been published."""

    def _ipython_display_(self):
        """Suppress IPython's second display when the magic is a cell's last expression."""


def _status_text(snapshot):
    states = {"inProgress": "In progress", "unresolved": "Awaiting status confirmation"}
    state = snapshot["state"]
    lines = [f"Status: {states.get(state, state.capitalize())}",
             f"Request handle: {snapshot['request_handle']}"]
    flags = {"waitingOnApproval": "Waiting for approval", "waitingOnUserInput": "Waiting for user input"}
    lines.extend(flags[flag] for flag in snapshot["active_flags"])
    return "\n".join(lines)


@magics_class
class WBMagics(Magics):
    def __init__(self, shell):
        super().__init__(shell)
        self.client = self.catalog = self.frontend = None
        self.profile = self.session = self.last_handle = None
        self._requests = {}

    def _clear_references(self):
        self._requests.clear()
        self.profile = self.session = self.last_handle = None

    def configure(self, client, *, catalog=None, frontend=None):
        if not isinstance(client, Client):
            raise UsageError("Supply an existing wb_client.Client with an explicitly selected transport.")
        if catalog is not None and not all(callable(getattr(catalog, name, None)) for name in ("list", "get")):
            raise UsageError("Optional catalog must be an explicit trusted metadata list/get adapter.")
        if frontend not in (None, "jupyterlab-4.4.9"):
            raise UsageError("Only the pinned jupyterlab-4.4.9 insertion route is admitted; omit frontend for display only.")
        self.client, self.catalog, self.frontend = client, catalog, frontend
        self._clear_references()

    @staticmethod
    def _show(value, text=None):
        if text is None:
            text = value if type(value) is str else json.dumps(value, ensure_ascii=False, indent=2)
        # Agent strings never become Markdown, HTML, Javascript or rich objects.
        display({"text/plain": text}, raw=True)
        return _DisplayedResult(value) if isinstance(value, dict) else value

    def _configured(self):
        if self.client is None:
            raise UsageError("Call wb_jupyter.configure(existing_client) explicitly first.")
        return self.client

    def _request(self, handle=None):
        handle = handle if handle is not None else self.last_handle
        if handle is None:
            raise UsageError("Supply the published request handle; no request has been selected.")
        client = self._configured()
        if handle not in self._requests:
            self._requests[handle] = client.request(handle)
        return self._requests[handle]

    def _insertion(self):
        kernel = _version("ipykernel")
        supported = self.frontend == "jupyterlab-4.4.9" and kernel == "6.30.1" and _zmq_shell(self.shell)
        return {"supported": supported, "deprecated_execution_payload": True,
                "frontend_selection": self.frontend, "kernel_version": kernel,
                "reason": "pinned ZMQ payload route" if supported else
                          "Explicit pinned frontend, ipykernel6.30.1 and ZMQ shell required; code remains displayed.",
                "browser_insertion_observed": False}

    @line_cell_magic
    @no_var_expand
    def wb(self, line="", cell=None):
        """Explicit text only: official no_var_expand prevents Kernel substitutions."""
        try:
            tokens = shlex.split(line)
        except ValueError:
            raise UsageError("Unmatched command quoting; no request was sent.") from None
        command, args = (tokens[0], tokens[1:]) if tokens else ("help", [])
        if cell is not None and command != "ask":
            raise UsageError("%%wb accepts only ask; other commands do not consume a cell body.")
        try:
            return self._dispatch(command, args, cell)
        except ClientError as error:
            # Sanitized existing Client fields preserve uncertain effects/IDs.
            if error.request_handle is not None:
                self.last_handle = error.request_handle
                if error.request_handle not in self._requests:
                    # Reuse public Client reference/error representation; its
                    # existing guards own full/partial/alias native constraints.
                    self._requests[error.request_handle] = Request(
                        self.client, error.request_handle, native=error.known_reference)
            details = [f"Request error: {error.code}"]
            if error.request_handle:
                details.append(f"Request handle: {error.request_handle}")
            if error.native_acknowledged:
                details.append("The original request was acknowledged.")
            if error.acceptance_unknown:
                details.append("Acceptance is unconfirmed. Check the original request before trying again.")
            details.extend(f"{key.replace('_', ' ').capitalize()}: {value}"
                           for key, value in (error.known_reference or {}).items())
            self._show("\n".join(details))
            raise UsageError(error.message) from None

    def _dispatch(self, command, args, cell):
        if command == "help":
            if args:
                raise UsageError("Use %wb help without arguments.")
            return self._show(HELP)
        if command == "doctor":
            if args:
                raise UsageError("Use %wb doctor without arguments.")
            return self._show({"configured": self.client is not None,
                               "profile": self.profile.name if self.profile else None,
                               "session": self._session_view(), "last_request_handle": self.last_handle,
                               "capabilities": self.client.capabilities() if self.client else None,
                               "insertion": self._insertion(), "automatic_context": False,
                               "variable_expansion": False, "connection_test_performed": False})
        if command in {"create", "approval", "approve", "input", "cancel"}:
            return self._unsupported(command)
        if command == "profile":
            return self._profile(args)
        if command == "session":
            return self._session(args)
        if command == "ask":
            return self._ask(args, cell)
        if command == "status":
            if len(args) > 1:
                raise UsageError("Use status [HANDLE].")
            status = self._request(args[0] if args else None).status()
            return self._show(status, _status_text(status))
        if command == "request":
            return self._request_command(args)
        if command == "template":
            if self.catalog is None:
                return self._show({"supported": False, "reason": "Configure an exact local metadata catalog separately; Host catalog discovery is unsupported."})
            if args == ["list"]:
                return self._show(self.catalog.list())
            if len(args) == 2 and args[0] == "show":
                return self._show(self.catalog.get(args[1]))
            raise UsageError("Use template list or template show ID.")
        raise UsageError("Unknown wb command. Use %wb help.")

    def _session_view(self):
        if self.session is None:
            return None
        return {"profile": self.session.profile, "thread_id": self.session.thread_id,
                "session_id": self.session.session_id}

    def _profile(self, args):
        client = self._configured()
        if args == ["list"]:
            names = [item.name for item in client.profiles()]
            return self._show({"profiles": names}, "\n".join(names) or "No profiles are available.")
        if len(args) == 2 and args[0] == "use":
            names = {item.name for item in client.profiles()}
            if args[1] not in names:
                raise UsageError("Select an existing visible Profile; no Profile is created.")
            if self.profile is None or self.profile.name != args[1]:
                self.session = self.last_handle = None
            self.profile = client.profile(args[1])
            return self._show({"profile": self.profile.name, "session_created": False},
                              f"Selected profile: {self.profile.name}")
        if args and args[0] == "inspect":
            parser = Parser("profile inspect")
            parser.add_argument("name", nargs="?")
            parser.add_argument("--thread")
            opts = parser.parse_args(args[1:])
            name = opts.name or (self.profile.name if self.profile else None)
            if name is None:
                raise UsageError("Select or explicitly name an existing Profile.")
            return self._show(client.profile(name).inspect(thread_id=opts.thread))
        raise UsageError("Use profile list/use NAME/inspect [NAME] [--thread THREAD].")

    def _session(self, args):
        client = self._configured()
        if args == ["list"]:
            sessions = [{"profile": item.profile, "thread_id": item.thread_id,
                         "session_id": item.session_id} for item in client.sessions()]
            text = "\n".join(f"{item['profile']} · {item['thread_id']}" for item in sessions)
            return self._show({"sessions": sessions}, text or "No conversations are available.")
        if args and args[0] == "create":
            return self._unsupported("session.create")
        if args and args[0] == "attach":
            parser = Parser("session attach")
            parser.add_argument("thread")
            parser.add_argument("--resume", action="store_true")
            opts = parser.parse_args(args[1:])
            if self.profile is None:
                raise UsageError("Use profile use NAME before attaching an existing Thread.")
            self.session = client.attach(self.profile.name, opts.thread, resume=opts.resume)
            return self._show(self._session_view(),
                              f"Connected to {self.session.profile} · {self.session.thread_id}")
        raise UsageError("Use session list or session attach THREAD [--resume].")

    def _ask(self, args, cell):
        if os.environ.get("WB_RULE_NOTEBOOK_PATH"):
            raise UsageError("Use Ask in the managed Notebook panel so this request carries its saved Rule Cells.")
        self._configured()
        parser = Parser("ask")
        parser.add_argument("--async", dest="asynchronous", action="store_true", required=True)
        parser.add_argument("--resume", action="store_true")
        parser.add_argument("--context", action="append", default=[])
        parser.add_argument("message", nargs="*")
        opts = parser.parse_args(args)
        if self.session is None:
            raise UsageError("Explicitly select a Profile and attach an existing Thread first.")
        if cell is not None and opts.message:
            raise UsageError("Put request text in the %%wb body, not in both line and body.")
        message = cell if cell is not None else " ".join(opts.message)
        references = named_style_excerpts(message)
        context = list(opts.context)
        if references:
            context.append("Workbench template reference:\n" + "\n\n".join(references))
        request = self.session.submit(message, context=context, resume=opts.resume)
        # Preserve the actual ACK object and its learned native constraints.
        # A previously known handle must never silently replace its reference.
        self._requests.setdefault(request.handle, request)
        self.last_handle = request.handle
        return self._show({"request_handle": request.handle, "native": request.native,
                           "acceptance": "native_acknowledged", "execution_state": "not_polled",
                           "selected_profile": self.profile.name},
                          f"Request accepted by {self.profile.name}.\nRequest handle: {request.handle}")

    def _request_command(self, args):
        if not args:
            raise UsageError("Use request status/events/result/generated/code/artifact.")
        action = args[0]
        if action in {"cancel", "approval", "approve", "input", "create"}:
            return self._unsupported("request." + action)
        if action == "artifact":
            if len(args) != 3:
                raise UsageError("Use request artifact HANDLE ARTIFACT_ID.")
            artifact = self._request(args[1]).artifact(args[2])
            # Explicit artifact retrieval, inert bytes; no automatic save/render.
            return self._show({"artifact": artifact.descriptor, "encoding": "base64",
                               "data": base64.b64encode(artifact.data).decode("ascii"), "code_execution": "inert_bytes_only"})
        if action not in {"status", "events", "result", "generated", "code", "generatedcode"}:
            raise UsageError("Unsupported request action; use %wb help.")
        parser = Parser("request " + action)
        parser.add_argument("handle", nargs="?")
        if action in {"generated", "code", "generatedcode"}:
            parser.add_argument("--item-id")
        if action in {"code", "generatedcode"}:
            parser.add_argument("--code-id")
            parser.add_argument("--insert", action="store_true")
        opts = parser.parse_args(args[1:])
        request = self._request(opts.handle)
        if action == "status":
            status = request.status()
            return self._show(status, _status_text(status))
        if action == "events":
            events = request.events()
            snapshot, *notifications = events["events"]
            lines = [_status_text(snapshot), *(event["method"] for event in notifications)]
            return self._show(events, "\n".join(lines))
        if action == "result":
            result = request.result()
            messages = result["messages"]
            answers = [item["text"] for item in messages if item["phase"] == "final_answer" and item["text"].strip()]
            if not answers:
                answers = [item["text"] for item in messages if item["text"].strip()]
            sections = ["\n\n".join(answers) or "No answer text was returned."]
            if result["state"] != "completed":
                sections.insert(0, _status_text(result))
            if result["artifacts"]:
                sections.append("Artifacts: " + ", ".join(item["id"] for item in result["artifacts"]))
            return self._show(result, "\n\n".join(sections))
        generated = request.generated(item_id=opts.item_id)
        if action == "generated":
            return self._show(generated)
        code = generated["content"]["code"]
        selected = [entry for entry in code if entry["id"] == opts.code_id] if opts.code_id else code
        if len(selected) != 1:
            raise UsageError("Select exactly one code entry using --code-id ID.")
        entry = selected[0]
        self._show(entry["source"])
        insertion = self._insertion()
        requested = bool(opts.insert and insertion["supported"])
        if requested:
            self.shell.set_next_input(entry["source"], replace=False)
        note = None
        if opts.insert:
            note = "New cell insertion requested." if requested else insertion["reason"]
        return self._show({"code_id": entry["id"], "source_sha256": entry["source_sha256"],
                           "provenance": generated["provenance"], "validation": generated["content"]["validation"],
                           "validation_provenance": generated["content"]["validation_provenance"],
                           "insertion_requested": requested, "insertion_capability": insertion,
                           "code_executed": False}, note or f"Code: {entry['id']}")

    def _unsupported(self, operation):
        return self._show({"supported": False, "operation": operation,
                           "route": "Use the existing native terminal for approval/input/cancel where available; Session creation uses the operator's existing source-free bootstrap and exact scope admission.",
                           "native_call_performed": False})

"""Authenticated same-origin Notebook actions. Configuration is operator-owned Python."""
import asyncio
import threading

from jupyter_server.auth.decorator import authorized
from jupyter_server.base.handlers import APIHandler
from jupyter_server.utils import url_path_join
from tornado import web
from wb_client import ClientError

from .bridge import Workbench
from .capacity import LEGACY, probe
from .comments import instructions
from .editing import InterfaceError, fields, strict_json


class WorkbenchHandler(APIHandler):
    def initialize(self, resolve):
        self.resolve = resolve

    @web.authenticated
    @authorized(action="execute", resource="wb-jupyter")
    async def post(self, operation):
        self.set_header("Cache-Control", "no-store")
        try:
            principal = self.current_user.username
            workbench = self.resolve(principal)
            limit = workbench.body_limit if operation in ("instructions", "send") else min(workbench.body_limit, 100000)
            if operation == "documentation":
                limit = 256 * 1024
            if operation == "study" and workbench.studies is not None and workbench.studies.principal == principal:
                capacity = workbench.studies.cell_capacity
                if capacity is not None:
                    limit = min(workbench.http_limit, capacity.http_body_bytes)
            if len(self.request.body) > limit:
                self.set_status(413)
                self.finish({"message": f"Notebook HTTP input exceeds the account limit "
                                        f"({len(self.request.body):,} bytes received, {limit:,} allowed). "
                                        "No Agent turn submitted."})
                return
            body = strict_json(self.request.body.decode("utf-8"))
            if operation == "documentation":
                from .documentation import documentation_request
                self.finish(await documentation_request(self, workbench, body))
                return
            if operation in ("linked-preview", "linked-send"):
                from .linked import linked_request
                self.finish(await linked_request(self, workbench, operation, body))
                return
            from .rule_cells import authorize_rules
            approval = await authorize_rules(self, workbench, operation, body)
            if approval is not None:
                self.finish(approval)
                return
            def execute():
                if operation == "instructions":
                    fields(body, ["epoch", "cell"], ["connection"])
                    if body["epoch"] != workbench.epoch:
                        raise InterfaceError("The server changed. Reconnect before using cell commands.")
                    cap = LEGACY
                    if "connection" in body:
                        with workbench.lock:
                            session = workbench.connections.get(body["connection"])
                        if session is None:
                            raise InterfaceError("Choose the original connection before reading the selected cell.")
                        cap = probe(session, workbench.account, workbench.body_limit)
                    return instructions(body["cell"], source_limit=cap.fragment_bytes)
                return workbench.dispatch(operation, body, principal=principal)
            result = await asyncio.to_thread(execute)
        except InterfaceError as error:
            self.set_status(400)
            self.finish({"message": str(error)})
        except ClientError as error:
            self.set_status(409)
            if operation == "linked-send":
                self.finish({"message": f"Linked request not confirmed ({error.code})."})
            else:
                self.finish({"message": f"Workbench refused this operation ({error.code}). Check the connection and original request."})
        except (ValueError, TypeError, UnicodeError):
            self.set_status(400)
            self.finish({"message": "Invalid Notebook action or configuration."})
        except Exception:
            self.set_status(503)
            self.finish({"message": "Workbench is unavailable. Check the operator configuration."})
        else:
            self.finish(result)


def _load_jupyter_server_extension(serverapp):
    settings = serverapp.web_app.settings
    factory = settings.get("wb_jupyter_factory")
    from pathlib import Path
    if "wb_rule_state" not in settings:
        settings["wb_rule_state"] = str(Path(serverapp.data_dir) / "wb-notebook-adoptions.sqlite3")
    stores = {}
    lock = threading.Lock()

    def resolve(principal):
        with lock:
            if principal not in stores:
                if len(stores) >= 128:
                    raise InterfaceError("The server has reached its configured user capacity.")
                stores[principal] = factory(principal) if factory else Workbench()
            return stores[principal]

    route = url_path_join(settings["base_url"], "wb-jupyter",
                          "(options|documentation|linked-preview|linked-send|rule-review|rule-adopt|study|connect|instructions|send|status|receive|discard|recover|activity|register-destination|profile-action|share-once)")
    serverapp.web_app.add_handlers(".*$", [(route, WorkbenchHandler, {"resolve": resolve})])

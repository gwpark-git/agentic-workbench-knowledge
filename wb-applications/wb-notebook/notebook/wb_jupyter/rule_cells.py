"""Authenticated adoption of saved rule editions in one commissioned Contents drive."""
import hashlib
from pathlib import Path
import sqlite3

from jupyter_core.utils import ensure_async

from .editing import InterfaceError, fields


async def authorize_rules(handler, workbench, operation, body):
    studies = workbench.studies
    path = getattr(studies, "notebook_path", None)
    if operation not in ("rule-review", "rule-adopt", "study", "send"):
        return
    if not path:
        if operation.startswith("rule-"):
            raise InterfaceError("This service has no commissioned rule notebook.")
        return
    if operation == "send" and body.get("payload", {}).get("kind") != "preset":
        raise InterfaceError("Use the commissioned notebook's managed study connection.")
    if operation == "send":
        return
    generating = True
    if operation == "study":
        action = body.get("action")
        data = body.get("data", {})
        # Include content-bearing historic reads, including visiting status.
        if action in ("profiles", "overview", "capabilities", "partners", "status", "attach",
                      "open", "observe", "lookup", "retire", "cell-instructions"):
            return
        origin = body.get("notebook_view")
        generating = action in ("cell-submit", "submit", "visit-cell") or (
                action == "workspace" and data.get("step") != "status") or (
                action == "visit" and data.get("action") in ("ask", "invite"))
        if generating:
            if origin != data.get("notebook"):
                raise InterfaceError("The study request and notebook view have different revisions.")
        if origin is None and not getattr(studies, "require_notebook_origin", True):
            return
    else:
        fields(body, ("path", "revision"), ("previous",))
        origin = {"path": body["path"], "revision": body["revision"]}
    if not isinstance(origin, dict) or set(origin) != ({"path", "revision"} if generating else {"path"}) or origin["path"] not in studies.rule_paths:
        raise InterfaceError("Open the commissioned notebook before using its rules or results.")
    path = origin["path"]
    if not await ensure_async(handler.authorizer.is_authorized(handler, handler.current_user, "read", "contents")):
        raise InterfaceError("This account cannot read the notebook.")
    if operation == "rule-adopt" and not await ensure_async(
            handler.authorizer.is_authorized(handler, handler.current_user, "write", "contents")):
        raise InterfaceError("This account cannot adopt rules for this notebook.")
    saved = await ensure_async(handler.contents_manager.get(path, content=True, type="notebook"))
    from wb_python.contracts import encoded
    from wb_python.notebook_rules import rule_rows
    rows = rule_rows(saved["content"]["cells"])
    revision = hashlib.sha256(encoded(rows)).hexdigest()
    if not generating:
        if action in ("visit", "cell-result", "result", "records", "workspace"):
            data["notebook"] = {"path": path, "revision": revision}
        body.pop("notebook_view", None)
        return
    if revision != origin["revision"]:
        raise InterfaceError("The saved Rule Cells changed. Review the saved notebook before sending.")
    # Scope the state to this deployment, authenticated editor and logical document.
    key = (handler.current_user.username, str(handler.contents_manager.root_dir), path)
    database = Path(handler.settings["wb_rule_state"])
    with sqlite3.connect(database) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS adoptions (principal TEXT, drive TEXT, path TEXT, revision TEXT,
                   PRIMARY KEY(principal,drive,path))""")
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT revision FROM adoptions WHERE principal=? AND drive=? AND path=?", key).fetchone()
        previous = row[0] if row else None
        if operation == "rule-adopt":
            if previous != body.get("previous") and previous != revision:
                raise InterfaceError("Another tab changed the adopted edition. Review it before sending.")
            db.execute("INSERT OR REPLACE INTO adoptions VALUES (?,?,?,?)", (*key, revision))
            return {"revision": revision}
        if operation == "rule-review":
            return {"revision": revision, "previous": previous, "active": [r[0] for r in rows if r[1] == "active"]}
        if revision != previous and any(r[1] == "active" for r in rows):
            raise InterfaceError("Review and adopt the marked Rule Cells before using this notebook.")
    if action in ("visit", "result", "cell-result"):
        data["notebook"] = origin
    elif action in ("submit", "cell-submit") and getattr(studies, "forward_saved_rule_rows", False):
        if len(encoded(rows)) > 65536:
            raise InterfaceError("The saved Rule Cells exceed the Notebook request budget.")
        data["notebook"] = {**origin, "saved_rule_rows": rows}
    body.pop("notebook_view", None)

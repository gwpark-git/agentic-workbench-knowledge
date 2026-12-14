"""The optional authenticated reading service for a saved local Notebook.

The operator selects executables, principal and any previously reviewed plots.
No session history, model, kernel or arbitrary project directory is opened here.
"""
from __future__ import annotations

import asyncio
import base64
import hashlib
from pathlib import Path
import re
import sqlite3
import threading
from contextlib import closing

from jupyter_core.utils import ensure_async

from .editing import InterfaceError, fields

BUSY=threading.BoundedSemaphore(1)
MAX_BYTES=32*1024**2
SETTING=re.compile(r"^\s*(?:#\s*)?wb:\s*(alias|sectioning)\s*=\s*(\S+)\s*$",re.I)


def local_path(root, supplied):
    if (type(supplied) is not str or len(supplied)>1024 or not supplied.endswith(".ipynb")
        or any(c in supplied for c in ("\\",":","\0")) or
        any(not p or p.startswith(".") or p=="external_references" for p in supplied.split("/"))):
        raise InterfaceError("Open a saved Notebook in the configured local drive.")
    root=Path(root).absolute()
    disk=root/supplied
    try:
        if disk.resolve(strict=True)!=disk or not disk.is_file() or disk.stat().st_size>MAX_BYTES:
            raise InterfaceError("Use a bounded, ordinary Notebook file on the selected drive.")
    except OSError:
        raise InterfaceError("Save the current Notebook on this drive first.") from None
    return disk


def rule_status(cells, identity, database, permitted):
    """Use only the actual adopted revision. This read cannot adopt or remove rules."""
    rows=[]
    for cell in cells:
        metadata=cell.get("metadata",{}).get("wb",{})
        if not isinstance(metadata,dict) or "rule" not in metadata:
            continue
        marker=metadata["rule"]
        if (not isinstance(marker,dict) or set(marker)!={"version","state"} or type(marker["version"]) is not int
            or marker["version"]!=1 or marker["state"] not in ("active","inactive")):
            raise InterfaceError("Review the unsupported Rule marker before documenting this Notebook.")
        rows.append([cell.get("id"),marker["state"],"".join(cell["source"])])
    active=[r for r in rows if r[1]=="active"]
    if not active:
        return {"state":"inactive" if rows else "none","overrides":{}}
    pending={"state":"pending","overrides":{}}
    if not permitted or not database or not Path(database).is_file():
        return pending
    from wb_python.contracts import encoded
    from wb_python.notebook_rules import rule_rows
    # Match the canonical ContentManager representation including LF joining.
    joined=[dict(c,source="".join(c["source"])) for c in cells]
    normalized=rule_rows(joined)
    revision=hashlib.sha256(encoded(normalized)).hexdigest()
    with closing(sqlite3.connect(Path(database).absolute().as_uri()+"?mode=ro",uri=True)) as db:
        row=db.execute("SELECT revision FROM adoptions WHERE principal=? AND drive=? AND path=?",identity).fetchone()
    if not row or row[0]!=revision:
        return pending
    values={}
    for _,state,source in normalized:
        if state!="active":
            continue
        for line in source.splitlines():
            match=SETTING.fullmatch(line)
            if match:
                key,value=match[1].lower(),match[2]
                if key in values and values[key]!=value:
                    raise InterfaceError("Resolve the conflicting adopted reading preferences.")
                values[key]=value
    return {"state":"adopted","overrides":values}


def _process(raw,body,config,rules,principal):
    try:
        from wb_scientific_publishing.notebook.service import document
        from wb_scientific_publishing.notebook.extract import decode
        from wb_scientific_publishing.policy import PublicationError
    except ImportError:
        raise InterfaceError("The operator needs to enable the wb scientific publishing Notebook adapter.") from None
    try:
        snapshot=hashlib.sha256(raw).hexdigest()
        if body.get("notebook",snapshot)!=snapshot:
            raise InterfaceError("The saved Notebook changed. Refresh the outline before export.")
        meta=rule_status(decode(raw)["cells"],*rules)
        overrides=meta["overrides"]
        researcher=overrides.get("alias",body.get("alias",""))
        mode=overrides.get("sectioning",body.get("mode","outline"))
        if researcher=="auto":
            researcher=""
        key=hashlib.sha256(repr((snapshot,meta,mode,researcher,principal,body["path"])).encode()).hexdigest()
        if body.get("basis",key)!=key:
            raise InterfaceError("The saved rules or preferences changed. Review the current reading plan.")
        if "tree" in body and overrides.get("sectioning") in ("original","query"):
            raise InterfaceError("This adopted Rule fixes the reading order. Review Notebook Rules first.")
        result=document(raw,body["action"],config,name=Path(body["path"]).stem.replace("_"," "),
                        preset=config.get("presets",{}).get(body["path"]),researcher=researcher,
                        tree=body.get("tree"),mode=mode,view=body.get("view","static"),
                        show_code=body.get("code",True),show_queries=body.get("queries",True))
        return dict(result,rules=meta,alias=researcher,basis=key)
    except PublicationError as exc:
        if exc.code in ("tool_failed","tool_timeout","dependency_unavailable"):
            raise InterfaceError("The local publication tool did not finish. Check the operator installation. No cells ran.") from None
        raise InterfaceError(str(exc)[:240]) from None


async def documentation_request(handler,workbench,body):
    fields(body,("path","epoch","action"),("alias","mode","view","code","queries","tree","notebook","basis"))
    config=handler.settings.get("wb_documentation")
    principal=handler.current_user.username
    if not config or config.get("principal")!=principal:
        raise InterfaceError("The local document exporter is not configured for this account.")
    if body["epoch"]!=workbench.epoch or body["action"] not in ("outline","html","pages","pdf"):
        raise InterfaceError("Reconnect and choose a supported documentation action.")
    if (body["action"]!="outline" or "tree" in body) and not {"basis","notebook"}<=body.keys():
        raise InterfaceError("Review a saved Notebook outline before export.")
    if not await ensure_async(handler.authorizer.is_authorized(handler,handler.current_user,"read","contents")):
        raise InterfaceError("This account cannot read the Notebook.")
    manager=handler.contents_manager
    path=body["path"]
    local_path(manager.root_dir,path)
    if not BUSY.acquire(blocking=False):
        raise InterfaceError("Another local document is rendering. Try again after it finishes.")
    try:
        # Use the authenticated Contents path, without saving, signing or trusting a notebook.
        saved=await ensure_async(manager.get(path,content=True,type="file",format="base64"))
        if saved.get("path")!=path or saved.get("format")!="base64" or len(saved["content"])>2*MAX_BYTES:
            raise InterfaceError("The saved file is unavailable on this drive.")
        raw=base64.b64decode("".join(saved["content"].split()),validate=True)
        if len(raw)>MAX_BYTES:
            raise InterfaceError("Choose a smaller Notebook for local publishing.")
        allowed=getattr(getattr(workbench,"studies",None),"rule_paths",())
        rules=((principal,str(manager.root_dir),path),handler.settings.get("wb_rule_state"),path in (allowed or ()))
        task=asyncio.create_task(asyncio.to_thread(_process,raw,body,config,rules,principal))
    except BaseException:
        BUSY.release()
        raise
    task.add_done_callback(lambda _: BUSY.release())
    return await asyncio.shield(task)

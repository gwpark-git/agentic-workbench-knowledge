"""A single-owner calculation queue with a moveable, study-scoped receipt.

No input paths are accepted from the browser. The registered source owner
resolves selections independently at submission and immediately before use.
The command sees only copied bytes and can return bounded ordinary artifacts.
"""
import base64
from datetime import datetime, timezone
import fcntl
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import stat
from threading import RLock, Thread, Event
from uuid import uuid4

from .compute import (MIB, Fault, calculate, digest, need, output_name, pack,
                      verified_file)

PROTOCOL = "wb.notebook.project.v1"
JOB = re.compile(r"p-[0-9a-f]{32}")
STEP = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,47}")
TERMINAL = ("succeeded", "failed", "cancelled", "interrupted")
HISTORY = 256
BACKLOG = 8


def now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def job_id(value):
    need(type(value) is str and JOB.fullmatch(value), "Use the original project job ID.")
    return value


def spec(body):
    need(type(body) is dict and {"script", "step"} <= body.keys()
         <= {"script", "step", "sources", "reuse", "seconds", "wait"})
    step, script = body["step"], body["script"]
    seconds = body.get("seconds", 3600)
    need(type(step) is str and STEP.fullmatch(step), "Name a short, stable calculation step.")
    need(type(script) is str and script.strip() and len(script.encode()) <= 65536 and "\0" not in script,
         "Use a Bash script of at most 64 KiB.")
    need(type(seconds) is int and 1 <= seconds <= 43200, "Choose 1 to 43200 seconds.")
    sources = body.get("sources", [])
    need(type(sources) is list and len(sources) <= 64
         and all(type(k) is str and 0 < len(k) <= 512 for k in sources))
    reuse = body.get("reuse", [])
    need(type(reuse) is list and len(reuse) <= 8)
    for item in reuse:
        need(type(item) is dict and set(item) == {"id", "name"})
        job_id(item["id"])
        output_name(item["name"])
    need(len(pack(body)) < 240000)
    return dict(step=step, script=script, seconds=seconds, sources=sorted(set(sources)), reuse=reuse)


def scope(ctx):
    # The server obtains the actor and Rule identity. Book is a placement
    # fingerprint within that single user's study, never an access grant.
    return {k: ctx[k] for k in ("principal", "profile", "main", "activation", "thread",
                                "session", "book", "rule_id", "revision", "grant")}


def slim(row):
    return {k: row[k] for k in ("id", "step", "state", "operation", "origin", "request",
                                 "created", "started", "finished", "seconds", "code", "note", "artifacts")}


class Projects:
    def __init__(self, root, verify, sources):
        self.root = Path(root)
        need(self.root.is_absolute() and self.root.resolve(strict=True) == self.root)
        st = self.root.stat()
        need(stat.S_ISDIR(st.st_mode) and st.st_uid == os.geteuid() and st.st_mode & 0o077 == 0)
        self.lock = RLock()
        self.verify, self.sources = verify, sources
        self.closing, self.drain = False, None
        self.storage_fault = False
        self.done, self.cancel = {}, {}
        self.guard = os.open(self.root/"project.lock", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        try:
            fcntl.flock(self.guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
            db = self.root/"project.sqlite3"
            if db.exists() or db.is_symlink():
                info = db.lstat()
                need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and
                     info.st_uid == os.geteuid() and info.st_mode & 0o077 == 0)
            self.db = sqlite3.connect(db, check_same_thread=False, timeout=2)
            db.chmod(0o600)
            self.db.execute("PRAGMA trusted_schema=OFF")
            self.db.execute("PRAGMA synchronous=FULL")
            with self.db:
                self.db.execute("""CREATE TABLE IF NOT EXISTS jobs(
                  seq INTEGER PRIMARY KEY, id TEXT UNIQUE NOT NULL, operation TEXT NOT NULL, step TEXT NOT NULL,
                  state TEXT NOT NULL, record BLOB NOT NULL, fingerprint TEXT NOT NULL,
                  value BLOB, UNIQUE(operation,step))""")
                # An unacknowledged launch is not a request to repeat. The
                # isolated child dies with its owner. Keep its original ID.
                for row in self._rows(active=True):
                    self._complete(row, "interrupted", "Owner restarted. Check this ID before any new run.")
        except BaseException:
            if hasattr(self, "db"):
                self.db.close()
            os.close(self.guard)
            raise

    def _rows(self, *, active=False, id=None, key=None):
        where, fields = "", ()
        if id is not None:
            where, fields = " WHERE id=?", (job_id(id),)
        elif key is not None:
            where, fields = " WHERE operation=? AND step=?", key
        elif active:
            where = " WHERE state IN ('queued','running','cancelling')"
        found = self.db.execute("SELECT id,operation,step,state,record,fingerprint FROM jobs" +
                                where + " ORDER BY seq", fields).fetchall()
        need(len(found) <= HISTORY)
        rows = []
        for ref, operation, step, state, raw, pin in found:
            need(digest(raw) == pin, "A stored job receipt changed. Check the original.")
            row = json.loads(raw)
            need((ref, operation, step, state) == tuple(row[k] for k in ("id","operation","step","state")))
            rows.append(row)
        return rows

    def _get(self, ident, ctx):
        rows = self._rows(id=ident)
        need(len(rows) == 1 and scope(rows[0]["context"]) == scope(ctx),
             "No such calculation in this investigation.")
        return rows[0]

    def _save(self, row, value=None, *, first=False):
        raw = pack(row)
        need(len(raw) <= 600000)
        with self.db:
            if first:
                self.db.execute("INSERT INTO jobs(id,operation,step,state,record,fingerprint) VALUES(?,?,?,?,?,?)",
                                (row["id"], row["operation"], row["step"], row["state"], raw, digest(raw)))
            else:
                changed = self.db.execute("UPDATE jobs SET state=?,record=?,fingerprint=?,value=? WHERE id=?",
                                          (row["state"], raw, digest(raw), value, row["id"]))
                need(changed.rowcount == 1)

    def _value(self, row):
        if not row.get("result"):
            return None
        blob, = self.db.execute("SELECT value FROM jobs WHERE id=?", (row["id"],)).fetchone()
        need(blob and digest(blob) == row["result"], "The previous calculation output changed.")
        value = json.loads(blob)
        need(self._files(value) == row["artifacts"])
        return value

    @staticmethod
    def _files(value):
        return [{k: f[k] for k in ("name", "bytes", "sha256")} for f in value["files"]]

    def _inputs(self, ctx, program):
        staged = self.sources(ctx, program["sources"])
        for request in program["reuse"]:
            with self.lock:
                row = self._get(request["id"], ctx)
                need(row["state"] == "succeeded", "The requested input job has no successful result.")
                artifact = next((f for f in self._value(row)["files"] if f["name"] == request["name"]), None)
            need(artifact, "Check the selected input artifact.")
            key = "prior/" + row["id"] + "/" + output_name(artifact["name"])
            need(key not in staged)
            staged[key] = verified_file(artifact)
        need(len(staged) <= 1024 and sum(map(len, staged.values())) <= 16*MIB,
             "Choose fewer inputs. A job accepts up to 16 MiB.")
        return staged

    def submit(self, ctx, body):
        program = spec(body)
        key = ctx["operation"], program["step"]
        token = digest(pack(dict(context=ctx, program=program)))
        self.verify(ctx, True)
        with self.lock:
            old = self._rows(key=key)
            if old:
                need(old[0]["request"] == token, "The step is already bound to another command. Inspect it first.")
                return dict(slim(old[0]), replayed=True)
        inputs = {k: digest(v) for k,v in self._inputs(ctx, program).items()}
        self.verify(ctx, True)
        with self.lock:
            old = self._rows(key=key)
            if old:
                need(old[0]["request"] == token, "The step is already bound to another command.")
                return dict(slim(old[0]), replayed=True)
            active = self._rows(active=True)
            need(not self.closing and not self.storage_fault and len(active) < BACKLOG, "The project queue is full or draining.")
            for other in active:
                if scope(other["context"]) == scope(ctx) and other["program"]["script"] == program["script"] and other["inputs"] == inputs:
                    raise Fault("The same calculation is pending. Inspect " + other["id"] + ".")
            need(self.db.execute("SELECT COUNT(*) FROM jobs").fetchone()[0] < HISTORY,
                 "Retain the existing history and arrange a new store with the operator.")
            need(shutil.disk_usage(self.root).free > 256*MIB, "The project task storage reserve is low.")
            ident = "p-" + uuid4().hex
            row = dict(id=ident, operation=key[0], step=key[1], request=token, context=ctx,
                       origin=ctx.get("origin"), inputs=inputs, program=program, seconds=program["seconds"],
                       state="queued", created=now(), started=None, finished=None, code=None, note="", artifacts=[])
            self._save(row, first=True)
            self.done[ident], self.cancel[ident] = Event(), Event()
            if self.drain is None:
                self.drain = Thread(target=self._pump, daemon=True, name="wb-project-jobs")
                self.drain.start()
            return dict(slim(row), replayed=False)

    def _complete(self, row, outcome, note, value=None):
        raw = pack(value) if value else None
        row.update(state=outcome, code=value["code"] if value else None, note=note, finished=now(),
                   result=digest(raw) if raw else None, artifacts=self._files(value) if value else [])
        self._save(row, raw)
        finished = self.done.pop(row["id"], None)
        self.cancel.pop(row["id"], None)
        if finished:
            finished.set()

    def _pump(self):
        try:
            self._process()
        except Exception:
            # A failed durable transition must not leave new work queued behind a dead thread.
            # Do not retry the calculation, even when only the delivery of the result failed.
            with self.lock:
                self.storage_fault = True
                self.drain = None
                for event in self.done.values():
                    event.set()
                try:
                    for row in self._rows(active=True):
                        self._complete(row, "interrupted", "Job storage unavailable. Retain the ID and check with the operator.")
                except Exception:
                    # A subsequent owner recovers any remaining active row as interrupted.
                    return

    def _process(self):
        while True:
            with self.lock:
                todo = self._rows(active=True)
                if self.closing or not todo:
                    self.drain = None
                    return
                row = todo[0]
                need(row["state"] == "queued")
                stop = self.cancel[row["id"]]
                row.update(state="running", started=now())
                self._save(row)
            result = None
            try:
                ctx, program = row["context"], row["program"]
                self.verify(ctx, False)
                files = self._inputs(ctx, program)
                need({k:digest(v) for k,v in files.items()} == row["inputs"],
                     "The approved input edition changed before launch.")
                result = calculate(program["script"], files, program["seconds"], stop,
                                   recheck=lambda:self.verify(ctx, False))
                state = "succeeded" if result["code"] == 0 and not result["note"] else "failed"
                note = result["note"] or ("" if state == "succeeded" else "Command exited with an error. Read its log.")
            except Fault as exc:
                state, note = "failed", str(exc)
            except Exception:
                state, note = "failed", "Project inputs, permission or worker unavailable. Inspect the original request."
            with self.lock:
                if stop.is_set():
                    self._complete(row, "cancelled", "Cancelled. No artifact delivered.")
                else:
                    self._complete(row, state, note, result)

    def request(self, ctx, command, args, *, browser=False):
        need(type(args) is dict)
        wait = args.get("wait", 0)
        need(type(wait) is int and 0 <= wait <= 4, "Wait at most four seconds and return the ID for longer jobs.")
        self.verify(ctx, not browser)
        if self.storage_fault:
            need(command in ("list", "read") and not self.active(),
                 "Project job storage needs operator recovery. No new calculation started.")
        if command == "run":
            need(not browser, "Use a calculation request in the admitted study.")
            first = self.submit(ctx, args)
            ident = first["id"]
        elif command == "list":
            need(not args)
            with self.lock:
                selected = [slim(r) for r in self._rows() if scope(r["context"]) == scope(ctx)]
            return {"jobs": selected[::-1] if browser else selected[-12:][::-1]}
        else:
            need(command in ("read", "cancel") and "id" in args)
            ident = job_id(args["id"])
            if command == "cancel":
                need(browser and set(args) == {"id"})
                with self.lock:
                    current = self._get(ident, ctx)
                    if current["state"] == "queued":
                        self._complete(current, "cancelled", "Cancelled before launch.")
                    elif current["state"] in ("running", "cancelling"):
                        self.cancel[ident].set()
                        current.update(state="cancelling")
                        self._save(current)
                    return {"job": slim(current)}
            need(set(args) <= {"id", "name", "offset", "wait"})
        with self.lock:
            row = self._get(ident, ctx)
            event = self.done.get(ident)
        if event and wait:
            event.wait(wait)
        self.verify(ctx, not browser)
        with self.lock:
            row = self._get(ident, ctx)
            need(not self.storage_fault or row["state"] in TERMINAL,
                 "Project job storage needs recovery. Do not retry a calculation.")
            info = slim(row)
            if command == "run":
                info["replayed"] = first["replayed"]
            result = self._value(row)
            if browser:
                info.update(inputs=row["inputs"], program=row["program"])
            if result:
                info.update(stdout=result["stdout"] if browser else result["stdout"][-6000:],
                            bytes_seen=result["bytes_seen"])
            response = {"job":info}
            if "name" in args:
                name = output_name(args["name"])
                need(row["state"] == "succeeded" and result is not None, "Inspect a successful job first.")
                artifact = next((f for f in result["files"] if f["name"] == name), None)
                need(artifact, "Check the stored artifact name.")
                raw = verified_file(artifact)
                if browser:
                    response["artifact"] = artifact
                else:
                    offset = args.get("offset", 0)
                    need(type(offset) is int and 0 <= offset < max(len(raw), 1))
                    response["base64"] = base64.b64encode(raw[offset:offset+8192]).decode()
                    response["next_offset"] = offset+8192 if offset+8192 < len(raw) else None
                    if name.endswith((".json", ".txt", ".csv", ".md", ".tsv", ".log")):
                        response["text"] = raw[offset:offset+8192].decode("utf-8", "replace")
            return response

    def active(self):
        with self.lock:
            return [r["id"] for r in self._rows(active=True)]

    def close(self):
        with self.lock:
            self.closing = True
            for event in self.cancel.values():
                event.set()
            drain = self.drain
        if drain:
            drain.join()
        with self.lock:
            try:
                for row in self._rows(active=True):
                    self._complete(row, "interrupted", "Stopped during owner shutdown.")
            finally:
                self.db.close()
                os.close(self.guard)

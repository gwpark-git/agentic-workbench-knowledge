"""A private job mailbox for one authenticated Notebook principal.

Persistent records belong to one commissioned service and remain independent
of kernel IDs and agent threads. The operation key covers an exact request.
Only the operator can select the fixed worker, store, adapters and policy.
"""
from __future__ import annotations

import fcntl
import json
import os
from pathlib import Path
import re
import shutil
import stat
from threading import RLock, Thread, Event
from uuid import UUID

from wb_interactive import LocalClient, ProtocolError
from wb_interactive.contracts import TERMINAL, object_fields, validate_task
from wb_interactive.storage import atomic_json, encoded, no_links, read_json, sha
from wb_diffusion_demo.solver import FreeDiffusion


ACTION = "sandbox-job"
SCHEMA = "wb.notebook.jobs.v1"
CAPACITY = 8
HISTORY = 256
RESERVE = 256 * 1024 * 1024
DIGEST = re.compile("[0-9a-f]{64}")
CELL = re.compile("[a-zA-Z0-9_-]{1,64}")
TASK = re.compile("t-[0-9a-f]{32}")
CATALOG = [
    dict(FreeDiffusion.manifest, title="Free diffusion · 3D"),
    {"operation": "integrate_decay", "title": "Exponential decay · integral",
     "scientific_scope": "Trapezoidal integral of exp(−rate x) from 0 to upper with an analytic reference.",
     "parameters": {
         "rate": {"type": "number", "minimum": 0, "maximum": 1000, "default": 1.25},
         "upper": {"type": "number", "minimum": 1e-12, "maximum": 1000, "default": 4},
         "steps": {"type": "integer", "minimum": 2, "maximum": 10_000_000, "default": 10000}
     }}
]


def check(condition, code="invalid_contract"):
    if not condition:
        raise ProtocolError(code, "Check the job, its source and the current operation.")


def match(pattern, value):
    check(type(value) is str and pattern.fullmatch(value))


def parse(body):
    """No client paths, code, resource aliases, policies or callbacks."""
    check(type(body) is dict and len(encoded(body)) <= 4096)
    book, verb = body.get("book"), body.get("verb")
    match(DIGEST, book)
    if verb == "list":
        object_fields(body, ("book", "verb"))
    elif verb == "submit":
        object_fields(body, ("book", "verb", "operation", "origin", "recipe"))
        token = body["operation"]
        check(type(token) is str and len(token) == 36 and str(UUID(token, version=4)) == token)
        source = body["origin"]
        object_fields(source, ("cell", "type", "sha256", "rules"))
        match(CELL, source["cell"])
        check(source["type"] in ("code", "markdown"))
        for key in ("sha256", "rules"):
            match(DIGEST, source[key])
        recipe = body["recipe"]
        object_fields(recipe, ("operation", "parameters"))
        check(recipe["operation"] in [item["operation"] for item in CATALOG], "unsupported_operation")
    elif verb in ("cancel", "read"):
        object_fields(body, ("book", "verb", "id"))
        match(TASK, body["id"])
    else:
        check(False)
    return verb


class Jobs:
    """One finite, demand-started FIFO. No network client or permanent timer.

    LocalClient.submit persists unlaunched tasks. Publish the binding atomically
    BEFORE start, so an interrupted request cannot leave an executing unbound
    task. An interrupted launch with uncertain liveness is never resubmitted.
    """

    def __init__(self, root, admit):
        self.root = no_links(Path(root))
        info = self.root.stat()
        check(stat.S_ISDIR(info.st_mode) and info.st_uid == os.geteuid()
              and not info.st_mode & 0o077, "unsafe_job_store")
        self.guard = os.open(self.root / ".owner", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        try:
            fcntl.flock(self.guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.lock = RLock()
            self.stop = Event()
            self.client = LocalClient(self.root / "tasks", start_workers=False, max_workers=1,
                                      allowed_operations=tuple(c["operation"] for c in CATALOG),
                                      adapters=(FreeDiffusion,))
            self.index = self.root / "jobs.json"
            self.records = read_json(self.index) if self.index.exists() else []
            self.admit, self.drain, self.paused = admit, None, None
            self.active = []
            seen = set()
            operations = set()
            check(type(self.records) is list and len(self.records) <= HISTORY, "job_integrity")
            for item in self.records:
                task = item["id"]
                match(TASK, task)
                check(task not in seen and parse(item["body"]) == "submit", "job_integrity")
                operation = item["body"]["operation"]
                check(operation not in operations and
                      sha(encoded(self._spec(item["body"]["recipe"]))) == item["request"], "job_integrity")
                operations.add(operation)
                seen.add(task)
                status = self._status(item)
                if status["state"] not in TERMINAL:
                    self.active.append(item)
            # New owner cannot infer that an old launched worker is dead.
            with self.lock:
                self._wake()
        except BaseException:
            os.close(self.guard)
            raise

    def close(self):
        with self.lock:
            self.stop.set()
        if self.drain:
            self.drain.join()
        os.close(self.guard)

    def _wake(self):
        if self.active and self.drain is None and not self.stop.is_set():
            self.drain = Thread(target=self._pump, name="wb-job-drain", daemon=True)
            self.drain.start()

    def _status(self, item):
        status = self.client.status(item["id"])
        check(status["task_id"] == item["id"], "job_integrity")
        return status

    def _pump(self):
        own = None
        try:
            while not self.stop.is_set():
                with self.lock:
                    if not self.active:
                        self.drain = self.paused = None
                        return
                    item = self.active[0]
                    task = item["id"]
                    status = self._status(item)
                    if status["state"] in TERMINAL:
                        self.active.pop(0)
                        own = self.paused = None
                        continue
                    if task != own:
                        record = read_json(self.client.root / task / "state.json")
                        if record.get("worker_launched"):
                            self.paused, self.drain = "reconcile_worker", None
                            return
                        check(status["state"] == "queued" and item["request"] == record["request_sha256"],
                              "job_integrity")
                        self._verify_spec(item)
                        # Admission is rechecked at the actual launch. A closed
                        # owner must never turn a queued request into a new run.
                        check(self.admit() == item["generation"], "job_scope_changed")
                        self.client.start(task)
                        self.paused, own = None, task
                self.stop.wait(0.10)
        except Exception:
            with self.lock:
                self.paused, self.drain = "check_admission_or_worker", None

    def _public(self, row):
        status = self._status(row)
        body = row["body"]
        return {"id": row["id"], "origin": body["origin"], "operation": body["operation"],
                "recipe": body["recipe"], "request": row["request"],
                **{k: status[k] for k in ("created_at", "updated_at", "state", "progress")}}

    def _spec(self, recipe):
        spec = dict(recipe)
        if spec["operation"] == "integrate_decay":
            spec["policy"] = {"execution": "sandbox", "data_access": "synthetic"}
        else:
            spec["inputs"] = {"resources": {}}
            spec["policy"] = {"execution": "sandbox", "data_access": "registered-read-only"}
        valid = validate_task(spec, self.client.allowed_operations, adapter_entries=self.client.registrations)
        if spec["operation"] == "integrate_decay":
            check(valid["parameters"]["upper"] >= 1e-12, "invalid_parameter")
        return valid

    def _submit(self, body):
        spec = self._spec(body["recipe"])
        request = sha(encoded(spec))
        for item in self.records:
            prior = item["body"]
            if prior["operation"] == body["operation"]:
                check(encoded(body) == encoded(prior) and item["request"] == request, "operation_conflict")
                return item, "replayed"
            if (prior["book"] == body["book"] and prior["origin"] == body["origin"]
                    and item["request"] == request and self._status(item)["state"] not in TERMINAL):
                # Do not silently substitute another operation for a lost one.
                check(False, "already_pending")
        check(not self.paused, "queue_held")
        check(len(self.records) < HISTORY and len(self.active) < CAPACITY, "queue_full")
        check(shutil.disk_usage(self.root).free >= RESERVE, "storage_budget")
        generation = self.admit()
        check(generation is not None, "profile_closed")
        task = self.client.submit(spec)
        item = {"id": task, "request": request, "generation": generation, "body": body}
        atomic_json(self.index, [*self.records, item])
        self.records.append(item)
        self.active.append(item)
        self._wake()
        return item, "accepted"

    def _verify_spec(self, item):
        # The worker independently checks both files. Catch a changed request
        # before launch as well, even if it is still within the numeric bounds.
        folder = self.client.root / item["id"]
        check(sha(encoded(read_json(folder / "request.json"))) == item["request"]
              == sha(encoded(self._spec(item["body"]["recipe"]))), "job_integrity")

    def _read(self, item):
        self._verify_spec(item)
        task = item["id"]
        result = self.client.result(task)
        check(result["task_id"] == task and result["state"] == "succeeded", "job_unavailable")
        provenance = result["provenance"]
        recipe = item["body"]["recipe"]
        check(provenance["request_sha256"] == item["request"]
              and provenance["operation"] == recipe["operation"]
              and provenance["parameters"] == recipe["parameters"]
              and result["execution"]["generated_code_executed"] is False
              and result["execution"]["fixed_backend_operation_executed"] is True, "job_integrity")
        raw = self.client.artifact(task, "numerical_result")
        check(len(raw) <= 98304 and encoded(result["result"]) == raw, "job_integrity")
        return {"data": raw.decode("ascii"), "sha256": sha(raw), "bytes": len(raw),
                "completed": provenance["completed_at"], "engine": provenance["interface_version"],
                "source": provenance.get("adapter_source_sha256", provenance["source_sha256"]["_worker.py"])}

    def request(self, body):
        body = json.loads(encoded(body))
        verb = parse(body)
        with self.lock:
            check(not self.stop.is_set(), "queue_held")
            response = {"schema": SCHEMA, "book": body["book"]}
            if verb == "list":
                # A detached worker may have finished after an owner restart.
                # Resume the remaining FIFO only on terminal evidence.
                if self.paused and self.active and self._status(self.active[0])["state"] in TERMINAL:
                    self._wake()
                rows = [self._public(i) for i in reversed(self.records) if i["body"]["book"] == body["book"]]
                return {**response, "jobs": rows, "catalog": CATALOG, "pause": self.paused}
            if verb == "submit":
                item, response["receipt"] = self._submit(body)
            else:
                item = next((i for i in self.records if i["id"] == body["id"]
                             and i["body"]["book"] == body["book"]), None)
                check(item is not None, "unknown_job")
                if verb == "cancel":
                    self.client.cancel(item["id"])
                    if self.paused and self._status(item)["state"] in TERMINAL:
                        self._wake()
                else:
                    response["artifact"] = self._read(item)
            return {**response, "job": self._public(item)}

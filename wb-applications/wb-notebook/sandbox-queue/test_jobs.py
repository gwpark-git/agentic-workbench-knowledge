"""Exercise the real local fixed interpreter. Use only a temporary private store."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch
import uuid

from wb_interactive.storage import read_json
from wb_interactive.contracts import TERMINAL
from wb_python.errors import WorkbenchError
from wb_jobs import ACTION, SCHEMA, Jobs
from wb_jobs.peer import JobPeer


class Base:
    principal = "fixture"
    valid = True

    def verify(self):
        return self.valid

    def __call__(self, studies, action, data, *, notebook_cells=False):
        return {"action": action, "data": data, "notebook_cells": notebook_cells}


class Queue(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.base, self.gen = Base(), "fixture:1"
        self.restart()
        self.addCleanup(lambda: self.route.close())
        self.base_request = {
            "book": "a"*64, "verb": "submit", "operation": str(uuid.uuid4()),
            "origin": {"cell": "a1", "type": "markdown", "sha256": "1"*64, "rules": "2"*64},
            "recipe": {"operation": "free_diffusion", "parameters": {
                "D": 0.8, "dt": .01, "q": 2, "steps": 64, "walkers": 6000, "seed": 13}}
        }

    def restart(self):
        if hasattr(self, "route"):
            self.route.close()
        self.route = JobPeer(self.base, self.root, lambda: self.gen)

    def spec(self, **kw):
        return dict(deepcopy(self.base_request), operation=str(uuid.uuid4()), **kw)

    def issue(self, data):
        result = self.route(self.base, ACTION, data, notebook_cells=True)
        self.assertEqual((result["book"], result["schema"]), (data["book"], SCHEMA))
        return result

    def recall(self, token, verb="read"):
        return self.issue(dict(verb=verb, book=self.base_request["book"], id=token))

    def status(self, token):
        records = self.issue(dict(verb="list", book="a"*64))["jobs"]
        return next(v["state"] for v in records if v["id"] == token)

    def wait(self, task, allowed=TERMINAL):
        end = time.monotonic() + 15
        while time.monotonic() < end:
            status = self.status(task)
            if status in allowed:
                return status
            time.sleep(.015)
        self.fail(f"timeout {status}")

    def check_error(self, data, code=None):
        with self.assertRaises(WorkbenchError) as err:
            self.issue(data)
        if code:
            self.assertEqual(err.exception.code, code)

    def test_receipt_fifo_and_conversation(self):
        request = self.spec()
        with ThreadPoolExecutor(5) as pool:
            receipts = list(pool.map(self.issue, [request]*8))
        task, = {v["job"]["id"] for v in receipts}
        self.assertEqual([v["receipt"] for v in receipts].count("accepted"), 1)
        self.assertEqual(self.wait(task, {"running"}), "running")
        self.check_error(self.spec(), "already_pending")
        self.check_error(dict(request, book="2"*64), "operation_conflict")
        integral = self.spec(recipe={"operation": "integrate_decay",
            "parameters": {"rate": 2., "upper": 2., "steps": 10000}})
        second = self.issue(integral)["job"]
        self.assertEqual(second["state"], "queued")
        self.assertEqual(self.route(self.base, "submit", {"message": "next"}, notebook_cells=True),
                         {"action": "submit", "data": {"message": "next"}, "notebook_cells": True})
        self.assertEqual(self.status(task), "running")
        self.assertEqual(self.wait(second["id"]), "succeeded")
        self.assertEqual(self.status(task), "succeeded")
        a = self.recall(task)
        b = self.recall(second["id"])
        self.assertLess(float(json.loads(b["artifact"]["data"])["absolute_error"]), 1e-8)
        logs = lambda t: read_json(self.root / "tasks" / t / "state.json")["logs"]
        self.assertLessEqual(logs(task)[-1]["at"], next(e for e in logs(second["id"])
                                                      if e["event"] == "worker_started")["at"])
        self.restart()
        self.assertEqual(self.recall(task), a)
        self.assertEqual(self.issue(request)["receipt"], "replayed")
        self.assertEqual([e["event"] for e in logs(task)].count("worker_started"), 1)
        self.assertEqual(self.recall(task, "cancel")["job"]["state"], "succeeded")
        self.assertFalse(any("fixture" in json.dumps(v) or str(self.root) in json.dumps(v) for v in (a, b)))

    def test_cancel_drain_and_failure(self):
        token = self.issue(self.spec())["job"]["id"]
        self.wait(token, {"running"})
        other = self.spec()
        other["recipe"]["parameters"]["D"] = 0
        nxt = self.issue(other)["job"]["id"]
        self.assertEqual(self.recall(nxt, "cancel")["job"]["state"], "cancelled")
        self.assertNotIn("worker_launched", read_json(self.root / "tasks" / nxt / "state.json"))
        self.recall(token, "cancel")
        self.assertEqual(self.wait(token), "cancelled")
        broken = self.spec()
        with patch("wb_interactive.client.subprocess.Popen", side_effect=OSError):
            fail = self.issue(broken)["job"]["id"]
            self.assertEqual(self.wait(fail), "failed")
        next_id = self.issue(other | {"operation": str(uuid.uuid4())})["job"]["id"]
        self.assertEqual(self.wait(next_id), "succeeded")
        self.assertTrue(all(row[1:] == [0,0,0,1,0,1] for row in json.loads(
            self.recall(next_id)["artifact"]["data"])["rows"]))

    def test_refusals(self):
        for key in ["path", "command", "args", "data", "script", "notebook", "thread", "policy"]:
            self.check_error(self.spec(**{key:"unused"}))
        for value in ["../path", 1.1, True, 0, 10000000, float("inf")]:
            req = self.spec()
            req["recipe"]["parameters"]["walkers"] = value
            self.check_error(req)
        for key, value in [("cell","/bad"),("sha256","1"*63),("type","raw"),("rules","x"*64)]:
            req = self.spec()
            req["origin"][key] = value
            self.check_error(req)
        self.check_error(self.spec(recipe={"operation":"other", "parameters":{}}), "unsupported_operation")
        with self.assertRaises(WorkbenchError):
            self.route(self.base, ACTION, self.spec())
        with self.assertRaises(BlockingIOError):
            Jobs(self.root, lambda: "fixture")
        self.base.valid = False
        self.check_error(self.spec(), "permission_denied")
        self.base.valid = True
        self.gen = None
        self.check_error(self.spec(), "profile_closed")
        self.assertEqual(list((self.root / "tasks").glob("t-*")), [])

    def test_integrity(self):
        task = self.issue(self.spec())["job"]["id"]
        self.check_error(dict(verb="read", id=task, book="a"*64))
        self.assertEqual(self.wait(task), "succeeded")
        for verb in ["cancel", "read"]:
            self.check_error(dict(verb=verb, id=task, book="2"*64), "unknown_job")
        self.assertEqual(self.issue(dict(verb="list", book="2"*64))["jobs"], [])
        saved = self.recall(task)
        folder = self.root / "tasks" / task
        for name in ["artifact-numerical_result", "result.json"]:
            path = folder / name
            raw = path.read_bytes()
            if name == "result.json":
                changed = json.loads(raw)
                changed["task_id"] = "t-"+"0"*32
                path.write_text(json.dumps(changed))
            else:
                path.write_bytes(b"!"+raw[1:])
            with self.assertRaises(WorkbenchError):
                self.recall(task)
            path.write_bytes(raw)
            self.assertEqual(self.recall(task), saved)

    def test_admission_fence(self):
        first = self.issue(self.spec())["job"]["id"]
        self.wait(first, {"running"})
        other = self.spec()
        other["recipe"]["parameters"]["D"] = 0
        second = self.issue(other)["job"]["id"]
        self.gen = "fixture:2"
        self.wait(first)
        for _ in range(100):
            if self.route.jobs.paused:
                break
            time.sleep(.02)
        self.assertEqual(self.status(second), "queued")
        self.assertIsNotNone(self.route.jobs.paused)
        self.assertEqual(self.recall(second,"cancel")["job"]["state"], "cancelled")


    def test_budgets_and_unstarted_recovery(self):
        jobs = self.route.jobs
        with patch("wb_jobs.shutil.disk_usage", return_value=type("Disk", (), {"free": 1})):
            self.check_error(self.spec(), "storage_budget")
        with patch.object(jobs, "_wake"):
            with patch("wb_jobs.CAPACITY",1):
                req = self.spec()
                token = self.issue(req)["job"]["id"]
                self.check_error(self.spec(book="b"*64),"queue_full")
        self.restart()
        self.assertEqual(self.wait(token), "succeeded")
        with patch("wb_jobs.HISTORY",1):
            self.check_error(self.spec(),"queue_full")
            self.assertEqual(self.issue(req)["receipt"],"replayed")
            self.assertEqual(self.recall(token)["job"]["state"],"succeeded")

    def test_changed_request_before_start(self):
        jobs = self.route.jobs
        with patch.object(jobs, "_wake"):
            token = self.issue(self.spec())["job"]["id"]
        path = self.root / "tasks" / token
        request = read_json(path/"request.json")
        request["parameters"]["seed"] += 1
        (path/"request.json").write_text(json.dumps(request))
        self.restart()
        self.await_hold()
        self.assertNotIn("worker_launched",read_json(path/"state.json"))
        self.assertEqual(self.recall(token,"cancel")["job"]["state"],"cancelled")

    def await_hold(self):
        for _ in range(120):
            if self.route.jobs.paused:
                return
            time.sleep(.015)
        self.fail("queue was not held")

    def test_uncertain_worker_never_relaunched(self):
        jobs = self.route.jobs
        from wb_interactive.storage import atomic_json
        with patch.object(jobs,"_wake"):
            token = self.issue(self.spec())["job"]["id"]
            other = self.spec()
            other["recipe"]["parameters"]["D"] = 0
            next_id = self.issue(other)["job"]["id"]
        path = self.root / "tasks" / token / "state.json"
        state = read_json(path)
        state.update(worker_launched=True,state="running")
        atomic_json(path,state)
        self.restart()
        self.await_hold()
        self.assertEqual(self.route.jobs.paused,"reconcile_worker")
        self.assertEqual(self.status(next_id),"queued")
        self.check_error(self.spec(book="b"*64),"queue_held")
        self.assertFalse(any(row["event"]=="worker_started" for row in read_json(path)["logs"]))
        # Simulate confirmed terminal evidence from an independent worker.
        state.update(state="cancelled")
        atomic_json(path,state)
        self.assertEqual(self.wait(next_id),"succeeded")
        self.assertEqual(self.status(token),"cancelled")


if __name__ == "__main__":
    unittest.main()

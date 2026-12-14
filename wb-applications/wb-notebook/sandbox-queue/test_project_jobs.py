"""Exercise the optional project store with synthetic inputs and a local test double.

This test never grants a browser access to a service. Set WB_TEST_PROJECT_WORKER=1
only on a reviewed Linux host to include one tiny real worker calculation.
"""
import base64
from pathlib import Path
import os
import tempfile
import unittest
from unittest.mock import patch
from uuid import uuid4

from wb_jobs.compute import Fault, decode, digest, need, pack
from wb_jobs.projects import Projects
from wb_jobs.project_bridge import project_key, project_text


class ProjectTests(unittest.TestCase):
    def setUp(self):
        store = tempfile.TemporaryDirectory()
        self.addCleanup(store.cleanup)
        self.root = Path(store.name).resolve()
        self.allowed = True
        self.ctx = dict(principal="example", profile="example", main=str(uuid4()),
                        activation=1, thread=str(uuid4()), session=str(uuid4()),
                        book=digest(b"one.ipynb"), rule_id=None, revision=None,
                        grant=digest(b"fixture"), operation=str(uuid4()))
        self.body = dict(step="sample_sum", sources=["sample"], wait=4,
                         script='python3 -c \'print(int(open("value.txt").read())+37)\' >results/sum.txt')
        self.content = b"5\n"
        self.calls = []
        self.queue = Projects(self.root, self.verify, self.sources)
        self.addCleanup(lambda: self.queue.close() if self.queue else None)
        self.worker = patch("wb_jobs.projects.calculate", side_effect=self.calculate)
        self.worker.start()
        self.addCleanup(self.worker.stop)

    def verify(self, context, pending):
        need(self.allowed and context["principal"] == "example")
        if pending:
            need(context["operation"] == self.ctx["operation"])

    def sources(self, context, keys):
        need(keys == ["sample"])
        return {"value.txt": self.content}

    def calculate(self, script, files, seconds, stop, *, recheck):
        recheck()
        self.calls.append(files)
        encoded = base64.b64encode(b"42\n").decode("ascii")
        return decode(pack(dict(stdout="", code=0, bytes_seen=0, note="", files={"sum.txt": encoded})))

    def submit(self):
        return self.queue.request(self.ctx, "run", self.body)["job"]

    def test_exact_replay_after_reopen(self):
        job = self.submit()
        self.assertEqual(job["state"], "succeeded")
        self.queue.close()
        self.queue = None
        self.queue = Projects(self.root, self.verify, self.sources)
        second = self.submit()
        self.assertTrue(second["replayed"])
        self.assertEqual(second["id"], job["id"])
        self.assertEqual(self.calls, [{"value.txt": b"5\n"}])
        self.body["script"] = "echo changed"
        with self.assertRaises(Fault):
            self.submit()

    def test_read_requires_same_study_and_permission(self):
        query = {"id": self.submit()["id"], "name": "sum.txt"}
        for k in ("book", "activation", "thread", "session", "profile", "grant", "main", "rule_id", "revision"):
            changed = dict(self.ctx, **{k: "different"})
            self.assertFalse(self.queue.request(changed, "list", {}, browser=True)["jobs"])
            with self.assertRaises(Fault, msg=k):
                self.queue.request(changed, "read", query, browser=True)
        self.allowed = False
        with self.assertRaises(Fault):
            self.queue.request(self.ctx, "read", query, browser=True)
        with self.assertRaises(Fault):
            self.submit()

    def test_browser_reads_and_native_reuse(self):
        job = self.submit()
        query = dict(id=job["id"], name="sum.txt")
        answer = self.queue.request(self.ctx, "read", query)
        self.assertEqual(answer["text"], "42\n")
        self.assertNotIn("program", answer["job"])
        browser = self.queue.request(self.ctx, "read", query, browser=True)
        self.assertEqual(browser["artifact"]["sha256"], digest(b"42\n"))
        self.assertEqual(browser["job"]["program"]["script"], self.body["script"])
        self.ctx["operation"] = str(uuid4())
        self.body.update(step="check", reuse=[query])
        self.assertEqual(self.submit()["state"], "succeeded")
        self.assertEqual(self.calls[1]["prior/" + query["id"] + "/sum.txt"], b"42\n")

    def test_changed_input_before_launch(self):
        with patch.object(self.queue, "sources", side_effect=[{"value.txt": b"5"}, {"value.txt": b"9"}]):
            job = self.submit()
        self.assertEqual(job["state"], "failed")
        self.assertFalse(self.calls)
        self.assertFalse(job["artifacts"])

    def test_damaged_saved_result(self):
        job = self.submit()
        with self.queue.lock, self.queue.db:
            self.queue.db.execute("UPDATE jobs SET value=? WHERE id=?", (b"{}", job["id"]))
        with self.assertRaises(Fault):
            self.queue.request(self.ctx, "read", dict(id=job["id"]))

    def test_direction_and_protocol(self):
        with self.assertRaises(Fault):
            self.queue.request(self.ctx, "run", self.body, browser=True)
        with self.assertRaises(Fault):
            self.queue.request(self.ctx, "run", dict(self.body, seconds=0))
        with self.assertRaises(Fault):
            project_key(dict(book=self.ctx["book"], rules="bad"))
        with self.assertRaises(Fault):
            project_text("Changed instruction", self.ctx["operation"], True)
        self.assertFalse(self.queue.active())
        self.assertFalse(self.calls)


if os.environ.get("WB_TEST_PROJECT_WORKER") == "1":
    class LinuxWorkerTest(unittest.TestCase):
        def test_python_sum(self):
            from threading import Event
            from wb_jobs.compute import calculate, verified_file
            script = 'python3 -c \'print(int(open("value.txt").read())+37)\' >results/sum.txt'
            value = calculate(script, {"value.txt": b"5\n"}, 20, Event())
            self.assertEqual((value["code"], value["note"]), (0, ""))
            self.assertEqual(verified_file(value["files"][0]), b"42\n")


if __name__ == "__main__":
    unittest.main()

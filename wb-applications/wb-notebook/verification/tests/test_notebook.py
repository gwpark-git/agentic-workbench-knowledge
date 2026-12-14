"""Isolated bridge regressions using a real Client and an inert test transport."""
import json
import tempfile
import time
import unittest
from uuid import uuid4

from test_magics import Peer, THREAD
from wb_client import Client
from wb_jupyter.bridge import Workbench
from wb_jupyter.editing import InterfaceError, TARGET, digest
from wb_jupyter.presets import RemotePresets, endpoint, local_decay


class NotebookPeer(Peer):
    """Keep results by acknowledged handle so interleaved requests retain their origin."""
    def __init__(self):
        super().__init__()
        self.replies = {}

    @property
    def reply(self):
        return self.replies[format(self.count, "064x")]

    @reply.setter
    def reply(self, value):
        self.replies[format(self.count, "064x")] = value

    def exchange(self, raw):
        v = json.loads(raw)
        if v["schema"] != "wb.python.remote.v1":
            return json.dumps({"schema": "wb.python.remote.v1", "id": v["id"],
                               "error": {"code": "unsupported_schema", "message": "Unsupported remote protocol version.",
                                         "acceptance_unknown": False}}).encode()
        if v["operation"] == "request.submit":
            payload = v["arguments"]["request"]
            self.last = payload
            ack = super().exchange(raw)
            self.reply = "This is a readable answer. <em>Literal text</em>"
            first = (payload.get("context") or [""])[0]
            if first.startswith("{"):
                edit = json.loads(first)
                if edit.get("schema") in ("wb.jupyter.cell-edit.request.v1", "wb.jupyter.cell-request.v2"):
                    source = edit["source"]
                    commentary = "Kept the original structure."
                    revised = source + ("\n# revised" if edit["cell_type"] == "code" else "\nRevised note. ![diagram](/wb-synthetic-image-marker)")
                    if "# make histogram based on Y" in source:
                        revised = "import matplotlib.pyplot as plt\nplt.hist(dat[:, 1], bins=[0, 2, 4])"
                    elif "# make ECDF based on Y" in source:
                        revised = "import numpy as np\nimport matplotlib.pyplot as plt\nplt.ecdf(dat[:, 1])"
                    elif "# make a 3D scatter of X and Y" in source:
                        if "Z = Y - X" in edit["instruction"]:
                            revised = ("import matplotlib.pyplot as plt\nX, Y = dat[:, 0], dat[:, 1]\n"
                                       "ax = plt.figure().add_subplot(projection='3d')\n"
                                       "ax.scatter(X, Y, Y - X)\nax.set(xlabel='X', ylabel='Y', zlabel='Y - X')")
                        else:
                            revised, commentary = "", "Which column supplies Z?"
                    origin = {k: edit[k] for k in TARGET}
                    if edit["schema"] == "wb.jupyter.cell-request.v2":
                        if edit["placement"] == "card":
                            result = {"kind": "commentary", "text": self.reply}
                        elif revised:
                            result = {"kind": edit["cell_type"], "source": revised, "note": commentary}
                        else:
                            result = {"kind": "clarification", "text": commentary}
                        self.reply = json.dumps({"schema": "wb.jupyter.cell-response.v2", **origin, "result": result})
                    else:
                        self.reply = json.dumps({"schema": "wb.jupyter.cell-edit.result.v1", **origin,
                                                 "revised_source": revised, "commentary": commentary})
            return ack
        if v["operation"] == "request.result":
            text = self.replies[v["arguments"]["request_handle"]]
            self.result_messages = [{"item_id": "answer", "phase": "final_answer", "text": text}]
        return super().exchange(raw)


class BridgeChecks(unittest.TestCase):
    def setUp(self):
        self.peer = NotebookPeer()
        self.bridge = Workbench(Client(self.peer))
        self.conn = self.call("connect", {"profile": "selected", "thread": THREAD})["connection"]
        self.source = "value = 42\n"
        self.cell = {"notebook_ref": str(uuid4()), "cell_id": "a1", "cell_type": "code",
                     "source": self.source, "base_sha256": digest(self.source)}

    def call(self, op, data):
        return self.bridge.dispatch(op, {"epoch": self.bridge.epoch, **data})

    def action(self, kind, **options):
        return {"action": str(uuid4()), "issued": time.time(), "payload":
                {"connection": self.conn, "kind": kind, "instruction": "Please explain.", **options}}

    def test_edit_ack_status_receive_and_repeated_send(self):
        a = self.action("edit", cell=self.cell)
        ack = self.call("send", a)
        self.assertEqual(self.call("send", a), ack)
        self.assertEqual(self.peer.count, 1)
        context, = self.peer.last["context"]
        self.assertEqual(json.loads(context), {
            "schema": "wb.jupyter.cell-edit.request.v1", "edit_id": a["action"],
            "instruction": a["payload"]["instruction"], **self.cell,
        })
        self.call("status", {"ticket": ack["ticket"]})
        self.assertNotIn("request.result", [c["operation"] for c in self.peer.calls])
        result = self.call("receive", {"ticket": ack["ticket"]})
        self.assertEqual(result["source"], self.source + "\n# revised")
        self.assertEqual(result["cell_id"], "a1")
        a["payload"]["instruction"] += "changed"
        with self.assertRaises(InterfaceError):
            self.call("send", a)

    def test_ask_share_and_explicit_consent(self):
        t = "time_s,position_m\n0,0\n1,0.25"
        self.call("send", self.action("ask"))
        self.assertEqual(self.peer.last["context"], [])
        self.call("send", self.action("ask", share={"text": t, "consent": "this-request", "sha256": digest(t)}))
        self.assertEqual(self.peer.last["context"], [t])
        for extra in ({"cell": self.cell}, {"share": {"text": t}}, {"share": {"text": t, "consent": "this-request", "sha256": "bad"}}):
            with self.assertRaises(InterfaceError):
                self.call("send", self.action("ask", **extra))
        self.assertEqual(self.peer.count, 2)

    def test_foreign_receipt_or_malformed_edit_is_never_applied(self):
        ack = self.call("send", self.action("edit", cell=self.cell))
        original = json.loads(self.peer.reply)
        for field, replacement in {"edit_id": str(uuid4()), "notebook_ref": str(uuid4()), "cell_id": "other",
                                   "cell_type": "markdown", "base_sha256": digest("other source")}.items():
            with self.subTest(field=field):
                self.peer.reply = json.dumps({**original, field: replacement})
                with self.assertRaises(InterfaceError):
                    self.call("receive", {"ticket": ack["ticket"]})
        self.peer.reply = '{"schema":"bad","schema":"duplicate"}'
        with self.assertRaises(InterfaceError):
            self.call("receive", {"ticket": ack["ticket"]})
        other = Workbench(Client(NotebookPeer()))
        with self.assertRaises(InterfaceError):
            other.dispatch("status", {"epoch": other.epoch, "ticket": ack["ticket"]})
        self.call("discard", {"ticket": ack["ticket"]})
        with self.assertRaises(InterfaceError):
            self.call("receive", {"ticket": ack["ticket"]})

    def test_cell_request_only_admits_selected_source(self):
        for field in ("outputs", "metadata", "attachments", "execution_count", "variables", "path"):
            with self.subTest(field=field), self.assertRaises(InterfaceError):
                self.call("send", self.action("edit", cell={**self.cell, field: "unselected"}))
        self.assertEqual(self.peer.count, 0)

    def test_read_only_edit_recovery_after_losing_browser_anchor(self):
        ack = self.call("send", self.action("edit", cell=self.cell))
        restored = self.call("recover", {"connection": self.conn, "handle": ack["reference"]})
        proposal = self.call("receive", {"ticket": restored["ticket"]})
        self.assertEqual(proposal["source"], self.source + "\n# revised")
        self.assertNotIn("cell_id", proposal)
        self.assertFalse(self.bridge.options()["single_writer"])

    def test_interleaved_generation_retains_mode_target_and_single_submit(self):
        requests = []
        for mode, cell_id in (("quick", "first"), ("deep", "second")):
            cell = {**self.cell, "cell_id": cell_id}
            action = self.action("generate", mode=mode, template="none", cell=cell)
            ack = self.call("send", action)
            self.assertEqual(self.call("send", action), ack)
            self.assertEqual(ack["mode"], mode)
            self.assertNotIn("mode", self.peer.last)
            self.assertNotIn("model", self.peer.last)
            self.assertNotIn("reasoning", self.peer.last)
            requests.append((action, ack, mode, cell_id))
        for action, ack, mode, cell_id in reversed(requests):
            output = self.call("receive", {"ticket": ack["ticket"]})
            self.assertEqual((output["kind"], output["mode"], output["edit_id"], output["cell_id"]),
                             ("generate", mode, action["action"], cell_id))
            self.assertEqual(self.call("receive", {"ticket": ack["ticket"]}), output)
            restored = self.call("recover", {"connection": self.conn, "handle": ack["reference"]})
            recovered = self.call("receive", {"ticket": restored["ticket"]})
            self.assertEqual(recovered["source"], output["source"])
            self.assertNotIn("edit_id", recovered)
        self.assertEqual(self.peer.count, 2)

    def test_remote_science_contract_and_actual_fixed_worker(self):
        with tempfile.TemporaryDirectory() as tmp:
            local = local_decay(tmp)
            class Pipe:
                def exchange(self, payload):
                    return endpoint(payload, local)
            r = RemotePresets(Pipe())
            self.assertEqual(r.capabilities()[0]["operation"], "integrate_decay")
            job = r.run("integrate_decay", {"rate": 1.25, "upper": 4, "steps": 10000})
            for worker in local.client._processes.values():
                self.addCleanup(worker.wait, timeout=10)
            for _ in range(100):
                if r.status(job) == "succeeded":
                    break
                time.sleep(.03)
            result = r.receive(job)
            self.assertAlmostEqual(result["rows"][0]["value"], 0.7946096589550992, places=12)
            with self.assertRaises(InterfaceError):
                r.run("unknown", {})

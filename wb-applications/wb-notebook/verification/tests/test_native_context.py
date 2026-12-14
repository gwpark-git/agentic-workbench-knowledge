"""Reviewed Notebook admission and typed returns, against a synthetic destination."""
import json
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from threading import Event
from unittest.mock import patch
from uuid import uuid4

from wb_client import Client, ClientError
from wb_jupyter.bridge import Workbench
from wb_jupyter.capacity import LEGACY, probe
from wb_jupyter.cell_response import ERROR_SCHEMA, RESULT_SCHEMA
from wb_jupyter.editing import InterfaceError, TARGET, digest
from test_magics import THREAD
from test_notebook import NotebookPeer


class NativeContext(unittest.TestCase):
    def setUp(self):
        self.peer = NotebookPeer()
        self.wb = Workbench(Client(self.peer))
        self.connection = self.call("connect", profile="selected", thread=THREAD)["connection"]
        self.session = self.wb.connections[self.connection]
        self.cell = dict(notebook_ref=str(uuid4()), cell_type="code", cell_id="target",
                         source="fit(scale)", base_sha256=digest("fit(scale)"))

    def call(self, operation, **data):
        return self.wb.dispatch(operation, {"epoch": self.wb.epoch, **data})

    def action(self, **fields):
        return dict(action=str(uuid4()), issued=time.time(), payload={
            "connection": self.connection, "cell": self.cell, "kind": "edit", "response_format": "auto",
            "placement": "below", "instruction": "Develop the numerical example.", **fields})

    def final(self, action, result):
        native = json.loads(self.peer.last["context"][0])
        self.peer.reply = json.dumps({"schema": RESULT_SCHEMA, **{k: native[k] for k in TARGET}, "result":result})
        return self.call("receive", ticket=action["action"])

    def test_scientific_result_request_can_clarify_missing_measurements(self):
        action = self.action(instruction="Plot the measured pressure with its standard error.")
        self.assertEqual(self.call("send", **action)["state"], "queued")
        self.assertIn("explaining how to attach it", self.peer.last["message"])
        self.assertIn("caller-supplied path or explicitly named input", self.peer.last["message"])
        self.assertEqual(len(self.peer.last["context"]), 1)

        result = self.final(action, {"kind": "clarification", "text": "Attach the measured pressure and its error."})
        self.assertEqual(result["kind"], "clarification")
        self.assertNotIn("source", result)

    def test_scoped_live_sources_diagnostic_and_csv(self):
        source = "scale = 0  # changed locally"
        row = dict(order=0, cell_id="definition", cell_type="code", source=source, sha256=digest(source))
        scope = dict(kind="entire", cells=[row], target_order=1, consent="this-request")
        error = dict(schema=ERROR_SCHEMA, cell_id="definition", origin="kernel_reply", provenance="matched",
                     ename="ValueError", evalue="bad scale", traceback=["bad scale"], execution_ref=str(uuid4()),
                     current_source_sha256=digest(source), executed_source_sha256=digest(source))
        text = json.dumps(error)
        action = self.action(scope=scope, share=dict(consent="this-request", text="x,y\n0,2", sha256=digest("x,y\n0,2")),
                             diagnostic=dict(text=text, consent="this-request", sha256=digest(text)))
        ack = self.call("send", **action)
        ctx = self.peer.last["context"]
        self.assertEqual(json.loads(ctx[0])["cell_id"], "target")
        self.assertEqual(json.loads(ctx[1]), {"role":"reference", **row})
        self.assertEqual(ctx[2:], ["x,y\n0,2", text])
        self.assertEqual(ack["preparation"]["source_cells"], 2)
        self.assertEqual(self.call("send", **action), ack)
        self.assertEqual(self.peer.count, 1)
        result = self.final(action, {"kind":"markdown","source":"### Objective\n$S=0$"})
        self.assertEqual((result["cell_type"],result["result_kind"], result["cell_id"]), ("code","markdown","target"))
        action = self.action()
        self.call("send", **action)
        result = self.final(action, {"kind":"code","source":"assert scale != 0"})
        self.assertEqual((result["kind"], result["result_kind"]), ("edit","code"))

    def test_scope_and_error_refusals(self):
        row = dict(order=2, cell_id="other", cell_type="raw", source="alpha", sha256=digest("alpha"))
        for kind,index,rows in [("entire",0,[row]), ("current",0,[row]),("preceding",3,[row]),
                                ("selected",0,[row,{**row,"order":3}]), ("selected",0,[{**row,"sha256":"wrong"}])]:
            with self.subTest(kind=kind,rows=rows), self.assertRaises(InterfaceError):
                self.call("send", **self.action(scope=dict(kind=kind, target_order=index, cells=rows, consent="this-request")))
        error = dict(schema=ERROR_SCHEMA, cell_id="target", origin="saved_error", provenance="unknown",
                     ename="ValueError", evalue="Bad", traceback=[])
        for extra in [{"execution_ref":str(uuid4())},{"provenance":"matched"},{"evalue":"Bad\x1b[0m"},
                      {"current_source_sha256":digest("other")},{"paths":["x"]}]:
            text = json.dumps({**error, **extra})
            with self.subTest(extra=extra), self.assertRaises(InterfaceError):
                self.call("send", **self.action(diagnostic=dict(text=text, sha256=digest(text), consent="this-request")))
        self.assertEqual(self.peer.count, 0)

    def test_read_only_and_foreign_answers(self):
        def fresh():
            action = self.action(kind="explain", placement="card")
            self.call("send", **action)
            return action
        result = self.final(fresh(), {"kind":"commentary","text":"Cause: scale is zero."})
        self.assertEqual((result["kind"],result["text"]), ("answer","Cause: scale is zero."))
        source = self.final(fresh(), {"kind":"code", "source":"x"})
        self.assertEqual(source, {"kind":"answer", "text":"x", "result_kind":"code"})
        for invalid in [{"kind":"markdown", "source":'display(Markdown("hello"))'},
                        {"kind":"code","source":"x","outputs":[]}, {"kind":"macro","source":"x"}]:
            with self.subTest(invalid=invalid), self.assertRaises(InterfaceError):
                self.final(fresh(), invalid)
        action = fresh()
        valid = self.final(action, {"kind":"markdown", "source":"# Title"})
        self.assertEqual(valid["kind"],"answer")
        reply = json.loads(self.peer.reply)
        self.peer.reply = json.dumps({**reply, "cell_id":"different"})
        with self.assertRaises(InterfaceError):
            self.call("receive", ticket=action["action"])

    def test_recover_typed_handle_cannot_rearm_write(self):
        action = self.action()
        ack = self.call("send", **action)
        self.final(action, {"kind":"code","source":"new = 1"})
        restore = self.call("recover", connection=self.connection, handle=ack["reference"])
        self.assertEqual(self.call("receive",ticket=restore["ticket"]),
                         dict(kind="answer", text="new = 1", result_kind="code"))

    def test_status_reconciles_the_original_receipt_without_resubmitting(self):
        action = self.action()
        ack = self.call("send", **action)
        ticket = self.wb.tickets[ack["ticket"]]
        original = ticket.request
        ticket.state, ticket.error = "unresolved", "Acknowledgement unavailable."
        ticket.request, ticket.reference = None, None
        ticket.capacity = replace(ticket.capacity, expanded=True)
        with patch.object(self.session, "recover_expanded", return_value=original) as lookup:
            status = self.call("status", ticket=ack["ticket"], include_receipt=True)
            lookup.assert_called_once_with(ack["ticket"], ticket.request_sha256, capacity=ticket.capacity.quote)
        self.assertEqual(status["receipt"]["reference"], ack["reference"])
        self.assertEqual(status["receipt"]["state"], "queued")
        self.assertNotIn("receipt", self.call("status", ticket=ack["ticket"]))
        self.assertEqual(self.peer.count, 1)

    def test_revoke_or_discard_during_activity_read(self):
        ack = self.call("send", **self.action())
        ticket = self.wb.tickets[ack["ticket"]]
        entered, release = Event(), Event()
        def slow(*, after, limit):
            entered.set()
            self.assertTrue(release.wait(3))
            return {"request_handle": ack["reference"],"coverage":"live","items":[],"next":None,
                    "more":False,"sealed":False,"reason":None}
        with patch.object(ticket.request, "activity", slow, create=True), ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(self.call, "activity", ticket=ack["ticket"],after=None,limit=8)
            self.assertTrue(entered.wait(2))
            self.call("discard",ticket=ack["ticket"])
            release.set()
            with self.assertRaises(InterfaceError):
                future.result(2)

    def test_trusted_capacity_identity_and_probed_downgrade(self):
        from unittest.mock import Mock
        for method in ("capacity", "configuration"):
            session = Mock(spec=["capacity", method])
            self.assertIs(probe(session, None, 200000), LEGACY)
            operation = getattr(session, method)
            for trusted, returned in (("Admin", "Ordinary"), ("Ordinary", "Admin")):
                quote = {"role": returned}
                operation.return_value = {"capacity": quote, "model_settings": None} if method == "configuration" else quote
                with self.assertRaises(InterfaceError):
                    probe(session, {"role": trusted}, 200000)
            operation.side_effect = ClientError("permission_denied", "no")
            with self.assertRaises(ClientError):
                probe(session, {"role": "Admin"}, 200000)
            operation.side_effect = ClientError("unsupported_schema", "old")
            self.assertIs(probe(session, {"role": "Admin"}, 200000), LEGACY)


if __name__ == "__main__":
    unittest.main()

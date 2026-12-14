"""Regression cases for commissioned managed Notebook capacity."""
import base64
import hashlib
import json
import unittest
from unittest.mock import patch
from uuid import uuid4

from wb_jupyter.capacity import LEGACY
from wb_jupyter.cell_response import RESULT_SCHEMA, ERROR_SCHEMA, present_cell
from wb_jupyter.editing import InterfaceError, digest, encode
from wb_jupyter.managed_cells import ManagedCells, BLOCK, PROTOCOL
from wb_jupyter.studies import LocalStudies
from wb_python.errors import WorkbenchError
from wb_python.managed_broker import dispatch


def uid():
    return str(uuid4())


def shared(text):
    return dict(text=text, consent="this-request", sha256=digest(text))


class Study:
    principal = "commissioned"
    uses_saved_rule_rows = True
    origin = None
    sent = None

    def capabilities(self, profile):
        return dict(profile=profile)

    def attach(self, *target):
        return dict(thread=target[2])

    def submit_selected_cells(self, *args):
        self.sent = args
        return dict(state="ACCEPTED")

    submit = submit_selected_cells
    submit_notebook = submit_selected_cells

    def result(self, *args, notebook=None):
        if self.origin != notebook:
            raise WorkbenchError("notebook_origin", "Select the original notebook.")
        return dict(state="completed", operation=self.op, messages=[dict(text=encode(self.result_body))],
                    input_evidence=dict(state="native_input_verified", operation=self.op))


class AdminCapacity(unittest.TestCase):
    def setUp(self):
        self.owner = Study()
        self.owner.op = uid()
        self.codec = ManagedCells(self.owner.principal, "profile", lambda: True)
        self.target = dict(profile="profile", activation=4, thread=uid(), session=uid(), operation=self.owner.op)
        self.source = "이론" * 25000
        self.cell = dict(notebook_ref=uid(), cell_id="cell", cell_type="code", base_sha256=digest(self.source))
        self.output = dict(**self.target, cell=self.cell, mode="deep")
        self.request = dict(**self.target, instruction="verify" * 6500,
                            cell=dict(**self.cell, source=self.source), mode="deep")
        self.owner.result_body = dict(schema=RESULT_SCHEMA, edit_id=self.owner.op, **self.cell,
                                      result=dict(kind="markdown", source="x" * 34314))

    def call(self, action, **data):
        return self.codec(self.owner, action, data, notebook_cells=True)

    def test_receipt_and_typed_source_boundaries(self):
        for size in (32767, 32768, 32769, 34314, 65537, 131073):
            self.owner.result_body["result"] = dict(kind="markdown", source="a"*size, note="n"*4097)
            got = self.call("result", review=dict(action="cell-result", data=self.output))
            self.assertEqual(got["value"]["source"], "a"*size)
            self.assertEqual(len(got["value"]["commentary"]), 4097)
        self.owner.result_body["result"] = dict(kind="code", source="x"*32769)
        target = dict(edit_id=self.owner.op, **self.cell)
        with self.assertRaisesRegex(InterfaceError, "returned cell source"):
            present_cell(encode(self.owner.result_body), target, "auto", "deep", LEGACY)
        with self.assertRaisesRegex(InterfaceError, "returned cell response"):
            present_cell("x"*65537, target, "auto", "deep", LEGACY)

    def test_native_receipt_and_rule_scope_remain_mandatory(self):
        self.owner.origin = dict(path="rules.ipynb", revision="a"*64)
        review = dict(action="cell-result", data=self.output)
        for kw in ({}, dict(notebook=dict(self.owner.origin, path="other.ipynb"))):
            with self.assertRaises(WorkbenchError):
                self.call("result", review=review, **kw)
        self.call("result", review=review, notebook=self.owner.origin)
        self.cell["base_sha256"] = "0"*64
        with self.assertRaisesRegex(WorkbenchError, "revision"):
            self.call("result", review=review, notebook=self.owner.origin)
        self.owner.op = uid()
        with self.assertRaisesRegex(WorkbenchError, "different request"):
            self.call("result", review=review, notebook=self.owner.origin)

    def test_multipart_no_dispatch_before_digest_and_exact_final_scope(self):
        rows = [dict(cell_id=f"s{i}", cell_type="raw", order=i, source="λ", sha256=digest("λ")) for i in range(150)]
        scope = dict(kind="entire", cells=rows, consent="this-request", target_order=len(rows))
        diagnostic = dict(schema=ERROR_SCHEMA, cell_id="cell", origin="kernel_reply", provenance="matched",
                          ename="Error", evalue="bad", traceback=["e"*18000], execution_ref=uid(),
                          current_source_sha256=digest(self.source), executed_source_sha256=digest(self.source),
                          execution_output="x"*12000)
        data = dict(self.request, scope=scope, share=shared("data"*27000), diagnostic=shared(encode(diagnostic)))
        wire = encode(dict(action="cell-submit", data=data)).encode()
        key = uid()
        for start in range(0, len(wire), BLOCK):
            chunk = wire[start:start+BLOCK]
            block = dict(id=key, offset=start, content=base64.b64encode(chunk).decode())
            self.call("notebook-block", **block)
            with self.assertRaises(WorkbenchError):
                self.call("notebook-block", **block)
        self.assertIsNone(self.owner.sent)
        ref = dict(id=key, size=len(wire), sha256=hashlib.sha256(wire).hexdigest())
        origin = dict(path="p", revision="b"*64, saved_rule_rows=[])
        self.call("submit", review=dict(upload=ref), notebook=origin)
        context = self.owner.sent[-2]
        self.assertIn(self.source, context)
        self.assertIn("x"*12000, context)
        self.assertIn("data"*27000, context)
        self.assertEqual(self.owner.sent[-1], origin)
        self.assertEqual(context.count('"role":"reference"'), 150)
        with self.assertRaises(WorkbenchError):
            self.call("submit", review=dict(upload=ref), notebook=origin)

    def test_large_ask_and_policy_isolation(self):
        data = dict(self.target, message="q"*45000, excerpt="X"*220000)
        self.call("submit", review=dict(action="submit", data=data))
        self.assertEqual(self.owner.sent[-1], dict(message=data["message"], context=[data["excerpt"]]))
        with self.assertRaises(WorkbenchError):
            dispatch(self.owner, "submit", data, notebook_cells=True)
        for invalid in (dict(data, role="Admin"), dict(data, profile="other"), dict(data, activation=True),
                        dict(data, message="x"*(4194304+1))):
            with self.assertRaises(WorkbenchError):
                self.call("submit", review=dict(action="submit", data=invalid))
        self.codec.verify = lambda: False
        with self.assertRaises(WorkbenchError):
            self.call("capabilities", profile="profile")

    def test_bad_digest_expiry_and_action_substitution(self):
        for expired in (False, True):
            key = uid()
            with patch("wb_jupyter.managed_cells.monotonic", return_value=0 if expired else 200):
                self.call("notebook-block", id=key, offset=0, content="e30=")
            with patch("wb_jupyter.managed_cells.monotonic", return_value=200), self.assertRaises(WorkbenchError):
                self.call("submit", review=dict(upload=dict(id=key, size=2, sha256=digest("{}") if expired else "0"*64)))
        with self.assertRaises(WorkbenchError):
            self.call("result", review=dict(action="cell-submit", data=self.request))
        self.assertIsNone(self.owner.sent)

    def test_receiver_negotiation_and_role_pin(self):
        with patch("wb_python.managed_broker.ManagedPeer.capabilities",
                   return_value=self.call("capabilities", profile="profile")):
            bound = LocalStudies.from_peer("/test", 100, "commissioned", notebook_cells=True, capacity_profile="profile")
            self.assertTrue(bound.cell_capacity.expanded)
            with self.assertRaises(ValueError):
                LocalStudies.from_peer("/test", 100, "unbound", notebook_cells=True, capacity_profile="profile")
            self.assertFalse(LocalStudies.from_peer("/test", 100, "commissioned", notebook_cells=True).cell_capacity.expanded)

    def test_large_result_reauthorizes_each_page(self):
        self.owner.result_body["result"] = dict(kind="commentary", text="검증"*520000)
        review = dict(action="cell-result", data=self.output)
        page = self.call("result", review=review)
        self.assertEqual(page["protocol"], PROTOCOL)
        first = base64.b64decode(page["content"])
        self.owner.origin = dict(path="p", revision="d"*64)
        with self.assertRaises(WorkbenchError):
            self.call("result", review=review, offset=len(first))
        second = self.call("result", review=review, offset=len(first), notebook=self.owner.origin)
        full = first + base64.b64decode(second["content"])
        self.assertEqual(hashlib.sha256(full).hexdigest(), page["sha256"])
        self.assertEqual(json.loads(full)["value"]["text"], "검증"*520000)

"""Inert Notebook answer checks. No connection, model, execution or real records."""
import json
import unittest
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

from wb_jupyter.capacity import managed_admin_capacity
from wb_jupyter.cell_response import (
    RESULT_SCHEMA, AnswerFormatError, history_preview, legacy_sequence, present_cell,
)
from wb_jupyter.editing import InterfaceError, digest, strict_json
from wb_jupyter.managed_cells import ManagedCells
from wb_python.errors import WorkbenchError


def uid():
    return str(uuid4())


def drop(text, command="left"):
    return text.replace("\\\\" + command, "\\" + command)


class AnswerChecks(unittest.TestCase):
    def setUp(self):
        self.cap = managed_admin_capacity()
        self.target = dict(profile="example", activation=2, thread=uid(), session=uid(), operation=uid())
        self.cell = dict(notebook_ref=uid(), cell_id="request", cell_type="markdown", base_sha256=digest("query"))
        self.ids = dict(edit_id=self.target["operation"], **self.cell)
        self.math = r"$$\left(1+\frac{M}{N}\right)^2$$"
        self.parts = [dict(kind="code", source=f"result_{i} = {i}") if i in (2, 5, 8, 11, 14, 17, 19)
                      else dict(kind="markdown", source=f"Section {i}\n" + "π" * 2100)
                      for i in range(20)]
        self.parts[10]["source"] += "\n\n" + self.math
        self.valid = self.envelope(dict(kind="cells", cells=self.parts))
        self.raw = drop(self.valid)
        self.calls = []
        self.study = SimpleNamespace(principal="example")
        self.codec = ManagedCells("example", self.target["profile"], lambda: True)
        self.evidence = dict(operation=self.target["operation"], state="native_input_verified")

    def envelope(self, result, **override):
        return json.dumps(dict(dict(schema=RESULT_SCHEMA, result=result, **self.ids), **override),
                          ensure_ascii=False)

    def decode(self, raw, *, preference="auto", placement="below", mode="deep", cap=None):
        return present_cell(raw, self.ids, preference, mode, cap or self.cap, placement=placement)

    def managed(self, raw, *, history=False, modern=True, inspect=False, changes=None, extra=None):
        def broker(study, action, data, **kw):
            self.assertIn(action, ("result", "attach"))
            self.assertNotIn("answer_review", data)
            self.assertNotIn("answer_inspect", data)
            self.calls.append((action, data))
            if action == "attach":
                return {}
            self.assertEqual(self.target, data)
            return dict(dict(self.target, state="completed", messages=[{"text": raw}],
                             input_evidence=self.evidence), **(changes or {}))

        payload = dict(self.target)
        if not history:
            payload.update(cell=self.cell, mode="deep")
        if modern:
            payload["answer_review"] = "wb.notebook.answer-review.v1"
        if inspect:
            payload["answer_inspect"] = True
        payload.update(extra or {})
        args = dict(review=dict(action="result" if history else "cell-result", data=payload))
        with patch("wb_jupyter.managed_cells.dispatch", broker):
            return self.codec(self.study, "result", args, notebook_cells=True)

    def test_exact_bytes_and_no_changes_to_valid_answers(self):
        self.assertGreater(len(self.raw.encode()), 54000)
        with self.assertRaises(InterfaceError):
            strict_json(self.raw)
        direct = self.decode(self.valid)
        self.assertNotIn("review_notice", direct)
        for mode in ("quick", "deep"):
            result = self.decode(self.raw, mode=mode)
            self.assertEqual(result["kind"], "answer")
            self.assertEqual(result["parts"], direct["parts"])
            self.assertEqual(result["parts"], self.parts)
            self.assertIn("Markdown math", result["review_notice"])
            self.assertNotIn("source", result)
            self.assertEqual(result["edit_id"], self.ids["edit_id"])

    def test_single_repaired_markdown_is_never_an_edit(self):
        for command in ("alpha", "Delta", "sqrt", "cdot", "sigma", "partial", "Omega", "phi"):
            md = dict(kind="markdown", source="$\\" + command + "{x}$")
            text = self.envelope(md)
            self.assertEqual(self.decode(text)["kind"], "generate")
            damaged = drop(text, command)
            value = self.decode(damaged, preference="markdown")
            self.assertEqual(value["parts"], [md])
            self.assertEqual(value["kind"], "answer")
            for override in (dict(placement="replace"), dict(placement="card"), dict(mode=None),
                             dict(preference="code")):
                with self.assertRaises(InterfaceError):
                    self.decode(damaged, **override)

    def test_never_fix_ambiguous_source_code_or_provenance(self):
        marked = self.math
        cases = [self.envelope(dict(kind="code", source=marked)),
                 self.envelope(dict(kind="markdown", source="OK", note=marked)),
                 self.envelope(dict(kind="markdown", source="OK"), cell_id=marked),
                 self.envelope(dict(kind="markdown", source="OK", **{marked: "OK"})),
                 self.envelope(dict(kind="commentary", text=marked))]
        for item in (r"\left(path\right)", "$x$" + marked.strip("$") + "$y$", "`" + marked + "`",
                     "```python\n" + marked + "\n```", "<pre>" + marked + "</pre>",
                     marked * 17, marked[:-2], marked.replace(")", "]"), r"$$\left(x$$"):
            cases.append(self.envelope(dict(kind="markdown", source=item)))
        for text in cases:
            with self.subTest(digest=digest(text)), self.assertRaises(InterfaceError):
                self.decode(drop(text))

    def test_malformed_and_duplicate_stay_inert(self):
        for raw in (self.raw[:-7], self.valid[:-1], self.valid + "\n{}", self.valid.replace("Section 0", r"\not\known"),
                    self.valid.replace("Section 0", r"\ud800"), '{"test":NaN}', self.valid.replace(
                        '"kind": "cells"', '"kind":"code","kind":"cells"'), "```json\n" + self.valid + "\n```"):
            with self.assertRaises(InterfaceError):
                self.decode(raw)
        with self.assertRaisesRegex(AnswerFormatError, "repeated field"):
            self.decode('{"kind":"a","kind":"b"}')
        with self.assertRaisesRegex(AnswerFormatError, "incomplete"):
            self.decode(self.valid[:-1])

    def test_aggregate_limits_and_identity(self):
        rows = [dict(kind="code", source="π")] * 64
        self.assertEqual(len(self.decode(self.envelope(dict(kind="cells", cells=rows)))["parts"]), 64)
        with self.assertRaises(InterfaceError):
            self.decode(self.envelope(dict(kind="cells", cells=rows + rows[:1])))
        with self.assertRaises(InterfaceError):
            self.decode(self.envelope(dict(kind="cells", cells=rows)), cap=replace(self.cap, returned_source_bytes=127))
        with self.assertRaises(InterfaceError):
            self.decode(self.raw, cap=replace(self.cap, logical_result_bytes=len(self.raw.encode()) - 1))
        for field in self.ids:
            bad = drop(self.envelope(dict(kind="markdown", source=self.math), **{field: uid()}))
            with self.assertRaises(InterfaceError):
                self.decode(bad)
        with self.assertRaises(InterfaceError):
            history_preview(self.raw, uid(), self.cap)

    def test_legacy_view_is_lossless_or_refused(self):
        proposal = self.decode(self.raw)
        old = legacy_sequence(proposal, self.cap)
        self.assertEqual(len(old["parts"]), 16)
        self.assertEqual(len(proposal["parts"]), 20)
        self.assertEqual("\n\n".join(x["source"] for x in old["parts"]),
                         "\n\n".join(x["source"] for x in self.parts))
        self.assertEqual([x for x in old["parts"] if x["kind"] == "code"],
                         [x for x in self.parts if x["kind"] == "code"])
        for kind, text in (("code", "a=0"), ("markdown", "```\nexample\n```")):
            with self.assertRaisesRegex(InterfaceError, "refresh"):
                legacy_sequence(dict(parts=[dict(kind=kind, source=text)] * 17), self.cap)

    def test_negotiation_and_history_never_replay(self):
        self.assertEqual(self.managed(self.raw)["value"]["parts"], self.parts)
        self.assertEqual(len(self.managed(self.raw, modern=False)["value"]["parts"]), 16)
        self.assertNotIn("history_preview", self.managed(self.raw, history=True, modern=False))
        history = self.managed(self.raw, history=True)
        self.assertIn(self.math, history["history_preview"])
        self.assertNotIn("parts", history)
        self.assertEqual(history["messages"][0]["text"], self.raw)
        self.assertEqual([k for k, _ in self.calls], ["result","attach","result","attach","result","result"])
        for values in (dict(operation=uid()), dict(thread=uid()), dict(session=uid()), dict(activation=3),
                       dict(input_evidence={}), dict(messages=[]), dict(input_evidence=dict(self.evidence, operation=uid()))):
            self.assertNotIn("history_preview", self.managed(self.raw, history=True, changes=values))

    def test_one_click_only_reveals_verified_inert_reply(self):
        raw = '{"kind":"two","kind":"fields"}'
        first = self.managed(raw)
        self.assertIn("repeated field", first["answer_issue"])
        self.assertNotIn("original_text", first)
        clicked = self.managed(raw, inspect=True)
        self.assertEqual(clicked["original_text"], raw)
        self.assertNotIn("value", clicked)
        self.assertEqual([k for k, _ in self.calls], ["result","result"])
        for values in (dict(thread=uid()), dict(session=uid()), dict(operation=uid()), dict(input_evidence={}),
                       dict(input_evidence=dict(self.evidence,operation=uid()))):
            with self.assertRaises(WorkbenchError):
                self.managed(raw, inspect=True, changes=values)
        for kwargs in (dict(modern=False), dict(extra={"answer_review":"unsupported"}),
                       dict(modern=False, inspect=True), dict(extra={"answer_inspect":1})):
            with self.assertRaises(WorkbenchError):
                self.managed(raw, **kwargs)
        self.codec.verify = lambda: False
        with self.assertRaises(WorkbenchError):
            self.managed(raw, inspect=True)


if __name__ == "__main__":
    unittest.main()

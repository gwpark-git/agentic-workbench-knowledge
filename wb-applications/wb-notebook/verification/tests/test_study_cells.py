import json
import unittest
from dataclasses import replace
from uuid import uuid4

from wb_jupyter.capacity import LEGACY
from wb_jupyter.cell_response import ERROR_SCHEMA, RESULT_SCHEMA
from wb_jupyter.editing import InterfaceError, digest
from wb_jupyter.studies import LocalStudies
from wb_python.errors import WorkbenchError


class StudyCellCommands(unittest.TestCase):
    def setUp(self):
        self.calls = []
        self.reply = {"state": "ACCEPTED"}
        self.cell = {
            "notebook_ref": str(uuid4()), "cell_id": "test-cell", "cell_type": "code",
            "source": "# request: Plot y", "base_sha256": digest("# request: Plot y"),
        }
        self.target = {
            "profile": "sample", "activation": 1, "thread": str(uuid4()),
            "session": str(uuid4()), "operation": str(uuid4()),
        }
        self.studies = LocalStudies("researcher", self.broker)

    def broker(self, action, data):
        self.calls.append((action, data))
        return self.reply if action == "result" else {"operation": data.get("operation")}

    def submit(self, mode, principal="researcher"):
        return self.studies.run(principal, "cell-submit", {
            **self.target, "mode": mode, "cell": self.cell, "instruction": "Plot y.",
        })

    def answer(self):
        source_free = {key: value for key, value in self.cell.items() if key != "source"}
        return {
            "schema": RESULT_SCHEMA, **source_free, "edit_id": self.target["operation"],
            "result": {"kind": "code", "source": "ax.plot(y)"},
        }

    def result(self):
        source_free = {key: value for key, value in self.cell.items() if key != "source"}
        return self.studies.run("researcher", "cell-result", {
            **self.target, "mode": "deep", "cell": source_free,
        })

    def test_quick_and_deep_reuse_selected_study_and_cell_contract(self):
        for mode, guidance in (("quick", "focused proposal"), ("deep", "assumptions")):
            with self.subTest(mode=mode):
                self.submit(mode)
                action, payload = self.calls[-1]
                self.assertEqual(action, "submit")
                self.assertEqual({key: payload[key] for key in self.target}, self.target)
                self.assertIn(guidance, payload["message"])
                excerpt = json.loads(payload["excerpt"])
                self.assertEqual(excerpt["source"], self.cell["source"])
                self.assertEqual(excerpt["placement"], "below")
                self.assertEqual(excerpt["scope"], {"kind": "current"})

    def test_notebook_origin_survives_quick_deep_and_full_cell_composition(self):
        origin = {"path": "study.ipynb", "revision": "3" * 64}
        studies = LocalStudies("researcher", self.broker, notebook_path=origin["path"])
        for mode, scope in (("quick", None), ("deep", None),
                            ("deep", {"kind": "entire", "consent": "this-request", "cells": [], "target_order": 0})):
            with self.subTest(mode=mode, scope=scope):
                data = {**self.target, "instruction": "Plot y.", "cell": self.cell, "mode": mode}
                if scope:
                    data["scope"] = scope
                with self.assertRaisesRegex(InterfaceError, "commissioned"):
                    studies.run("researcher", "cell-submit", data)
                studies.run("researcher", "cell-submit", {**data, "notebook": origin})
                action, payload = self.calls[-1]
                self.assertEqual((action, payload["notebook"]), ("submit", origin))
                self.assertEqual(payload["message"].count("Quick request (wb-Q)"), int(mode == "quick"))
                self.assertEqual(json.loads(payload["excerpt"])["instruction"], "Plot y.")
                self.assertIn(self.cell["source"], payload["excerpt"])

    def test_direct_and_legacy_requests_keep_a_short_answer_preference_outside_the_query(self):
        from wb_jupyter.cell_response import compose_cell
        from wb_jupyter.editing import compose
        for mode in ("quick", "deep"):
            for cell_type in ("markdown", "code"):
                instruction = "Explain why. Do not change the estimate."
                body = dict(kind="generate", connection=self.target["thread"], mode=mode,
                            instruction=instruction, cell=dict(self.cell, cell_type=cell_type))
                for fn in (compose, compose_cell):
                    typed = dict(body, response_format="auto", placement="below")
                    message, parts, _ = (fn(self.target["operation"], typed, LEGACY) if fn == compose_cell
                                         else fn(self.target["operation"], body))
                    self.assertEqual(message.count("Quick request (wb-Q)"), int(mode == "quick"))
                    self.assertEqual(json.loads(parts[0])["instruction"], instruction)
                    self.assertEqual(json.loads(parts[0])["source"], self.cell["source"])
                    if mode == "quick":
                        for need in ("promptly", "short", "only what", "requested response format"):
                            self.assertIn(need, message)

    def test_result_is_typed_and_requires_live_study_attachment(self):
        self.assertEqual(self.result(), {"state": "ACCEPTED"})
        self.reply = {"state": "completed", "messages": [{"text": json.dumps(self.answer())}]}
        result = self.result()
        self.assertEqual(result["value"]["kind"], "generate")
        self.assertEqual(result["value"]["result_kind"], "code")
        self.assertEqual(result["value"]["source"], "ax.plot(y)")
        self.assertTrue(result["connectable"])
        self.assertEqual(self.calls[-1], ("attach", {k: v for k, v in self.target.items() if k != "operation"}))

    def test_retired_result_is_read_only_and_rechecks_original_access(self):
        self.reply = {"state": "completed", "messages": [{"text": json.dumps(self.answer())}]}
        revoked = False

        def disconnected(action, data):
            if action == "attach":
                self.calls.append((action, data))
                raise WorkbenchError("managed_unavailable", "Study retired.")
            if revoked and self.calls:
                raise WorkbenchError("request_not_authorized", "Result access revoked.")
            return self.broker(action, data)

        self.studies = LocalStudies("researcher", disconnected)
        self.assertFalse(self.result()["connectable"])
        self.assertEqual([action for action, _ in self.calls], ["result", "attach", "result"])
        self.calls.clear()
        revoked = True
        with self.assertRaisesRegex(InterfaceError, "request_not_authorized"):
            self.result()

    def test_mismatched_operation_proof_is_not_applied(self):
        self.reply = {"state":"completed", "messages":[{"text":json.dumps(self.answer())}],
                      "input_evidence":{"state":"native_input_verified", "operation":"another-request"}}
        with self.assertRaisesRegex(InterfaceError, "different request"):
            self.result()
        self.assertEqual([action for action, _ in self.calls], ["result"])

    def test_expanded_result_requires_native_input_verification(self):
        self.reply = {"state": "completed", "messages": [{"text": json.dumps(self.answer())}]}
        self.studies = LocalStudies("researcher", self.broker, cell_capacity=replace(LEGACY, fragment_bytes=32768))
        with self.assertRaisesRegex(InterfaceError, "did not verify"):
            self.result()
        self.assertEqual([action for action, _ in self.calls], ["result"])

    def test_managed_comment_parsing_uses_negotiated_cell_size_without_sending(self):
        cell = dict(cell_type="code", language="python", source="# request: Check units\n" + " " * 20000)
        with self.assertRaises(InterfaceError):
            self.studies.run("researcher", "cell-instructions", {"cell": cell})
        expanded = LocalStudies("researcher", self.broker, cell_capacity=replace(LEGACY, fragment_bytes=32768))
        with self.assertRaises(InterfaceError):
            expanded.run("another-user", "cell-instructions", {"cell": cell})
        parsed = expanded.run("researcher", "cell-instructions", {"cell": cell})
        self.assertEqual(parsed["blocks"][0]["instruction"], "Check units")
        self.assertEqual(self.calls, [])

    def test_wrong_principal_source_digest_and_wrong_answer_never_apply(self):
        with self.assertRaises(InterfaceError):
            self.submit("quick", "another-user")
        self.cell["source"] = "# changed without updating the request"
        with self.assertRaises(InterfaceError):
            self.submit("quick")
        self.assertEqual(self.calls, [])
        wrong = {**self.answer(), "cell_id": "other-cell"}
        self.reply = {"state": "completed", "messages": [{"text": json.dumps(wrong)}]}
        with self.assertRaisesRegex(InterfaceError, "belongs to another action"):
            self.result()
        self.assertEqual([action for action, _ in self.calls], ["result"])

    def test_reviewed_error_is_sent_once_with_the_source(self):
        error = {
            "schema": ERROR_SCHEMA, "cell_id": self.cell["cell_id"], "origin": "saved_error",
            "provenance": "unknown", "ename": "ZeroDivisionError", "evalue": "division by zero",
            "traceback": ["only the selected line"],
        }
        diagnostic = json.dumps(error)
        self.studies.run("researcher", "cell-submit", {
            **self.target, "kind": "edit", "cell": self.cell, "instruction": "Fix the reviewed error.",
            "response_format": "code", "placement": "below",
            "diagnostic": {"text": diagnostic, "sha256": digest(diagnostic), "consent": "this-request"},
        })
        action, submitted = self.calls.pop()
        self.assertEqual(action, "submit")
        source, selected_diagnostic = map(json.loads, submitted["excerpt"].split("\n\n"))
        self.assertEqual(source["source"], self.cell["source"])
        self.assertEqual(selected_diagnostic, error)

    def test_read_only_explanation_cannot_be_a_cell_replacement(self):
        with self.assertRaises(InterfaceError):
            self.studies.run("researcher", "cell-submit", {
                **self.target, "kind": "explain", "cell": self.cell, "instruction": "Explain it.",
                "response_format": "commentary", "placement": "replace",
            })
        self.assertEqual(self.calls, [])

    def test_oversized_combined_excerpt_is_refused_before_dispatch(self):
        self.cell["source"] = "é" * 8000
        self.cell["base_sha256"] = digest(self.cell["source"])
        with self.assertRaisesRegex(InterfaceError, "16 KiB"):
            self.studies.run("researcher", "cell-submit", {
                **self.target, "kind": "edit", "cell": self.cell, "instruction": "Clarify the numerical assumptions.",
                "share": {"text": "a" * 2048, "sha256": digest("a" * 2048), "consent": "this-request"},
            })
        self.assertEqual(self.calls, [])

    def test_opted_in_whole_notebook_preserves_order_target_and_exact_sources(self):
        capacity = replace(LEGACY, fragment_count=128, logical_request_bytes=128 * 1024)
        studies = LocalStudies('researcher', self.broker, cell_capacity=capacity)
        target_order = 17
        rows = []
        for order in range(40):
            if order != target_order:
                text = f"# Unsaved reference {order}\n" + 'α' * 1100
                rows.append(dict(cell_id=f'ref-{order}', cell_type='code', order=order,
                                 source=text, sha256=digest(text)))
        request = dict(self.target, kind='explain', cell=self.cell, instruction='Read the definition at the end.',
                       response_format='commentary', placement='card',
                       scope=dict(kind='entire', target_order=target_order, cells=rows, consent='this-request'))
        with self.assertRaisesRegex(InterfaceError, 'admits 8'):
            self.studies.run('researcher', 'cell-submit', request)
        self.assertEqual(self.calls, [])

        studies.run('researcher', 'cell-submit', request)
        action, submitted = self.calls.pop()
        self.assertEqual(action, 'submit')
        self.assertNotIn('excerpt', submitted)
        self.assertGreater(len(submitted['cell_context'].encode()), 80 * 1024)
        anchor, *references = map(json.loads, submitted['cell_context'].split('\n\n'))
        self.assertEqual(anchor['cell_id'], self.cell['cell_id'])
        self.assertEqual(anchor['placement'], 'card')
        self.assertEqual(anchor['scope'], dict(kind='entire', target_order=target_order, reference_count=len(rows)))
        self.assertEqual(references, [dict(row, role='reference') for row in rows])
        with self.assertRaisesRegex(InterfaceError, 'Review the cell source selection'):
            studies.run('researcher', 'submit', submitted)
        with self.assertRaisesRegex(InterfaceError, 'Review this Notebook source scope'):
            studies.run('researcher', 'cell-submit', dict(request, scope=dict(request['scope'], consent='preview')))
        with self.assertRaisesRegex(InterfaceError, '131,072-byte limit'):
            wide_rows = [dict(row, source='α' * 3000, sha256=digest('α' * 3000)) for row in rows]
            studies.run('researcher', 'cell-submit', dict(request, scope=dict(request['scope'], cells=wide_rows)))
        self.assertEqual(self.calls, [])

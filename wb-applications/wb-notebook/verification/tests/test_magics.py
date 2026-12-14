"""Real IPython dispatch, synthetic Client wire; no Kernel/server/native/SSH.

"""
import base64
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from IPython.core.error import UsageError
from IPython.core.interactiveshell import InteractiveShell
from IPython.core.profiledir import ProfileDir
from traitlets.config import Config
from wb_client import Client
from wb_jupyter import configure, load_ipython_extension, unload_ipython_extension

THREAD = "00000000-0000-4000-8000-000000000001"
TREE = "00000000-0000-4000-8000-000000000002"
TURN = "00000000-0000-4000-8000-000000000003"
USER = "00000000-0000-4000-8000-000000000004"


class Peer:
    def __init__(self):
        self.calls = []
        self.count = 0
        self.closed = False
        self.source = "def square(x):\n    return x * x\n"
        self.state = "completed"
        self.flags = []
        self.response_native_changes = {}
        self.result_messages = None

    def native(self, number, terminal=True):
        return {"profile": "selected", "thread_id": THREAD, "session_id": TREE,
                "queued_submission_id": "queue-" + str(number), "client_user_message_id": USER,
                "turn_id": TURN if terminal else None, "correlation_item_id": "user-item" if terminal else None}

    def snapshot(self, handle):
        return {"request_handle": handle, "native": {**self.native(int(handle, 16)), **self.response_native_changes},
                "state": self.state, "source": "native_snapshot", "thread_status": "idle",
                "active_flags": self.flags, "progress": None, "event_replay_supported": False}

    def descriptor(self):
        raw = self.source.encode()
        return {"id": "source", "thread_id": self.response_native_changes.get("thread_id", THREAD),
                "turn_id": self.response_native_changes.get("turn_id", TURN), "native_item_id": "answer",
                "media_type": "text/x-python", "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

    def exchange(self, raw):
        call = json.loads(raw)
        self.calls.append(call)
        op, args = call["operation"], call["arguments"]
        if op == "profile.list":
            result = {"profiles": [{"profile": "selected"}, {"profile": "other"}]}
        elif op == "profile.inspect":
            result = {"profile": args["profile"], "registered": True}
        elif op in {"session.list", "session.attach", "session.resume"}:
            row = {"profile": "selected", "thread_id": THREAD, "session_id": TREE,
                   "native_resume_requested": op == "session.resume"}
            result = {"sessions": [row]} if op == "session.list" else row
        elif op == "request.submit":
            self.count += 1
            digest = hashlib.sha256(json.dumps({"schema": "wb.python.v1", **args["request"]},
                ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
            result = {"request_handle": format(self.count, "064x"), "acceptance": "native_acknowledged",
                      "native": self.native(self.count, False), "request_sha256": digest}
        elif op in {"request.status", "request.events", "request.result"}:
            result = self.snapshot(args["request_handle"])
            if op == "request.events":
                result = {"request_handle": args["request_handle"], "events": [{"kind": "snapshot", **result}],
                          "event_replay_supported": False}
            elif op == "request.result":
                proposal = {"schema": "wb.generated-result.v1", "explanation": "<script>inert</script>",
                            "code": [{"id": "square", "language": "python", "source": self.source}],
                            "dependencies": [], "validation": {"status": "reported_pass", "evidence": ["Agent claim"]}}
                messages = self.result_messages if self.result_messages is not None else [
                    {"item_id": "answer", "phase": "final_answer", "text": json.dumps(proposal)}]
                result.update(messages=messages,
                              artifacts=[self.descriptor()], error=None, code_execution="inert_text_only")
        elif op == "request.artifact":
            result = {"request_handle": args["request_handle"], "artifact": self.descriptor(), "encoding": "base64",
                      "data": base64.b64encode(self.source.encode()).decode()}
        else:
            raise AssertionError("Unexpected wire operation: " + op)
        return json.dumps({"schema": "wb.python.remote.v1", "id": call["id"], "result": result}).encode()

    def close(self):
        self.closed = True


class MagicBoundaries(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="wb-magics-")
        self.root = Path(self.tmp.name)
        profile = ProfileDir.create_profile_dir(str(self.root / "profile"))
        self.shell = InteractiveShell(profile_dir=profile, config=Config({"HistoryManager": {"enabled": False, "hist_file": ":memory:"}}))
        self.output = patch("wb_jupyter.magics.display")
        self.display = self.output.start()
        self.peer = Peer()
        self.client = Client(self.peer)
        load_ipython_extension(self.shell)
        self.controller = configure(self.client, shell=self.shell)

    def tearDown(self):
        unload_ipython_extension(self.shell)
        self.client.close()
        self.output.stop()
        self.shell.history_manager.end_session()
        self.tmp.cleanup()

    def line(self, command):
        return self.shell.run_line_magic("wb", command)

    def attach(self):
        self.line("profile use selected")
        self.line("session attach " + THREAD + " --resume")

    def ask(self):
        self.attach()
        return self.shell.run_cell_magic("wb", "ask --async", "Explicit synthetic request")

    def test_loading_configuration_help_doctor_never_connect_or_create(self):
        self.assertEqual(self.peer.calls, [])
        self.assertIn("%%wb ask", self.line("help"))
        doctor = self.line("doctor")
        self.assertFalse(doctor["variable_expansion"])
        self.assertFalse(doctor["connection_test_performed"])
        self.assertEqual(self.peer.calls, [])
        self.assertFalse(doctor["insertion"]["supported"])
        self.line("profile list")
        self.assertEqual(self.peer.calls[-1]["operation"], "profile.list")
        with self.assertRaises(UsageError):
            self.line("profile use absent")
        self.assertEqual(self.peer.count, 0)

    def test_official_no_var_expand_preserves_line_header_and_cell_body(self):
        self.attach()
        self.shell.user_ns["private_secret"] = "KERNEL-PRIVATE-NEVER-TRANSMIT"
        self.line("ask --async --context '$private_secret {private_secret}' 'literal $private_secret {private_secret}'")
        self.shell.run_cell_magic("wb", "ask --async --context '$private_secret {private_secret}'",
                                  "  literal body $private_secret {private_secret}\n")
        sent = [call["arguments"]["request"] for call in self.peer.calls if call["operation"] == "request.submit"]
        self.assertEqual(sent[0]["message"], "literal $private_secret {private_secret}")
        self.assertEqual(sent[1]["message"], "  literal body $private_secret {private_secret}\n")
        self.assertEqual(sent[0]["context"], ["$private_secret {private_secret}"])
        self.assertNotIn("KERNEL-PRIVATE-NEVER-TRANSMIT", json.dumps(self.peer.calls))

    def test_commissioned_kernel_directs_line_and_cell_ask_to_authenticated_panel(self):
        with patch.dict("os.environ", {"WB_RULE_NOTEBOOK_PATH": "pairs.ipynb"}):
            with self.assertRaisesRegex(UsageError, "managed Notebook panel"):
                self.line("ask --async compare")
            with self.assertRaisesRegex(UsageError, "managed Notebook panel"):
                self.shell.run_cell_magic("wb", "ask --async", "compare")
        self.assertFalse(self.peer.calls)

    def test_async_returns_ack_only_other_calculation_and_same_thread_followup(self):
        first = self.ask()
        self.assertEqual(first["execution_state"], "not_polled")
        self.assertEqual(self.peer.calls[-1]["operation"], "request.submit")
        self.assertNotIn("request.start", [call["operation"] for call in self.peer.calls])
        self.shell.run_cell("synthetic_unrelated_value = 6 * 7", store_history=False)
        self.assertEqual(self.shell.user_ns["synthetic_unrelated_value"], 42)
        second = self.shell.run_cell_magic("wb", "ask --async --resume", "Explicit followup")
        self.assertNotEqual(first["request_handle"], second["request_handle"])
        self.assertEqual(first["native"]["thread_id"], second["native"]["thread_id"])
        self.assertTrue(self.peer.calls[-1]["arguments"]["resume"])

    def test_explicit_plot_style_uses_owner_api_in_context(self):
        self.attach()
        for message, expected in (("wb-plot-style적용해주세요", "wb_plot_styles"), ("Explain WB_STYLE.", "wb_style")):
            self.shell.run_cell_magic("wb", "ask --async --context selected", message)
            request = self.peer.calls[-1]["arguments"]["request"]
            self.assertEqual(request["message"], message)
            selected, reference = request["context"]
            self.assertEqual(selected, "selected")
            self.assertIn(f"from {expected} import ", reference)
            self.assertIn("0.2.1" if expected == "wb_plot_styles" else "0.2.0", reference)
            self.assertNotIn("wb_plot_styles.notebook", reference)
        self.line("ask --async wb-plot-styles-extra")
        self.assertEqual(self.peer.calls[-1]["arguments"]["request"]["context"], [])
        for message in ("Do not apply wb-plot-style", "No templates for this wb-style example"):
            self.shell.run_cell_magic("wb", "ask --async", message)
            self.assertEqual(self.peer.calls[-1]["arguments"]["request"]["context"], [])

    def test_status_events_result_artifact_and_new_reference_use_existing_client(self):
        accepted = self.ask()
        self.peer.flags = ["waitingOnApproval", "waitingOnUserInput"]
        self.assertEqual(self.line("status")["active_flags"], self.peer.flags)
        self.assertIsNone(self.line("request status")["progress"])
        self.assertFalse(self.line("request events")["event_replay_supported"])
        self.line("request result")
        artifact = self.line("request artifact " + accepted["request_handle"] + " source")
        self.assertEqual(base64.b64decode(artifact["data"]), self.peer.source.encode())
        other = configure(Client(self.peer), shell=self.shell)
        self.assertIsNone(other.last_handle)
        self.assertEqual(self.line("request status " + accepted["request_handle"])["request_handle"], accepted["request_handle"])

    def test_readable_request_output_preserves_data_without_a_second_display(self):
        self.attach()
        self.display.reset_mock()
        submitted = self.shell.run_cell("%%wb ask --async\nExplain a central difference.")
        self.assertTrue(submitted.success)
        ack = submitted.result
        self.assertEqual(dict(ack)["acceptance"], "native_acknowledged")
        self.assertEqual(self.shell.display_formatter.format(ack), ({}, {}))
        self.display.assert_called_once_with(
            {"text/plain": "Request accepted by selected.\nRequest handle: " + ack["request_handle"]}, raw=True)

        self.peer.flags = ["waitingOnApproval", "waitingOnUserInput"]
        self.assertEqual(self.line("status")["active_flags"], self.peer.flags)
        status = self.display.call_args.args[0]["text/plain"]
        self.assertIn("Waiting for approval\nWaiting for user input", status)
        self.assertNotIn("active_flags", status)

        answer = "중심차분 공식\n\n<script>literal text</script>"
        self.peer.result_messages = [
            {"item_id": "progress", "phase": "commentary", "text": "Checking the expansion."},
            {"item_id": "answer", "phase": "final_answer", "text": answer},
        ]
        result = self.line("request result")
        self.assertEqual(result["messages"], self.peer.result_messages)
        self.assertEqual(self.shell.display_formatter.format(result), ({}, {}))
        self.assertEqual(self.display.call_args.args[0], {"text/plain": answer + "\n\nArtifacts: source"})

    def test_adversarial_agent_text_only_uses_plain_mime_and_never_executes(self):
        self.ask()
        sentinel = self.root / "never-run"
        self.peer.source = "open(" + repr(str(sentinel)) + ", 'w').write('bad')\n# <script>alert(1)</script>"
        code = self.line("request code")
        self.assertFalse(code["code_executed"])
        self.assertFalse(code["insertion_requested"])
        self.assertFalse(sentinel.exists())
        self.line("request generated")
        for call in self.display.call_args_list:
            self.assertEqual(set(call.args[0]), {"text/plain"})
            self.assertEqual(call.kwargs, {"raw": True})

    def test_explicit_pinned_insertion_requests_payload_only_and_falls_back(self):
        self.ask()
        with patch.object(self.shell, "set_next_input") as insert:
            self.assertFalse(self.line("request code --insert")["insertion_requested"])
            insert.assert_not_called()
            configure(self.client, frontend="jupyterlab-4.4.9", shell=self.shell)
            handle = format(1, "064x")
            with patch("wb_jupyter.magics._zmq_shell", return_value=True), patch("wb_jupyter.magics._version", return_value="6.30.1"):
                self.assertFalse(self.line("request code " + handle)["insertion_requested"])
                result = self.line("request code " + handle + " --insert --item-id answer --code-id square")
                self.assertTrue(result["insertion_requested"])
                self.assertFalse(result["insertion_capability"]["browser_insertion_observed"])
                self.assertFalse(result["code_executed"])
                insert.assert_called_once_with(self.peer.source, replace=False)
            self.assertFalse(self.line("request code " + handle + " --insert")["insertion_requested"])

    def test_missing_selection_unknown_flags_and_unsupported_operations_never_send(self):
        for command in ("ask text", "ask --async text", "session attach " + THREAD,
                        "request code", "ask --async --files /private/x text", "'unmatched"):
            with self.subTest(command=command), self.assertRaises(UsageError):
                self.line(command)
        for command in ("cancel", "approval", "input", "session create", "request cancel fake"):
            self.assertFalse(self.line(command)["supported"])
        self.assertEqual(self.peer.calls, [])
        with self.assertRaises(UsageError):
            self.shell.run_cell_magic("wb", "status", "ignored private body")
        with self.assertRaises(UsageError):
            configure(self.client, frontend="unknown", shell=self.shell)

    def test_optional_catalog_and_unload_reconfigure_preserve_caller_client(self):
        class Catalog:
            def list(self): return ({"id": "synthetic", "python_import": "never_import"},)
            def get(self, identity): return {"id": identity}
        self.assertFalse(self.line("template list")["supported"])
        configure(self.client, catalog=Catalog(), shell=self.shell)
        self.assertEqual(self.line("template list")[0]["id"], "synthetic")
        self.assertEqual(self.line("template show synthetic")["id"], "synthetic")
        other = Client(Peer())
        configure(other, shell=self.shell)
        self.assertFalse(self.peer.closed)
        unload_ipython_extension(self.shell)
        self.assertIsNone(self.shell.find_line_magic("wb"))
        self.assertFalse(self.peer.closed)
        self.assertFalse(other._transport.closed)
        other.close()

    def test_uncertain_post_ack_error_retains_known_handle_without_replay(self):
        self.attach()
        original = self.peer.exchange
        handle = format(1, "064x")
        def uncertain(raw):
            packet = json.loads(raw)
            if packet["operation"] != "request.submit":
                return original(raw)
            self.peer.calls.append(packet)
            return json.dumps({"schema": "wb.python.remote.v1", "id": packet["id"], "error": {
                "code": "post_ack_output_failure", "message": "Inspect retained accepted IDs; do not replay.",
                "acceptance_unknown": False, "native_acknowledged": True, "request_handle": handle,
                "known_native_reference": {"thread_id": THREAD, "queue_id": "queue-1", "client_message_id": USER,
                                           "request_sha256": hashlib.sha256(
                                               b'{"context":[],"message":"explicit","schema":"wb.python.v1"}'
                                           ).hexdigest()}}}).encode()
        with patch.object(self.peer, "exchange", side_effect=uncertain), self.assertRaises(UsageError):
            self.line("ask --async explicit")
        self.assertEqual(self.controller.last_handle, handle)
        self.assertEqual(sum(call["operation"] == "request.submit" for call in self.peer.calls), 1)
        self.assertFalse(any(call["operation"] == "request.status" for call in self.peer.calls))
        self.peer.response_native_changes = {"queued_submission_id": "foreign-queue"}
        with self.assertRaises(UsageError):
            self.line("status")
        self.assertEqual(sum(call["operation"] == "request.submit" for call in self.peer.calls), 1)

    def test_ack_reference_constrains_same_handle_status_and_generated(self):
        self.ask()
        self.peer.response_native_changes = {"thread_id": "00000000-0000-4000-8000-000000000005"}
        for command in ("status", "request generated"):
            with self.subTest(command=command), self.assertRaises(UsageError):
                self.line(command)
        self.assertEqual(sum(call["operation"] == "request.submit" for call in self.peer.calls), 1)

    def test_older_ack_handle_keeps_identity_after_newer_ack(self):
        first = self.ask()
        self.line("ask --async explicit followup")
        self.peer.response_native_changes = {"queued_submission_id": "foreign-queue"}
        with self.assertRaises(UsageError):
            self.line("request status " + first["request_handle"])

    def test_learned_turn_survives_status_to_code_and_refuses_before_insert(self):
        configure(self.client, frontend="jupyterlab-4.4.9", shell=self.shell)
        self.ask()
        self.assertEqual(self.line("status")["native"]["turn_id"], TURN)
        self.peer.response_native_changes = {"turn_id": "00000000-0000-4000-8000-000000000005"}
        with patch("wb_jupyter.magics._zmq_shell", return_value=True), \
                patch("wb_jupyter.magics._version", return_value="6.30.1"), \
                patch.object(self.shell, "set_next_input") as insert:
            with self.assertRaises(UsageError):
                self.line("request code --insert")
            insert.assert_not_called()

    def test_first_reconnected_handle_learns_constraints_for_later_commands(self):
        handle = format(1, "064x")
        self.line("request status " + handle)
        self.peer.response_native_changes = {"turn_id": "00000000-0000-4000-8000-000000000005"}
        with self.assertRaises(UsageError):
            self.line("request generated " + handle)

    def test_reference_cleanup_on_explicit_reconfigure_and_unload_keeps_clients_open(self):
        ack = self.ask()
        previous_calls = len(self.peer.calls)
        replacement_peer = Peer()
        replacement_peer.response_native_changes = {"thread_id": "00000000-0000-4000-8000-000000000005"}
        replacement = Client(replacement_peer)
        configure(replacement, shell=self.shell)
        # A new explicitly configured context starts without the old references.
        self.line("request status " + ack["request_handle"])
        self.assertEqual(len(self.peer.calls), previous_calls)
        self.assertFalse(self.peer.closed)
        unload_ipython_extension(self.shell)
        with self.assertRaises(UsageError):
            self.controller._request(ack["request_handle"])
        self.assertFalse(replacement_peer.closed)
        replacement.close()

    def test_existing_foreign_cell_magic_is_not_replaced_by_extension_loading(self):
        unload_ipython_extension(self.shell)
        def foreign(line, cell):
            return "foreign-owner"
        self.shell.register_magic_function(foreign, magic_kind="cell", magic_name="wb")
        with self.assertRaises(UsageError):
            load_ipython_extension(self.shell)
        self.assertIs(self.shell.find_cell_magic("wb"), foreign)
        self.assertIsNone(self.shell.find_line_magic("wb"))
        self.assertFalse(self.peer.closed)
        self.shell.magics_manager.magics["cell"].pop("wb")


if __name__ == "__main__":
    unittest.main()

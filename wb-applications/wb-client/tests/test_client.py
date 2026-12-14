"""Independent synthetic wire peer; no wb/Sandbox imports or SSH connections."""
import base64
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from wb_client import Client, ClientError, RemoteError, TransportError
from wb_client.contract import MAX_RESPONSE, SCHEMA, request_sha256, selected_request

THREAD = "00000000-0000-4000-8000-000000000001"
TREE = "00000000-0000-4000-8000-000000000002"
TURN = "00000000-0000-4000-8000-000000000003"
CLIENT = "00000000-0000-4000-8000-000000000004"
FOREIGN = "00000000-0000-4000-8000-000000000005"
HANDLE = "a" * 64


class Peer:
    def __init__(self):
        self.calls = []
        self.state = "completed"
        self.text = "print('inert')"
        self.artifact = b"print('inert artifact')\n"
        self.failure = None
        self.gaps = 0

    def native(self, terminal=False):
        return {"profile": "selected", "thread_id": THREAD, "session_id": TREE,
                "queued_submission_id": "native-queue-1", "client_user_message_id": CLIENT,
                "turn_id": TURN if terminal else None, "correlation_item_id": "user-1" if terminal else None}

    def descriptor(self):
        return {"id": "answer", "thread_id": THREAD, "turn_id": TURN, "native_item_id": "message-1",
                "media_type": "text/x-python", "bytes": len(self.artifact), "sha256": hashlib.sha256(self.artifact).hexdigest()}

    def snapshot(self):
        gap = self.gaps > 0
        if gap:
            self.gaps -= 1
        return {"request_handle": HANDLE, "native": self.native(not gap), "state": "unresolved" if gap else self.state,
                "source": "native_snapshot", "thread_status": "notLoaded", "active_flags": [],
                "progress": None, "event_replay_supported": False}

    def result(self, operation, args):
        if operation == "profile.list":
            return {"profiles": [{"profile": "selected"}]}
        if operation == "profile.inspect":
            result = {"profile": args["profile"], "registered": True}
            if "thread_id" in args:
                result.update(thread_id=THREAD, recovery_state="READY", record_state="PARKED", handoff_sha256="b" * 64)
            return result
        if operation in ("session.list", "session.attach", "session.resume"):
            session = {"profile": "selected", "thread_id": THREAD, "session_id": TREE,
                       "native_resume_requested": operation == "session.resume"}
            return {"sessions": [session]} if operation == "session.list" else session
        if operation == "request.submit":
            canonical = {"schema": "wb.python.v1", **args["request"]}
            digest = hashlib.sha256(json.dumps(canonical, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
            return {"request_handle": HANDLE, "native": self.native(), "request_sha256": digest,
                    "acceptance": "native_acknowledged"}
        if operation == "request.start":
            return {"request_handle": HANDLE, "native": self.native(True)}
        if operation == "request.status":
            return self.snapshot()
        if operation == "request.events":
            return {"request_handle": HANDLE, "events": [{"kind": "snapshot", **self.snapshot()},
                    {"kind": "native_notification", "method": "turn/completed", "thread_id": THREAD, "turn_id": TURN}],
                    "event_replay_supported": False}
        if operation == "request.result":
            return {**self.snapshot(), "messages": [{"item_id": "message-1", "text": self.text, "phase": "final_answer"}],
                    "code_execution": "inert_text_only", "artifacts": [self.descriptor()], "error": None}
        if operation == "request.artifact":
            return {"request_handle": HANDLE, "artifact": self.descriptor(), "encoding": "base64",
                    "data": base64.b64encode(self.artifact).decode()}
        raise AssertionError("Unrecognized synthetic operation")

    def exchange(self, raw):
        request = json.loads(raw)
        self.calls.append(request)
        if self.failure:
            return self.failure(request)
        return json.dumps({"schema": SCHEMA, "id": request["id"], "result": self.result(request["operation"], request["arguments"])}).encode()

    def close(self):
        pass


class PublicClient(unittest.TestCase):
    def setUp(self):
        self.peer = Peer()
        self.client = Client(self.peer)

    def error(self, code, operation):
        with self.assertRaises(ClientError) as caught:
            operation()
        self.assertEqual(caught.exception.code, code)
        return caught.exception

    def session(self):
        return self.client.attach("selected", THREAD)

    def submit(self):
        return self.session().submit("Return an inert synthetic function.", context=["Shape=(2,3)"], resume=True)

    def test_meaningful_profile_session_and_explicit_resume_methods(self):
        self.assertIs(self.client.connect(), self.client)
        profile = self.client.profiles()[0]
        self.assertEqual(profile.name, "selected")
        self.assertEqual(profile.inspect(thread_id=THREAD)["record_state"], "PARKED")
        session = profile.attach(THREAD)
        self.assertEqual((session.thread_id, session.session_id), (THREAD, TREE))
        self.assertEqual(self.client.sessions()[0].thread_id, THREAD)
        self.assertEqual(session.resume().thread_id, THREAD)
        self.assertEqual(self.peer.calls[-1]["operation"], "session.resume")
        before = len(self.peer.calls)
        self.error("unsupported_operation", lambda: self.client.create_session("selected"))
        self.assertEqual(len(self.peer.calls), before)

    def test_submit_is_explicit_bounded_content_and_no_ambient_inspection(self):
        session = self.session()
        with patch.object(Path, "read_bytes", side_effect=AssertionError("ambient file read")):
            request = session.submit("Explicit message", context=["Explicit synthetic schema"], resume=True)
        sent = self.peer.calls[-1]
        self.assertEqual(sent["operation"], "request.submit")
        self.assertEqual(sent["arguments"], {"profile": "selected", "thread_id": THREAD,
                         "request": {"message": "Explicit message", "context": ["Explicit synthetic schema"]}, "resume": True})
        self.assertEqual(request.handle, HANDLE)
        self.assertEqual(request.native["queued_submission_id"], "native-queue-1")
        self.assertNotEqual(request.handle, request.native["queued_submission_id"])
        self.assertNotIn("request.start", [call["operation"] for call in self.peer.calls])

    def test_unknown_context_objects_ids_and_limits_refuse_before_transport(self):
        session = self.session()
        before = len(self.peer.calls)
        for bad in (object(), {"files": "private"}, [object()], ["x"] * 9):
            with self.assertRaises(ClientError):
                session.submit("x", context=bad)
        self.error("invalid_text", lambda: session.submit("x" * 32769))
        self.error("invalid_identifier", lambda: self.client.attach("selected", "selected"))
        self.error("invalid_identifier", lambda: self.client.request(THREAD))
        with self.assertRaises(TypeError):
            session.submit("x", files=["private"])
        self.assertEqual(len(self.peer.calls), before)

    def test_new_client_handle_reconnect_status_events_result_and_inert_artifact(self):
        accepted = self.submit()
        new_client = Client(self.peer)
        request = new_client.request(accepted.handle)
        self.assertIsNone(request.native)
        self.assertEqual(request.status()["native"]["turn_id"], TURN)
        self.assertEqual(request.events()["events"][0]["request_handle"], HANDLE)
        with tempfile.TemporaryDirectory(prefix="wb-host-inert-") as chosen:
            sentinel = Path(chosen) / "never-run"
            self.peer.text = "open(" + repr(str(sentinel)) + ",'w').write('bad')"
            result = request.result()
            artifact = request.artifact("answer")
            self.assertEqual(result["code_execution"], "inert_text_only")
            self.assertEqual(artifact.data, self.peer.artifact)
            self.assertFalse(sentinel.exists())
        self.assertEqual(sum(call["operation"] == "request.submit" for call in self.peer.calls), 1)

    def test_wait_visibility_gap_and_timeout_make_only_read_calls(self):
        request = self.submit()
        self.peer.gaps = 2
        before = len(self.peer.calls)
        self.assertEqual(request.wait(timeout=1, interval=0.01)["state"], "completed")
        self.assertTrue(all(call["operation"] in {"request.status", "request.result"} for call in self.peer.calls[before:]))
        self.peer.gaps = 10
        error = self.error("wait_timeout", lambda: self.client.request(HANDLE).wait(timeout=0))
        self.assertEqual(error.request_handle, HANDLE)
        self.assertEqual(sum(call["operation"] == "request.submit" for call in self.peer.calls), 1)

    def test_correlated_remote_errors_keep_admission_semantics_and_known_ids(self):
        def denied(call):
            return json.dumps({"schema": SCHEMA, "id": call["id"], "error": {
                "code": "operation_not_authorized", "message": "Not admitted.", "acceptance_unknown": False}}).encode()
        self.peer.failure = denied
        with self.assertRaises(RemoteError) as caught:
            self.client.attach("selected", THREAD, resume=True)
        self.assertFalse(caught.exception.acceptance_unknown)
        self.assertEqual(len(self.peer.calls), 1)

    def test_lost_invalid_or_foreign_write_ack_is_uncertain_without_replay(self):
        session = self.session()
        responses = [lambda call: b"not json", lambda call: json.dumps({"schema": "other", "id": call["id"], "result": {}}).encode(),
                     lambda call: json.dumps({"schema": SCHEMA, "id": "wrong", "result": {}}).encode()]
        for failure in responses:
            self.peer.failure = failure
            before = len(self.peer.calls)
            with self.assertRaises(ClientError) as caught:
                session.submit("x")
            self.assertTrue(caught.exception.acceptance_unknown)
            self.assertEqual(len(self.peer.calls), before + 1)
            self.assertEqual(caught.exception.known_reference["thread_id"], THREAD)

    def test_selected_request_hash_matches_public_requestspec_and_rejects_wrong_ack(self):
        canonical = '{"context":["shape=(2,3)"],"message":"가 α","schema":"wb.python.v1"}'.encode("utf-8")
        self.assertEqual(request_sha256(selected_request("가 α", ["shape=(2,3)"])), hashlib.sha256(canonical).hexdigest())
        session = self.session()
        def wrong_hash(call):
            result = self.peer.result(call["operation"], call["arguments"])
            result["request_sha256"] = "0" * 64
            return json.dumps({"schema": SCHEMA, "id": call["id"], "result": result}).encode()
        self.peer.failure = wrong_hash
        before = len(self.peer.calls)
        error = self.error("protocol_error", lambda: session.submit("Explicit selected text"))
        self.assertTrue(error.acceptance_unknown)
        self.assertEqual(error.request_handle, HANDLE)
        self.assertEqual(error.known_reference["queued_submission_id"], "native-queue-1")
        self.assertEqual(len(self.peer.calls), before + 1)

    def test_transport_failure_preserves_complete_ack_and_never_parses_foreign_partial(self):
        session = self.session()
        def acknowledged(call):
            response = json.dumps({"schema": SCHEMA, "id": call["id"], "result": self.peer.result(call["operation"], call["arguments"])}).encode()
            raise TransportError("transport_timeout", "Synthetic transport fault", partial_stdout=response)
        self.peer.failure = acknowledged
        error = self.error("transport_timeout", lambda: session.submit("x"))
        self.assertTrue(error.native_acknowledged)
        self.assertFalse(error.acceptance_unknown)
        self.assertEqual(error.request_handle, HANDLE)
        self.assertEqual(error.known_reference["queued_submission_id"], "native-queue-1")
        def wrong(call):
            raise TransportError("transport_failure", "Synthetic secret stderr", partial_stdout=b'{"partial":')
        self.peer.failure = wrong
        before = len(self.peer.calls)
        error = self.error("transport_failure", lambda: session.submit("x"))
        self.assertTrue(error.acceptance_unknown)
        self.assertNotIn("secret stderr", json.dumps(error.as_dict()))
        self.assertEqual(len(self.peer.calls), before + 1)

    def test_protocol_scope_result_identity_and_artifact_hash_failures(self):
        accepted = self.submit()
        def foreign(call):
            value = self.peer.result(call["operation"], call["arguments"])
            value["native"]["thread_id"] = FOREIGN
            return json.dumps({"schema": SCHEMA, "id": call["id"], "result": value}).encode()
        self.peer.failure = foreign
        self.error("protocol_error", accepted.status)
        self.peer.failure = None
        original = self.peer.descriptor
        self.peer.descriptor = lambda: {**original(), "sha256": "0" * 64}
        self.error("artifact_integrity_error", lambda: accepted.artifact("answer"))
        before = len(self.peer.calls)
        self.error("invalid_identifier", lambda: accepted.artifact("../private"))
        self.assertEqual(len(self.peer.calls), before)

    def test_start_checks_every_known_native_identity_and_preserves_original(self):
        accepted = self.submit()
        original = accepted.native
        for key, wrong in (("session_id", FOREIGN), ("queued_submission_id", "foreign-queue"),
                           ("client_user_message_id", FOREIGN)):
            def changed(call, key=key, wrong=wrong):
                value = self.peer.result(call["operation"], call["arguments"])
                value["native"][key] = wrong
                return json.dumps({"schema": SCHEMA, "id": call["id"], "result": value}).encode()
            self.peer.failure = changed
            before = len(self.peer.calls)
            error = self.error("protocol_error", accepted.start)
            self.assertTrue(error.acceptance_unknown)
            self.assertEqual(error.request_handle, HANDLE)
            self.assertEqual(error.known_reference["queued_submission_id"], original["queued_submission_id"])
            self.assertEqual(error.known_reference["session_id"], original["session_id"])
            self.assertEqual(error.known_reference["client_user_message_id"], original["client_user_message_id"])
            self.assertEqual(accepted.native, original)
            self.assertEqual(len(self.peer.calls), before + 1)

    def test_flat_remote_error_aliases_cannot_replace_known_queue_client_or_turn(self):
        accepted = self.submit()
        accepted.status()  # The first uniquely correlated Turn/item is now known.
        original = accepted.native
        self.assertEqual(original["turn_id"], TURN)
        for key, wrong in (("queue_id", "foreign-queue"), ("client_message_id", FOREIGN), ("turn_id", FOREIGN)):
            def changed(call, key=key, wrong=wrong):
                return json.dumps({"schema": SCHEMA, "id": call["id"], "error": {
                    "code": "native_rejected", "message": "Synthetic correlated error.", "acceptance_unknown": False,
                    "known_native_reference": {"thread_id": THREAD, key: wrong}, "request_handle": HANDLE}}).encode()
            self.peer.failure = changed
            before = len(self.peer.calls)
            error = self.error("protocol_error", accepted.start)
            self.assertTrue(error.acceptance_unknown)
            self.assertEqual(error.known_reference["queue_id"], original["queued_submission_id"])
            self.assertEqual(error.known_reference["client_message_id"], original["client_user_message_id"])
            self.assertEqual(error.known_reference["turn_id"], TURN)
            self.assertEqual(accepted.native, original)
            self.assertEqual(len(self.peer.calls), before + 1)

    def test_new_reader_learns_derived_turn_and_rejects_later_rebinding(self):
        request = self.client.request(HANDLE)
        self.assertIsNone(request.native)
        request.events()
        original = request.native
        self.assertEqual(original["turn_id"], TURN)
        self.assertEqual(original["correlation_item_id"], "user-1")
        for key, wrong in (("turn_id", FOREIGN), ("correlation_item_id", "foreign-user-item")):
            def changed(call, key=key, wrong=wrong):
                value = self.peer.result(call["operation"], call["arguments"])
                value["native"][key] = wrong
                return json.dumps({"schema": SCHEMA, "id": call["id"], "result": value}).encode()
            self.peer.failure = changed
            error = self.error("protocol_error", request.status)
            self.assertFalse(error.acceptance_unknown)  # Read-only call.
            self.assertEqual(error.known_reference["turn_id"], TURN)
            self.assertEqual(request.native, original)

    def test_partial_ack_checks_identity_and_retains_first_valid_turn(self):
        accepted = self.submit()
        original = accepted.native
        def wrong(call):
            value = self.peer.result(call["operation"], call["arguments"])
            value["native"]["queued_submission_id"] = "foreign-queue"
            raw = json.dumps({"schema": SCHEMA, "id": call["id"], "result": value}).encode()
            raise TransportError("transport_failure", "Synthetic lost transport", partial_stdout=raw)
        self.peer.failure = wrong
        before = len(self.peer.calls)
        error = self.error("protocol_error", accepted.start)
        self.assertTrue(error.acceptance_unknown)
        self.assertEqual(error.known_reference["queue_id"], original["queued_submission_id"])
        self.assertEqual(accepted.native, original)
        self.assertEqual(len(self.peer.calls), before + 1)
        def valid(call):
            value = self.peer.result(call["operation"], call["arguments"])
            raw = json.dumps({"schema": SCHEMA, "id": call["id"], "result": value}).encode()
            raise TransportError("transport_failure", "Synthetic post-ack transport fault", partial_stdout=raw)
        self.peer.failure = valid
        error = self.error("transport_failure", accepted.start)
        self.assertFalse(error.acceptance_unknown)
        self.assertTrue(error.native_acknowledged)
        self.assertEqual(accepted.native["turn_id"], TURN)
        self.assertEqual(accepted.native["correlation_item_id"], "user-1")

    def test_known_session_resume_preserves_original_tree_on_conflict(self):
        session = self.session()
        def wrong(call):
            value = self.peer.result(call["operation"], call["arguments"])
            value["session_id"] = FOREIGN
            return json.dumps({"schema": SCHEMA, "id": call["id"], "result": value}).encode()
        self.peer.failure = wrong
        before = len(self.peer.calls)
        error = self.error("protocol_error", session.resume)
        self.assertTrue(error.acceptance_unknown)
        self.assertEqual(error.known_reference["session_id"], TREE)
        self.assertEqual(session.session_id, TREE)
        self.assertEqual(len(self.peer.calls), before + 1)

    def test_duplicate_utf16_oversize_responses_are_protocol_failures(self):
        request = self.client.request(HANDLE)
        for response in (b'{"schema":"wb.python.remote.v1","id":"a","id":"b"}', b" " * (MAX_RESPONSE + 1)):
            self.peer.failure = lambda _call, raw=response: raw
            self.error("protocol_error", request.status)
        self.peer.failure = lambda call: json.dumps({"schema": SCHEMA, "id": call["id"], "result": self.peer.snapshot()}).encode("utf-16")
        self.error("protocol_error", request.status)


if __name__ == "__main__":
    unittest.main()

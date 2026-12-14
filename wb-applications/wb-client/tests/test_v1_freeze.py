"""Independent wire responses for the v1 client freeze."""
import hashlib
import json
import subprocess
import unittest
from unittest.mock import patch

from wb_client import Client, ClientError, RemoteError, Request, SandboxSSHTransport, TransportError

SCHEMA = "wb.python.remote.v1"
THREAD = "00000000-0000-4000-8000-000000000001"
TREE = "00000000-0000-4000-8000-000000000002"
CLIENT_ID = "00000000-0000-4000-8000-000000000003"
TURN = "00000000-0000-4000-8000-000000000004"
HANDLE = "a" * 64
DIGEST = hashlib.sha256(b'{"context":[],"message":"check","schema":"wb.python.v1"}').hexdigest()


class Peer:
    def __init__(self):
        self.calls = []
        self.replies = []

    def exchange(self, request):
        data = json.loads(request)
        self.calls.append(data)
        reply, lost = self.replies.pop(0)
        packet = json.dumps({"schema": SCHEMA, "id": data["id"], **reply}).encode()
        if lost:
            raise TransportError("transport_failure", "fixture", partial_stdout=packet)
        return packet


def native(turn=None):
    return {"profile": "selected", "thread_id": THREAD, "session_id": TREE,
            "queued_submission_id": "queue-1", "client_user_message_id": CLIENT_ID,
            "turn_id": turn, "correlation_item_id": None}


def remote_error(*, unknown, acknowledged, digest=DIGEST):
    return {"error": {"code": "native_timeout", "message": "fixture",
                      "acceptance_unknown": unknown, "native_acknowledged": acknowledged,
                      "known_native_reference": {"thread_id": THREAD, "queue_id": "queue-1",
                                                 "client_message_id": CLIENT_ID, "request_sha256": digest}}}


class Freeze(unittest.TestCase):
    def setUp(self):
        self.peer = Peer()
        self.client = Client(self.peer)

    def session(self):
        self.peer.replies.append(({"result": {"profile": "selected", "thread_id": THREAD,
                                              "session_id": TREE, "native_resume_requested": False}}, False))
        return self.client.attach("selected", THREAD)

    def test_submit_error_hash_and_ack_flags_validate_on_normal_and_recovered_responses(self):
        session = self.session()
        for lost in (False, True):
            for digest, unknown in (("b" * 64, False), (DIGEST, True)):
                self.peer.replies.append((remote_error(unknown=unknown, acknowledged=True, digest=digest), lost))
                with self.assertRaises(ClientError) as caught:
                    session.submit("check")
                self.assertNotIsInstance(caught.exception, RemoteError)
                self.assertTrue(caught.exception.acceptance_unknown)
                self.assertFalse(caught.exception.native_acknowledged)
                self.assertEqual(caught.exception.known_reference["request_sha256"], DIGEST)
                self.assertNotIn("queue_id", caught.exception.known_reference)
        self.assertEqual([r["operation"] for r in self.peer.calls], ["session.attach"] + ["request.submit"] * 4)

    def test_existing_queue_ack_may_coexist_with_unknown_turn_start(self):
        session = self.session()
        self.peer.replies.append(({"result": {"request_handle": HANDLE, "acceptance": "native_acknowledged",
                                              "native": native(), "request_sha256": DIGEST}}, False))
        request = session.submit("check")
        for lost in (False, True):
            self.peer.replies.append((remote_error(unknown=True, acknowledged=True), lost))
            with self.assertRaises(RemoteError) as caught:
                request.start()
            self.assertTrue(caught.exception.acceptance_unknown)
            self.assertTrue(caught.exception.native_acknowledged)
            self.assertEqual(caught.exception.request_handle, HANDLE)
            self.peer.replies.append((remote_error(unknown=True, acknowledged=True, digest="b" * 64), lost))
            with self.assertRaises(ClientError) as caught:
                request.start()
            self.assertNotIsInstance(caught.exception, RemoteError)
            self.assertEqual(caught.exception.known_reference["request_sha256"], DIGEST)

    def test_recovered_submit_ack_keeps_digest_for_reconstructed_request(self):
        session = self.session()
        self.peer.replies.append(({"result": {"request_handle": HANDLE, "acceptance": "native_acknowledged",
                                              "native": native(), "request_sha256": DIGEST}}, True))
        with self.assertRaises(ClientError) as caught:
            session.submit("check")
        error = caught.exception
        self.assertTrue(error.native_acknowledged)
        self.assertEqual(error.known_reference["request_sha256"], DIGEST)
        recovered = Request(self.client, error.request_handle, native=error.known_reference)
        self.peer.replies.append((remote_error(unknown=True, acknowledged=True, digest="b" * 64), False))
        with self.assertRaises(ClientError) as caught:
            recovered.start()
        self.assertNotIsInstance(caught.exception, RemoteError)
        self.assertEqual(caught.exception.known_reference["request_sha256"], DIGEST)

    def acknowledged_request(self):
        session = self.session()
        self.peer.replies.append(({"result": {"request_handle": HANDLE, "acceptance": "native_acknowledged",
                                              "native": native(), "request_sha256": DIGEST}}, False))
        return session.submit("check")

    def test_complete_events_response_in_transport_failure_preserves_reference(self):
        request = self.acknowledged_request()
        snapshot = self.result([])["result"]
        for key in ("messages", "code_execution", "artifacts", "error"):
            del snapshot[key]
        response = {"result": {"request_handle": HANDLE, "events": [{"kind": "snapshot", **snapshot}],
                               "event_replay_supported": False}}
        self.peer.replies.append((response, True))

        with self.assertRaises(ClientError) as caught:
            request.events()
        error = caught.exception
        self.assertEqual(error.code, "transport_failure")
        self.assertEqual(error.request_handle, HANDLE)
        self.assertEqual(error.known_reference["turn_id"], TURN)
        self.assertEqual(error.known_reference["request_sha256"], DIGEST)
        self.assertFalse(error.acceptance_unknown)
        self.assertFalse(error.native_acknowledged)
        self.assertEqual(request.native["turn_id"], TURN)
        self.assertEqual([call["operation"] for call in self.peer.calls],
                         ["session.attach", "request.submit", "request.events"])

    def test_invalid_event_evidence_cannot_replace_known_reference(self):
        request = self.acknowledged_request()
        snapshot = self.result([])["result"]
        for key in ("messages", "code_execution", "artifacts", "error"):
            del snapshot[key]
        snapshot["native"]["queued_submission_id"] = "different-queue"
        self.peer.replies.append(({"result": {"request_handle": HANDLE, "event_replay_supported": False,
                                             "events": [{"kind": "snapshot", **snapshot}]}}, True))
        with self.assertRaises(ClientError) as caught:
            request.events()
        self.assertEqual(caught.exception.code, "protocol_error")
        self.assertEqual(caught.exception.request_handle, HANDLE)
        self.assertEqual(caught.exception.known_reference["queued_submission_id"], "queue-1")
        self.assertEqual(caught.exception.known_reference["request_sha256"], DIGEST)
        self.assertIsNone(request.native["turn_id"])
        self.assertEqual(self.peer.calls[-1]["operation"], "request.events")

    def test_recovered_start_status_and_result_merge_turn_with_known_request_hash(self):
        terminal = self.result([])
        snapshot = {key: value for key, value in terminal["result"].items()
                    if key not in ("messages", "code_execution", "artifacts", "error")}
        for name, response in (("start", {"result": {"request_handle": HANDLE, "native": native(TURN)}}),
                               ("status", {"result": snapshot}), ("result", terminal)):
            with self.subTest(name=name):
                request = self.acknowledged_request()
                self.peer.replies.append((response, True))
                with self.assertRaises(ClientError) as caught:
                    getattr(request, name)()
                error = caught.exception
                self.assertEqual(error.code, "transport_failure")
                self.assertEqual(error.request_handle, HANDLE)
                self.assertEqual(error.known_reference["request_sha256"], DIGEST)
                self.assertEqual(error.known_reference["queued_submission_id"], "queue-1")
                self.assertEqual(error.known_reference["turn_id"], TURN)
                self.assertFalse(error.acceptance_unknown)
                self.assertEqual(error.native_acknowledged, name == "start")
                self.assertEqual(request.native["turn_id"], TURN)
                self.assertEqual([call["operation"] for call in self.peer.calls[-3:]],
                                 ["session.attach", "request.submit", "request." + name])

    def test_mismatched_submit_success_only_keeps_validated_reconciliation_hints(self):
        session = self.session()
        self.peer.replies.append(({"result": {"request_handle": HANDLE, "acceptance": "native_acknowledged",
                                              "native": native(), "request_sha256": "f" * 64}}, True))
        with self.assertRaises(ClientError) as caught:
            session.submit("check")
        error = caught.exception
        self.assertTrue(error.acceptance_unknown)
        self.assertFalse(error.native_acknowledged)
        self.assertEqual(error.request_handle, HANDLE)
        self.assertEqual(error.known_reference["request_sha256"], DIGEST)
        self.assertEqual(error.known_reference["queued_submission_id"], "queue-1")
        self.assertEqual(error.known_reference["session_id"], TREE)
        self.assertEqual([call["operation"] for call in self.peer.calls], ["session.attach", "request.submit"])

    def test_profile_recovery_shape_and_exponent_overflow(self):
        full = {"profile": "selected", "registered": True, "thread_id": THREAD,
                "recovery_state": "READY", "record_state": None, "handoff_sha256": None}
        self.peer.replies.append(({"result": full}, False))
        self.assertEqual(self.client.inspect_profile("selected", thread_id=THREAD), full)
        for change in ({"record_state": False}, {"record_state": "OTHER"},
                       {"record_state": "PARKED"}, {"handoff_sha256": "b" * 64}):
            self.peer.replies.append(({"result": {**full, **change}}, False))
            with self.assertRaises(ClientError):
                self.client.inspect_profile("selected", thread_id=THREAD)
        self.peer.replies.append(({"result": full}, False))
        with self.assertRaises(ClientError):
            self.client.inspect_profile("selected")

        def overflow(raw):
            call = json.loads(raw)
            return ('{"schema":"wb.python.remote.v1","id":"' + call["id"] +
                    '","result":{"profile":"selected","registered":true,"record_state":1e999}}').encode()
        with patch.object(self.peer, "exchange", side_effect=overflow), self.assertRaises(ClientError):
            self.client.inspect_profile("selected")

    @staticmethod
    def result(messages):
        return {"result": {"request_handle": HANDLE, "native": native(TURN),
                           "state": "completed", "source": "native_snapshot", "thread_status": "idle",
                           "active_flags": [], "progress": None, "event_replay_supported": False,
                           "messages": messages, "code_execution": "inert_text_only", "artifacts": [], "error": None}}

    def test_terminal_message_fingerprints_preserve_initial_observation(self):
        original = {"item_id": "answer-1", "phase": "final_answer", "text": "first"}
        valid = self.result([original])
        request = self.client.request(HANDLE)
        self.peer.replies.extend([(valid, False), (self.result([{**original, "text": "edited"}]), False),
                                  (self.result([original, original]), False), (valid, False)])
        request.result()["messages"][0]["text"] = "caller edit"
        with self.assertRaises(ClientError) as caught:
            request.generated()
        self.assertEqual(caught.exception.code, "protocol_error")
        with self.assertRaises(ClientError):
            request.result()
        self.assertEqual(request.result()["messages"], [original])

    def test_sbx_explicit_path_preserves_fixed_helpers_and_refuses_command_input(self):
        args = dict(user="_default_user_", sbx_home="/home/selected")
        transport = SandboxSSHTransport("ResearchAPP.sbx", **args, sbx_executable="/usr/local/bin/sbx",
                                        hostname="effective.sbx", host_key_alias="effective-key")
        config = transport._argv()
        self.assertIn('ProxyCommand="/usr/local/bin/sbx" ssh proxy \'%n\'', config)
        self.assertIn('KnownHostsCommand="/usr/local/bin/sbx" ssh known-hosts %H', config)
        self.assertIn("HostName=effective.sbx", config)
        self.assertIn("HostKeyAlias=effective-key", config)
        self.assertEqual(config[-2:], ["ResearchAPP.sbx", "wb-python-endpoint"])
        with patch.object(subprocess, "Popen") as spawn:
            for kwargs in ({"sbx_executable": "/usr/bin/sbx;other"}, {"sbx_executable": "/usr/bin/%h"},
                           {"sbx_executable": "/usr/bin/../sbx"}, {"hostname": "bad name"},
                           {"host_key_alias": "bad$(cmd)"}):
                with self.subTest(kwargs=kwargs), self.assertRaises(ClientError):
                    SandboxSSHTransport("ResearchAPP.sbx", **args, **kwargs)
            spawn.assert_not_called()

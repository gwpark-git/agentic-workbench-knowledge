"""Source-review regressions; synthetic peers do not establish Host deployment."""
import base64
import hashlib
import json
import unittest
from unittest.mock import patch

from wb_client import Client, ClientError, TransportError
from wb_client.contract import SCHEMA
from test_client import Peer, THREAD, TREE, TURN, FOREIGN, HANDLE


class ReviewRegressions(unittest.TestCase):
    def setUp(self):
        self.peer = Peer()
        self.client = Client(self.peer)

    def packet(self, call, value):
        return json.dumps({"schema": SCHEMA, "id": call["id"], "result": value}).encode()

    def test_resume_flag_and_session_conflicts_in_normal_and_lost_ack_paths(self):
        session = self.client.attach("selected", THREAD)
        for change in ({"native_resume_requested": False}, {"session_id": FOREIGN},
                       {"profile": "foreign"}, {"thread_id": FOREIGN}):
            for lost in (False, True):
                with self.subTest(change=change, lost=lost):
                    def reply(call):
                        value = {**self.peer.result(call["operation"], call["arguments"]), **change}
                        raw = self.packet(call, value)
                        if lost:
                            raise TransportError("transport_timeout", "Synthetic post-response timeout", partial_stdout=raw)
                        return raw
                    self.peer.failure = reply
                    before = len(self.peer.calls)
                    with self.assertRaises(ClientError) as caught:
                        session.resume()
                    error = caught.exception
                    self.assertTrue(error.acceptance_unknown)
                    self.assertFalse(error.native_acknowledged)
                    self.assertEqual(error.known_reference, {"profile": "selected", "thread_id": THREAD, "session_id": TREE})
                    self.assertEqual(session.session_id, TREE)
                    self.assertEqual(len(self.peer.calls), before + 1)

    def test_valid_resume_lost_ack_preserves_same_session_without_retry(self):
        session = self.client.attach("selected", THREAD)
        def reply(call):
            raise TransportError("transport_failure", "Synthetic post-ACK exit",
                                 partial_stdout=self.packet(call, self.peer.result(call["operation"], call["arguments"])))
        self.peer.failure = reply
        before = len(self.peer.calls)
        with self.assertRaises(ClientError) as caught:
            session.resume()
        self.assertTrue(caught.exception.native_acknowledged)
        self.assertFalse(caught.exception.acceptance_unknown)
        self.assertEqual(caught.exception.known_reference["session_id"], TREE)
        self.assertEqual(len(self.peer.calls), before + 1)

    def test_remote_resume_rejection_keeps_original_session_and_explicit_rejection(self):
        session = self.client.attach("selected", THREAD)
        def denied(call):
            return json.dumps({"schema": SCHEMA, "id": call["id"], "error": {
                "code": "operation_not_authorized", "message": "Denied", "acceptance_unknown": False,
                "known_native_reference": {"thread_id": THREAD}}}).encode()
        self.peer.failure = denied
        with self.assertRaises(ClientError) as caught:
            session.resume()
        self.assertFalse(caught.exception.acceptance_unknown)
        self.assertEqual(caught.exception.known_reference, {"profile": "selected", "thread_id": THREAD, "session_id": TREE})

    def test_handle_only_artifact_resolves_result_before_rejecting_foreign_provenance(self):
        for change in ({"thread_id": FOREIGN}, {"turn_id": FOREIGN}):
            with self.subTest(change=change):
                request = self.client.request(HANDLE)
                self.assertIsNone(request.native)
                def reply(call):
                    value = self.peer.result(call["operation"], call["arguments"])
                    if call["operation"] == "request.artifact":
                        value["artifact"].update(change)
                    return self.packet(call, value)
                self.peer.failure = reply
                before = len(self.peer.calls)
                with self.assertRaises(ClientError):
                    request.artifact("answer")
                operations = [c["operation"] for c in self.peer.calls[before:]]
                self.assertEqual(operations, ["request.result", "request.artifact"])
                self.assertEqual(request.native["thread_id"], THREAD)
                self.assertEqual(request.native["turn_id"], TURN)

    def test_unresolved_turn_never_downloads_or_promotes_artifact(self):
        request = self.client.request(HANDLE)
        self.peer.gaps = 1
        with self.assertRaises(ClientError):
            request.artifact("answer")
        self.assertEqual([c["operation"] for c in self.peer.calls], ["request.result"])
        self.assertIsNone(request.native)

    def test_download_descriptor_must_equal_previously_observed_result(self):
        changes = [{"native_item_id": "foreign-item"}, {"media_type": "text/plain"},
                   {"sha256": "0" * 64}, {"bytes": 0}, {"id": "other"},
                   {"thread_id": FOREIGN}, {"turn_id": FOREIGN}]
        for change in changes:
            with self.subTest(change=change):
                self.peer.failure = None
                request = self.client.request(HANDLE)
                request.result()
                def reply(call):
                    value = self.peer.result(call["operation"], call["arguments"])
                    if call["operation"] == "request.artifact":
                        value["artifact"].update(change)
                    return self.packet(call, value)
                self.peer.failure = reply
                with self.assertRaises(ClientError):
                    request.artifact("answer")

    def test_self_consistent_replacement_bytes_and_digest_are_still_rejected(self):
        request = self.client.request(HANDLE)
        request.result()
        replacement = b"different but self-consistent content"
        def reply(call):
            value = self.peer.result(call["operation"], call["arguments"])
            if call["operation"] == "request.artifact":
                value["artifact"].update(bytes=len(replacement), sha256=hashlib.sha256(replacement).hexdigest())
                value["data"] = base64.b64encode(replacement).decode()
            return self.packet(call, value)
        self.peer.failure = reply
        with self.assertRaises(ClientError):
            request.artifact("answer")

    def test_result_descriptor_drift_and_duplicate_ids_do_not_replace_pin(self):
        request = self.client.request(HANDLE)
        first = request.result()
        # Mutating the returned dictionary must not edit the internal pin.
        first["artifacts"][0]["native_item_id"] = "caller-changed"
        original = self.peer.descriptor
        self.peer.descriptor = lambda: {**original(), "native_item_id": "new-item"}
        with self.assertRaises(ClientError):
            request.result()
        self.peer.descriptor = original
        def duplicate(call):
            value = self.peer.result(call["operation"], call["arguments"])
            value["artifacts"].append(dict(value["artifacts"][0]))
            return self.packet(call, value)
        self.peer.failure = duplicate
        with self.assertRaises(ClientError):
            self.client.request(HANDLE).result()

    def test_fresh_client_artifact_checks_result_and_preserves_inert_bytes(self):
        request = Client(self.peer).request(HANDLE)
        artifact = request.artifact("answer")
        self.assertEqual(artifact.data, self.peer.artifact)
        self.assertEqual(artifact.descriptor, self.peer.descriptor())
        self.assertEqual([c["operation"] for c in self.peer.calls], ["request.result", "request.artifact"])

    def test_wait_is_polling_budget_not_hard_deadline(self):
        clock = [0.0]
        def reply(call):
            clock[0] += 2.0  # Synchronous exchanges can overrun polling budget.
            return self.packet(call, self.peer.result(call["operation"], call["arguments"]))
        self.peer.failure = reply
        with patch("wb_client.client.time.monotonic", side_effect=lambda: clock[0]):
            self.assertEqual(self.client.request(HANDLE).wait(timeout=0.1)["state"], "completed")
        self.assertEqual(clock[0], 4.0)  # Status plus result; no implied hard limit.
        self.assertEqual([c["operation"] for c in self.peer.calls], ["request.status", "request.result"])


if __name__ == "__main__":
    unittest.main()

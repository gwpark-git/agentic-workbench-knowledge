"""Generated-code data contracts, native provenance and no implicit execution."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from wb_client import Client, ClientError, parse_generated_result

THREAD = "00000000-0000-4000-8000-000000000001"
TREE = "00000000-0000-4000-8000-000000000002"
TURN = "00000000-0000-4000-8000-000000000003"
USER = "00000000-0000-4000-8000-000000000004"
HANDLE = "a" * 64


def content(source="def square(x):\n    return x * x\n"):
    return {"schema": "wb.generated-result.v1", "explanation": "Synthetic proposal",
            "code": [{"id": "square", "language": "python", "source": source}],
            "dependencies": [], "validation": {"status": "reported_pass", "evidence": ["Agent claims a check passed."]}}


class ResultPeer:
    def __init__(self):
        self.calls = []
        self.state = "completed"
        self.queue = "queue-1"
        self.messages = [{"item_id": "answer-1", "phase": "final_answer", "text": json.dumps(content())}]

    def exchange(self, raw):
        packet = json.loads(raw)
        self.calls.append(packet)
        if packet["operation"] != "request.result":
            raise AssertionError("Only explicit result retrieval is permitted")
        native = {"profile": "selected", "thread_id": THREAD, "session_id": TREE,
                  "queued_submission_id": self.queue, "client_user_message_id": USER,
                  "turn_id": TURN, "correlation_item_id": "user-1"}
        result = {"request_handle": HANDLE, "native": native, "state": self.state,
                  "source": "native_snapshot", "thread_status": "notLoaded", "active_flags": [],
                  "progress": None, "event_replay_supported": False, "messages": self.messages,
                  "artifacts": [], "code_execution": "inert_text_only",
                  "error": None if self.state == "completed" else {"code": "native_" + self.state}}
        return json.dumps({"schema": "wb.python.remote.v1", "id": packet["id"], "result": result}).encode()


class StrictGeneratedContent(unittest.TestCase):
    def test_exact_unicode_source_digest_and_claims_stay_unverified(self):
        source = "# α\r\ndef f():\n    return '가'  \n"
        result = parse_generated_result(json.dumps(content(source), ensure_ascii=False))
        self.assertEqual(result["code"][0]["source"], source)
        self.assertEqual(result["code"][0]["source_sha256"], hashlib.sha256(source.encode("utf-8")).hexdigest())
        self.assertEqual(result["validation"]["status"], "reported_pass")
        self.assertEqual(result["validation_provenance"], {"classification": "agent_reported", "independently_verified": False})
        self.assertEqual(result["code_execution"], "inert_text_only")

    def test_full_json_only_duplicate_unknown_schema_and_nonfinite_refuse(self):
        valid = json.dumps(content())
        for text in ("```json\n" + valid + "\n```", "Explanation\n" + valid, valid + " trailing",
                     valid[:-1], '{"schema":1,"schema":2}', valid.replace('"evidence": [', '"evidence": [NaN,'),
                     valid.replace('"language": "python"', '"language":"python","language":"python"')):
            with self.subTest(text=text[:40]), self.assertRaises(ClientError):
                parse_generated_result(text)
        for change in ({"schema": "other"}, {"native": {"thread_id": THREAD}}, {"request_handle": HANDLE},
                       {"code": []}, {"code": content()["code"] * 9}, {"dependencies": ["x"] * 33},
                       {"validation": {"status": [], "evidence": []}}, {"validation": {"status": "passed", "evidence": []}},
                       {"validation": {"status": "not_run", "evidence": ["x"] * 33}}):
            with self.subTest(change=change), self.assertRaises(ClientError):
                parse_generated_result(json.dumps({**content(), **change}))
        for change in ({"language": "shell"}, {"source": "α" * 65_537}, {"source": "\ud800"}, {"path": "/private/x.py"}):
            value = content()
            value["code"][0].update(change)
            with self.subTest(change=list(change)), self.assertRaises(ClientError):
                parse_generated_result(json.dumps(value, ensure_ascii=True))

    def test_inert_adversarial_source_and_dependency_text_never_runs(self):
        with tempfile.TemporaryDirectory(prefix="wb-generated-") as root:
            sentinel = Path(root) / "must-not-exist"
            value = content("open(" + repr(str(sentinel)) + ", 'w').write('bad')")
            value["dependencies"] = ["never_import_or_install_this"]
            result = parse_generated_result(json.dumps(value))
            self.assertFalse(sentinel.exists())
            self.assertEqual(result["dependencies"], value["dependencies"])
            self.assertEqual(result["code"][0]["source"], value["code"][0]["source"])


    def test_exact_multibyte_source_limit_and_duplicate_code_ids(self):
        value = content("α" * 65_536)
        self.assertEqual(len(parse_generated_result(json.dumps(value, ensure_ascii=False))["code"][0]["source"].encode()), 131_072)
        value["code"][0]["source"] += "α"
        with self.assertRaises(ClientError):
            parse_generated_result(json.dumps(value, ensure_ascii=False))
        value = content()
        value["code"].append(dict(value["code"][0]))
        with self.assertRaises(ClientError):
            parse_generated_result(json.dumps(value))


class NativeGeneratedSelection(unittest.TestCase):
    def setUp(self):
        self.peer = ResultPeer()
        self.client = Client(self.peer)
        self.request = self.client.request(HANDLE)

    def test_native_item_and_message_hash_are_derived_from_validated_result(self):
        with patch.object(Path, "read_bytes", side_effect=AssertionError("no ambient file collection")):
            result = self.request.generated()
        provenance = result["provenance"]
        self.assertEqual(provenance["request_handle"], HANDLE)
        self.assertEqual(provenance["native"]["turn_id"], TURN)
        self.assertEqual(provenance["native_item_id"], "answer-1")
        self.assertEqual(provenance["message_sha256"], hashlib.sha256(self.peer.messages[0]["text"].encode()).hexdigest())
        self.assertEqual(provenance["selection"], "unique_final_answer")
        self.assertEqual(len(self.peer.calls), 1)
        self.assertEqual(self.peer.calls[0]["arguments"], {"request_handle": HANDLE})
        self.assertEqual(set(self.peer.calls[0]), {"schema", "id", "operation", "arguments"})

    def test_no_final_or_multiple_finals_refuse_without_fence_guess(self):
        self.peer.messages[0]["phase"] = "commentary"
        with self.assertRaises(ClientError) as caught:
            self.request.generated()
        self.assertEqual(caught.exception.request_handle, HANDLE)
        self.assertEqual(caught.exception.code, "generated_item_ambiguous")
        self.assertEqual(self.request.generated(item_id="answer-1")["provenance"]["selection"], "explicit_item_id")
        self.peer.messages[0]["phase"] = "final_answer"
        self.peer.messages.append({"item_id": "answer-2", "phase": "final_answer", "text": "malformed"})
        self.request = self.client.request(HANDLE)
        with self.assertRaises(ClientError) as caught:
            self.request.generated()
        self.assertEqual(caught.exception.code, "generated_item_ambiguous")
        self.assertEqual(self.request.generated(item_id="answer-1")["provenance"]["native_item_id"], "answer-1")
        with self.assertRaises(ClientError):
            self.request.generated(item_id="answer-2")

    def test_explicit_unknown_duplicate_invalid_item_and_failed_result_refuse(self):
        with self.assertRaises(ClientError):
            self.request.generated(item_id="absent")
        before = len(self.peer.calls)
        with self.assertRaises(ClientError):
            self.request.generated(item_id="../private")
        self.assertEqual(len(self.peer.calls), before)
        self.peer.messages.append(dict(self.peer.messages[0]))
        with self.assertRaises(ClientError):
            self.request.generated(item_id="answer-1")
        self.peer.messages.pop()
        self.peer.state = "failed"
        with self.assertRaises(ClientError) as caught:
            self.request.generated()
        self.assertEqual(caught.exception.code, "generated_result_unavailable")
        self.assertEqual(caught.exception.known_reference["turn_id"], TURN)

    def test_identity_drift_and_malformed_content_keep_original_handle_no_replay(self):
        self.request.generated()
        self.peer.queue = "foreign-queue"
        with self.assertRaises(ClientError) as caught:
            self.request.generated()
        self.assertEqual(caught.exception.request_handle, HANDLE)
        self.assertEqual(caught.exception.known_reference["queued_submission_id"], "queue-1")
        self.peer.queue = "queue-1"
        self.peer.messages[0]["text"] = "```python\nprint('not a contract')\n```"
        with self.assertRaises(ClientError) as caught:
            self.request.generated()
        self.assertEqual(caught.exception.request_handle, HANDLE)
        self.assertEqual(caught.exception.code, "protocol_error")
        self.assertTrue(all(call["operation"] == "request.result" for call in self.peer.calls))

    def test_capabilities_are_no_io_static_support_and_do_not_grant_policy(self):
        result = self.client.capabilities()
        self.assertEqual(self.peer.calls, [])
        self.assertEqual(result["kind"], "static_api_support")
        self.assertEqual(result["policy_admission"], "not_evaluated")
        for name in ("session_create", "approval_reply", "input_reply", "cancel", "event_replay", "template_catalog"):
            self.assertIs(result["features"][name], False)
        result["features"]["cancel"] = True
        self.assertIs(self.client.capabilities()["features"]["cancel"], False)


if __name__ == "__main__":
    unittest.main()

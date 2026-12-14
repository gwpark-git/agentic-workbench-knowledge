"""Probe stage effect boundaries over a synthetic peer; no Host/SSH run."""
import importlib.util
from pathlib import Path
import unittest

from wb_client import Client, ClientError
from test_client import Peer, THREAD, HANDLE

spec = importlib.util.spec_from_file_location("reviewed_probe", Path(__file__).resolve().parents[1] / "verification/host_probe.py")
probe_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe_module)


class ProbeStages(unittest.TestCase):
    def args(self, stage, *extra):
        return probe_module.parser().parse_args([stage, "--host", "example.invalid", "--user", "synthetic",
                                                "--known-hosts", "/synthetic/trust", "--identity-file", "/synthetic/key", *extra])

    def test_read_stage_never_touches_native_or_admits_mutation_arguments(self):
        peer = Peer()
        client = Client(peer)
        output = probe_module.probe(client, self.args("read", "--profile", "selected"))
        self.assertEqual(output["profiles"], ["selected"])
        self.assertEqual([c["operation"] for c in peer.calls], ["profile.list", "profile.inspect"])
        before = len(peer.calls)
        for extra in (("--resume",), ("--message", "x"), ("--thread", THREAD), ("--artifact-id", "answer")):
            with self.subTest(extra=extra), self.assertRaises(ClientError):
                probe_module.probe(client, self.args("read", *extra))
        self.assertEqual(len(peer.calls), before)

    def test_submit_then_new_client_result_never_auto_starts_or_executes(self):
        peer = Peer()
        accepted = probe_module.probe(Client(peer), self.args("submit", "--profile", "selected", "--thread", THREAD,
                                                             "--message", "Return inert synthetic text", "--resume"))
        self.assertEqual(accepted["request_handle"], HANDLE)
        self.assertEqual([c["operation"] for c in peer.calls], ["session.attach", "request.submit"])
        before = len(peer.calls)
        result = probe_module.probe(Client(peer), self.args("result", "--thread", THREAD, "--handle", HANDLE, "--artifact-id", "answer"))
        self.assertEqual(result["code_execution"], "inert_text_only")
        self.assertNotIn("messages", result)
        self.assertTrue(all(c["operation"] in {"request.status", "request.events", "request.result", "request.artifact"}
                            for c in peer.calls[before:]))


if __name__ == "__main__":
    unittest.main()

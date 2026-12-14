"""Owned fake-SSH process checks: no SSH connection or native task is launched."""
import os
from contextlib import contextmanager
import select
import signal
import subprocess
import sys
import time
import unittest
from unittest import mock

from wb_client import transport
from wb_client.errors import ClientError, TransportError

_REAL_POPEN = subprocess.Popen


class SSHTransportTests(unittest.TestCase):
    def setUp(self):
        self.children = []
        self.calls = []

    def tearDown(self):
        # Test-owned peers only, including cleanup if a regression fails a check.
        for process in self.children:
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait(timeout=2)
            for stream in (process.stdin, process.stdout, process.stderr):
                if stream is not None and not stream.closed:
                    stream.close()

    def client(self, **changes):
        settings = dict(user="synthetic", known_hosts="/synthetic/known_hosts",
                        identity_file="/synthetic/id_ed25519", timeout=2.0)
        host = changes.pop("host", "peer.example")
        settings.update(changes)
        return transport.SSHTransport(host, **settings)

    def peer(self, script):
        def launch(argv, **settings):
            self.calls.append((argv, settings))
            process = _REAL_POPEN([sys.executable, "-I", "-u", "-c", script], **settings)
            self.children.append(process)
            return process
        return mock.patch.object(transport.subprocess, "Popen", side_effect=launch)

    @contextmanager
    def ready_peer(self, script):
        """Start the interpreter and handshake before the tested I/O deadline.

        The marker must precede stdin.read(), after any signal setup. Startup
        failure is diagnosed separately from transport timeout behavior.
        """
        read_fd, write_fd = os.pipe()
        try:
            ready = f"__import__('os').write({write_fd}, b'R'); __import__('os').close({write_fd})"
            process = _REAL_POPEN([sys.executable, "-I", "-u", "-c", script.replace("READY_MARKER", ready)],
                                 stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                 close_fds=True, start_new_session=True, pass_fds=(write_fd,),
                                 env={"PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C"})
            self.children.append(process)
            os.close(write_fd)
            write_fd = None
            self.assertTrue(select.select([read_fd], [], [], 10)[0], "Synthetic peer startup readiness timed out")
            self.assertEqual(os.read(read_fd, 1), b"R", "Synthetic peer failed before readiness")
            def launch(argv, **settings):
                self.calls.append((argv, settings))
                return process
            with mock.patch.object(transport.subprocess, "Popen", side_effect=launch):
                yield
        finally:
            os.close(read_fd)
            if write_fd is not None:
                os.close(write_fd)

    def test_one_explicit_request_is_sent_unchanged_and_response_is_inert_bytes(self):
        script = "import sys; data=sys.stdin.buffer.read(); sys.stdout.buffer.write(data)"
        payload = b'{"message":"__import__(\\"os\\").system(\\"never-execute\\")"}'
        with self.peer(script):
            self.assertEqual(self.client().exchange(payload), payload)
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(self.children[0].returncode, 0)
        self.assertTrue(all(stream.closed for stream in
                            (self.children[0].stdin, self.children[0].stdout, self.children[0].stderr)))

    def test_fixed_command_options_and_minimal_environment_ignore_ambient_settings(self):
        ambient = {"HOME": "/synthetic/home", "SSH_AUTH_SOCK": "/synthetic/agent",
                   "SSH_ASKPASS": "/synthetic/askpass", "SSH_SK_PROVIDER": "/synthetic/provider",
                   "SSH_ORIGINAL_COMMAND": "arbitrary-command", "PYTHONPATH": "/synthetic/modules",
                   "LD_PRELOAD": "/synthetic/library", "OPENSSL_CONF": "/synthetic/crypto",
                   "LANG": "synthetic_SECRET", "HTTP_PROXY": "http://synthetic.invalid"}
        with mock.patch.dict(os.environ, ambient), self.peer("import sys; sys.stdin.buffer.read()"):
            self.assertEqual(self.client(port=2222).exchange(b"{}"), b"")
        argv, settings = self.calls[0]
        self.assertEqual(argv[:4], ["/usr/bin/ssh", "-F", "/dev/null", "-T"])
        self.assertEqual(argv[-8:], ["-i", "/synthetic/id_ed25519", "-p", "2222", "-l", "synthetic",
                                    "peer.example", "wb-python-endpoint"])
        self.assertNotIn("-n", argv)
        options = dict(argv[i + 1].split("=", 1) for i, value in enumerate(argv) if value == "-o")
        expected = {"BatchMode": "yes", "StrictHostKeyChecking": "yes", "IdentityAgent": "none",
                    "IdentitiesOnly": "yes", "ForwardAgent": "no", "ForwardX11": "no", "Tunnel": "no",
                    "ClearAllForwardings": "yes", "PermitLocalCommand": "no", "LocalCommand": "none",
                    "ProxyCommand": "none", "ProxyJump": "none", "ControlMaster": "no",
                    "ControlPath": "none", "ControlPersist": "no", "SendEnv": "-*",
                    "GlobalKnownHostsFile": "/dev/null", "UserKnownHostsFile": "/synthetic/known_hosts",
                    "UpdateHostKeys": "no", "KnownHostsCommand": "none", "VerifyHostKeyDNS": "no",
                    "PasswordAuthentication": "no", "KbdInteractiveAuthentication": "no",
                    "ConnectionAttempts": "1"}
        for key, value in expected.items():
            self.assertEqual(options[key], value, key)
        self.assertEqual(settings["env"], {"PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C"})
        self.assertFalse(settings["shell"])
        self.assertTrue(settings["close_fds"])
        self.assertTrue(settings["start_new_session"])
        for stream in ("stdin", "stdout", "stderr"):
            self.assertEqual(settings[stream], subprocess.PIPE)

    def test_sandbox_route_only_admits_fixed_reported_helpers_and_explicit_home(self):
        with mock.patch.dict(os.environ, {"HOME": "/unselected", "SSH_AUTH_SOCK": "/private"}), self.peer("import sys; sys.stdin.buffer.read()"):
            chosen = transport.SandboxSSHTransport("ResearchAPP.sbx", user="synthetic", sbx_home="/synthetic/home")
            self.assertEqual(chosen.exchange(b"{}"), b"")
        argv, settings = self.calls[0]
        self.assertEqual(argv[:4], ["/usr/bin/ssh", "-F", "/dev/null", "-T"])
        options = dict(argv[i+1].split("=", 1) for i, arg in enumerate(argv) if arg == "-o")
        self.assertEqual(options["ProxyCommand"], '"/opt/homebrew/bin/sbx" ssh proxy \'%n\'')
        self.assertEqual(options["KnownHostsCommand"], '"/opt/homebrew/bin/sbx" ssh known-hosts %H')
        self.assertEqual(options["HostName"], "researchapp.sbx")
        self.assertEqual(options["StrictHostKeyChecking"], "yes")
        self.assertEqual(options["ProxyJump"], "none")
        self.assertEqual(options["IdentityAgent"], "none")
        self.assertEqual(options["LocalCommand"], "none")
        self.assertEqual(options["ClearAllForwardings"], "yes")
        self.assertEqual(options["UserKnownHostsFile"], "/dev/null")
        self.assertEqual(argv[-8:], ["-i", "/dev/null", "-p", "22", "-l", "synthetic", "ResearchAPP.sbx", "wb-python-endpoint"])
        self.assertEqual(settings["env"], {"PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C", "HOME": "/synthetic/home"})

    def test_sandbox_route_rejects_helper_or_target_injection_before_execution(self):
        with mock.patch.object(transport.subprocess, "Popen") as launch:
            for target in ("ResearchAPP.sbx;bad", "$(bad).sbx", "a.b.sbx", "-oProxyCommand.sbx", "ResearchAPP", "a'bad.sbx"):
                with self.subTest(target=target), self.assertRaises(ClientError):
                    transport.SandboxSSHTransport(target, user="synthetic", sbx_home="/synthetic/home")
            with self.assertRaises(ClientError):
                transport.SandboxSSHTransport("ResearchAPP.sbx", user="synthetic", sbx_home="${HOME}")
            with self.assertRaises(TypeError):
                transport.SandboxSSHTransport("ResearchAPP.sbx", user="synthetic", sbx_home="/synthetic/home", proxy_command="bad")
            launch.assert_not_called()

    def test_transport_settings_refuse_option_shell_and_config_expansion_injection(self):
        cases = [dict(host="-oProxyCommand=bad"), dict(host="peer;bad"), dict(host="ssh://peer"),
                 dict(host="peer\nother"), dict(user="root -oProxyCommand=bad"), dict(user="$(bad)"),
                 dict(port=True), dict(port=0), dict(port=65536), dict(timeout=float("nan")),
                 dict(timeout=float("inf")), dict(timeout=True), dict(timeout=0), dict(timeout=121),
                 dict(timeout=10 ** 1000),
                 dict(known_hosts="relative/path"), dict(identity_file="/synthetic/../bad"),
                 dict(known_hosts="/synthetic/path with space"), dict(known_hosts="/synthetic/%h"),
                 dict(identity_file="/synthetic/${SECRET}"), dict(identity_file="/synthetic/\nfile"),
                 dict(identity_file="/synthetic/\\file"), dict(identity_file="/synthetic/'file"),
                 dict(identity_file="/synthetic/\ud800")]
        with mock.patch.object(transport.subprocess, "Popen") as launch:
            for case in cases:
                with self.subTest(case=case), self.assertRaises(ClientError):
                    self.client(**case)
            with self.assertRaises(TypeError):
                self.client(_ssh_executable="/synthetic/arbitrary")
            launch.assert_not_called()

    def test_request_limit_is_enforced_before_launch_and_exact_bound_is_supported(self):
        with mock.patch.object(transport.subprocess, "Popen") as launch:
            for payload in (b"x" * (transport.MAX_REQUEST + 1), "not-bytes", bytearray(b"{}")):
                with self.assertRaises(ClientError):
                    self.client().exchange(payload)
            launch.assert_not_called()
        script = "import sys; data=sys.stdin.buffer.read(); sys.stdout.buffer.write(str(len(data)).encode())"
        with self.peer(script):
            self.assertEqual(self.client().exchange(b"x" * transport.MAX_REQUEST), b"65536")

    def test_nonzero_endpoint_error_bytes_are_private_evidence_without_replay_or_stderr(self):
        error = b'{"schema":"wb.python.remote.v1","id":"selected","error":{"code":"denied"}}'
        script = ("import sys; sys.stdin.buffer.read(); sys.stdout.buffer.write(" + repr(error) + "); "
                  "sys.stderr.buffer.write(b'PRIVATE credential path diagnostic'); sys.exit(7)")
        with self.peer(script), self.assertRaises(TransportError) as caught:
            self.client().exchange(b"{}")
        failure = caught.exception
        self.assertEqual(failure.code, "transport_failure")
        self.assertEqual(failure.partial_stdout, error)
        self.assertFalse(failure.truncated)
        self.assertNotIn("PRIVATE", str(failure))
        self.assertNotIn("credential", str(failure.as_dict()))
        self.assertNotIn("partial_stdout", failure.as_dict())
        self.assertEqual(len(self.calls), 1)

    def test_complete_ack_then_connection_failure_is_preserved_without_resubmission(self):
        ack = b'{"schema":"wb.python.remote.v1","id":"selected","result":{"accepted":true}}'
        script = "import sys; sys.stdin.buffer.read(); sys.stdout.buffer.write(" + repr(ack) + "); sys.exit(255)"
        with self.peer(script), self.assertRaises(TransportError) as caught:
            self.client().exchange(b'{"operation":"request.submit"}')
        self.assertEqual(caught.exception.partial_stdout, ack)
        self.assertFalse(caught.exception.truncated)
        self.assertEqual(len(self.calls), 1)

    def test_partial_ack_then_timeout_stays_partial_and_transport_never_replays(self):
        partial = b'{"schema":"wb.python.remote.v1","id":"selected","result":'
        script = ("import sys,time; READY_MARKER; sys.stdin.buffer.read(); sys.stdout.buffer.write(" + repr(partial) + "); "
                  "sys.stdout.buffer.flush(); time.sleep(30)")
        with self.ready_peer(script):
            started = time.monotonic()
            with self.assertRaises(TransportError) as caught:
                self.client(timeout=0.15).exchange(b"{}")
        self.assertEqual(caught.exception.code, "transport_timeout")
        self.assertEqual(caught.exception.partial_stdout, partial)
        self.assertLess(time.monotonic() - started, 2)
        self.assertEqual(len(self.calls), 1)
        self.assertIsNotNone(self.children[0].poll())

    def test_malformed_peer_bytes_remain_inert_for_the_contract_layer_to_reject(self):
        malformed = b'not-json\xff; exec(never)\n{"second":"document"}'
        script = "import sys; sys.stdin.buffer.read(); sys.stdout.buffer.write(" + repr(malformed) + ")"
        with self.peer(script):
            self.assertEqual(self.client().exchange(b"{}"), malformed)
        self.assertEqual(len(self.calls), 1)

    def test_response_exact_limit_and_overflow_have_bounded_private_storage(self):
        for size in (transport.MAX_RESPONSE, transport.MAX_RESPONSE + 1):
            script = "import sys; sys.stdin.buffer.read(); sys.stdout.buffer.write(b'x'*" + str(size) + ")"
            with self.subTest(size=size), self.peer(script):
                if size == transport.MAX_RESPONSE:
                    self.assertEqual(len(self.client().exchange(b"{}")), size)
                else:
                    with self.assertRaises(TransportError) as caught:
                        self.client().exchange(b"{}")
                    self.assertEqual(caught.exception.code, "response_too_large")
                    self.assertTrue(caught.exception.truncated)
                    self.assertEqual(len(caught.exception.partial_stdout), transport.MAX_RESPONSE)
        self.assertEqual(len(self.calls), 2)

    def test_stderr_is_bounded_discarded_and_never_reflected_in_error(self):
        script = ("import sys; sys.stdin.buffer.read(); sys.stderr.buffer.write(b'SECRET' * "
                  + str(transport.MAX_STDERR) + ")")
        with self.peer(script), self.assertRaises(TransportError) as caught:
            self.client().exchange(b"{}")
        self.assertEqual(caught.exception.code, "transport_stderr_limit")
        self.assertNotIn("SECRET", str(caught.exception.as_dict()))
        self.assertLessEqual(len(caught.exception.partial_stdout), transport.MAX_RESPONSE)
        self.assertEqual(len(self.calls), 1)

    def test_timeout_kills_only_owned_transport_group_and_preserves_unrelated_work(self):
        sentinel = _REAL_POPEN([sys.executable, "-I", "-c", "import time; time.sleep(30)"],
                               stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                               start_new_session=True)
        self.children.append(sentinel)
        script = ("import signal,sys,time; signal.signal(signal.SIGTERM, signal.SIG_IGN); READY_MARKER; "
                  "sys.stdin.buffer.read(); sys.stdout.buffer.write(b'ack'); sys.stdout.buffer.flush(); time.sleep(30)")
        real_killpg = os.killpg
        try:
            with self.ready_peer(script), mock.patch.object(transport.os, "killpg", wraps=real_killpg) as signals:
                with self.assertRaises(TransportError) as caught:
                    self.client(timeout=0.15).exchange(b"{}")
                owned = self.children[-1]
                self.assertEqual(caught.exception.code, "transport_timeout")
                self.assertEqual(caught.exception.partial_stdout, b"ack")
                self.assertEqual(owned.returncode, -signal.SIGKILL)
                self.assertIsNone(sentinel.poll())
                self.assertTrue(signals.call_args_list)
                self.assertTrue(all(call.args[0] == owned.pid for call in signals.call_args_list))
                self.assertIn(mock.call(owned.pid, signal.SIGTERM), signals.call_args_list)
                self.assertIn(mock.call(owned.pid, signal.SIGKILL), signals.call_args_list)
        finally:
            real_killpg(sentinel.pid, signal.SIGKILL)
            sentinel.wait(timeout=2)

    def test_closed_streams_do_not_escape_the_process_deadline(self):
        script = "import os,time; os.close(0); os.close(1); os.close(2); time.sleep(30)"
        with self.peer(script), self.assertRaises(TransportError) as caught:
            self.client(timeout=0.1).exchange(b"{}")
        self.assertEqual(caught.exception.code, "transport_timeout")
        self.assertIsNotNone(self.children[0].poll())

    def test_launch_error_is_sanitized_and_is_not_retried(self):
        with mock.patch.object(transport.subprocess, "Popen", side_effect=OSError("PRIVATE path credential")) as launch:
            with self.assertRaises(TransportError) as caught:
                self.client().exchange(b"{}")
        self.assertEqual(caught.exception.code, "transport_failure")
        self.assertEqual(caught.exception.partial_stdout, b"")
        self.assertNotIn("PRIVATE", str(caught.exception))
        launch.assert_called_once()

    def test_close_is_idempotent_and_prevents_new_subprocesses(self):
        client = self.client()
        client.close()
        client.close()
        with mock.patch.object(transport.subprocess, "Popen") as launch:
            with self.assertRaises(ClientError) as caught:
                client.exchange(b"{}")
        self.assertEqual(caught.exception.code, "transport_closed")
        launch.assert_not_called()


if __name__ == "__main__":
    unittest.main()

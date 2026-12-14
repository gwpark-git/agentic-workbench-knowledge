"""Bounded fixed-command POSIX OpenSSH transport; returned bytes are inert."""
import math
import os
from pathlib import PurePosixPath
import re
import selectors
import signal
import subprocess
import time

from .contract import MAX_REQUEST, MAX_RESPONSE
from .errors import TransportError, require

ENDPOINT_COMMAND = "wb-python-endpoint"
MAX_STDERR = 16_384
_CHUNK = 16_384


def _selected_path(value):
    # OpenSSH expands several path tokens even without a shell. Reject those,
    # config quoting/word separators and relative paths without opening a file.
    require(type(value) is str and 1 < len(value) <= 4096 and value.startswith("/")
            and ".." not in PurePosixPath(value).parts
            and not any(ord(c) <= 32 or ord(c) == 127 or 0xD800 <= ord(c) <= 0xDFFF
                        or c in '%$"\\\'' for c in value),
            "invalid_transport", "Select an explicit absolute SSH input path without expansion or whitespace.")
    return value


def _signal_owned_group(process, sig):
    """Popen(start_new_session=True) makes this child's PID its owned group."""
    try:
        os.killpg(process.pid, sig)
    except ProcessLookupError:
        pass


def _cleanup(process):
    # A local helper can keep a pipe open after ssh exits. The group is local
    # transport ownership only; it does not contain the remote native task.
    _signal_owned_group(process, signal.SIGTERM)
    try:
        process.wait(timeout=0.2)
    except subprocess.TimeoutExpired:
        _signal_owned_group(process, signal.SIGKILL)
        try:
            process.wait(timeout=1.0)
        except subprocess.TimeoutExpired:
            raise TransportError("transport_cleanup_failed", "The owned SSH child did not exit within cleanup bounds.") from None
    finally:
        # Also terminate a transport helper that survived its group leader.
        _signal_owned_group(process, signal.SIGKILL)
        for stream in (process.stdin, process.stdout, process.stderr):
            if stream is not None and not stream.closed:
                stream.close()


class SSHTransport:
    """One owned SSH child per call, with no replay or native cancellation.

    Explicit paths configure transport authentication only. Actual account and
    forced-command restrictions remain the separately verified deployment's job.
    No ambient SSH configuration, shell, proxy or transport environment is used.
    Calls are synchronous; close prevents further calls and retains no session.
    """
    def __init__(self, host, *, user, port=22, known_hosts, identity_file, timeout=30.0):
        require(type(host) is str and 1 <= len(host) <= 253
                and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.:-]*", host),
                "invalid_transport", "Select an explicit SSH hostname/address without options or URL syntax.")
        require(type(user) is str and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.-]{0,63}", user),
                "invalid_transport", "Select the explicit approved SSH account.")
        require(type(port) is int and 1 <= port <= 65535
                and type(timeout) in (int, float) and 0 < timeout <= 120 and math.isfinite(timeout),
                "invalid_transport", "SSH port and timeout must be finite bounded settings.")
        self._host, self._user, self._port, self._timeout = host, user, port, float(timeout)
        self._known_hosts = _selected_path(known_hosts)
        self._identity = _selected_path(identity_file)
        self._closed = False

    def _argv(self):
        options = (
            "BatchMode=yes", "StrictHostKeyChecking=yes", "RequestTTY=no",
            "ForwardAgent=no", "ForwardX11=no", "ForwardX11Trusted=no", "Tunnel=no",
            "ClearAllForwardings=yes", "PermitLocalCommand=no", "LocalCommand=none",
            "SendEnv=-*", "ProxyCommand=none", "ProxyJump=none", "ControlMaster=no",
            "ControlPath=none", "ControlPersist=no", "IdentityAgent=none",
            "IdentitiesOnly=yes", "AddKeysToAgent=no", "PreferredAuthentications=publickey",
            "PasswordAuthentication=no", "KbdInteractiveAuthentication=no",
            "HostbasedAuthentication=no", "GSSAPIAuthentication=no", "NumberOfPasswordPrompts=0",
            "GlobalKnownHostsFile=/dev/null", "UserKnownHostsFile=" + self._known_hosts,
            "KnownHostsCommand=none", "VerifyHostKeyDNS=no", "UpdateHostKeys=no",
            "CanonicalizeHostname=no", "ConnectionAttempts=1",
            "ConnectTimeout=" + str(max(1, math.ceil(self._timeout))),
            "ServerAliveInterval=5", "ServerAliveCountMax=1", "LogLevel=ERROR",
        )
        argv = ["/usr/bin/ssh", "-F", "/dev/null", "-T"]
        for option in options:
            argv.extend(["-o", option])
        return argv + ["-i", self._identity, "-p", str(self._port), "-l", self._user,
                       self._host, ENDPOINT_COMMAND]

    def _environment(self):
        return {"PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C"}

    def exchange(self, payload: bytes) -> bytes:
        require(not self._closed, "transport_closed", "This SSH transport has been closed.")
        require(type(payload) is bytes and len(payload) <= MAX_REQUEST,
                "request_too_large", "Only a bounded explicit wire document is sent.")
        process = None
        selector = selectors.DefaultSelector()
        output = bytearray()
        stderr_bytes = 0
        deadline = time.monotonic() + self._timeout
        try:
            process = subprocess.Popen(
                self._argv(), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                shell=False, close_fds=True, start_new_session=True,
                env=self._environment(),
            )
            for stream in (process.stdin, process.stdout, process.stderr):
                os.set_blocking(stream.fileno(), False)
            selector.register(process.stdin, selectors.EVENT_WRITE, "input")
            selector.register(process.stdout, selectors.EVENT_READ, "output")
            selector.register(process.stderr, selectors.EVENT_READ, "error")
            position = 0
            while selector.get_map():
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TransportError("transport_timeout", "SSH wait ended; native work is not cancelled or replayed.",
                                         partial_stdout=bytes(output))
                for key, _ in selector.select(min(0.1, remaining)):
                    stream, kind = key.fileobj, key.data
                    if kind == "input":
                        try:
                            position += os.write(stream.fileno(), payload[position:position + _CHUNK])
                        except BlockingIOError:
                            continue
                        except BrokenPipeError:
                            position = len(payload)
                        if position == len(payload):
                            selector.unregister(stream)
                            stream.close()  # EOF delimits the endpoint's one request.
                        continue
                    try:
                        data = os.read(stream.fileno(), _CHUNK)
                    except BlockingIOError:
                        continue
                    if not data:
                        selector.unregister(stream)
                        stream.close()
                    elif kind == "output":
                        available = MAX_RESPONSE - len(output)
                        output.extend(data[:available])
                        if len(data) > available:
                            raise TransportError("response_too_large", "SSH stdout exceeded the response bound.",
                                                 partial_stdout=bytes(output), truncated=True)
                    else:
                        # Count and discard: raw SSH diagnostics never enter errors.
                        stderr_bytes += len(data)
                        if stderr_bytes > MAX_STDERR:
                            raise TransportError("transport_stderr_limit", "SSH stderr exceeded its byte bound.",
                                                 partial_stdout=bytes(output))
            try:
                code = process.wait(timeout=max(0.001, deadline - time.monotonic()))
            except subprocess.TimeoutExpired:
                raise TransportError("transport_timeout", "SSH wait ended; native work is not cancelled or replayed.",
                                     partial_stdout=bytes(output)) from None
            if code != 0:
                raise TransportError("transport_failure", "SSH failed; native acceptance may need reconciliation without replay.",
                                     partial_stdout=bytes(output))
            return bytes(output)
        except OSError:
            raise TransportError("transport_failure", "The selected SSH process failed; diagnostics and automatic replay are withheld.",
                                 partial_stdout=bytes(output)) from None
        finally:
            selector.close()
            if process is not None:
                _cleanup(process)

    def close(self):
        """Prevent subsequent calls; each completed exchange has cleaned its child."""
        self._closed = True


class SandboxSSHTransport(SSHTransport):
    """Explicit sbx0.54 SSH route, based on the operator-reported configuration.

    No ambient SSH config is loaded. Only the two fixed sbx helper commands are
    admitted, not an arbitrary ProxyCommand. The selected home is transport-only
    state for the trusted Host sbx binary, never model context. Host verification
    of the binary/daemon/account/route remains required; fixture tests are not it.
    """
    SBX_EXECUTABLE = "/opt/homebrew/bin/sbx"

    def __init__(self, target, *, user, sbx_home, port=22, timeout=30.0,
                 sbx_executable=None, hostname=None, host_key_alias=None):
        require(type(target) is str and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,62}\.sbx", target),
                "invalid_transport", "Select one explicit Sandbox .sbx target without shell/config syntax.")
        self._sbx_home = _selected_path(sbx_home)
        executable = self.SBX_EXECUTABLE if sbx_executable is None else sbx_executable
        # OpenSSH invokes the proxy through a shell. Limit the executable path
        # to literal path characters even inside the fixed quoting.
        self._sbx_executable = _selected_path(executable)
        require(re.fullmatch(r"/[A-Za-z0-9_./-]+", self._sbx_executable),
                "invalid_transport", "Select a literal absolute sbx executable path.")
        self._hostname = target.lower() if hostname is None else self._lookup_name(hostname)
        self._host_key_alias = None if host_key_alias is None else self._lookup_name(host_key_alias)
        super().__init__(target, user=user, port=port, known_hosts="/dev/null",
                         identity_file="/dev/null", timeout=timeout)

    @staticmethod
    def _lookup_name(value):
        require(type(value) is str and len(value) <= 253 and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", value),
                "invalid_transport", "Select a literal HostName or HostKeyAlias.")
        return value

    def _argv(self):
        argv = super()._argv()
        replacements = {
            "ProxyCommand=none": f'ProxyCommand="{self._sbx_executable}" ssh proxy \'%n\'',
            "KnownHostsCommand=none": f'KnownHostsCommand="{self._sbx_executable}" ssh known-hosts %H',
        }
        argv = [replacements.get(argument, argument) for argument in argv]
        # %n retains the selected original target for sbx proxy; %H uses this
        # reported effective lowercase hostname for the known-hosts helper.
        options = ["-o", "HostName=" + self._hostname]
        if self._host_key_alias is not None:
            options.extend(("-o", "HostKeyAlias=" + self._host_key_alias))
        return argv[:4] + options + argv[4:]

    def _environment(self):
        # sbx may resolve its existing per-user daemon state through HOME. The
        # caller selects it explicitly; ambient environment is never copied.
        return {**super()._environment(), "HOME": self._sbx_home}

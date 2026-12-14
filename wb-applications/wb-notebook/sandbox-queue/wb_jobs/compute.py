"""Execute in a new mount, user, process and network namespace. No writable host path."""
import base64
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import selectors
import signal
import subprocess
import tempfile
import time

MIB = 1024 * 1024
ARTIFACT_LIMIT = 4 * MIB
OUTPUT_LIMIT = 6 * MIB
RESULT = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,112}\.(json|csv|tsv|txt|png|npz|npy|dat|md|log|py|c|h|cpp|hpp|sh)")
BWRAP = "/usr/bin/bwrap"


class Fault(ValueError):
    """Report a bounded, actionable issue without host environment details."""


def need(ok, message="Check this project job and the active study."):
    if not ok:
        raise Fault(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def pack(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def output_name(name):
    need(type(name) is str and RESULT.fullmatch(name),
         "Use simple result file names with data, image or source extensions.")
    return name


def verified_file(row):
    raw = base64.b64decode(row["data"], validate=True)
    need(len(raw) == row["bytes"] <= ARTIFACT_LIMIT and digest(raw) == row["sha256"],
         "The stored artifact changed. Retain the original receipt.")
    return raw


def decode(raw):
    # No returned path, format, control field or message is executable.
    value = json.loads(raw)
    need(type(value) is dict and set(value) == {"code", "stdout", "bytes_seen", "files", "note"})
    need(type(value["stdout"]) is str and len(value["stdout"]) <= 49152)
    need(type(value["code"]) is int and -255 <= value["code"] <= 255)
    need(type(value["bytes_seen"]) is int and value["bytes_seen"] >= 0)
    need(type(value["note"]) is str and len(value["note"]) <= 180)
    need(type(value["files"]) is dict and len(value["files"]) <= 16)
    need(not value["files"] or value["code"] == 0 and not value["note"])
    rows, total = [], 0
    for name, encoded in sorted(value.pop("files").items()):
        output_name(name)
        need(type(encoded) is str)
        data = base64.b64decode(encoded, validate=True)
        total += len(data)
        need(total <= ARTIFACT_LIMIT)
        rows.append(dict(name=name, bytes=len(data), sha256=digest(data), data=encoded))
    return dict(**value, files=rows)


def command(directory, seconds):
    # Same disposable working-copy boundary as wb-python. This runner uses
    # a bounded memory filesystem for both work and scratch, and passes bytes
    # back through a pipe. Even a failed command gets no writable source mount.
    argv = ["/usr/bin/prlimit", "--core=0", "--nofile=256", "--nproc=384",
            "--fsize=268435456", "--as=3221225472", "--cpu=" + str(seconds + 10), "--",
            BWRAP, "--unshare-all", "--unshare-user", "--disable-userns", "--cap-drop", "ALL",
            "--die-with-parent", "--new-session", "--clearenv",
            "--ro-bind", "/usr/bin", "/usr/bin", "--ro-bind", "/usr/lib", "/usr/lib",
            "--ro-bind-try", "/usr/lib64", "/usr/lib64", "--ro-bind", "/usr/share", "/usr/share",
            "--ro-bind", "/usr/include", "/usr/include", "--ro-bind-try", "/usr/libexec", "/usr/libexec",
            "--ro-bind-try", "/etc/alternatives", "/etc/alternatives",
            "--ro-bind-try", "/etc/ld.so.cache", "/etc/ld.so.cache",
            "--ro-bind-try", "/etc/fonts", "/etc/fonts", "--ro-bind-try", "/etc/matplotlibrc", "/etc/matplotlibrc",
            "--symlink", "usr/bin", "/bin", "--symlink", "usr/lib", "/lib",
            "--symlink", "usr/lib64", "/lib64", "--proc", "/proc", "--dev", "/dev",
            "--size", str(128 * MIB), "--tmpfs", "/tmp",
            "--size", str(512 * MIB), "--tmpfs", "/work",
            "--ro-bind", str(directory / "inputs"), "/inputs",
            "--ro-bind", str(directory / "program.sh"), "/program.sh",
            "--ro-bind", str(Path(__file__).with_name("guest.py").absolute()), "/guest.py"]
    for k, v in dict(PATH="/usr/bin:/bin", HOME="/tmp", USER="researcher",
                     LANG="C.UTF-8", LC_ALL="C.UTF-8", TZ="UTC", PYTHONDONTWRITEBYTECODE="1",
                     PYTHONNOUSERSITE="1", MPLBACKEND="Agg", MPLCONFIGDIR="/tmp/matplotlib",
                     OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="2", MKL_NUM_THREADS="1",
                     WB_RESULTS="/work/results").items():
        argv.extend(("--setenv", k, v))
    return argv + ["--chdir", "/work", "--", "/usr/bin/python3", "-IB", "/guest.py"]


def calculate(script, staged, seconds, stop, *, recheck=None):
    need(type(seconds) is int and 1 <= seconds <= 43200)
    need(type(script) is str and 0 < len(script.encode()) <= 65536 and "\0" not in script)
    need(len(staged) <= 1024 and sum(map(len, staged.values())) <= 16 * MIB)
    with tempfile.TemporaryDirectory(prefix="wb-project-inputs-") as name:
        folder = Path(name)
        inp = folder / "inputs"
        inp.mkdir(mode=0o700)
        for key, raw in staged.items():
            path = PurePosixPath(key)
            need(not path.is_absolute() and path.parts and str(path) == key and
                 all(p not in ("..", "external_references", "quarantine", "test-evidence-quarantine")
                     and not p.startswith(".") for p in path.parts) and path.parts[0] != "results")
            target = inp / path
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as file:
                file.write(raw)
        (folder / "program.sh").write_bytes(script.encode())
        if recheck:
            recheck()
        need(not stop.is_set(), "Cancelled before execution.")
        end = time.monotonic() + seconds
        raw = bytearray()
        # The guest can only return one bounded document. Do not pipe its
        # environment, interpreter tracebacks or local paths to the caller.
        with subprocess.Popen(command(folder, seconds), cwd=folder, stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, close_fds=True,
                              start_new_session=True, env={"PATH":"/usr/bin:/bin", "LC_ALL":"C.UTF-8"}) as proc:
            try:
                with selectors.DefaultSelector() as selector:
                    selector.register(proc.stdout, selectors.EVENT_READ)
                    selector.register(proc.stderr, selectors.EVENT_READ)
                    while selector.get_map() or proc.poll() is None:
                        need(not stop.is_set(), "Cancelled by the researcher.")
                        need(time.monotonic() < end, "The project calculation reached its declared elapsed-time limit.")
                        for ready, _ in selector.select(0.10):
                            chunk = os.read(ready.fd, 65536)
                            if not chunk:
                                selector.unregister(ready.fd)
                            elif ready.fileobj is proc.stdout:
                                raw.extend(chunk)
                                need(len(raw) <= OUTPUT_LIMIT, "Worker reply exceeded the artifact budget.")
                    need(proc.wait() == 0, "Isolated worker unavailable or failed during collection. No result claimed.")
            finally:
                if proc.poll() is None:
                    try:
                        os.killpg(proc.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    proc.wait()
        return decode(raw)

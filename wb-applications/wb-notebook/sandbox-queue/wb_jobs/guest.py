"""Disposable part of one project calculation. Runs inside the isolated working copy."""
import base64
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys

# The parent treats this entire response as untrusted, including file names.
MIB = 1024 * 1024
LIMIT = 4 * MIB
LOG = 48 * 1024
WORK = Path("/work")


def collect():
    shutil.copytree("/inputs", WORK, dirs_exist_ok=True, copy_function=shutil.copyfile)
    output = WORK / "results"
    output.mkdir()
    with subprocess.Popen(["/bin/bash", "-eo", "pipefail", "/program.sh"], cwd=WORK,
                          stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, close_fds=True) as proc:
        # Keep a bounded tail, even for programs with very long lines.
        tail = b""
        count = 0
        while chunk := proc.stdout.read(32768):
            count += len(chunk)
            tail = (tail + chunk)[-LOG:]
        status = proc.wait()
    files, note = {}, ""
    if status == 0:
        total = 0
        with os.scandir(output) as entries:
            for item in entries:
                info = item.stat(follow_symlinks=False)
                if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or len(files) >= 16
                        or info.st_size > LIMIT - total):
                    note = "Use up to 16 ordinary result files totalling at most 4 MiB."
                    break
                fd = os.open(item.path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
                with os.fdopen(fd, "rb") as f:
                    if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
                        raise ValueError("Unexpected result type.")
                    raw = f.read(LIMIT-total+1)
                if len(raw) != info.st_size:
                    note = "A result changed during collection."
                    break
                total += len(raw)
                files[item.name] = base64.b64encode(raw).decode("ascii")
    print(json.dumps(dict(code=status, stdout=tail.decode("utf-8", "replace"),
                          bytes_seen=count, files=files if not note else {}, note=note),
                     ensure_ascii=True, separators=(",", ":")))


if __name__ == "__main__":
    if not sys.flags.isolated or Path.cwd() != WORK or not Path("/program.sh").is_file():
        raise SystemExit("Use the configured worker.")
    collect()

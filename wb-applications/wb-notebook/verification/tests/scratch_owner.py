"""One disposable test owner. Never interpret browser or model content as a program."""
from difflib import unified_diff
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import json

from wb_python.workspace_discovery import WorkspaceDiscovery
from wb_python.workspace_execution import execute


class ScratchOwner:
    text = "def estimate(values):\n    return sum(values)\n"
    command = """set -eu
sed -i 's|return sum(values)$|return sum(values) / len(values)|' estimator.py
python3 -B -c 'from estimator import estimate; assert estimate([2,4,9])==5; print("mean = 5")'
"""

    def __init__(self):
        self.done = {}
        self.starts = 0

    def __call__(self, step, *, principal, target, notebook, **intent):
        assert principal == "user-test" and target["profile"] == "host"
        assert notebook["path"] == "visits.ipynb"
        base = sha256(self.text.encode()).hexdigest()
        receipt = (target["thread"], notebook["revision"], intent.get("operation"))
        if step == "status":
            return self.done[receipt]
        plan = dict(owner="fixture", workspace="isolated sample", inputs="estimator.py", base_sha256=base,
                    tools="sed, Python", scope="scratch-only", verification="mean of 2, 4 and 9 must be 5",
                    missing="source withheld" if intent["question"] != "Check the sample mean" else "")
        if step == "preview":
            return plan
        assert step == "start" and intent["plan"] == plan and not plan["missing"]
        if receipt in self.done:
            return self.done[receipt]
        self.starts += 1
        with TemporaryDirectory() as td:
            root = Path(td)
            original = root / "estimator.py"
            original.write_text(self.text)
            directory = root / "private"
            directory.mkdir(mode=0o700)
            info = directory.stat()
            log = []
            session = SimpleNamespace(directory=directory, _directory_identity=(info.st_dev, info.st_ino),
                                      record=lambda k,v: log.append(k))
            wb = SimpleNamespace(workspace=root, check_path=lambda path, disclosure: None)
            discovery = WorkspaceDiscovery(wb, [Path("estimator.py")], [Path("private")], (".py",))
            result = execute(session, discovery, "mean", json.dumps(["estimator.py"]), self.command, 10)
            assert result["status"] == "passed" and result["output"].strip() == "mean = 5", result
            assert original.read_text() == self.text and len(log) == 2
            changed = directory / "execution/mean/work/estimator.py"
            diff = "".join(unified_diff(self.text.splitlines(True), changed.read_text().splitlines(True),
                                       fromfile="base/estimator.py", tofile="work/estimator.py"))
            self.done[receipt] = dict(state="completed", operation=intent["operation"], base_sha256=base,
                                      diff=diff, verification=result["output"].strip())
        return self.done[receipt]

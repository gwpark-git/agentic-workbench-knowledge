"""Verify the extracted application and its Notebook source inventory. Python 3.11+."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import stat
import sys
import tomllib

MANIFEST = "DISTRIBUTION_MANIFEST.json"


def required(condition, reason):
    if not condition:
        raise ValueError(reason)


def checksum(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def inspect(root):
    """Include dotfiles. Allow a repository's own top-level Git metadata only."""
    found = {}
    seen = set()
    for folder, dirs, names in os.walk(root, followlinks=False, onerror=refuse):
        if Path(folder) == root and ".git" in dirs:
            required(not (root / ".git").is_symlink(), "Unexpected Git link")
            dirs.remove(".git")
        for part in dirs + names:
            path = Path(folder, part)
            name = path.relative_to(root).as_posix()
            required(part.casefold() != ".git" and "\\" not in part and name.casefold() not in seen,
                     f"Ambiguous or nested path {name!r}")
            seen.add(name.casefold())
            mode = path.lstat().st_mode
            if stat.S_ISDIR(mode):
                continue
            required(stat.S_ISREG(mode), f"Unexpected link or special file {name!r}")
            if name != MANIFEST:
                found[name] = (path.stat().st_size, checksum(path), "100755" if mode & 0o111 else "100644")
    return found


def refuse(error):
    raise error


def check(root, schema):
    actual = inspect(root)
    manifest = json.loads((root / MANIFEST).read_bytes())
    required(set(manifest) == {"schema", "entries"} and manifest["schema"] == schema, "Unexpected manifest")
    expected = {}
    for item in manifest["entries"]:
        required(set(item) == {"path", "bytes", "mode", "sha256"}, "Unexpected record fields")
        key = item["path"]
        name = PurePosixPath(key)
        required(str(name) == key and not name.is_absolute() and ".." not in name.parts and
                 key not in expected and key in actual, f"Missing or invalid member {key!r}")
        expected[key] = (item["bytes"], item["sha256"], item["mode"])
        required(expected[key][:2] == actual[key][:2], f"Content changed in {key}")
        if os.name == "posix":
            required(expected[key][2] == actual[key][2], f"Executable mode changed in {key}")
    required(expected and set(actual) == set(expected), f"Unexpected member {sorted(set(actual) - set(expected))[:2]}")
    return len(expected)


def verify():
    root = Path(__file__).resolve().parent
    outer = check(root, "wb.notebook.handover.v1")
    inner = check(root / "notebook", "wb.notebook.distribution.v1")
    for folder, dist, py, web in [("notebook", "wb-notebook", "0.8.0rc8", "0.8.0-rc.8"),
                                  ("org-viewer", "wb-org-reader", "0.3.1", "0.3.1")]:
        base = root / folder
        project = tomllib.loads((base / "pyproject.toml").read_text(encoding="utf-8"))["project"]
        assets = base / "labextension"
        package = json.loads((assets / "package.json").read_bytes())
        required((project["name"], project["version"], package["name"], package["version"]) ==
                 (dist, py, dist, web), f"Edition mismatch in {folder}")
        entry = package["jupyterlab"]["_build"]["load"]
        required(entry in {p.relative_to(assets).as_posix() for p in (assets / "static").glob("remoteEntry.*.js")},
                 f"Missing browser entry in {folder}")
    print(f"Verified {outer} application files including the inventory for {inner} Notebook files.")
    print("Application manifest SHA-256", checksum(root / MANIFEST))
    print("Use a trusted copy of this digest for source identity. No installation or service check was performed.")


if __name__ == "__main__":
    try:
        verify()
    except (OSError, KeyError, TypeError, ValueError) as error:
        sys.exit(f"Verification failed. {error}")

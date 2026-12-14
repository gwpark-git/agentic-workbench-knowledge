"""Prepare the pinned Agentic Workbench sources. See INSTALL.md before use."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
if sys.version_info < (3, 11):
    sys.exit("Use Python 3.11 or later.")
import tomllib

ROOT = Path(__file__).resolve().parent
REPOS = ("wb-plugins", "wb-templates")
APPS = {"wb-client": ".", "wb-notebook": "notebook"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def fingerprint(folder):
    """Hash sorted relative POSIX names, executable flags and exact file bytes."""
    require(folder.is_dir() and not folder.is_symlink(), f"Expected directory: {folder}")
    digest = hashlib.sha256()

    def fail(error):
        raise error

    files = []
    for base, dirs, names in os.walk(folder, onerror=fail):
        for name in dirs + names:
            path = Path(base, name)
            require(not path.is_symlink(), f"Unexpected link: {path}")
            if name in names:
                require(path.is_file(), f"Unexpected file type: {path}")
                if name != ".DS_Store":
                    files.append(path.relative_to(folder).as_posix())
    for name in sorted(files):
        path = folder / name
        digest.update(name.encode("utf-8") + b"\0")
        digest.update(b"x" if path.stat().st_mode & 0o111 else b"-")
        with path.open("rb") as stream:
            digest.update(hashlib.file_digest(stream, "sha256").digest())
    return digest.hexdigest()


def verify(path, expected):
    require(fingerprint(path) == expected, f"Source mismatch in {path}. Keep local edits and use a fresh directory.")


def fetch(name, pin, stage):
    """Export a detached commit without leaving a nested Git repository."""
    git = ["git", "-c", "core.hooksPath=/dev/null", "-c", "core.autocrlf=false",
           "-c", "core.symlinks=true", "-c", "http.followRedirects=false"]
    repo = stage / (name + ".git")
    target = stage / name
    target.mkdir()
    subprocess.run(git + ["init", "-q", "--bare", "--template=", str(repo)], check=True)
    git += ["--git-dir", str(repo)]
    subprocess.run(git + ["fetch", "--no-tags", "--depth=1", pin["repository"], pin["commit"]], check=True)
    got = subprocess.check_output(git + ["rev-parse", "FETCH_HEAD^{commit}"], text=True).strip()
    require(got == pin["commit"], f"Wrong revision for {name}")
    subprocess.run(git + ["--work-tree", str(target), "read-tree", "--reset", "-u", got], check=True)
    verify(target, pin["sha256"])
    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--version", action="store_true", help="show the main release version and date offline")
    group.add_argument("--check", action="store_true", help="verify local sources offline")
    group.add_argument("--plan", choices=("minimum", "normal"),
                       help="verify offline and run the reviewed Installer's first-use preview")
    args = parser.parse_args()
    require(os.name == "posix", "Use Python 3.11+ on POSIX")
    release = json.loads((ROOT / "releases.json").read_bytes())
    version = release["version"]
    require(isinstance(version, str) and re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version),
            "Expected a three-part Workbench version in releases.json")
    edition = f"Agentic Workbench {version} ({release['release']})"
    if args.version:
        print(edition)
        return 0
    repos = release["repositories"]
    require(release["schema"] == 1 and set(repos) == set(REPOS)
            and set(release["bundled"]) == set(APPS), "Unexpected release layout")
    apps = ROOT / "wb-applications"
    verify(apps, release["applications_sha256"])
    for name, subdir in APPS.items():
        project = tomllib.loads((apps / name / subdir / "pyproject.toml").read_text("utf-8"))["project"]
        require((project["name"], project["version"]) == (name, release["bundled"][name]),
                f"Incorrect bundled edition: {name}")
    missing = []
    for name in REPOS:
        pin = repos[name]
        require(pin["repository"] == f"https://github.com/gwpark-git/{name}.git"
                and re.fullmatch("[0-9a-f]{40}", pin["commit"])
                and re.fullmatch("[0-9a-f]{64}", pin["sha256"]), f"Invalid pin for {name}")
        if os.path.lexists(ROOT / name):
            verify(ROOT / name, pin["sha256"])
        else:
            missing.append(name)
    if missing:
        require(not (args.check or args.plan), "Missing " + ", ".join(missing) + ". Run bootstrap.py first.")
        with tempfile.TemporaryDirectory(dir=ROOT) as temp:
            # Verify all transfers before placing anything beside the applications.
            staged = {name: fetch(name, repos[name], Path(temp)) for name in missing}
            for name, folder in staged.items():
                dest = ROOT / name
                require(not os.path.lexists(dest), f"Destination appeared during fetch: {dest}")
                folder.rename(dest)
    print(f"Verified sources for {edition}. No installation or service activation.", flush=True)
    if args.plan:
        tool = ROOT / "wb-plugins/wb-plugin-installer/scripts/plugin_installer.py"
        return subprocess.call([sys.executable, "-IB", str(tool), "start", "--root", str(apps),
                                "--scope", "wb-applications", "--mode", args.plan], cwd=ROOT)
    print("Read INSTALL.md before planning. Choose --plan minimum or --plan normal after review.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError) as error:
        sys.exit(f"Bootstrap stopped: {error}")

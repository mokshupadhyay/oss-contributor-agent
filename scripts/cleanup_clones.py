#!/usr/bin/env python3
"""Free disk space by removing clones whose work is all on a remote.

Usage: cleanup_clones.py [DIR] [--delete]

Without --delete it only reports. A clone is kept when it has modified files,
untracked files (build folders aside), stashes, or commits that are on no
remote branch. Folders that are not plain git clones are always kept.
"""
import argparse
import os
import shutil
import subprocess
import sys

from ghlib import agent_home

IGNORED_UNTRACKED = ("node_modules/", "vendor/", ".venv/", "target/", "dist/", "build/", "__pycache__/")


def _git(args, cwd):
    proc = subprocess.run(["git"] + args, cwd=cwd, capture_output=True, text=True)
    return proc.stdout if proc.returncode == 0 else None


def local_only_work(path):
    """Return the reasons a clone still holds work that exists nowhere else."""
    reasons = []
    status = _git(["status", "--porcelain"], path)
    if status is None:
        return ["git status failed"]
    for line in status.splitlines():
        name = line[3:]
        if line.startswith("??"):
            if not name.startswith(IGNORED_UNTRACKED) and "untracked files" not in reasons:
                reasons.append("untracked files")
        elif "modified files" not in reasons:
            reasons.append("modified files")
    if (_git(["log", "--branches", "--not", "--remotes", "--oneline", "-1"], path) or "").strip():
        reasons.append("commits on no remote")
    if (_git(["stash", "list"], path) or "").strip():
        reasons.append("stashes")
    return reasons


def size_mb(path):
    out = subprocess.run(["du", "-sk", path], capture_output=True, text=True).stdout.split()
    return int(out[0]) / 1024.0 if out else 0.0


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("directory", nargs="?", default=os.path.join(agent_home(), "work"))
    parser.add_argument("--delete", action="store_true")
    args = parser.parse_args()
    root = os.path.realpath(args.directory)
    if not os.path.isdir(root) or root in ("/", os.path.expanduser("~")):
        sys.exit("refusing to scan " + root)
    freed = kept_mb = 0.0
    for name in sorted(os.listdir(root)):
        path = os.path.join(root, name)
        if os.path.islink(path) or not os.path.isdir(os.path.join(path, ".git")):
            continue
        reasons = local_only_work(path)
        megabytes = size_mb(path)
        if reasons:
            kept_mb += megabytes
            print("keep    %-40s %7.0f MB  %s" % (name, megabytes, ", ".join(reasons)))
            continue
        freed += megabytes
        if args.delete:
            shutil.rmtree(path)
        print("%s %-40s %7.0f MB" % ("deleted" if args.delete else "clean  ", name, megabytes))
    print("\n%s %.1f GB; kept %.1f GB with local-only work"
          % ("freed" if args.delete else "would free", freed / 1024, kept_mb / 1024))


if __name__ == "__main__":
    main()

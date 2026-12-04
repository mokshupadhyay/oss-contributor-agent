#!/usr/bin/env python3
"""Create the agent home and its config file, and check the tools it needs.

Usage:
  setup.py --check
  setup.py --profile drafter [--attribution none|disclose] [--exclude-owner ORG ...]
           [--max-open 20] [--max-new-per-day 5] [--force]

The agent home (default ~/.oss-agent, or $OSS_AGENT_HOME) holds:
  config.json        who you are on GitHub, the permission profile, the limits
  state/ledger.jsonl what happened to each pull request, with points
  state/STATE.md     the agent's running notes, read at the start of every tick
  state/goal.json    the current goal (written by goal.py)
  work/              the clones

Nothing here is a secret. The agent uses the `gh` login you already have and
never stores a token.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys

from ghlib import agent_home

PROFILES = ("observer", "drafter", "contributor", "autonomous")


def tool_report():
    report = {}
    for tool in ("git", "gh", "python3"):
        report[tool] = bool(shutil.which(tool))
    login = ""
    if report["gh"]:
        proc = subprocess.run(["gh", "api", "user", "--jq", ".login"], capture_output=True, text=True)
        login = proc.stdout.strip() if proc.returncode == 0 else ""
    report["gh_login"] = login
    name = subprocess.run(["git", "config", "user.name"], capture_output=True, text=True).stdout.strip()
    email = subprocess.run(["git", "config", "user.email"], capture_output=True, text=True).stdout.strip()
    report["git_identity_set"] = bool(name and email)
    return report


def build_config(login, profile, attribution, exclude, max_open, max_new):
    if profile not in PROFILES:
        raise ValueError("profile must be one of: " + ", ".join(PROFILES))
    if attribution not in ("none", "disclose"):
        raise ValueError("attribution must be 'none' or 'disclose'")
    return {
        "github_user": login,
        "profile": profile,
        "attribution": attribution,
        "exclude_owners": list(exclude),
        "limits": {
            "max_open_prs": max_open,
            "max_new_prs_per_day": max_new,
            "max_open_prs_per_repo": 1,
            "score_threshold": 12,
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--check", action="store_true", help="only report the tools; write nothing")
    parser.add_argument("--profile", default="drafter", choices=PROFILES)
    parser.add_argument("--attribution", default="none", choices=("none", "disclose"))
    parser.add_argument("--exclude-owner", action="append", default=[])
    parser.add_argument("--max-open", type=int, default=20)
    parser.add_argument("--max-new-per-day", type=int, default=5)
    parser.add_argument("--force", action="store_true", help="overwrite an existing config")
    args = parser.parse_args()

    report = tool_report()
    if args.check:
        print(json.dumps(report, indent=1))
        return 0
    missing = [tool for tool in ("git", "gh", "python3") if not report[tool]]
    if missing:
        sys.exit("missing tools: " + ", ".join(missing))
    if not report["gh_login"]:
        sys.exit("`gh` is not signed in. Run `gh auth login` yourself, then run setup again.")
    if not report["git_identity_set"]:
        sys.exit("git user.name / user.email are not set. Set them yourself; the agent never changes git config.")

    home = agent_home()
    path = os.path.join(home, "config.json")
    if os.path.exists(path) and not args.force:
        sys.exit("%s already exists. Pass --force to replace it." % path)
    for sub in ("state", "work"):
        os.makedirs(os.path.join(home, sub), exist_ok=True)
    config = build_config(report["gh_login"], args.profile, args.attribution, args.exclude_owner,
                          args.max_open, args.max_new_per_day)
    with open(path, "w") as handle:
        json.dump(config, handle, indent=2)
        handle.write("\n")
    state = os.path.join(home, "state", "STATE.md")
    if not os.path.exists(state):
        with open(state, "w") as handle:
            handle.write("# Agent state\n\nNo goal yet. Start one with /oss-contributor:run.\n")
    print("wrote %s (profile: %s, GitHub user: %s)" % (path, args.profile, report["gh_login"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())

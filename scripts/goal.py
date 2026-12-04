#!/usr/bin/env python3
"""Set, show or clear the agent's goal: a start point and an end point.

Usage:
  goal.py set [--merged N] [--until YYYY-MM-DD] [--focus "go cli tools"] [--note "..."]
  goal.py show      # progress, and whether the goal is done
  goal.py clear

A goal ends when the number of pull requests merged since it started reaches
--merged, or the date passes --until, whichever comes first. With neither, the
goal is "keep the open pull requests healthy" and never ends on its own.
Merges are counted from the ledger (score.py event ... merged).
"""
import argparse
import json
import os
import sys
from datetime import datetime, timezone

from ghlib import agent_home
from score import read_ledger

STAMP = "%Y-%m-%dT%H:%M:%SZ"


def goal_path():
    return os.path.join(agent_home(), "state", "goal.json")


def progress(goal, events, now):
    """Return the goal's status given ledger events and the current time."""
    merged = sum(1 for e in events if e["event"] == "merged" and e["at"] >= goal["started_at"])
    target, until = goal.get("merged"), goal.get("until")
    reached = target is not None and merged >= target
    expired = until is not None and now.strftime("%Y-%m-%d") > until
    return {"merged_since_start": merged, "target_merged": target, "until": until,
            "focus": goal.get("focus"), "started_at": goal["started_at"],
            "done": bool(reached or expired),
            "reason": "target reached" if reached else ("deadline passed" if expired else "")}


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    setter = sub.add_parser("set")
    setter.add_argument("--merged", type=int)
    setter.add_argument("--until")
    setter.add_argument("--focus", default="")
    setter.add_argument("--note", default="")
    sub.add_parser("show")
    sub.add_parser("clear")
    args = parser.parse_args()
    path = goal_path()
    now = datetime.now(timezone.utc)
    if args.command == "set":
        if args.until:
            datetime.strptime(args.until, "%Y-%m-%d")
        if args.merged is not None and args.merged < 1:
            sys.exit("--merged must be 1 or more")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        goal = {"started_at": now.strftime(STAMP), "merged": args.merged, "until": args.until,
                "focus": args.focus, "note": args.note}
        with open(path, "w") as handle:
            json.dump(goal, handle, indent=2)
            handle.write("\n")
        print(json.dumps(goal))
    elif args.command == "show":
        if not os.path.exists(path):
            print(json.dumps({"goal": None}))
            return
        with open(path) as handle:
            goal = json.load(handle)
        print(json.dumps(progress(goal, read_ledger(), now)))
    else:
        if os.path.exists(path):
            os.remove(path)
        print(json.dumps({"goal": None}))


if __name__ == "__main__":
    main()

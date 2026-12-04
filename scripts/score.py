#!/usr/bin/env python3
"""Points for and against: decide whether a fix is worth a pull request, and
keep a per-repository record of how past pull requests went.

Usage:
  score.py candidate --signals reproduced regression_test suite_passes small_diff ...
  score.py event owner/repo merged [--pr 12] [--note "..."]
  score.py repos            # repository scores, best first
  score.py signals          # list every signal and event with its points

The numbers are in docs/SCORING.md. Change them there and here together.
"""
import argparse
import json
import os
import sys
from datetime import datetime, timezone

from ghlib import agent_home, load_config

# Before a pull request: is this fix good enough to spend a maintainer's time?
REQUIRED = ("reproduced", "regression_test", "suite_passes")
BLOCKERS = ("duplicate", "rule_blocker", "open_pr_in_repo", "unverified_claim")
CANDIDATE_POINTS = {
    "reproduced": 5,          # the bug shows on the upstream default branch, with real output
    "regression_test": 5,     # a test fails before the fix and passes after it
    "suite_passes": 3,        # the repository's own tests and linters pass
    "fast_repo": 3,           # outside pull requests merge in 72 hours or less (median)
    "user_visible": 3,        # wrong result, crash or data loss a user would hit
    "confirmed_issue": 3,     # a maintainer confirmed the issue
    "small_diff": 2,          # about 50 changed lines or fewer, three files or fewer
    "docs_match": 1,          # the documentation already promises the fixed behaviour
    "changes_public_output": -4,   # changes a public format or default
    "maybe_by_design": -6,    # the current behaviour may be deliberate
    "no_real_user": -3,       # found only by reading code; nobody is known to hit it
    "large_diff": -3,
    "duplicate": -100,
    "rule_blocker": -100,     # AI ban, unsigned CLA, issue-first rule not met, ...
    "open_pr_in_repo": -100,  # one open pull request per repository
    "unverified_claim": -100,  # the pull request text says something that was not measured
}
DEFAULT_THRESHOLD = 12

# After a pull request: what happened, and what it says about the repository and about us.
EVENT_POINTS = {
    "merged": 10,
    "merged_within_24h": 2,
    "approved": 3,
    "maintainer_thanks": 1,
    "changes_requested": -1,        # normal review, small cost
    "closed_fixed_by_maintainer": -1,   # the bug was real; they fixed it their own way
    "our_ci_failure": -3,           # a check failed because of our change
    "closed_by_design": -4,
    "wrong_claim_corrected": -5,    # we had to correct something we wrote
    "closed_duplicate": -6,
    "rule_violation": -15,          # we broke a contribution rule
    "spam_complaint": -30,          # a maintainer said the pull requests are unwelcome
}
COOLDOWN_AT = -10
BLOCK_EVENTS = ("spam_complaint", "rule_violation")


def score_candidate(signals, threshold=DEFAULT_THRESHOLD):
    """Return a decision for a candidate fix. Unknown signals are an error."""
    unknown = [s for s in signals if s not in CANDIDATE_POINTS]
    if unknown:
        raise ValueError("unknown signals: " + ", ".join(unknown))
    signals = list(dict.fromkeys(signals))
    total = sum(CANDIDATE_POINTS[s] for s in signals)
    missing = [s for s in REQUIRED if s not in signals]
    blockers = [s for s in BLOCKERS if s in signals]
    if blockers:
        decision, why = "drop", "blocked by: " + ", ".join(blockers)
    elif missing:
        decision, why = "not_ready", "missing required evidence: " + ", ".join(missing)
    elif total < threshold:
        decision, why = "hold", "score %d is under the threshold %d" % (total, threshold)
    else:
        decision, why = "go", "score %d meets the threshold %d" % (total, threshold)
    return {"score": total, "decision": decision, "why": why, "signals": signals}


def repo_scores(events):
    """Fold ledger events into {repo: {score, events, blocked, cooldown}}."""
    repos = {}
    for event in events:
        entry = repos.setdefault(event["repo"], {"score": 0, "events": 0, "blocked": False})
        entry["score"] += EVENT_POINTS.get(event["event"], 0)
        entry["events"] += 1
        if event["event"] in BLOCK_EVENTS:
            entry["blocked"] = True
    for entry in repos.values():
        entry["cooldown"] = entry["blocked"] or entry["score"] <= COOLDOWN_AT
    return repos


def ledger_path():
    return os.path.join(agent_home(), "state", "ledger.jsonl")


def read_ledger(path=None):
    path = path or ledger_path()
    if not os.path.exists(path):
        return []
    with open(path) as handle:
        return [json.loads(line) for line in handle if line.strip()]


def append_event(repo, event, pr=None, note="", path=None):
    if event not in EVENT_POINTS:
        raise ValueError("unknown event: " + event)
    path = path or ledger_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    row = {"at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "repo": repo,
           "event": event, "pr": pr, "note": note, "points": EVENT_POINTS[event]}
    with open(path, "a") as handle:
        handle.write(json.dumps(row) + "\n")
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    cand = sub.add_parser("candidate")
    cand.add_argument("--signals", nargs="+", required=True)
    cand.add_argument("--threshold", type=int,
                      default=(load_config().get("limits") or {}).get("score_threshold", DEFAULT_THRESHOLD))
    event = sub.add_parser("event")
    event.add_argument("repo")
    event.add_argument("event")
    event.add_argument("--pr", type=int)
    event.add_argument("--note", default="")
    sub.add_parser("repos")
    sub.add_parser("signals")
    args = parser.parse_args()
    try:
        if args.command == "candidate":
            result = score_candidate(args.signals, args.threshold)
            print(json.dumps(result))
            sys.exit(0 if result["decision"] == "go" else 3)
        elif args.command == "event":
            print(json.dumps(append_event(args.repo, args.event, args.pr, args.note)))
        elif args.command == "repos":
            rows = sorted(repo_scores(read_ledger()).items(), key=lambda kv: -kv[1]["score"])
            for repo, entry in rows:
                flag = " BLOCKED" if entry["blocked"] else (" cooldown" if entry["cooldown"] else "")
                print("%5d  %-40s %d events%s" % (entry["score"], repo, entry["events"], flag))
        else:
            for title, table in (("candidate signals", CANDIDATE_POINTS), ("outcome events", EVENT_POINTS)):
                print(title)
                for name, points in sorted(table.items(), key=lambda kv: -kv[1]):
                    print("  %+5d  %s" % (points, name))
    except ValueError as error:
        sys.stderr.write(str(error) + "\n")
        sys.exit(2)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Sweep every unmerged pull request of the user and say what each one needs.

Usage: sweep_prs.py [--user LOGIN] [--json] [--include-closed]

Buckets:
  changes_requested  a maintainer asked for changes (may be stale: check dates)
  needs_reply        a human spoke after our last word (read it: it may need no answer)
  real_ci_failure    a check failed that is not known noise
  conflict           the branch no longer merges cleanly
  approved           approved, waiting for the merge
  waiting            nothing to do
  closed             closed without merging (shown with the last human comment)
"""
import argparse
import json
import re
import sys

from ghlib import die, is_bot, load_config, scope_query, search_prs

# Checks that fail for reasons a contributor cannot fix from a fork.
NOISE_CHECKS = re.compile(
    r"vercel|netlify|codecov|coveralls|cla|license/|deploy|preview|chromatic|socket|sonar|"
    r"semantic pull request|labeler|labels|size-limit|argos|percy|changeset", re.I)

FIELDS = """repository{nameWithOwner} number title state url reviewDecision mergeable updatedAt
  comments(last:8){nodes{author{login __typename} createdAt body}}
  reviews(last:6){nodes{author{login __typename} state submittedAt body}}
  reviewThreads(first:20){nodes{isResolved isOutdated
    comments(last:2){nodes{author{login __typename} createdAt body path}}}}
  commits(last:1){nodes{commit{committedDate statusCheckRollup{state
    contexts(first:40){nodes{__typename ... on CheckRun{name conclusion}
      ... on StatusContext{context state}}}}}}}"""


def _human(author, user):
    if not author:
        return False
    login = author.get("login", "")
    return login.lower() != user.lower() and not is_bot(login, author.get("__typename", ""))


def failing_checks(pr):
    """Return (real, noise) lists of failing check names."""
    real, noise = [], []
    nodes = (pr.get("commits") or {}).get("nodes") or []
    rollup = (nodes[0]["commit"].get("statusCheckRollup") or {}) if nodes else {}
    for ctx in ((rollup.get("contexts") or {}).get("nodes") or []):
        name = ctx.get("name") or ctx.get("context") or ""
        state = (ctx.get("conclusion") or ctx.get("state") or "").upper()
        if state in ("FAILURE", "ERROR", "TIMED_OUT", "STARTUP_FAILURE"):
            (noise if NOISE_CHECKS.search(name) else real).append(name)
    return real, noise


def classify(pr, user):
    """Return a dict with the bucket and the evidence for one pull request."""
    comments = [c for c in pr["comments"]["nodes"] if c]
    reviews = [r for r in pr["reviews"]["nodes"] if r]
    ours = [c["createdAt"] for c in comments if (c.get("author") or {}).get("login", "").lower() == user.lower()]
    nodes = (pr.get("commits") or {}).get("nodes") or []
    if nodes:
        ours.append(nodes[0]["commit"].get("committedDate") or "")
    last_ours = max([stamp for stamp in ours if stamp] or [""])

    human_comments = [c for c in comments if _human(c.get("author"), user)]
    human_reviews = [r for r in reviews if _human(r.get("author"), user)
                     and (r.get("body") or r.get("state") != "COMMENTED")]
    open_threads = []
    for thread in pr["reviewThreads"]["nodes"]:
        if thread["isResolved"] or thread["isOutdated"]:
            continue
        last = [c for c in thread["comments"]["nodes"] if c][-1:]
        if last and _human(last[0].get("author"), user):
            open_threads.append(last[0])

    newest_human = max(
        [c["createdAt"] for c in human_comments]
        + [r.get("submittedAt") or "" for r in human_reviews]
        + [t.get("createdAt") or "" for t in open_threads] or [""])
    unanswered = bool(newest_human) and newest_human > last_ours
    real, noise = failing_checks(pr)

    if pr["state"] == "CLOSED":
        bucket = "closed"
    elif pr.get("reviewDecision") == "CHANGES_REQUESTED":
        bucket = "changes_requested"
    elif pr.get("mergeable") == "CONFLICTING":
        bucket = "conflict"  # nothing can merge until this is fixed, even an approved one
    elif pr.get("reviewDecision") == "APPROVED" and not open_threads:
        bucket = "approved"  # the approval note is still shown as the last comment
    elif unanswered or open_threads:
        bucket = "needs_reply"
    elif real:
        bucket = "real_ci_failure"
    else:
        bucket = "waiting"

    last_word = ""
    if human_comments:
        last = human_comments[-1]
        last_word = "%s: %s" % (last["author"]["login"], " ".join((last.get("body") or "").split())[:240])
    return {
        "pr": "%s#%s" % (pr["repository"]["nameWithOwner"], pr["number"]),
        "url": pr["url"], "title": pr["title"], "bucket": bucket,
        "stale_request": bucket == "changes_requested" and not unanswered and not open_threads,
        "conflict": pr.get("mergeable") == "CONFLICTING",
        "real_failures": real, "noise_failures": noise,
        "open_threads": [{"by": t["author"]["login"], "path": t.get("path"),
                          "text": " ".join((t.get("body") or "").split())[:240]} for t in open_threads],
        "last_human_comment": last_word,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--user")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--include-closed", action="store_true")
    args = parser.parse_args()
    config = load_config()
    user = args.user or config.get("github_user") or die("no --user and no github_user in config")
    base = scope_query(user, config.get("exclude_owners"))
    queries = [base + " is:open"] + ([base + " is:closed is:unmerged"] if args.include_closed else [])
    results = [classify(pr, user) for query in queries for pr in search_prs(query, FIELDS)]
    if args.json:
        json.dump(results, sys.stdout, indent=1)
        return
    order = ["changes_requested", "needs_reply", "real_ci_failure", "conflict", "approved", "closed", "waiting"]
    print("%d unmerged pull requests" % len(results))
    for bucket in order:
        rows = [r for r in results if r["bucket"] == bucket]
        if not rows:
            continue
        print("\n== %s (%d)" % (bucket, len(rows)))
        if bucket == "waiting":
            continue
        for row in rows:
            note = " (stale: answered, waiting for re-review)" if row["stale_request"] else ""
            print("%s%s  %s" % (row["pr"], note, row["title"][:70]))
            for thread in row["open_threads"][:3]:
                print("   thread %s (%s): %s" % (thread["by"], thread["path"], thread["text"][:160]))
            if row["last_human_comment"]:
                print("   last: " + row["last_human_comment"][:200])
            if row["real_failures"]:
                print("   failing: " + ", ".join(row["real_failures"][:5]))


if __name__ == "__main__":
    main()

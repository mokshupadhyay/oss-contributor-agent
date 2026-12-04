#!/usr/bin/env python3
"""Rank repositories by how quickly they merge pull requests from outside contributors.

Usage:
  scan_repos.py --repos owner/a owner/b ...
  scan_repos.py --topic cli --language go --min-stars 300 --limit 40

A repository is worth an outside contributor's time when maintainers have
recently merged pull requests from several outside authors, and did so fast.
Output: one JSON object per line, best first.
"""
import argparse
import json
import statistics
import sys
from datetime import datetime, timedelta, timezone

from ghlib import gh, graphql, is_bot

OUTSIDE = {"CONTRIBUTOR", "FIRST_TIME_CONTRIBUTOR", "FIRST_TIMER", "NONE"}
QUERY = """query($owner:String!,$name:String!){repository(owner:$owner,name:$name){
  isArchived isFork stargazerCount licenseInfo{spdxId}
  pullRequests(states:MERGED,last:40){nodes{createdAt mergedAt authorAssociation
    author{login __typename}}}}}"""


def _parse(stamp):
    return datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def merge_stats(prs, now, days=30):
    """Summarise merged PRs from outside authors inside the window."""
    since = now - timedelta(days=days)
    hours, authors = [], set()
    for pr in prs:
        author = pr.get("author") or {}
        if pr.get("authorAssociation") not in OUTSIDE or is_bot(author.get("login"), author.get("__typename", "")):
            continue
        merged = _parse(pr["mergedAt"])
        if merged < since:
            continue
        hours.append((merged - _parse(pr["createdAt"])).total_seconds() / 3600.0)
        authors.add(author.get("login"))
    return {
        "outside_merges": len(hours),
        "outside_authors": len(authors),
        "median_hours": round(statistics.median(hours), 1) if hours else None,
    }


def worth_it(stats, min_merges=3, min_authors=2, max_median_hours=72):
    return (stats["outside_merges"] >= min_merges and stats["outside_authors"] >= min_authors
            and stats["median_hours"] is not None and stats["median_hours"] <= max_median_hours)


def discover(topic, language, min_stars, limit):
    query = "stars:>=%d archived:false fork:false pushed:>%s" % (
        min_stars, (datetime.now(timezone.utc) - timedelta(days=30)).strftime("%Y-%m-%d"))
    if topic:
        query += " topic:" + topic
    if language:
        query += " language:" + language
    out = gh(["api", "-X", "GET", "search/repositories", "-f", "q=" + query, "-f", "sort=updated",
              "-f", "per_page=%d" % min(limit, 100), "--jq", ".items[].full_name"])
    return [line for line in out.splitlines() if line][:limit]


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--repos", nargs="*", default=[])
    parser.add_argument("--topic")
    parser.add_argument("--language")
    parser.add_argument("--min-stars", type=int, default=200)
    parser.add_argument("--limit", type=int, default=30)
    parser.add_argument("--days", type=int, default=30)
    parser.add_argument("--all", action="store_true", help="print repositories that fail the bar too")
    args = parser.parse_args()
    repos = args.repos or discover(args.topic, args.language, args.min_stars, args.limit)
    now = datetime.now(timezone.utc)
    rows = []
    for full in repos:
        owner, _, name = full.partition("/")
        try:
            repo = graphql(QUERY, owner=owner, name=name)["repository"]
        except RuntimeError as error:
            sys.stderr.write("skip %s: %s\n" % (full, error))
            continue
        if not repo or repo["isArchived"] or repo["isFork"]:
            continue
        stats = merge_stats(repo["pullRequests"]["nodes"], now, args.days)
        stats.update(repo=full, stars=repo["stargazerCount"],
                     license=(repo["licenseInfo"] or {}).get("spdxId"), worth_it=worth_it(stats))
        rows.append(stats)
    rows.sort(key=lambda r: (not r["worth_it"], r["median_hours"] if r["median_hours"] is not None else 1e9))
    for row in rows:
        if row["worth_it"] or args.all:
            print(json.dumps(row))


if __name__ == "__main__":
    main()

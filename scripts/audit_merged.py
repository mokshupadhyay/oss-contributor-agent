#!/usr/bin/env python3
"""Check a merged-pull-request count one pull request at a time.

Usage: audit_merged.py [--user LOGIN] [--json]

A search total is easy to over-count. This lists every merged pull request the
search returns and checks each one through the pull request API: it is really
merged, the user wrote it, someone else merged it, and the repository is
public, not archived, not a fork and not one the user can push to.
"""
import argparse
import json
import sys

from ghlib import die, gh, load_config, scope_query


def problems_for(pr, repo, user):
    """Return the reasons a merged pull request should not be counted."""
    found = []
    if not pr.get("merged"):
        found.append("not merged")
    if (pr.get("user") or {}).get("login", "").lower() != user.lower():
        found.append("not authored by the user")
    if ((pr.get("merged_by") or {}).get("login") or "").lower() == user.lower():
        found.append("self-merged")
    if repo.get("private"):
        found.append("private repository")
    if repo.get("fork"):
        found.append("repository is a fork")
    if repo.get("archived"):
        found.append("repository is archived")
    permissions = repo.get("permissions") or {}
    if permissions.get("push") or permissions.get("admin"):
        found.append("the user has push access")
    return found


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--user")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    config = load_config()
    user = args.user or config.get("github_user") or die("no --user and no github_user in config")
    query = scope_query(user, config.get("exclude_owners")) + " is:merged"
    items, page = [], 1
    while True:
        out = gh(["api", "-X", "GET", "search/issues", "-f", "q=" + query, "-f", "per_page=100",
                  "-f", "page=%d" % page])
        batch = json.loads(out)["items"]
        items += batch
        if len(batch) < 100 or page >= 10:  # the search API stops at 1000 results
            break
        page += 1
    rows, repos = [], {}
    for item in items:
        full = item["repository_url"].split("/repos/", 1)[1]
        pr = json.loads(gh(["api", "repos/%s/pulls/%d" % (full, item["number"])]))
        if full not in repos:
            repos[full] = json.loads(gh(["api", "repos/" + full]))
        rows.append({"pr": "%s#%d" % (full, item["number"]), "merged_at": pr.get("merged_at"),
                     "changed_lines": (pr.get("additions") or 0) + (pr.get("deletions") or 0),
                     "problems": problems_for(pr, repos[full], user)})
    counted = [row for row in rows if not row["problems"]]
    summary = {"search_results": len(rows), "counted": len(counted), "repositories": len(repos),
               "not_counted": [row for row in rows if row["problems"]],
               "tiny_changes": [row["pr"] for row in counted if row["changed_lines"] <= 2]}
    if args.json:
        json.dump({"summary": summary, "rows": rows}, sys.stdout, indent=1)
    else:
        print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()

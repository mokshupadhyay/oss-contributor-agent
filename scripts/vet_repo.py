#!/usr/bin/env python3
"""First-pass check of a repository's contribution rules.

Usage: vet_repo.py owner/repo [--json]

Reads the contribution files through the GitHub API and flags rules that
change what the agent may do. It is a keyword screen: the agent must still
read the files itself before it opens a pull request. A missed rule is the
agent's fault, not the script's.

Verdicts:
  skip         a rule forbids this kind of contribution (for example an AI ban)
  needs_human  a human must act first (sign a CLA, sign commits, write own words)
  go           nothing blocking was found
"""
import argparse
import base64
import json
import re
import sys

from ghlib import gh

FILES = [
    "CONTRIBUTING.md", ".github/CONTRIBUTING.md", "docs/CONTRIBUTING.md", "CONTRIBUTING.rst",
    "AGENTS.md", "CLAUDE.md", ".github/copilot-instructions.md", "AI_POLICY.md",
    ".github/pull_request_template.md", ".github/PULL_REQUEST_TEMPLATE.md",
    "PULL_REQUEST_TEMPLATE.md", "CODE_OF_CONDUCT.md", "DCO", "README.md",
]

# (flag, verdict, pattern)
RULES = [
    ("ai_banned", "skip", r"(no|not accept|do not accept|don't accept|prohibit|ban|reject)[^.\n]{0,60}"
                          r"(ai[- ]generated|llm|generative ai|ai[- ]assisted|chatgpt|copilot|machine[- ]generated)"),
    ("ai_disclosure_required", "needs_human", r"(disclos|declare|state|indicate|label)[^.\n]{0,80}"
                                               r"(ai|llm|generative|copilot|chatgpt|assistant)"
                                               r"|##+\s*ai (use|usage|disclosure)"),
    ("own_words_required", "needs_human", r"(in your own words|written by (a )?human|human[- ]written|"
                                           r"not (be )?(written|generated) by (an? )?(ai|llm))"),
    ("cla_required", "needs_human", r"contributor licen[cs]e agreement|\bCLA\b|cla-assistant|sign the cla"),
    ("dco_required", "needs_human", r"developer certificate of origin|\bDCO\b|signed-off-by|git commit -s\b"),
    ("signed_commits_required", "needs_human", r"(commits? (must|should|need to) be (gpg[- ])?signed|"
                                                r"signed commits|verified commits|gpg sign)"),
    ("issue_first", "needs_human", r"(open|file|create)[^.\n]{0,40}issue[^.\n]{0,40}(first|before)|issue[- ]first|"
                                    r"(must|should) (be )?(linked|reference)[^.\n]{0,30}issue"),
    ("claim_issue_first", "needs_human", r"(assign(ed)?|claim)[^.\n]{0,40}(issue|before (you )?start)"),
    ("no_static_analysis_prs", "skip", r"(static analysis|automated (tool|scan)|bulk|drive-by)[^.\n]{0,60}"
                                        r"(not|won't|will not|do not)[^.\n]{0,30}(accept|merge|welcome)"),
]
ORDER = {"go": 0, "needs_human": 1, "skip": 2}


def scan_text(text):
    """Return {flag: verdict} for every rule that matches `text`."""
    found = {}
    for flag, verdict, pattern in RULES:
        if re.search(pattern, text, re.I):
            found[flag] = verdict
    return found


def verdict_for(flags):
    worst = "go"
    for value in flags.values():
        if ORDER[value] > ORDER[worst]:
            worst = value
    return worst


def fetch(repo, path):
    try:
        raw = gh(["api", "repos/%s/contents/%s" % (repo, path), "--jq", ".content"], retries=2)
    except RuntimeError:
        return None
    try:
        return base64.b64decode(raw).decode("utf-8", "replace")
    except ValueError:
        return None


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("repo")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    flags, read, evidence = {}, [], {}
    for path in FILES:
        text = fetch(args.repo, path)
        if text is None:
            continue
        read.append(path)
        if path == "README.md":
            # a README mentions licences and tools all the time: only trust explicit AI rules there
            hits = {k: v for k, v in scan_text(text).items() if k.startswith("ai_")}
        else:
            hits = scan_text(text)
        for flag, value in hits.items():
            flags[flag] = value
            evidence.setdefault(flag, path)
    result = {"repo": args.repo, "verdict": verdict_for(flags), "flags": flags,
              "evidence": evidence, "files_read": read,
              "note": "keyword screen only: read the files before acting"}
    if args.json:
        json.dump(result, sys.stdout, indent=1)
        print()
    else:
        print("%s: %s" % (args.repo, result["verdict"].upper()))
        for flag, value in sorted(flags.items()):
            print("  %-26s %-12s (%s)" % (flag, value, evidence[flag]))
        print("  files read: " + (", ".join(read) or "none found"))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Checks to run in a clone right before `git push`. Exits non-zero on any failure.

Usage: preflight.py --upstream owner/repo [--remote fork] [--branch NAME]

It checks that:
  1. the push remote belongs to the configured GitHub user,
  2. that fork's parent on GitHub is the upstream repository,
  3. the push is a fast-forward (no force needed),
  4. the working tree is clean,
  5. every new commit is authored with the identity already set in git config,
  6. commit messages follow the attribution policy from the config,
  7. no file that looks like a secret is in the new commits.

It prints the commits that would go, so a human can see them before the push.
"""
import argparse
import json
import re
import subprocess
import sys

from ghlib import gh, load_config

SECRET_PATH = re.compile(
    r"(^|/)(\.env(\..*)?|id_rsa|id_ed25519|.*\.pem|.*\.p12|.*\.jks|.*\.keystore|keystore\.properties|"
    r"credentials(\.json)?|secrets?\.(json|ya?ml|toml)|\.npmrc|\.netrc|.*recovery[-_]codes.*)$", re.I)
ATTRIBUTION = re.compile(r"co-authored-by:.*(claude|anthropic|copilot|chatgpt|openai|gemini|cursor|\bai\b)"
                         r"|generated with|🤖", re.I)


def owner_of_url(url):
    match = re.search(r"github\.com[:/]+([^/]+)/[^/]+?(?:\.git)?/?$", (url or "").strip())
    return match.group(1).lower() if match else ""


def repo_of_url(url):
    match = re.search(r"github\.com[:/]+([^/]+/[^/]+?)(?:\.git)?/?$", (url or "").strip())
    return match.group(1) if match else ""


def secret_paths(paths):
    return [path for path in paths if SECRET_PATH.search(path)]


def attribution_violations(messages, policy):
    """`policy` is 'none' (no AI attribution lines) or 'disclose' (they are allowed)."""
    if policy != "none":
        return []
    return [message.splitlines()[0][:70] for message in messages if ATTRIBUTION.search(message)]


def git(args, check=True):
    proc = subprocess.run(["git"] + args, capture_output=True, text=True)
    if check and proc.returncode != 0:
        raise RuntimeError("git %s: %s" % (" ".join(args), proc.stderr.strip()))
    return proc.stdout.strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--upstream", required=True, help="owner/repo the pull request targets")
    parser.add_argument("--remote", default="fork")
    parser.add_argument("--branch")
    args = parser.parse_args()
    config = load_config()
    user = config.get("github_user", "")
    policy = config.get("attribution", "none")
    problems = []
    branch = args.branch or git(["rev-parse", "--abbrev-ref", "HEAD"])
    url = git(["remote", "get-url", "--push", args.remote], check=False)

    if not user:
        problems.append("github_user is not set in the config")
    if owner_of_url(url) != user.lower():
        problems.append("remote '%s' (%s) does not belong to %s" % (args.remote, url or "missing", user))
    else:
        try:
            parent = gh(["api", "repos/" + repo_of_url(url), "--jq", ".parent.full_name"]).strip()
        except RuntimeError as error:
            parent = ""
            problems.append("could not read the fork from GitHub: %s" % error)
        if parent.lower() != args.upstream.lower():
            problems.append("the fork's parent is '%s', expected '%s'" % (parent, args.upstream))

    git(["fetch", "--quiet", args.remote], check=False)
    remote_ref = "%s/%s" % (args.remote, branch)
    exists = subprocess.run(["git", "rev-parse", "--verify", "--quiet", remote_ref],
                            capture_output=True).returncode == 0
    if exists:
        if subprocess.run(["git", "merge-base", "--is-ancestor", remote_ref, branch]).returncode != 0:
            problems.append("%s is not an ancestor of %s: this push would need force" % (remote_ref, branch))
        base = remote_ref
    else:
        base = git(["merge-base", branch, "origin/HEAD"], check=False) or branch + "~1"

    if git(["status", "--porcelain", "--untracked-files=no"]):
        problems.append("the working tree has uncommitted changes")

    expected = git(["config", "user.email"], check=False)
    log = git(["log", "--no-merges", "--format=%H%x1f%ae%x1f%B%x1e", "%s..%s" % (base, branch)], check=False)
    commits = [entry.strip().split("\x1f") for entry in log.split("\x1e") if entry.strip()]
    for sha, email, _ in commits:
        if expected and email != expected:
            problems.append("commit %s is authored by another identity" % sha[:7])
    for line in attribution_violations([c[2] for c in commits], policy):
        problems.append("attribution line in commit '%s' but the policy is 'none'" % line)
    changed = git(["diff", "--name-only", "%s..%s" % (base, branch)], check=False).splitlines()
    for path in secret_paths(changed):
        problems.append("looks like a secret file: " + path)

    print("Would push to %s (%s):" % (remote_ref, url))
    print(git(["log", "--format=  %h %an | %s", "%s..%s" % (base, branch)], check=False) or "  (nothing new)")
    print(json.dumps({"ok": not problems, "problems": problems}, indent=1))
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()

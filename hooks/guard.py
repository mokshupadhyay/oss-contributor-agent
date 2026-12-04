#!/usr/bin/env python3
"""PreToolUse guard for the oss-contributor agent.

Blocks shell commands that the agent must never run on its own, and enforces
the permission profile from the config file. It is defence in depth, not a
sandbox: the skills carry the same rules, and Claude Code's own permission
prompts still apply.

It only acts when the agent is active: the command runs inside the agent home
(default ~/.oss-agent) or OSS_AGENT_ACTIVE=1 is set. Other sessions are left
alone.

Exit code 2 blocks the tool call and shows stderr to the model.
"""
import json
import os
import re
import shlex
import subprocess
import sys

PROFILES = ("observer", "drafter", "contributor", "autonomous")
READ_ONLY_GIT_CONFIG = {"--get", "--get-all", "--get-regexp", "--list", "-l", "--show-origin"}
PUBLIC_WRITE_GH = {
    ("pr", "create"), ("pr", "comment"), ("pr", "review"), ("pr", "edit"),
    ("pr", "ready"), ("pr", "reopen"), ("issue", "create"), ("issue", "comment"),
    ("issue", "edit"), ("issue", "reopen"), ("repo", "fork"),
}
WRAPPERS = {"command", "builtin", "exec", "env", "sudo", "time", "nohup", "nice", "xargs", "timeout"}
SHELLS = {"sh", "bash", "zsh", "dash"}
ALWAYS_DENIED_GH = {
    ("pr", "merge"): "merging is the maintainer's decision",
    ("pr", "close"): "closing a pull request needs the human's explicit word",
    ("issue", "close"): "closing an issue needs the human's explicit word",
    ("issue", "delete"): "deleting an issue is never the agent's job",
    ("repo", "delete"): "deleting a repository is never the agent's job",
    ("repo", "archive"): "archiving a repository is never the agent's job",
    ("release", "create"): "releases are never the agent's job",
    ("secret", "set"): "the agent never handles secrets",
}


def agent_home():
    return os.path.realpath(os.environ.get("OSS_AGENT_HOME", os.path.expanduser("~/.oss-agent")))


def load_config(home=None):
    path = os.path.join(home or agent_home(), "config.json")
    try:
        with open(path) as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return {}


def split_segments(command):
    """Split a shell line on && || ; | and newlines. Quoting is not parsed here."""
    return [part.strip() for part in re.split(r"&&|\|\||;|\||\n", command) if part.strip()]


def tokens(segment):
    try:
        return shlex.split(segment)
    except ValueError:
        return segment.split()


def owner_of_url(url):
    """Return the account that owns a GitHub remote URL, lower-cased, or ''."""
    match = re.search(r"github\.com[:/]+([^/]+)/[^/]+?(?:\.git)?/?$", (url or "").strip())
    return match.group(1).lower() if match else ""


def remote_url(remote, cwd):
    try:
        out = subprocess.run(["git", "remote", "get-url", "--push", remote], cwd=cwd,
                             capture_output=True, text=True, timeout=10)
        return out.stdout.strip() if out.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def in_scope(cwd, home):
    if os.environ.get("OSS_AGENT_ACTIVE") == "1":
        return True
    try:
        real = os.path.realpath(cwd or ".")
    except OSError:
        return False
    return real == home or real.startswith(home + os.sep)


def check_git(args, cwd, profile, user, lookup):
    reasons = []
    # drop global options such as `-C dir` and `-c key=value`
    work = cwd
    rest = list(args)
    while rest and rest[0].startswith("-"):
        flag = rest.pop(0)
        if flag in ("-C", "-c", "--git-dir", "--work-tree") and rest:
            value = rest.pop(0)
            if flag == "-C":
                work = os.path.join(work, value)
    if not rest:
        return reasons
    sub, rest = rest[0], rest[1:]
    if "--no-verify" in rest or (sub == "commit" and "-n" in rest):
        reasons.append("--no-verify skips the project's own hooks; fix the cause instead")
    if sub == "config":
        if not any(flag in READ_ONLY_GIT_CONFIG for flag in rest):
            reasons.append("the agent never changes git config; it uses the identity already set")
    if sub == "commit" and profile == "observer":
        reasons.append("the observer profile is read-only: no commits")
    if sub == "push":
        if profile in ("observer", "drafter"):
            reasons.append("the %s profile does not push; hand the branch to the human" % profile)
        flags = [item for item in rest if item.startswith("-")]
        positional = [item for item in rest if not item.startswith("-")]
        if any(f in ("-f", "--force", "--mirror", "--delete", "-d") or f.startswith("--force")
               for f in flags):
            reasons.append("force-push and remote branch deletion are never allowed; add a follow-up commit")
        if any(ref.startswith("+") or ref.startswith(":") for ref in positional[1:]):
            reasons.append("a '+' or ':' refspec rewrites or deletes the remote branch; not allowed")
        if not positional:
            reasons.append("name the fork remote explicitly, for example `git push fork <branch>`")
        elif user:
            owner = owner_of_url(lookup(positional[0], work))
            if owner != user.lower():
                reasons.append("remote '%s' belongs to '%s', not to %s; push only to your own fork"
                               % (positional[0], owner or "unknown", user))
    return reasons


def check_gh(args, profile, command):
    reasons = []
    words = [item for item in args if not item.startswith("-")]
    pair = tuple(words[:2])
    if pair in ALWAYS_DENIED_GH:
        reasons.append("`gh %s %s`: %s" % (pair[0], pair[1], ALWAYS_DENIED_GH[pair]))
    if pair in PUBLIC_WRITE_GH and profile in ("observer", "drafter"):
        reasons.append("the %s profile does not write to GitHub; draft the text for the human" % profile)
    if words[:1] == ["api"]:
        method = "GET"
        has_fields = False
        for index, item in enumerate(args):
            if item in ("-X", "--method") and index + 1 < len(args):
                method = args[index + 1].upper()
            elif item.startswith("--method="):
                method = item.split("=", 1)[1].upper()
            elif item in ("-f", "-F", "--field", "--raw-field", "--input"):
                has_fields = True
        explicit = any(item in ("-X", "--method") or item.startswith("--method=") for item in args)
        graphql = "graphql" in words
        if graphql:
            write = bool(re.search(r"\bmutation\b", command))
        else:
            write = method in ("POST", "PUT", "PATCH", "DELETE") or (has_fields and not explicit)
        if method == "DELETE":
            reasons.append("`gh api` DELETE requests are never allowed")
        elif write and profile in ("observer", "drafter"):
            reasons.append("the %s profile does not write through the GitHub API" % profile)
    return reasons


def check(command, cwd, config, lookup=remote_url, depth=0):
    """Return a list of reasons to block `command`. Empty list means allowed."""
    profile = config.get("profile", "drafter")
    if profile not in PROFILES:
        profile = "drafter"
    user = config.get("github_user", "")
    reasons = []
    work = cwd or "."
    for segment in split_segments(command):
        # subshell and substitution openers hide the real first word
        segment = re.sub(r"^(\$\(|[({`!]|\s)+", "", segment)
        segment = re.sub(r"[)}`]+$", "", segment)
        parts = tokens(segment)
        changed = True
        while parts and changed:
            changed = False
            if re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", parts[0]):
                parts.pop(0)  # leading VAR=value
                changed = True
            elif parts[0] in WRAPPERS:
                parts.pop(0)
                # options, and the duration that `timeout 60 cmd` takes
                while parts and (parts[0].startswith("-") or re.match(r"^\d+(\.\d+)?[smhd]?$", parts[0])):
                    parts.pop(0)
                changed = True
        if not parts:
            continue
        if parts[0] in SHELLS or parts[0] == "eval":
            # `bash -c "git push ..."`: check the quoted script as a command of its own
            inner = [item for item in parts[1:] if not item.startswith("-")]
            if inner and depth < 3:
                reasons += check(" ".join(inner) if parts[0] == "eval" else inner[0],
                                 work, config, lookup, depth + 1)
            continue
        if parts[0] == "cd" and len(parts) > 1:
            work = os.path.join(work, os.path.expanduser(parts[1]))
        elif parts[0] == "git":
            reasons += check_git(parts[1:], work, profile, user, lookup)
        elif parts[0] == "gh":
            reasons += check_gh(parts[1:], profile, segment)
    return reasons


def main():
    try:
        event = json.load(sys.stdin)
    except ValueError:
        return 0
    if event.get("tool_name") != "Bash":
        return 0
    command = (event.get("tool_input") or {}).get("command", "")
    cwd = event.get("cwd") or os.getcwd()
    home = agent_home()
    if not command or not in_scope(cwd, home):
        return 0
    reasons = check(command, cwd, load_config(home))
    if reasons:
        sys.stderr.write("oss-contributor guard blocked this command:\n- " + "\n- ".join(reasons) + "\n")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())

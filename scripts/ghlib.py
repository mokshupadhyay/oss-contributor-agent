"""Small helpers shared by the scripts. Standard library only; needs the `gh` CLI."""
import json
import os
import subprocess
import sys
import time

BOT_LOGINS = {
    "codecov", "coveralls", "coderabbitai", "github-actions", "vercel", "netlify",
    "sonarcloud", "changeset-bot", "cla-assistant", "claassistant", "pkg-pr-new",
    "dependabot", "renovate", "carsonbot", "codspeed-hq", "socket-security",
}


def agent_home():
    return os.path.realpath(os.environ.get("OSS_AGENT_HOME", os.path.expanduser("~/.oss-agent")))


def load_config():
    try:
        with open(os.path.join(agent_home(), "config.json")) as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return {}


def is_bot(login, typename=""):
    login = (login or "").lower()
    return (typename == "Bot" or login.endswith("[bot]") or login.endswith("-bot")
            or login in BOT_LOGINS)


def gh(args, retries=5, pause=4.0, timeout=120):
    """Run `gh` and return stdout. Retries on server errors and rate limits.

    GitHub's secondary rate limit punishes bursts, so every call is followed by
    a short pause and failures back off.
    """
    last = ""
    for attempt in range(retries):
        try:
            proc = subprocess.run(["gh"] + list(args), capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            last = "timeout"
            time.sleep(pause * (attempt + 1))
            continue
        if proc.returncode == 0:
            time.sleep(0.4)
            return proc.stdout
        last = proc.stderr.strip()
        retryable = any(mark in last for mark in ("502", "503", "504", "rate limit", "abuse", "timeout"))
        if not retryable:
            break
        time.sleep(pause * (attempt + 1))
    raise RuntimeError("gh %s failed: %s" % (" ".join(args[:3]), last[:300]))


def graphql(query, **variables):
    args = ["api", "graphql", "-f", "query=" + query]
    for key, value in variables.items():
        if value is not None:
            args += ["-f", "%s=%s" % (key, value)]
    return json.loads(gh(args))["data"]


def search_prs(query, fields, page_size=15):
    """Yield pull requests for a search query, using small pages (big pages return 502)."""
    template = """query($q:String!,$after:String){search(query:$q,type:ISSUE,first:%d,after:$after){
      pageInfo{hasNextPage endCursor} nodes{... on PullRequest{%s}}}}""" % (page_size, fields)
    after = None
    while True:
        data = graphql(template, q=query, after=after)["search"]
        for node in data["nodes"]:
            if node:
                yield node
        if not data["pageInfo"]["hasNextPage"]:
            return
        after = data["pageInfo"]["endCursor"]


def scope_query(user, exclude_owners):
    """Search filter for PRs by `user` in repositories they do not own."""
    parts = ["is:pr", "author:" + user, "-user:" + user]
    parts += ["-org:" + owner for owner in exclude_owners or []]
    return " ".join(parts)


def die(message):
    sys.stderr.write(message + "\n")
    sys.exit(1)

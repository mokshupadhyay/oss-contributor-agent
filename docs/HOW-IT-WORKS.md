# How it works

## The pieces

```
commands/   /oss-contributor:setup  run  tick  status
skills/     oss-contribute (the manual) + repo-vetting, bug-hunt, fix-and-verify,
            pr-writing, review-response, pr-sweep
agents/     bug-hunter, fixer, reviewer   (workers: local commits only)
hooks/      guard.py (blocks unsafe git/gh commands), session.py (one status line)
scripts/    scan_repos, vet_repo, sweep_prs, score, goal, preflight, audit_merged,
            cleanup_clones, setup          (Python standard library + the gh CLI)
profiles/   Claude Code permission snippets, one per profile
```

State lives outside the plugin, in `~/.oss-agent`:

```
config.json          GitHub user, profile, attribution, limits
state/goal.json      the goal: when it started, target, deadline, focus
state/ledger.jsonl   one line per outcome, with points
state/STATE.md       the agent's notes: candidates, held work, what waits on you
work/                clones
```

## From start to end

1. **You give a goal.** `/oss-contributor:run 10 merged PRs in Python data tools by 2027-01-31`. The start is now; the end is the number, the date, or both.
2. **A tick runs.** Sweep the open pull requests, answer what is waiting, record outcomes, check the goal, then take one step on a new contribution if the limits allow.
3. **The tick repeats** on a timer until `goal.py show` reports `done`.
4. **A final report** lists what merged, what is still open, what is held and what only you can do.

One contribution moves through these stages, usually across several ticks:

```
scan_repos → vet_repo → bug-hunter → score (candidate)
          → fixer → reviewer → score (go?) → preflight → push to fork → pull request
          → sweep → review-response → … → merged / closed → score (event)
```

## Keeping it running

| Way | How | Runs when | Notes |
|---|---|---|---|
| In-session loop | `/oss-contributor:run <goal>` starts it; or type `/loop 30m /oss-contributor:tick` | while that Claude Code session is open | Simplest. Stops when you close the session. |
| Scheduled headless run | a cron or launchd entry that runs `claude -p "/oss-contributor:tick"` in `~/.oss-agent` | whenever your machine is on | Can only do what your Claude Code permission rules allow, so merge a `profiles/` snippet first. Not tested as part of this release. |
| Cloud scheduled task | Claude Code's `/schedule` | always | Has no access to your local clones or your `gh` login. Suitable for an `observer`-style sweep only if GitHub is connected there. Not tested as part of this release. |

Every tick starts by reading `STATE.md`, so it does not matter which of these woke it.

## What it connects to

| Connection | Needed | Used for |
|---|---|---|
| `gh` CLI, signed in by you | yes | everything on GitHub |
| `git` with your identity set | yes | commits |
| Python 3.10+ | yes | the scripts and the hook |
| Each project's toolchain (Node, Go, Ruby, PHP, …) | per project | running its tests; if it is missing the agent says the check was not run |
| A mail connector (for example Gmail) | no | reading GitHub notification mail as an extra prompt; never sending |
| A browser tool, a phone or simulator | no | projects whose fix has to be seen running |

The agent stores no token. It uses the `gh` login already on the machine.

## What it will not do

Push to a repository that is not your fork; force-push; merge or close; change git config; sign
a CLA or add a sign-off for you; deny AI assistance; open a second pull request in a repository
where you already have one open; report a number it did not measure.

# oss-contributor

A Claude Code plugin that contributes to open-source projects the way a careful person would:
it finds a real bug, proves it, fixes it with a test, opens a pull request under the project's
own rules, and then stays with that pull request through review until it merges or closes.

You give it a start and an end ("10 merged pull requests in Go CLI tools by the end of January").
It works in ticks on a timer and stops when the goal is met.

It was built from the notes of one real run of AI-assisted open-source contribution. What went
wrong in that run is in [docs/LESSONS.md](docs/LESSONS.md), and each lesson is now a rule, a
script or a check.

## Where it came from

This plugin was written **after** a manual, AI-assisted run with Claude Code, and it packages
what that run taught. The numbers below are from that run, not from this plugin, which is new
and has no track record yet.

| On 4 December 2026 | |
|---|---|
| Pull requests merged into public repositories the author did not own | 124 |
| Still open at that point | 142 |

How to read them: 117 of the merged pull requests, across 60 repositories, were checked one by
one (really merged, merged by someone else, public repository, no push access); the later ones
are from GitHub search. Many were small fixes, and one group of 14 landed in a single project.
More were open than merged, which is the main reason this agent sweeps and answers reviews
before it opens anything new. The current list is public:
[merged pull requests](https://github.com/pulls?q=is%3Apr+is%3Amerged+author%3Amokshupadhyay+-user%3Amokshupadhyay).

## What it does on each tick

1. **Sweeps** every open pull request you have in outside repositories: merges, review comments, real CI failures, conflicts.
2. **Answers** what is waiting: fixes what the reviewer asked for, tests it, pushes a follow-up commit, replies point by point.
3. **Scores** outcomes, so it learns which repositories to prefer and which to leave alone.
4. **Contributes**, if your limits leave room: picks a repository that actually merges outside pull requests, reads its rules, finds and proves a bug, fixes it, and opens (or drafts) the pull request.
5. **Reports** in a few lines, including what only you can do.

## Install

Requirements: [Claude Code](https://claude.com/claude-code), `git` with your name and email set,
the [`gh` CLI](https://cli.github.com) signed in, Python 3.10 or newer.

```
/plugin marketplace add mokshupadhyay/oss-contributor-agent
/plugin install oss-contributor@oss-contributor-agent
```

Then, in Claude Code:

```
/oss-contributor:setup
/oss-contributor:run 5 merged PRs in Python CLI tools by 2027-01-31
/oss-contributor:status
```

`setup` checks your tools, asks which permission profile you want, and writes
`~/.oss-agent/config.json`. It never signs in for you and never changes your git config.

## Permission profiles

| Profile | What the agent may do |
|---|---|
| `observer` | Read and report only. |
| `drafter` (default) | Fix and commit locally; draft the pull request and replies for you to post. |
| `contributor` | Push to your fork; open each pull request after you approve it; reply on your own pull requests. |
| `autonomous` | Open pull requests without asking, inside the limits you set. |

In every profile it will not push to anything but your fork, force-push, merge, close, change
git config, sign a CLA or sign-off for you, or deny that AI was used. A hook blocks the
dangerous commands; details and the hook's limits are in [docs/PERMISSIONS.md](docs/PERMISSIONS.md).

## Quality bar

A fix becomes a pull request only when the bug is reproduced on the default branch, a test fails
without the fix and passes with it, and the project's own checks pass. A points system adds
weight for user-visible bugs and fast-merging projects and takes it away for anything that may
be by design. Outcomes are scored too: a merge raises a repository's standing, a close lowers
it, and a maintainer saying the pull requests are unwelcome blocks the repository for good.
See [docs/SCORING.md](docs/SCORING.md).

## Please use it responsibly

Every pull request costs a maintainer time. This tool is built to raise the share of your pull
requests that deserve to merge, not to raise the number you open. Keep the limits low, read what
it sends under your name, respect projects that do not want AI-assisted contributions, and be
honest about how the work was done when someone asks.

## More

- [How it works](docs/HOW-IT-WORKS.md): the pieces, the loop, how to keep it running, what it connects to.
- [Permissions](docs/PERMISSIONS.md)
- [Scoring](docs/SCORING.md)
- [Field notes](docs/LESSONS.md)
- [Security](SECURITY.md) · [Contributing](CONTRIBUTING.md) · [Changelog](CHANGELOG.md)

## Status

Version 0.1.0. The scripts and the hook have unit tests (`python3 -m unittest discover -s tests`).
The scheduled headless and cloud ways of running it are described but not yet tested.

MIT licensed.

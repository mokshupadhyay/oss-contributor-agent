---
name: repo-vetting
description: Choose which open-source repository to contribute to and read its rules before any work. Use when picking a new target repository, or before the first pull request to a repository.
---

# Choosing a repository and reading its rules

Most wasted work comes from two mistakes: fixing a bug in a project that does not merge outside
pull requests, and opening a pull request that breaks a rule written in a file nobody read.

## 1. Is the project worth the time?

```bash
python3 $S/scan_repos.py --repos owner/name other/name     # known candidates
python3 $S/scan_repos.py --language go --topic cli --min-stars 300 --limit 40
python3 $S/score.py repos                                   # how past pull requests went
```

`scan_repos.py` keeps repositories where, in the last 30 days, at least 3 pull requests from at
least 2 outside authors were merged, with a median time to merge of 72 hours or less. Prefer
those. Skip a repository that `score.py repos` marks `BLOCKED` or `cooldown`.

Good sources of candidates: libraries the user already uses, repositories where an earlier pull
request merged fast, and sibling projects of the same maintainers.

Also check by hand:

- Is the user a member or collaborator? Then it is not an outside contribution; leave it.
- Is there already an open pull request from the user? One per repository.
- Does the default branch build and pass its tests before you touch it? If not, you cannot prove anything there.

## 2. Read the rules. All of them.

```bash
python3 $S/vet_repo.py owner/name
```

It reads the contribution files and the names of the checks on recent pull requests, because
many projects enforce a CLA or DCO through a bot and never write it down. The script is a keyword screen. It tells you where to look; it does not replace reading. Read
`CONTRIBUTING`, any `AGENTS.md` / `CLAUDE.md` / AI policy, the pull request template, and the
last few merged pull requests from outside authors (title style, test expectations, changelog
habits, how big they are).

| Finding | What to do |
|---|---|
| AI-written contributions are not accepted | Skip the repository. Record it in `STATE.md`. |
| AI use must be disclosed | With `attribution: disclose`, follow their format. With `none`, hold the work and ask the user. |
| "In your own words", human-written description required | The fix can be prepared; the description is the user's to write. |
| CLA | The user signs it. Give the link. Do not open the pull request first if the project asks for the CLA up front. |
| DCO sign-off, signed commits | The user's identity and keys. Prepare the branch; hold the push until the user has set it up. |
| Open or claim an issue first | Follow it: file the issue with the reproduction, wait for a maintainer, then send the fix. |
| Changelog entry, changeset file, commit message format, target branch | Do exactly what they ask. These are the most common reasons for a first review round. |

Write the result into `STATE.md` under the repository's name, so the next tick does not repeat
the reading: verdict, the rules that apply, the test and lint commands, the target branch.

## 3. Set up the clone

Clone into `~/.oss-agent/work/<name>`. Name the remotes so they cannot be confused:
`origin` is upstream (read-only for you) and `fork` is the user's fork. Create the fork with
`gh repo fork owner/name --clone=false` only when a fix is ready, and only in a profile that allows it.
Then add it as the `fork` remote yourself and wait a few seconds: a new fork is not readable straight away. Confirm the fork's parent before any push; `preflight.py` does this, so run it and push only if it passes (chain them with `&&`).

Clones are large. When disk space matters, `python3 $S/cleanup_clones.py` lists the clones whose
work is all on a remote; delete only those, and only when the user asks.

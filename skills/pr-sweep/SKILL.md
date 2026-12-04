---
name: pr-sweep
description: Check every open and recently closed pull request the user has in outside repositories for merges, review comments, real CI failures and conflicts, and sort them by what they need. Use at the start of every tick, and when the user asks what is happening with their pull requests.
---

# Sweeping the open pull requests

```bash
python3 $S/sweep_prs.py                 # readable summary
python3 $S/sweep_prs.py --json          # for filtering
python3 $S/sweep_prs.py --include-closed
python3 $S/sweep_prs.py --ack owner/name#12 --note "lint fails in a file we did not touch"
```

The sweep reads GitHub directly, so it needs no email access. It pages in small batches and
retries, because large GraphQL pages fail with 502 and bursts of calls hit the secondary rate
limit. If you make your own `gh` calls in a loop, pause between them.

## What the buckets mean

| Bucket | Meaning | Next |
|---|---|---|
| `changes_requested` | A reviewer asked for changes. If marked *stale*, you already answered and they have not looked again. | Not stale: `review-response`. Stale: wait. |
| `needs_reply` | A person spoke after your last word. Read it: a "thanks" or "will look later" needs no answer. | `review-response` if they asked or requested something. |
| `real_ci_failure` | A check failed that is not known noise. | Read the log before believing it (below). |
| `conflict` | The branch no longer merges. | Merge the default branch, test, push. No force-push. |
| `approved` | Waiting for the merge. | Nothing. Do not ask for the merge. |
| `closed` | Closed without merging. | `review-response`, the section on closes. |
| `acknowledged` | You triaged it earlier with `--ack` and nothing has changed since. | Nothing. It returns on its own after a new commit or a new human comment. |
| `waiting` | Nothing to do. | Nothing. |

**Acknowledge what you have triaged.** When you have read a flagged pull request and it needs
nothing from you (a red check that is not yours, a maintainer saying "I will handle it"), record
it with `--ack` and a one-line reason. Otherwise the same dozen pull requests are re-read on
every tick. Never acknowledge something that is waiting on you or on the user.

## Reading a red check

A red check is a claim, not a fact about your change. Open the log:

```bash
gh pr checks <n> --repo owner/name
gh run view <run-id> --repo owner/name --log-failed | tail -60
```

- **Yours**: the failure is in code or tests you touched. Fix it now; record `our_ci_failure`.
- **Pre-existing**: it fails the same way on the default branch or on other recent pull requests. Check that before saying so. No change needed; mention it in one line only if a maintainer asks.
- **Noise**: preview deployments, coverage upload, licence or CLA bots, checks that need a secret a fork does not have, checks waiting for approval to run. The sweep already separates the common ones.
- **Dependency drift**: the project has no lock file, a tool it depends on released a new version, and an existing test now fails on the default branch too. Prove it by running that test on the default branch with the current and the previous version of the tool. No change in your pull request.
- **Linter drift**: a lint error in a file you did not touch, while the default branch looks green because its last run used an older linter.
- **Infrastructure**: the job died before it checked anything (a download failed, a runner image lost a version, the workflow refuses to check out fork code). It needs a re-run or a maintainer.
- **Flaky**: passes on a re-run. You usually cannot re-run on someone else's repository; leave it.

Before you open a second pull request to fix a project's CI, check nobody has; and remember one
open pull request per repository.

## Merges and the count

Record each merge with `score.py event owner/name merged --pr <n>`.

A merge can unblock held work. Check the "Held" section of `STATE.md` for anything that was
waiting on this pull request (a follow-up fix in the same repository, for example) and move it
to the next step.

When the user asks for a total, or a goal depends on one, do not trust a search total. Run:

```bash
python3 $S/audit_merged.py
```

It checks each merged pull request one by one: really merged, written by the user, merged by
someone else, in a public repository the user cannot push to. Report the audited number, and
list anything not counted with its reason.

## Notifications

`gh api notifications` shows what GitHub would email. If the user has connected a mail tool,
use it only to read GitHub notification mail; never to send, and never to read anything else.
The sweep is the source of truth either way.

## Write it down

Update `STATE.md` after every sweep: the date, the counts, each pull request that needs
something and what, and each thing that is waiting on the user. The next tick starts from that
file, not from memory.

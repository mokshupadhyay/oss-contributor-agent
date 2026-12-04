---
name: pr-sweep
description: Check every open and recently closed pull request the user has in outside repositories for merges, review comments, real CI failures and conflicts, and sort them by what they need. Use at the start of every tick, and when the user asks what is happening with their pull requests.
---

# Sweeping the open pull requests

```bash
python3 $S/sweep_prs.py                 # readable summary
python3 $S/sweep_prs.py --json          # for filtering
python3 $S/sweep_prs.py --include-closed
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
| `waiting` | Nothing to do. | Nothing. |

## Reading a red check

A red check is a claim, not a fact about your change. Open the log:

```bash
gh pr checks <n> --repo owner/name
gh run view <run-id> --repo owner/name --log-failed | tail -60
```

- **Yours**: the failure is in code or tests you touched. Fix it now; record `our_ci_failure`.
- **Pre-existing**: it fails the same way on the default branch or on other recent pull requests. Check that before saying so. No change needed; mention it in one line only if a maintainer asks.
- **Noise**: preview deployments, coverage upload, licence or CLA bots, checks that need a secret a fork does not have, checks waiting for approval to run. The sweep already separates the common ones.
- **Flaky**: passes on a re-run. You usually cannot re-run on someone else's repository; leave it.

## Merges and the count

Record each merge with `score.py event owner/name merged --pr <n>`.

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

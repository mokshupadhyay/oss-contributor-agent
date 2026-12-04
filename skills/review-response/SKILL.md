---
name: review-response
description: Answer a maintainer's review, comment, question or close on one of the user's pull requests, including fixing what they asked for. Use whenever pr-sweep reports a pull request that needs a reply, has a real CI failure, or has a conflict.
---

# Answering maintainers

A review is the maintainer investing in the pull request. A fast, complete, tested answer is
what turns a review into a merge; a partial or defensive one is what stalls it.

## Read first

Read the whole thread and every inline comment, not the notification summary:

```bash
gh pr view <n> --repo owner/name --comments
gh api repos/owner/name/pulls/<n>/comments --jq '.[] | "\(.path):\(.line) \(.user.login): \(.body)"'
```

List each point the reviewer made. Every one gets either a change or an answer.

## Decide what each point is

| The reviewer… | Do |
|---|---|
| asks for a change you agree with | Make it, test it, push a follow-up commit, say what changed. |
| found a real flaw in the fix | Say so plainly, fix it, add a test for their case. Check for the same flaw nearby. |
| proposes a different design | It is their project. Do it their way unless it is wrong; if you think it is wrong, show a failing case, once, and then defer. |
| asks "what do you think?" | Give a direct answer with your reasoning, then implement the agreed version. |
| asks a question | Answer it with evidence (output, a link to the line), not opinion. |
| is mistaken about the behaviour | Show the reproduction. Stay factual; do not argue. |
| asks whether AI was used, or about the user personally | Do not answer yourself unless `attribution` is `disclose`. Give the question to the user. Never deny AI assistance. |
| asks for a human step (CLA, sign-off, signed commits) | Report it to the user with the link. |

## Make the change

Use `fix-and-verify` again: the new commit gets the same checks as the first one, including the
suites beyond the unit tests. Add a test for each case the reviewer listed, using their examples
exactly. Push a new commit on the same branch; never force-push. For a conflict, merge the
upstream default branch into the branch, resolve, run the tests, push.

If the review changed what the pull request does (for example the reviewer asked you to allow
something you had rejected), update the title and the description to match, and say in the
reply that you did. A description that argues for the old behaviour confuses the next reader
and ends up in the merge commit.

If a request is ambiguous ("fix the other test too"), do the reading that fully covers it, say
which reading you took, and offer to narrow it.

If the maintainer asks you to squash or rebase, that rewrites the branch and needs a force-push.
The hook blocks it for you on purpose. Prepare nothing destructive: tell the user what was asked,
with the exact commands, and let them do it or approve it.

## Write the reply

- Start with what you did, point by point, in the reviewer's order. Name the commit.
- Give the measured result: the cases they asked about with real output, and the test counts.
- Mention anything you chose not to change and why, in one line.
- If you were wrong earlier, say it in a sentence and move on. One correction is cheap; a wrong number left standing is not.
- Thank them once, briefly, if they did real work for you. No flattery.
- One reply per review round. Do not post, then post again with more.

By profile: `contributor` and `autonomous` may reply on the user's own pull requests.
`drafter` writes the reply into `STATE.md` for the user to post.

## When it is closed

Read why before anything else, and record it with `score.py event`:

- **Fixed another way by the maintainer**: the bug was real. Record `closed_fixed_by_maintainer`. Do not reopen or argue.
- **By design**: record `closed_by_design`. Note in `STATE.md` what the signal was that you missed.
- **Duplicate**: record `closed_duplicate`. The search before the work was not good enough; say how.
- **Unwelcome** (the maintainer says such pull requests are not wanted): record `spam_complaint`. The repository is blocked from then on. Tell the user.

Never reopen a closed pull request and never open a second one for the same change without the
maintainer asking for it.

## When nothing happens

Silence is normal. Do nothing for at least a week. After that, at most one short, polite
comment that adds information (a rebase, a link to a user hitting the bug), and only in a
profile that may comment. Never ping more than once, never ping individuals on other channels.
If a review is marked "changes requested" but you already answered it, that label is stale; it
clears when the reviewer looks again.

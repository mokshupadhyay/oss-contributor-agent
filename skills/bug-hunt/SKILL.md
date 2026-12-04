---
name: bug-hunt
description: Find a real bug in an open-source repository and prove it with a reproduction before any fix is written. Use when looking for something to contribute to a repository that has passed repo-vetting.
---

# Finding a bug worth fixing

A candidate is real when you can show it: a few lines that anyone can run against the project's
default branch, with the wrong output next to the expected output. Until then it is a guess, and
guesses are what maintainers close.

## Where real bugs are

In rough order of how often they led to a merged fix:

1. **Open issues with a clear report and no fix.** Prefer ones a maintainer has confirmed or labelled as a bug. Check nobody is assigned and no pull request is linked.
2. **Documented behaviour the code does not deliver.** Read the README or docs for a function, then try the edges: empty input, zero, a single element, the last element, negative numbers, Unicode, very long input, a trailing separator.
3. **Inconsistent siblings.** Two functions that should agree and do not: an encoder and its decoder, a getter and a setter, the sync and async versions, one platform and another.
4. **Values that look falsy.** `0`, `""`, `false` and `null` treated the same when only one is "missing" is a common, user-visible class of bug.
5. **Error paths.** The wrong exception, a swallowed error, a crash where the docs promise a return value.

Avoid: style changes, typo-only pull requests, dependency bumps, refactors, "add tests for X"
without a bug, anything a linter could produce, and behaviour that may be deliberate. Avoid
large features entirely; they need a design discussion, not a surprise pull request.

## Prove it

1. Sync the clone to the upstream default branch. A bug that is already fixed there is not a bug.
2. Write the smallest reproduction and run it. Keep the exact command and its output.
3. Find the cause in the code, not only the symptom. If you cannot explain why it happens, you are not ready to fix it.
4. Search for prior work, open and closed:
   ```bash
   gh search prs --repo owner/name "<key words>" --limit 20      # open and closed; no --state
   gh search issues --repo owner/name "<key words>" --limit 20
   ```
   Try two or three wordings; search matches words, not meaning. Look at the last few merged
   pull requests too: a recent fix next to yours tells you the status code, wording and test
   style the maintainer expects.
   ```bash
   gh pr list --repo owner/name --state merged --limit 10
   ```
   A closed pull request with a maintainer saying "this is intended" ends the candidate.
5. Ask whether it is by design. Look at the tests: a test asserting the current behaviour means someone chose it. Look at `git log -S` or `git blame` for the line.

## Decide with the score

```bash
python3 $S/score.py candidate --signals reproduced user_visible small_diff fast_repo
```

At this stage the result will be `not_ready` because the test and the suite run come later. Use
it to compare candidates: drop anything with `maybe_by_design` or `changes_public_output` unless
a maintainer has asked for the change. Keep at most a few candidates in `STATE.md`, each with its
reproduction, so a later tick can pick one up without redoing the search.

## When you find something bigger than a bug

A security problem is not a pull request. Do not open a public issue or pull request for it.
Tell the user, and point to the project's `SECURITY.md` for private reporting.

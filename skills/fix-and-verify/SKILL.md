---
name: fix-and-verify
description: Write the fix for a proven bug in an outside repository, add a regression test, and verify both with the project's own checks. Use after bug-hunt has produced a reproduction, and again when changing a pull request during review.
---

# Fixing and verifying

The maintainer will run their checks and read your test before they read your reasoning. Do
both first.

## Write the fix

- Branch from the upstream default branch (or the branch the project asks for). One bug, one branch, one pull request.
- Make the smallest change that fixes the cause. Do not reformat, rename or tidy nearby code; unrelated lines in a diff are the fastest way to lose a reviewer.
- Match the code around you: naming, error handling, comment style, import order. Add no dependency.
- Think about the neighbours of the fix. If you changed how `0` is handled, check `""`, `null` and `false`. If you bounded a loop, check the input just under and just over the bound.

## Write the test

- Put it where the project's tests for that code live, in their style and with their helpers.
- It must **fail on the default branch and pass with the fix**. Check both directions and keep both outputs:
  ```bash
  git stash        # or check out the base version of the source file only
  <test command>   # expect: fails, for the reason you described
  git stash pop
  <test command>   # expect: passes
  ```
- Cover the reported case, the neighbours you thought about, and one case that must keep working (so the fix cannot pass by breaking the normal path).
- Never edit an existing test to make it pass unless the test encoded the bug, and say so plainly in the pull request if you do.

## Run everything the project runs

Read the CI workflow files and `CONTRIBUTING` for the real list. The unit tests alone are often
not all of it: projects also run linters, formatters, type checkers, static analysis, benchmark
or pathological-input suites, and build steps. Run each one that applies to your change.

- A failure that also happens on the untouched default branch is not yours. Confirm that by running it there, and report it as pre-existing.
- If a check cannot be run locally (missing toolchain, a service you do not have), say that it was not run. Do not describe it as passing.
- Keep the exact counts: tests run, assertions, failures. They go in the pull request.

## Performance and safety of the fix itself

If the fix adds a loop, a regular expression or a scan over input, ask what happens on a very
long or hostile input. A correctness fix that makes parsing quadratic will be sent back.

## Commit

- Use the identity already in git config. Follow the project's commit message format, and the `attribution` policy in the config.
- Stage only the files you changed. Leave lock files and generated files alone unless the project wants them updated.

## Second opinion, then score

For anything beyond a one-line fix, give the diff and the reproduction to the `reviewer` agent
and ask it to break the fix. Then:

```bash
python3 $S/score.py candidate --signals reproduced regression_test suite_passes small_diff user_visible fast_repo
```

Only `"decision": "go"` moves on to `pr-writing`. `hold` means keep the branch and note why in
`STATE.md`; it is not a reason to pad the signals.

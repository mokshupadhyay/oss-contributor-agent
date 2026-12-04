---
name: pr-writing
description: Push a verified fix to the user's fork and open the pull request with a description a maintainer can check in a minute. Use only after fix-and-verify has ended with a "go" score.
---

# Opening the pull request

## Before the push

```bash
cd ~/.oss-agent/work/<name>
python3 $S/preflight.py --upstream owner/name --remote fork
```

It checks the remote is the user's fork, the fork's parent is the right project, the push is a
fast-forward, the commits use the user's identity, the attribution policy holds and no secret
file is included. It prints the commits that would go. Push only if it reports `"ok": true`:

```bash
git push fork <branch>
```

Check the limits once more: no other open pull request by the user in this repository, and the
daily and total caps in the config are not reached.

## The description

Use the project's pull request template if it has one, and fill every section honestly; do not
delete sections or tick boxes for things you did not do. Otherwise use this shape:

```
<What is wrong, in one or two sentences, from the user's point of view.>

Reproduction (on <default branch> at <short sha>):
    <the few lines>
    # actual:   <output>
    # expected: <output>

Cause: <one or two sentences naming the code.>

Fix: <what the change does, and what it deliberately leaves alone.>

Tests: <the new test, that it fails without the fix and passes with it, and the suite
counts you measured.>

<Anything the maintainer should decide: a behaviour change, a neighbour you did not touch.>
```

What makes a description work:

- **The title** follows the project's convention (look at recent merged titles) and says what changed, not "fix bug".
- **Link the issue** with the project's keyword (`Fixes #123`) when there is one.
- **Short.** A maintainer should be able to verify the claim from the reproduction alone.
- **Plain.** No praise for the project, no apology, no "I hope this helps", no emoji, no bullet list of virtues. Write the way the project's own contributors write.
- **Only measured facts.** If a check was not run, say so.
- **Name the trade-off** before the reviewer finds it. "This also changes X for callers who pass Y" earns more trust than a clean-looking diff.

Follow `attribution` from the config. If the project requires AI disclosure and the policy is
`disclose`, use their exact format.

## By profile

- `contributor`: show the user the title, the description and the commit list, and wait for a yes. Then `gh pr create`.
- `autonomous`: create it, then report.
- `drafter` and `observer`: write the title and description into `STATE.md` with the branch name. The user opens it.

```bash
gh pr create --repo owner/name --head <user>:<branch> --base <target> --title "..." --body-file <file>
```

## After it is open

- Record the pull request in `STATE.md` (repository, number, branch, what it fixes, what you are waiting for).
- Look at the checks once they finish. A check that waits for a maintainer's approval to run on a fork is normal; say nothing.
- Do not comment "ready for review", do not request reviewers, do not ping. The pull request is the notification.

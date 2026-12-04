# Field notes

These come from one real run: an AI-assisted effort to land pull requests in public repositories
the author did not own. Each note is something that went wrong, or nearly did, and the rule the
agent now follows because of it. The agent reads this file once per goal.

## Choosing where to work

- **Merge speed is the best predictor.** Projects that had recently merged pull requests from several outside authors within a few days merged ours too. Projects with a long queue of unreviewed outside pull requests mostly left ours open. Hence `scan_repos.py`.
- **Open is not merged.** At the end of the run more pull requests were open than merged. Opening more does not move the merged number; answering reviews does. Hence: sweep first, every tick.
- **Many small pull requests in one project look like farming**, even when each is correct, and a reviewer may weigh them that way. Hence one open pull request per repository.
- **Read the rules before the work, not after.** Fixes were finished and then held because the project needed a signed CLA, a DCO sign-off, signed commits, a description in the contributor's own words, or AI disclosure. Those are human steps. Hence `vet_repo.py` first, and a "waiting on you" list in every report.
- **Some projects do not want AI-assisted contributions.** Skip them. Do not look for a way around the rule.

## Proving and fixing

- **Run every suite the project runs, not only the unit tests.** A fix passed the unit tests and was sent back because it made a parsing scan quadratic; the project had a separate pathological-input suite that would have caught it. After bounding the scan, the same input went from about 3 seconds to about 0.03.
- **A correctness fix can break a neighbour.** The same review found inputs next to the fixed case that had stopped working. Hence: test the neighbours, and add the reviewer's examples as tests exactly as written.
- **The test must fail without the fix.** Every regression test is run against the base code first. A test that passes either way proves nothing.
- **A red check is not always yours.** Failures came from snapshot drift after a test-runner upgrade, static-analysis errors in files the pull request did not touch, coverage upload, preview deployments, and CLA jobs that failed at startup and passed on the next run. Check the default branch before changing anything.
- **Never loosen a test to get green.**

## Talking to maintainers

- **Answer every point, with output.** Replies that listed each requested case with its real result closed review rounds in one pass.
- **When a maintainer asks "what do you think?", answer and then build it their way.** One asked to support an input form the pull request had rejected; agreeing and implementing it was a one-line change plus tests.
- **Correct your own mistakes in the thread.** A reply once quoted an assertion count that did not match the run. A wrong number costs more trust than the correction does.
- **"Changes requested" goes stale.** After the fix is pushed and answered, the label stays until the reviewer returns. Do not push more commits or extra comments at it.
- **Sometimes the maintainer fixes it their own way and closes yours.** The bug was real and it got fixed. Leave it closed.
- **No force-push.** Follow-up commits and a merge of the default branch kept every review thread intact.
- **Some maintainers ask for a squash.** That is the one case where rewriting the branch is right, and it is the human's call: the agent reports the request and the commands, and does not force-push on its own.
- **Silence is normal.** One short ping after a week at most.

## Counting honestly

- **A search total can be wrong in both directions.** The first export was capped by the search API and mixed in the author's own organisation's pull requests. The audited number came from checking each pull request: merged, written by the author, merged by someone else, public repository, no push access. Hence `audit_merged.py`.
- **Say how the work was done.** When the count was used in an application, the text stated that the work was AI-assisted and pointed out which pull requests were small. The agent never denies AI assistance.

## Running the machine

- **GitHub punishes bursts.** Large GraphQL pages returned 502 and rapid calls hit the secondary rate limit. Small pages, a pause after every call, and retries fixed both.
- **Shells differ.** A loop that relied on word-splitting a variable worked in bash and produced 404s in zsh. The scripts are Python for that reason.
- **Workers commit, the lead verifies and pushes.** Subagents made local commits only. The lead checked the author, the diff and the before/after output, then checked the fork's parent, then pushed. A worker's report is a claim to verify, never an approval.
- **Check the fork's parent before pushing.** Fork names collide. `preflight.py` refuses when the parent is not the project the pull request targets.
- **Clones fill the disk.** A few hundred clones took tens of gigabytes. `cleanup_clones.py` removes only clones whose work is all on a remote and lists the rest.
- **Write state to a file.** Long runs lose context. `STATE.md` and the ledger are what the next tick starts from.
- **Mail is optional.** GitHub notification mail was useful as a prompt, but the mail connection dropped at times and the GitHub API had the same facts. The sweep reads GitHub directly.

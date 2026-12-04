# Changelog

## 0.2.2

- `repo-vetting`: correct `gh repo fork` command; push only when the pre-push check passes.

## 0.2.1

- Rules check: AI words must be whole words ("ai" inside "maintainers" caused false alarms); detects "signature that GitHub verifies" as a signed-commits rule.

## 0.2.0

From the first day of real use.

- Sweep: `--ack` remembers a triaged pull request until it gets a new commit or a new human comment; a review thread that was answered no longer counts as open; the last human comment shows its date.
- Rules check: detects CLA and DCO bots from the checks on recent pull requests.
- Skills: fixed a wrong `gh search` command in `bug-hunt`; more kinds of red check in `pr-sweep`; held work is re-checked on every merge; title and description are updated when review changes the behaviour; maintenance-only ticks when over the open limit.
- Added a plugin icon. Python 3.10 or newer.

## 0.1.0

First version.

- Commands: `setup`, `run`, `tick`, `status`.
- Skills: `oss-contribute`, `repo-vetting`, `bug-hunt`, `fix-and-verify`, `pr-writing`, `review-response`, `pr-sweep`.
- Agents: `bug-hunter`, `fixer`, `reviewer`.
- Guard hook with four permission profiles.
- Scripts: `scan_repos`, `vet_repo`, `sweep_prs`, `score`, `goal`, `preflight`, `audit_merged`, `cleanup_clones`, `setup`.

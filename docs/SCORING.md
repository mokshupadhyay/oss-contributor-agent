# Points for and against

Two scores keep the agent honest about quality. Both live in `scripts/score.py`; run
`python3 scripts/score.py signals` to print the current tables.

## 1. Before a pull request: is this fix good enough?

Each signal is something the agent has done or observed.

| Signal | Points | Meaning |
|---|---|---|
| `reproduced` | +5 | The bug shows on the upstream default branch, with real output. **Required.** |
| `regression_test` | +5 | A test fails before the fix and passes after. **Required.** |
| `suite_passes` | +3 | The project's own tests and linters pass. **Required.** |
| `fast_repo` | +3 | Outside pull requests merge there in 72 hours or less (median). |
| `user_visible` | +3 | A wrong result, crash or data loss a user would hit. |
| `confirmed_issue` | +3 | A maintainer confirmed the issue. |
| `small_diff` | +2 | About 50 changed lines or fewer, in three files or fewer. |
| `docs_match` | +1 | The documentation already promises the fixed behaviour. |
| `no_real_user` | −3 | Found only by reading code; nobody is known to hit it. |
| `large_diff` | −3 | |
| `changes_public_output` | −4 | Changes a public format or a default. |
| `maybe_by_design` | −6 | The current behaviour may be deliberate. |
| `duplicate`, `rule_blocker`, `open_pr_in_repo`, `unverified_claim` | block | Any one of these drops the candidate. |

Decision:

- any blocker → `drop`;
- a required signal missing → `not_ready`;
- total under the threshold (default 12) → `hold`;
- otherwise → `go`.

The three required signals alone give 13, so a proven, tested, passing fix clears the bar unless
something counts against it. A fix that may be by design (−6) needs a confirmed issue or a fast,
user-visible case to make up for it. That is the intent: doubt has to be paid for with evidence.

## 2. After a pull request: what happened?

Each outcome is appended to `~/.oss-agent/state/ledger.jsonl`.

| Event | Points |
|---|---|
| `merged` | +10 |
| `approved` | +3 |
| `merged_within_24h` | +2 |
| `maintainer_thanks` | +1 |
| `changes_requested` | −1 |
| `closed_fixed_by_maintainer` | −1 |
| `our_ci_failure` | −3 |
| `closed_by_design` | −4 |
| `wrong_claim_corrected` | −5 |
| `closed_duplicate` | −6 |
| `rule_violation` | −15 |
| `spam_complaint` | −30 |

The total per repository decides where to work next:

- a high score means the project and the agent work well together: prefer it;
- −10 or lower puts the repository in **cooldown**: no new pull requests there;
- a `rule_violation` or `spam_complaint` **blocks** the repository for good.

## Why these numbers

They are a starting point drawn from one run, not a measured model. The shape matters more than
the values: evidence is required, doubt costs more than size, a merge is worth about as much as
two bad closes cost, and a maintainer saying "stop" outweighs everything. Change the values in
`score.py` and this file together, and the tests will tell you if a decision flipped.

The score is never a target. The agent may not add a signal it has not earned to cross the
threshold; `unverified_claim` exists as a blocker for exactly that.

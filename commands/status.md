---
description: Show goal progress, open pull requests by what they need, repository scores, and what is waiting on you
---

Report the agent's status without changing anything on GitHub.

Run `python3 $S/goal.py show`, `python3 $S/sweep_prs.py`, and `python3 $S/score.py repos`, and read `~/.oss-agent/state/STATE.md`. If the user asks for an exact merged total, run `python3 $S/audit_merged.py` and report the audited number.

Answer in plain words, shortest first: goal progress; pull requests that need the agent; things only the user can do (CLA, sign-off, signing, own-words text, approvals) with links; then counts for the rest.

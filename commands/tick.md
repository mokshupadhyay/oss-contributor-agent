---
description: One pass of the agent loop — sweep open pull requests, answer reviews, then work on the next fix
---

Run one tick of the loop in the `oss-contribute` skill (load it first, then the skill for each step).

1. Read `~/.oss-agent/state/STATE.md` and the config. Run `python3 $S/goal.py show`.
2. Sweep (`pr-sweep`). Handle everything waiting on the agent (`review-response`). Record events with `score.py event`.
3. If the goal reports `done`: write a final report (merged since the start, open, held, what is waiting on the user), stop any running loop, and end.
4. If the limits leave room and the profile allows it, take the next step of one contribution: continue a candidate from `STATE.md` if there is one, otherwise vet a repository and hunt. One contribution per tick is enough; do not rush the verification to fit more in.
5. Update `STATE.md`. Report in a few lines: what changed, what is waiting on the user (with exact links), what the next tick will do. If nothing changed, say so in one line.

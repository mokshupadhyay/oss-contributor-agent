---
description: Give the agent a goal with a start and an end, run the first tick, and keep it going on a timer
argument-hint: "<goal, e.g. '10 merged PRs in Go CLI tools by 2027-01-15'>"
---

Start working toward this goal: **$ARGUMENTS**

1. Load the `oss-contribute` skill. Read `~/.oss-agent/config.json` and `state/STATE.md`. If the config is missing, stop and point to `/oss-contributor:setup`.
2. Turn the goal into `python3 $S/goal.py set [--merged N] [--until YYYY-MM-DD] [--focus "..."] [--note "..."]`. If the goal names neither a number nor a date, set it open-ended and say so. If `$ARGUMENTS` is empty, show the current goal with `goal.py show` and ask what the goal should be.
3. Read `docs/LESSONS.md` in the plugin once.
4. Run one full tick exactly as `/oss-contributor:tick` describes.
5. Keep it going. If the `loop` skill is available, invoke it with `30m /oss-contributor:tick` so the next ticks run on their own while this session is open. If it is not, tell the user the two other ways from `docs/HOW-IT-WORKS.md` (a `/loop` they type, or a scheduled headless run). Say plainly that an in-session loop stops when the session closes.

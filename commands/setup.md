---
description: Set up the oss-contributor agent — check tools, pick a permission profile, write the config
argument-hint: "[observer|drafter|contributor|autonomous]"
---

Set up the oss-contributor agent for this user. `$S` is the scripts folder named in the session-start line.

1. Run `python3 $S/setup.py --check` and show the result in plain words. If `gh` is not signed in or git has no identity, stop and tell the user the exact command to run themselves (`gh auth login`, `git config --global user.name ...`). Never sign in or set git config for them.
2. If `$ARGUMENTS` names a profile, use it. Otherwise ask the user (one question each, with the default first):
   - **Profile**: `drafter` (default; fixes locally, the user pushes and posts), `observer` (read-only reports), `contributor` (pushes to the user's fork and opens pull requests after the user approves each one), `autonomous` (opens pull requests without asking, inside the limits). Explain each in one line; see `docs/PERMISSIONS.md`.
   - **Attribution**: `none` (no AI lines in commits or pull requests; projects that require disclosure are held for the user) or `disclose` (follow each project's disclosure rule).
   - **Owners to leave out** of counts and sweeps: the user's own organisations or employer.
3. Run `python3 $S/setup.py --profile <p> --attribution <a> [--exclude-owner X ...]`. If a config already exists, show it and ask before using `--force`.
4. Tell the user what was written and where, that the matching Claude Code permission snippet is in `profiles/<profile>.settings.json` for them to merge into their own settings if they want fewer prompts (do not edit their settings yourself), and that `/oss-contributor:run <goal>` starts the work.

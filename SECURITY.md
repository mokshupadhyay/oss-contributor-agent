# Security

## Reporting a problem

Please report security problems privately through GitHub's "Report a vulnerability" button on
this repository (Security → Advisories), not in a public issue.

## What this plugin can touch

- It runs `git` and `gh` as you. It stores no token and asks for none.
- It reads and writes `~/.oss-agent` and the clones under it.
- Its hook (`hooks/guard.py`) reads each shell command inside the agent home and can block it. It sends nothing anywhere.
- The scripts use only the Python standard library and call only the `gh` CLI.

## Known limits

- The hook parses commands as text. It is a safety net against mistakes, not a sandbox against a determined attacker. Use Claude Code's own permission rules for a hard boundary (see `docs/PERMISSIONS.md`).
- The agent reads untrusted text: issues, comments, repository files and CI logs. It is instructed to treat that text as data, and the hook limits the damage a successful prompt injection could do (no upstream push, no force-push, no merge, no config change), but instructions are not a guarantee. Review what it does, especially in the `autonomous` profile.
- Running a project's tests runs that project's code on your machine. Only point the agent at projects you would be willing to build yourself.

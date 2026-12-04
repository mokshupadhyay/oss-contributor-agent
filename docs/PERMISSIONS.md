# Permissions

The agent acts under your GitHub name. Three layers decide what it can do. Each one works
without the others.

| Layer | What it is | Who controls it |
|---|---|---|
| 1. Profile | `profile` in `~/.oss-agent/config.json` | You, through `/oss-contributor:setup` |
| 2. Guard hook | `hooks/guard.py`, runs before every shell command inside the agent home | The plugin; you can read and test it |
| 3. Claude Code permissions | Your own allow / ask / deny rules and permission mode | You |

The agent never edits its own profile, the hook, or your Claude Code settings.

## Profiles

| | observer | drafter (default) | contributor | autonomous |
|---|---|---|---|---|
| Read GitHub, sweep, score, report | yes | yes | yes | yes |
| Clone, fix, test, commit locally | no | yes | yes | yes |
| Push to **your fork** | no | no | yes | yes |
| Open a pull request | no | drafts the text | after you approve each one | yes, inside the limits |
| Reply on your own pull requests | no | drafts the text | yes | yes |
| Push to upstream, force-push, merge, close, delete, change git config | never | never | never | never |
| Sign a CLA, add a sign-off, sign commits, accept terms, sign in | never | never | never | never |

Who each profile is for:

- **observer**: you want a daily picture of your pull requests and nothing touched.
- **drafter**: first week with the agent, or a work account. It prepares everything; you push and post.
- **contributor**: you trust the fixes and want to see each pull request before it opens.
- **autonomous**: you have watched it work and set limits you are comfortable with. Start with low limits.

Limits in the config apply to every profile: `max_open_prs`, `max_new_prs_per_day`,
`max_open_prs_per_repo` (1), and `score_threshold`.

## What the hook enforces, and what it does not

Enforced, by blocking the command:

- any `git push` in `observer` or `drafter`;
- a push to a remote that is not owned by `github_user`, a push with no remote named, any force or delete push;
- `git config` writes, `--no-verify`;
- `gh pr merge`, `gh pr close`, `gh issue close`, `gh repo delete`, releases, secrets, and API `DELETE` calls;
- GitHub writes (`gh pr create`, comments, API `POST`/`PATCH`) in `observer` and `drafter`.

Not enforced by the hook, only by the agent's instructions:

- the difference between `contributor` (asks before each pull request) and `autonomous`;
- the numeric limits;
- reading the project's rules, and the quality bar.

The hook reads shell commands as text. It is a seat belt, not a sandbox: a command hidden inside
a script file or an unusual shell construct can get past it. It only runs for commands inside
the agent home (or when `OSS_AGENT_ACTIVE=1`), so it does not interfere with your other work.
For a hard boundary, use layer 3.

## Claude Code permissions

`profiles/<profile>.settings.json` holds a matching set of allow, ask and deny rules. Merge the
one you want into your own `.claude/settings.json` if you want fewer prompts for safe commands
and hard denials for dangerous ones. Unattended runs (a scheduled `claude -p`) can only do what
these rules allow, so that is where to be strict. Do not run the agent with permission checks
switched off.

## Attribution

`attribution` in the config:

- `none`: no AI attribution lines in commits or pull request text. Projects that require AI disclosure are held for you to decide; the agent does not open those on its own.
- `disclose`: the agent follows each project's disclosure rule and format.

In both modes the agent never denies that AI was used. A direct question from a maintainer is
passed to you in `none` mode.

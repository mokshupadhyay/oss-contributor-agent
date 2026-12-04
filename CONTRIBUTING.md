# Contributing

Thanks for looking. Small, focused pull requests are easiest to review.

- Run the tests: `python3 -m unittest discover -s tests`. They need nothing but Python 3.10+.
- Try a change for real without installing it: `claude --plugin-dir . -p "/oss-contributor:status"` from a folder with a config. Follow each command in a skill you edit at least once; a wrong flag in an instruction is a bug.
- The scripts and the hook use only the standard library. Please keep it that way.
- A change to what the hook blocks or allows needs a test in `tests/test_guard.py` for both sides.
- A change to the points needs the same change in `docs/SCORING.md`.
- Skills are instructions for a model. Explain why a rule exists; a rule with a reason is followed better than a bare order.
- Do not weaken a safety rule (fork-only push, no force-push, no merge or close, no git config change, honesty about AI use) without an issue discussing it first.

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "hooks"))
import guard  # noqa: E402

REMOTES = {
    "fork": "https://github.com/alice/tool.git",
    "origin": "git@github.com:upstream-org/tool.git",
}


def lookup(remote, cwd):
    return REMOTES.get(remote, "")


def run(command, profile="contributor"):
    return guard.check(command, "/tmp", {"profile": profile, "github_user": "alice"}, lookup)


class GuardTest(unittest.TestCase):
    def test_push_to_own_fork_is_allowed(self):
        self.assertEqual(run("git push fork fix/thing"), [])
        self.assertEqual(run("cd repo && git push fork fix/thing"), [])
        self.assertEqual(run("git push -u fork fix/thing"), [])

    def test_push_to_upstream_is_blocked(self):
        self.assertTrue(run("git push origin fix/thing"))

    def test_push_without_remote_is_blocked(self):
        self.assertTrue(run("git push"))

    def test_force_push_is_blocked(self):
        for command in ("git push -f fork b", "git push --force fork b",
                        "git push --force-with-lease fork b", "git push fork +b",
                        "git push fork :b", "git push --delete fork b"):
            self.assertTrue(run(command), command)

    def test_no_verify_is_blocked(self):
        self.assertTrue(run("git commit --no-verify -m x"))
        self.assertTrue(run("git push --no-verify fork b"))

    def test_git_config_writes_are_blocked_reads_allowed(self):
        self.assertTrue(run("git config user.email someone@example.com"))
        self.assertTrue(run("git config --global user.name X"))
        self.assertEqual(run("git config --get user.email"), [])
        self.assertEqual(run("git -c core.pager=cat log -1"), [])

    def test_merge_and_close_are_never_allowed(self):
        for profile in guard.PROFILES:
            self.assertTrue(run("gh pr merge 5 -R o/r", profile))
            self.assertTrue(run("gh pr close 5 -R o/r", profile))
            self.assertTrue(run("gh repo delete o/r --yes", profile))

    def test_profiles_gate_public_writes(self):
        for command in ("gh pr create -R o/r --title t --body b", "gh pr comment 5 -R o/r --body hi",
                        "gh issue create -R o/r --title t"):
            self.assertTrue(run(command, "observer"), command)
            self.assertTrue(run(command, "drafter"), command)
            self.assertEqual(run(command, "contributor"), [], command)
            self.assertEqual(run(command, "autonomous"), [], command)

    def test_drafter_commits_but_does_not_push(self):
        self.assertEqual(run("git commit -m 'fix: thing'", "drafter"), [])
        self.assertTrue(run("git push fork b", "drafter"))
        self.assertTrue(run("git commit -m x", "observer"))

    def test_gh_api_reads_allowed_writes_gated(self):
        self.assertEqual(run("gh api repos/o/r/pulls/5", "observer"), [])
        self.assertEqual(run("gh api -X GET search/issues -f q=is:pr", "observer"), [])
        self.assertEqual(run("gh api graphql -f query='query{viewer{login}}'", "observer"), [])
        self.assertTrue(run("gh api repos/o/r/issues/5/comments -f body=hi", "observer"))
        self.assertTrue(run("gh api -X POST repos/o/r/issues/5/comments -f body=hi", "drafter"))
        self.assertTrue(run("gh api graphql -f query='mutation{x}'", "drafter"))
        self.assertEqual(run("gh api -X POST repos/o/r/issues/5/comments -f body=hi", "contributor"), [])
        self.assertTrue(run("gh api -X DELETE repos/o/r/git/refs/heads/b", "autonomous"))

    def test_wrappers_and_nested_shells_are_seen_through(self):
        for command in ('bash -c "git push -f fork b"', "command git push origin b",
                        "env X=1 git push --force fork b", "sudo git push origin b",
                        "time git push origin b", "xargs git push origin", "$(git push origin b)",
                        "(cd r && git push origin b)", "eval git push origin b",
                        "timeout 60 gh pr merge 5 -R o/r"):
            self.assertTrue(run(command), command)
        self.assertEqual(run('bash -c "git push fork b"'), [])
        self.assertEqual(run('echo "git push origin is bad"'), [])

    def test_ordinary_commands_pass(self):
        self.assertEqual(run("go test ./... && git status --short"), [])
        self.assertEqual(run("gh pr view 5 -R o/r --json state"), [])
        self.assertEqual(run("FOO=1 git log --oneline | head -3"), [])

    def test_unknown_profile_falls_back_to_drafter(self):
        self.assertTrue(guard.check("git push fork b", "/tmp", {"profile": "yolo", "github_user": "alice"}, lookup))

    def test_owner_of_url(self):
        self.assertEqual(guard.owner_of_url("https://github.com/Alice/tool.git"), "alice")
        self.assertEqual(guard.owner_of_url("git@github.com:alice/tool.git"), "alice")
        self.assertEqual(guard.owner_of_url("https://gitlab.com/alice/tool"), "")

    def test_scope(self):
        home = os.path.realpath("/tmp/oss-agent-home-test")
        self.assertTrue(guard.in_scope(home + "/work/repo", home))
        self.assertFalse(guard.in_scope("/tmp/elsewhere", home))


if __name__ == "__main__":
    unittest.main()

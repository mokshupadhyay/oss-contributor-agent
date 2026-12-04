import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import audit_merged  # noqa: E402
import cleanup_clones  # noqa: E402
import goal  # noqa: E402
import preflight  # noqa: E402
import scan_repos  # noqa: E402
import score  # noqa: E402
import sweep_prs  # noqa: E402
import vet_repo  # noqa: E402


def comment(login, at, body="text", kind="User"):
    return {"author": {"login": login, "__typename": kind}, "createdAt": at, "body": body}


def make_pr(**over):
    pr = {
        "repository": {"nameWithOwner": "o/r"}, "number": 7, "title": "fix", "state": "OPEN",
        "url": "u", "reviewDecision": None, "mergeable": "MERGEABLE",
        "comments": {"nodes": []}, "reviews": {"nodes": []}, "reviewThreads": {"nodes": []},
        "commits": {"nodes": [{"commit": {"committedDate": "2026-01-01T00:00:00Z",
                                          "statusCheckRollup": {"contexts": {"nodes": []}}}}]},
    }
    pr.update(over)
    return pr


class SweepTest(unittest.TestCase):
    def test_waiting_when_nothing_happened(self):
        self.assertEqual(sweep_prs.classify(make_pr(), "alice")["bucket"], "waiting")

    def test_needs_reply_after_new_human_comment(self):
        pr = make_pr(comments={"nodes": [comment("maint", "2026-01-02T00:00:00Z", "why?")]})
        self.assertEqual(sweep_prs.classify(pr, "alice")["bucket"], "needs_reply")

    def test_answered_comment_is_waiting(self):
        pr = make_pr(comments={"nodes": [comment("maint", "2026-01-02T00:00:00Z"),
                                         comment("alice", "2026-01-03T00:00:00Z")]})
        self.assertEqual(sweep_prs.classify(pr, "alice")["bucket"], "waiting")

    def test_bot_comments_are_ignored(self):
        pr = make_pr(comments={"nodes": [comment("codecov", "2026-01-02T00:00:00Z"),
                                         comment("some-app", "2026-01-02T00:00:00Z", kind="Bot")]})
        self.assertEqual(sweep_prs.classify(pr, "alice")["bucket"], "waiting")

    def test_stale_change_request_is_flagged(self):
        pr = make_pr(reviewDecision="CHANGES_REQUESTED",
                     reviews={"nodes": [{"author": {"login": "maint", "__typename": "User"},
                                         "state": "CHANGES_REQUESTED", "body": "fix x",
                                         "submittedAt": "2026-01-02T00:00:00Z"}]},
                     comments={"nodes": [comment("alice", "2026-01-03T00:00:00Z", "done")]})
        result = sweep_prs.classify(pr, "alice")
        self.assertEqual(result["bucket"], "changes_requested")
        self.assertTrue(result["stale_request"])

    def test_noise_checks_are_not_real_failures(self):
        contexts = {"nodes": [{"__typename": "CheckRun", "name": "Vercel – docs", "conclusion": "FAILURE"},
                              {"__typename": "StatusContext", "context": "coverage/coveralls", "state": "FAILURE"}]}
        pr = make_pr(commits={"nodes": [{"commit": {"committedDate": "2026-01-01T00:00:00Z",
                                                    "statusCheckRollup": {"contexts": contexts}}}]})
        result = sweep_prs.classify(pr, "alice")
        self.assertEqual(result["bucket"], "waiting")
        self.assertEqual(len(result["noise_failures"]), 2)

    def test_real_failure_and_conflict(self):
        contexts = {"nodes": [{"__typename": "CheckRun", "name": "test (3.12)", "conclusion": "FAILURE"}]}
        pr = make_pr(commits={"nodes": [{"commit": {"committedDate": "2026-01-01T00:00:00Z",
                                                    "statusCheckRollup": {"contexts": contexts}}}]})
        self.assertEqual(sweep_prs.classify(pr, "alice")["bucket"], "real_ci_failure")
        self.assertEqual(sweep_prs.classify(make_pr(mergeable="CONFLICTING"), "alice")["bucket"], "conflict")

    def test_approval_with_a_note_is_approved_not_needs_reply(self):
        pr = make_pr(reviewDecision="APPROVED",
                     reviews={"nodes": [{"author": {"login": "maint", "__typename": "User"}, "state": "APPROVED",
                                         "body": "lgtm, thanks", "submittedAt": "2026-01-02T00:00:00Z"}]})
        self.assertEqual(sweep_prs.classify(pr, "alice")["bucket"], "approved")
        self.assertEqual(sweep_prs.classify(dict(pr, mergeable="CONFLICTING"), "alice")["bucket"], "conflict")

    def test_answered_thread_is_not_open(self):
        thread = {"isResolved": False, "isOutdated": False, "comments": {"nodes": [
            dict(comment("maint", "2026-01-02T00:00:00Z", "add tests"), path="a.go")]}}
        pr = make_pr(reviewDecision="CHANGES_REQUESTED", reviewThreads={"nodes": [thread]},
                     comments={"nodes": [comment("alice", "2026-01-03T00:00:00Z", "done in abc")]})
        result = sweep_prs.classify(pr, "alice")
        self.assertEqual(result["open_threads"], [])
        self.assertTrue(result["stale_request"])

    def test_acknowledgement_holds_until_something_changes(self):
        contexts = {"nodes": [{"__typename": "CheckRun", "name": "lint", "conclusion": "FAILURE"}]}
        commit = {"oid": "a" * 40, "committedDate": "2026-01-01T00:00:00Z",
                  "statusCheckRollup": {"contexts": contexts}}
        row = sweep_prs.classify(make_pr(commits={"nodes": [{"commit": commit}]}), "alice")
        self.assertEqual(row["bucket"], "real_ci_failure")
        with tempfile.TemporaryDirectory() as folder:
            last, acks = os.path.join(folder, "last.json"), os.path.join(folder, "acks.json")
            with open(last, "w") as handle:
                json.dump([row], handle)
            sweep_prs.acknowledge("o/r#7", "lint fails in a file we did not touch", last, acks)
            with self.assertRaises(ValueError):
                sweep_prs.acknowledge("o/r#99", "", last, acks)
            saved = sweep_prs.load_acks(acks)
        same = sweep_prs.apply_acks([dict(row)], saved)[0]
        self.assertEqual((same["bucket"], same["was"]), ("acknowledged", "real_ci_failure"))
        new_commit = sweep_prs.apply_acks([dict(row, head="b" * 12)], saved)[0]
        self.assertEqual(new_commit["bucket"], "real_ci_failure")
        new_comment = sweep_prs.apply_acks([dict(row, newest_human="2026-02-01T00:00:00Z")], saved)[0]
        self.assertEqual(new_comment["bucket"], "real_ci_failure")

    def test_open_review_thread(self):
        thread = {"isResolved": False, "isOutdated": False, "comments": {"nodes": [
            dict(comment("maint", "2026-01-02T00:00:00Z", "use Clean"), path="a.go")]}}
        result = sweep_prs.classify(make_pr(reviewThreads={"nodes": [thread]}), "alice")
        self.assertEqual(result["bucket"], "needs_reply")
        self.assertEqual(result["open_threads"][0]["path"], "a.go")


class ScoreTest(unittest.TestCase):
    def test_go_needs_required_evidence_and_threshold(self):
        base = ["reproduced", "regression_test", "suite_passes"]
        self.assertEqual(score.score_candidate(base + ["small_diff"])["decision"], "go")
        self.assertEqual(score.score_candidate(base + ["maybe_by_design"])["decision"], "hold")
        self.assertEqual(score.score_candidate(["reproduced", "fast_repo", "user_visible", "small_diff"])["decision"],
                         "not_ready")

    def test_blockers_always_drop(self):
        signals = ["reproduced", "regression_test", "suite_passes", "user_visible", "fast_repo", "rule_blocker"]
        self.assertEqual(score.score_candidate(signals)["decision"], "drop")

    def test_unknown_signal_is_an_error(self):
        with self.assertRaises(ValueError):
            score.score_candidate(["reproduced", "vibes"])

    def test_ledger_and_repo_scores(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "ledger.jsonl")
            score.append_event("a/fast", "merged", 1, path=path)
            score.append_event("a/fast", "approved", 1, path=path)
            score.append_event("b/slow", "closed_by_design", 2, path=path)
            score.append_event("b/slow", "closed_duplicate", 3, path=path)
            score.append_event("c/angry", "spam_complaint", 4, path=path)
            repos = score.repo_scores(score.read_ledger(path))
        self.assertEqual(repos["a/fast"]["score"], 13)
        self.assertFalse(repos["a/fast"]["cooldown"])
        self.assertEqual(repos["b/slow"]["score"], -10)
        self.assertTrue(repos["b/slow"]["cooldown"])
        self.assertTrue(repos["c/angry"]["blocked"])


class VetTest(unittest.TestCase):
    def test_flags(self):
        self.assertEqual(vet_repo.scan_text("We do not accept AI-generated pull requests."), {"ai_banned": "skip"})
        self.assertIn("cla_required", vet_repo.scan_text("Please sign the CLA before we can merge."))
        self.assertIn("dco_required", vet_repo.scan_text("Add a Signed-off-by line (git commit -s)."))
        self.assertIn("ai_disclosure_required", vet_repo.scan_text("## AI use\nRequired. Which tools wrote code?"))
        self.assertIn("issue_first", vet_repo.scan_text("Please open an issue first to discuss the change."))
        self.assertIn("signed_commits_required", vet_repo.scan_text(
            "All commits in a pull request must have a signature that GitHub verifies."))
        self.assertEqual(vet_repo.scan_text("Run the tests with make test."), {})

    def test_ai_words_must_be_whole_words(self):
        # both lines were real false alarms: "ai" inside "maintainers"
        self.assertEqual(vet_repo.scan_text(
            "Please disclose any vulnerabilities found responsibly - report security issues to the maintainers."), {})
        self.assertEqual(vet_repo.scan_text("State the reason so maintainers can follow."), {})
        self.assertIn("ai_disclosure_required", vet_repo.scan_text("Please disclose any use of AI tools in the PR."))
        self.assertIn("ai_disclosure_required", vet_repo.scan_text("Indicate whether an LLM wrote the change."))

    def test_bot_checks_reveal_cla_and_dco(self):
        self.assertEqual(vet_repo.bot_flags(["license/cla", "build (3.12)"]), {"cla_required": "needs_human"})
        self.assertEqual(vet_repo.bot_flags(["DCO", "lint"]), {"dco_required": "needs_human"})
        self.assertEqual(vet_repo.bot_flags(["CLA Assistant Lite"]), {"cla_required": "needs_human"})
        self.assertEqual(vet_repo.bot_flags(["test", "classify", "docs"]), {})

    def test_verdict_is_the_worst_flag(self):
        self.assertEqual(vet_repo.verdict_for({}), "go")
        self.assertEqual(vet_repo.verdict_for({"cla_required": "needs_human"}), "needs_human")
        self.assertEqual(vet_repo.verdict_for({"cla_required": "needs_human", "ai_banned": "skip"}), "skip")


class ScanTest(unittest.TestCase):
    def test_merge_stats_counts_only_recent_outside_humans(self):
        now = datetime(2026, 2, 1, tzinfo=timezone.utc)

        def pr(login, assoc, created, merged, kind="User"):
            return {"author": {"login": login, "__typename": kind}, "authorAssociation": assoc,
                    "createdAt": created, "mergedAt": merged}
        prs = [
            pr("x", "CONTRIBUTOR", "2026-01-20T00:00:00Z", "2026-01-20T10:00:00Z"),
            pr("y", "NONE", "2026-01-21T00:00:00Z", "2026-01-22T00:00:00Z"),
            pr("x", "CONTRIBUTOR", "2026-01-25T00:00:00Z", "2026-01-25T02:00:00Z"),
            pr("owner", "MEMBER", "2026-01-25T00:00:00Z", "2026-01-25T01:00:00Z"),
            pr("dependabot", "CONTRIBUTOR", "2026-01-25T00:00:00Z", "2026-01-25T01:00:00Z", "Bot"),
            pr("old", "CONTRIBUTOR", "2025-10-01T00:00:00Z", "2025-10-02T00:00:00Z"),
        ]
        stats = scan_repos.merge_stats(prs, now)
        self.assertEqual(stats, {"outside_merges": 3, "outside_authors": 2, "median_hours": 10.0})
        self.assertTrue(scan_repos.worth_it(stats))
        self.assertFalse(scan_repos.worth_it(scan_repos.merge_stats(prs[:1], now)))


class PreflightTest(unittest.TestCase):
    def test_secret_paths(self):
        paths = ["src/a.py", ".env", "config/.env.local", "keys/id_rsa", "app/release.jks", "docs/environment.md"]
        self.assertEqual(preflight.secret_paths(paths), [".env", "config/.env.local", "keys/id_rsa", "app/release.jks"])

    def test_attribution_policy(self):
        messages = ["fix: thing\n\nCo-Authored-By: Claude <noreply@anthropic.com>", "fix: other",
                    "feat: x\n\nCo-authored-by: Jane Doe <jane@example.com>"]
        self.assertEqual(preflight.attribution_violations(messages, "none"), ["fix: thing"])
        self.assertEqual(preflight.attribution_violations(messages, "disclose"), [])

    def test_urls(self):
        self.assertEqual(preflight.owner_of_url("git@github.com:Alice/tool.git"), "alice")
        self.assertEqual(preflight.repo_of_url("https://github.com/alice/tool.git"), "alice/tool")


class AuditTest(unittest.TestCase):
    def test_problems(self):
        good_pr = {"merged": True, "user": {"login": "alice"}, "merged_by": {"login": "maint"}}
        good_repo = {"private": False, "fork": False, "archived": False, "permissions": {"push": False}}
        self.assertEqual(audit_merged.problems_for(good_pr, good_repo, "alice"), [])
        self.assertEqual(audit_merged.problems_for(dict(good_pr, merged_by={"login": "Alice"}), good_repo, "alice"),
                         ["self-merged"])
        self.assertIn("the user has push access",
                      audit_merged.problems_for(good_pr, dict(good_repo, permissions={"push": True}), "alice"))


class CleanupTest(unittest.TestCase):
    def test_local_only_work_is_detected(self):
        with tempfile.TemporaryDirectory() as folder:
            def git(*args):
                subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com",
                                "-c", "commit.gpgsign=false"] + list(args),
                               cwd=folder, check=True, capture_output=True)
            git("init", "-q")
            with open(os.path.join(folder, "a.txt"), "w") as handle:
                handle.write("one\n")
            git("add", "a.txt")
            git("commit", "-q", "-m", "first")
            self.assertEqual(cleanup_clones.local_only_work(folder), ["commits on no remote"])
            with open(os.path.join(folder, "a.txt"), "a") as handle:
                handle.write("two\n")
            self.assertIn("modified files", cleanup_clones.local_only_work(folder))


class GoalTest(unittest.TestCase):
    def test_progress(self):
        started = {"started_at": "2026-01-10T00:00:00Z", "merged": 2, "until": "2026-01-20", "focus": "go"}
        events = [{"event": "merged", "at": "2026-01-09T00:00:00Z"},   # before the goal started
                  {"event": "merged", "at": "2026-01-11T00:00:00Z"},
                  {"event": "approved", "at": "2026-01-12T00:00:00Z"}]
        day = datetime(2026, 1, 15, tzinfo=timezone.utc)
        self.assertEqual(goal.progress(started, events, day)["merged_since_start"], 1)
        self.assertFalse(goal.progress(started, events, day)["done"])
        more = events + [{"event": "merged", "at": "2026-01-13T00:00:00Z"}]
        self.assertEqual(goal.progress(started, more, day)["reason"], "target reached")
        late = datetime(2026, 1, 21, tzinfo=timezone.utc)
        self.assertEqual(goal.progress(started, events, late)["reason"], "deadline passed")
        open_ended = {"started_at": "2026-01-10T00:00:00Z", "merged": None, "until": None}
        self.assertFalse(goal.progress(open_ended, more, late)["done"])


if __name__ == "__main__":
    unittest.main()

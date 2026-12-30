"""Synthetic fixtures only. The normal suite needs neither macOS nor any model."""
from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from test_hakimi_mem import create_fixture_repo, hakimi_mem as cli, run_cli


class MemoryReviewTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.mem = create_fixture_repo(Path(tmp.name))
        self.notes = self.mem / "notes" / "sample-note.md"
        self.notes.write_text("a beach trip\na holiday\na recipe\n", encoding="utf-8")
        self.diary = self.mem / "diary" / "2026-01.md"
        self.diary.write_text(
            "## 2026-01-01 · First\n用户喜欢大字体。\n试用新字体。\n"
            "## 2026-01-02 · Second\n用户决定改回小字体。\n"
            "```text\n不要记录这一行。\n```\n", encoding="utf-8",
        )

    def invoke(self, *args):
        return run_cli(["--memory-dir", str(self.mem), *args])

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.mem, text=True).strip()

    def init_git(self):
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "Example")
        self.git("config", "user.email", "example@example.invalid")
        self.git("config", "commit.gpgsign", "false")
        self.git("add", ".")
        self.git("commit", "-qm", "fixture")

    @patch.object(cli, "semantic_scores", return_value=[[0.85, 0.1, 0.04]])
    def test_search_keeps_exact_hits_first_and_scope(self, scores):
        code, out, err = self.invoke("search", "holiday", "--semantic", "--scope", "notes", "--context", "0")
        self.assertEqual(code, 0, err)
        scores.assert_called_once_with("holiday", ["a beach trip", "a holiday", "a recipe"])
        self.assertIn(":2: [literal]", out.splitlines()[0])
        self.assertIn(":1: [related 0.85]", out.splitlines()[1])
        self.assertNotIn("recipe", out)
        _, limited, _ = self.invoke("search", "holiday", "--semantic", "--scope", "notes",
                                    "--context", "0", "--limit", "1")
        self.assertNotIn("trip", limited)

    def test_search_fallback_and_invalid_options(self):
        with patch.object(cli.sys, "platform", "linux"):
            code, out, err = self.invoke("search", "holiday", "--semantic", "--scope", "notes")
            self.assertEqual(code, 0, err)
            self.assertIn("Using literal search", err)
            self.assertIn("a holiday", out)
        for flag in ("--regex", "--case-sensitive"):
            code, _, _ = self.invoke("search", "holiday", "--semantic", flag)
            self.assertNotEqual(code, 0)

    def test_private_input_uses_stdin_and_malformed_scores_are_discarded(self):
        with patch.object(cli.sys, "platform", "darwin"), patch.object(cli.subprocess, "run") as call:
            call.return_value.stdout = '[[0.9]]'
            code, out, err = self.invoke("search", "holiday", "--semantic", "--scope", "notes")
            self.assertEqual(code, 0)
            self.assertIn("literal search", err)
            self.assertNotIn("holiday", str(call.call_args.args))
            self.assertEqual(json.loads(call.call_args.kwargs["input"])["query"], "holiday")
            self.assertNotIn("related", out)

    def test_skip_links_outside_the_vault(self):
        outside = self.mem.parent / "other.md"
        outside.write_text("external-content", encoding="utf-8")
        try:
            (self.mem / "notes" / "link.md").symlink_to(outside)
        except OSError:
            self.skipTest("symlinks unavailable")
        with patch.object(cli, "semantic_scores", return_value=None) as rank:
            _, out, _ = self.invoke("search", "external-content", "--scope", "notes", "--semantic")
            self.assertIn("No matches", out)
            self.assertNotIn("external-content", rank.call_args.args[1])

    @patch.object(cli, "semantic_scores", return_value=[[], [0.99], [0.83, 0.45]])
    def test_reflect_quotes_changes_and_pairs_only_different_days(self, rank):
        before = {p: p.read_bytes() for p in self.mem.rglob("*") if p.is_file()}
        code, out, err = self.invoke("reflect", "--month", "2026-01", "--semantic")
        self.assertEqual(code, 0, err)
        self.assertIn("优先核对是否有变更或撤回", out)
        self.assertIn("2026-01.md#L5", out)
        self.assertNotIn("不要记录这一行", out)
        pairs = out.split("### 不同日期提到的相近话题")[1]
        self.assertIn("2026-01-01 L2", pairs)
        self.assertIn("2026-01-02 L5", pairs)
        self.assertNotIn("L3", pairs)
        self.assertEqual(before, {p: p.read_bytes() for p in self.mem.rglob("*") if p.is_file()})

    def test_proposal_requires_cat_branch_and_preserves_review_edits(self):
        self.init_git()
        args = ["reflect", "--month", "2026-01", "--write-proposal", "--write-summary"]
        self.assertNotEqual(self.invoke(*args)[0], 0)
        self.assertFalse((self.mem / "summaries").exists())
        self.git("checkout", "-qb", "cat-pr/example")
        self.assertEqual(self.invoke(*args)[0], 0)
        proposal = self.mem / "proposals" / "consolidation-2026-01.md"
        self.assertIn("用户决定改回小字体", proposal.read_text(encoding="utf-8"))
        proposal.write_text("Reviewed draft", encoding="utf-8")
        self.assertNotEqual(self.invoke(*args)[0], 0)
        self.assertEqual(proposal.read_text(encoding="utf-8"), "Reviewed draft")

    def test_routine_commit_does_not_bundle_staged_proposal(self):
        self.init_git()
        draft = "proposals/next.md"
        (self.mem / draft).write_text("Await review", encoding="utf-8")
        self.git("add", draft)
        code, _, err = self.invoke("save", "--bump-session", "--commit", "routine")
        self.assertEqual(code, 0, err)
        self.assertEqual(self.git("diff", "--name-only", "HEAD^", "HEAD"), "state.json")
        self.assertEqual(self.git("diff", "--cached", "--name-only"), draft)


if __name__ == "__main__":
    unittest.main()

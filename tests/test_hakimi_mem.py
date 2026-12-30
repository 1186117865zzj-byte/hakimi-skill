#!/usr/bin/env python3
"""Unit tests for .agents/skills/hakimi/scripts/hakimi-mem.py."""

from __future__ import annotations

import importlib.util
import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT_PATH = REPO_ROOT / ".agents" / "skills" / "hakimi" / "scripts" / "hakimi-mem.py"

_SPEC = importlib.util.spec_from_file_location("hakimi_mem", SCRIPT_PATH)
assert _SPEC and _SPEC.loader
hakimi_mem = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(hakimi_mem)


def make_sample_state() -> dict:
    sample_day = "2026-01-01"
    return {
        "schema_version": 1,
        "cat_name": "Gemini (Sample)",
        "initialized_at": sample_day,
        "last_interaction_at": "2026-01-02",
        "session_count": 2,
        "stats": {
            "affection": 25,
            "affection_max": 100,
            "mood": "cheerful",
            "mood_code": "cheerful",
            "plane_ears_risk": 5,
            "dried_fish_stock": 10,
            "headpats_received": 1,
            "jiqi_streak_record": 3,
        },
        "current_outfit": "Default Star Outfit",
        "active_flags": ["memory_vault_online", "pr_review_enabled"],
        "milestones": [
            {"date": "2026-01-01", "event": "Initialized memory vault."},
            {"date": "2026-01-02", "event": "Merged sample Cat PR #1."},
        ],
        "pending_followups": ["Review next memory upgrade"],
    }


def create_fixture_repo(base: Path) -> Path:
    mem = base / "hakimi-memory"
    (mem / "diary").mkdir(parents=True)
    (mem / "notes").mkdir(parents=True)
    (mem / "proposals").mkdir(parents=True)

    (mem / "state.json").write_text(
        json.dumps(make_sample_state(), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    (mem / "profile.md").write_text(
        "# Memory Profile\n\n> Example note\n\n## Preferences\n- Call style: partner\n",
        encoding="utf-8",
    )
    (mem / "shared_memes.md").write_text(
        "# Shared Memes\n\n| Trigger | Reaction | Date |\n| :--- | :--- | :--- |\n"
        "| `sample_cue` | Sample catgirl response | 2026-01-01 |\n",
        encoding="utf-8",
    )
    (mem / "diary" / "2026-01.md").write_text(
        "# 2026-01 Diary\n\n"
        "## 2026-01-01 · Day One\n\n"
        "- **关键事件**：\n  - First sample session.\n\n"
        "## 2026-01-02 · Day Two\n\n"
        "- **关键事件**：\n  - Tested search keyword banana_star and link to [note](../notes/sample-note.md).\n",
        encoding="utf-8",
    )
    (mem / "notes" / "sample-note.md").write_text(
        "# Sample Research Note\n\n## Highlights\n- Contains unique token: nebula_42.\n",
        encoding="utf-8",
    )
    (mem / "proposals" / "README.md").write_text("# Proposals\n", encoding="utf-8")
    (mem / "proposals" / "001-sample.md").write_text(
        "# Proposal 001: Sample\n\nDetails here.\n",
        encoding="utf-8",
    )
    return mem


def run_cli(argv: list[str]) -> tuple[int, str, str]:
    out_buf = io.StringIO()
    err_buf = io.StringIO()
    with redirect_stdout(out_buf), redirect_stderr(err_buf):
        code = hakimi_mem.main(argv)
    return code, out_buf.getvalue(), err_buf.getvalue()


class HakimiMemTests(unittest.TestCase):
    def test_load_stateless_when_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "does-not-exist"
            # Force find_memory_dir to return None by patching temporarily.
            orig = hakimi_mem.find_memory_dir
            hakimi_mem.find_memory_dir = lambda explicit=None: None
            try:
                code, out, _ = run_cli(["load", "--memory-dir", str(missing), "--no-prs"])
            finally:
                hakimi_mem.find_memory_dir = orig
            self.assertEqual(code, 0)
            self.assertIn("stateless mode", out)

    def test_load_compact_shows_latest_diary_and_earlier_headings(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            mem = create_fixture_repo(Path(tmp))
            code, out, err = run_cli(["load", "--memory-dir", str(mem), "--no-prs"])
            self.assertEqual(code, 0, err)
            self.assertIn("affection: 25/100", out)
            self.assertIn("Review next memory upgrade", out)
            self.assertIn("showing latest 1 of 2 entries", out)
            self.assertIn("earlier headings: 2026-01-01 · Day One", out)
            self.assertIn("2026-01-02 · Day Two", out)
            self.assertIn("notes/sample-note.md", out)

    def test_index_write_and_check(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            mem = create_fixture_repo(Path(tmp))
            code, _, _ = run_cli(["index", "--memory-dir", str(mem), "--check"])
            self.assertEqual(code, 1)

            code, out, err = run_cli(["index", "--memory-dir", str(mem), "--write"])
            self.assertEqual(code, 0, err)
            self.assertIn("INDEX.md", out)

            code, out, _ = run_cli(["index", "--memory-dir", str(mem), "--check"])
            self.assertEqual(code, 0)
            self.assertIn("up to date", out)

            index_text = (mem / "INDEX.md").read_text(encoding="utf-8")
            self.assertIn("diary/2026-01.md", index_text)
            self.assertIn("notes/sample-note.md", index_text)
            self.assertIn("proposals/001-sample.md", index_text)

    def test_search_across_scopes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            mem = create_fixture_repo(Path(tmp))
            code, out, _ = run_cli(["search", "nebula_42", "--memory-dir", str(mem), "--scope", "notes"])
            self.assertEqual(code, 0)
            self.assertIn("notes/sample-note.md:4:", out)

            code, out, _ = run_cli(["search", "nebula_42", "--memory-dir", str(mem), "--scope", "diary"])
            self.assertEqual(code, 0)
            self.assertIn("No matches", out)

    def test_validate_catches_inflation_and_broken_links(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            mem = create_fixture_repo(Path(tmp))
            run_cli(["index", "--memory-dir", str(mem), "--write"])

            code, out, err = run_cli(["validate", "--memory-dir", str(mem), "--check-index", "--strict"])
            self.assertEqual(code, 0, err)
            self.assertIn("Validation passed", out)

            # Corrupt affection to 999 (anti-inflation guardrail).
            state = json.loads((mem / "state.json").read_text(encoding="utf-8"))
            state["stats"]["affection"] = 999
            (mem / "state.json").write_text(json.dumps(state), encoding="utf-8")

            # Add broken relative link.
            (mem / "notes" / "sample-note.md").write_text(
                "# Broken\nSee [missing](../diary/1999-99.md)\n",
                encoding="utf-8",
            )

            code, _, err = run_cli(["validate", "--memory-dir", str(mem)])
            self.assertEqual(code, 1)
            self.assertIn("anti-inflation", err)
            self.assertIn("broken relative link", err)

    def test_save_dry_run_and_apply(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            mem = create_fixture_repo(Path(tmp))
            run_cli(["index", "--memory-dir", str(mem), "--write"])

            # Dry-run should not mutate files.
            code, out, err = run_cli(
                [
                    "save",
                    "--memory-dir",
                    str(mem),
                    "--date",
                    "2026-01-03",
                    "--bump-session",
                    "--affection-delta",
                    "2",
                    "--diary-title",
                    "Dry Run Day",
                    "--dry-run",
                ]
            )
            self.assertEqual(code, 0, err)
            self.assertIn("[dry-run]", out)
            state_after_dry = json.loads((mem / "state.json").read_text(encoding="utf-8"))
            self.assertEqual(state_after_dry["stats"]["affection"], 25)

            # Real save updates state.json, appends diary, and refreshes INDEX.md.
            code, out, err = run_cli(
                [
                    "save",
                    "--memory-dir",
                    str(mem),
                    "--date",
                    "2026-01-03",
                    "--bump-session",
                    "--affection-delta",
                    "2",
                    "--headpats-delta",
                    "1",
                    "--mood",
                    "super happy",
                    "--mood-code",
                    "happy",
                    "--milestone",
                    "Completed Stage 1 memory upgrade.",
                    "--clear-followup",
                    "Review next memory upgrade",
                    "--diary-title",
                    "Stage 1 Upgrade",
                    "--diary-event",
                    "Added CLI and CI checks.",
                    "--diary-note",
                    "No more truncated startup logs!",
                ]
            )
            self.assertEqual(code, 0, err)
            self.assertIn("Saved memory updates", out)

            state = json.loads((mem / "state.json").read_text(encoding="utf-8"))
            self.assertEqual(state["session_count"], 3)
            self.assertEqual(state["stats"]["affection"], 27)
            self.assertEqual(state["stats"]["headpats_received"], 2)
            self.assertEqual(state["pending_followups"], [])
            self.assertEqual(state["milestones"][-1]["date"], "2026-01-03")

            diary_text = (mem / "diary" / "2026-01.md").read_text(encoding="utf-8")
            self.assertIn("## 2026-01-03 · Stage 1 Upgrade", diary_text)
            self.assertIn("Added CLI and CI checks.", diary_text)

            # INDEX.md should have been refreshed automatically.
            code, _, err = run_cli(["index", "--memory-dir", str(mem), "--check"])
            self.assertEqual(code, 0, err)

    def test_save_rejects_inflation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            mem = create_fixture_repo(Path(tmp))
            code, _, err = run_cli(
                [
                    "save",
                    "--memory-dir",
                    str(mem),
                    "--affection-delta",
                    "900",
                ]
            )
            self.assertEqual(code, 1)
            self.assertIn("failed validation", err)
            # Original state must remain intact.
            state = json.loads((mem / "state.json").read_text(encoding="utf-8"))
            self.assertEqual(state["stats"]["affection"], 25)

    def test_followup_lifecycle_and_validation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            mem = create_fixture_repo(Path(tmp))
            code, out, err = run_cli(
                [
                    "followup",
                    "add",
                    "Check new release notes",
                    "--due",
                    "2026-01-05",
                    "--hint",
                    "when surfing AI news",
                    "--priority",
                    "high",
                    "--date",
                    "2026-01-02",
                    "--memory-dir",
                    str(mem),
                ]
            )
            self.assertEqual(code, 0, err)
            self.assertIn("Added follow-up fu-001", out)

            # List as of 2026-01-10 should flag OVERDUE and HIGH.
            code, out, err = run_cli(
                ["followup", "list", "--today", "2026-01-10", "--memory-dir", str(mem)]
            )
            self.assertEqual(code, 0, err)
            self.assertIn("[fu-001]", out)
            self.assertIn("[HIGH]", out)
            self.assertIn("[OVERDUE due=2026-01-05]", out)
            self.assertIn("when surfing AI news", out)

            # Validation must pass with structured follow-up.
            code, _, err = run_cli(["validate", "--memory-dir", str(mem)])
            self.assertEqual(code, 0, err)

            # Resolve by ID.
            code, out, err = run_cli(["followup", "done", "fu-001", "--memory-dir", str(mem)])
            self.assertEqual(code, 0, err)
            self.assertIn("Resolved 1 follow-up", out)

            # Duplicate ID or invalid priority should fail validation.
            state = json.loads((mem / "state.json").read_text(encoding="utf-8"))
            state["pending_followups"] = [
                {"id": "fu-999", "topic": "One", "priority": "urgent"},
                {"id": "fu-999", "topic": "Two", "due": "2026-99-99"},
            ]
            (mem / "state.json").write_text(json.dumps(state), encoding="utf-8")
            code, _, err = run_cli(["validate", "--memory-dir", str(mem)])
            self.assertEqual(code, 1)
            self.assertIn("duplicate", err)
            self.assertIn("priority", err)
            self.assertIn("valid calendar date", err)

    def test_project_shards_index_and_search(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            mem = create_fixture_repo(Path(tmp))
            run_cli(["index", "--memory-dir", str(mem), "--write"])

            code, out, err = run_cli(
                [
                    "project",
                    "init",
                    "demo-app",
                    "--title",
                    "Demo App Context",
                    "--stack",
                    "Python, FastAPI",
                    "--summary",
                    "Track architectural choices for demo-app.",
                    "--date",
                    "2026-01-03",
                    "--memory-dir",
                    str(mem),
                ]
            )
            self.assertEqual(code, 0, err)
            self.assertIn("projects/demo-app.md", out)
            self.assertIn("INDEX.md", out)

            code, out, err = run_cli(
                [
                    "project",
                    "note",
                    "demo-app",
                    "Adopt SQLite WAL mode for local tests.",
                    "--section",
                    "decisions",
                    "--date",
                    "2026-01-04",
                    "--memory-dir",
                    str(mem),
                ]
            )
            self.assertEqual(code, 0, err)

            code, out, err = run_cli(["project", "list", "--memory-dir", str(mem)])
            self.assertEqual(code, 0, err)
            self.assertIn("demo-app [active]", out)
            self.assertIn("2026-01-04", out)

            code, out, err = run_cli(["project", "show", "demo-app", "--memory-dir", str(mem)])
            self.assertEqual(code, 0, err)
            self.assertIn("Adopt SQLite WAL mode", out)

            code, out, err = run_cli(
                ["search", "SQLite WAL", "--scope", "projects", "--memory-dir", str(mem)]
            )
            self.assertEqual(code, 0, err)
            self.assertIn("projects/demo-app.md", out)

            code, _, err = run_cli(["validate", "--check-index", "--strict", "--memory-dir", str(mem)])
            self.assertEqual(code, 0, err)

    def test_reflect_writes_summary_and_proposal_without_touching_diary(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            mem = create_fixture_repo(Path(tmp))
            run_cli(["index", "--memory-dir", str(mem), "--write"])
            original_diary = (mem / "diary" / "2026-01.md").read_text(encoding="utf-8")

            code, out, err = run_cli(
                [
                    "reflect",
                    "--month",
                    "2026-01",
                    "--date",
                    "2026-01-31",
                    "--write-summary",
                    "--write-proposal",
                    "--memory-dir",
                    str(mem),
                ]
            )
            self.assertEqual(code, 0, err)
            self.assertIn("summaries/2026-01.md", out)
            self.assertIn("proposals/consolidation-2026-01.md", out)

            # Original diary must remain byte-for-byte identical.
            self.assertEqual(
                (mem / "diary" / "2026-01.md").read_text(encoding="utf-8"),
                original_diary,
            )

            summary_text = (mem / "summaries" / "2026-01.md").read_text(encoding="utf-8")
            self.assertIn("../diary/2026-01.md", summary_text)
            self.assertIn("2026-01-01 · Day One", summary_text)

            proposal_text = (mem / "proposals" / "consolidation-2026-01.md").read_text(encoding="utf-8")
            self.assertIn("Review next memory upgrade", proposal_text)

            # Full validation (including relative links and INDEX.md) must pass!
            code, _, err = run_cli(["validate", "--check-index", "--strict", "--memory-dir", str(mem)])
            self.assertEqual(code, 0, err)


if __name__ == "__main__":
    unittest.main()

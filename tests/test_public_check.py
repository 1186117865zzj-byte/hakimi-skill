"""Exercise the scanner on an isolated, synthetic Git repository."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "check_public.py"


class PublicCheckTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "public"
        self.root.mkdir()
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "Fixture")
        self.git("config", "user.email", "fixture@example.invalid")
        self.git("config", "commit.gpgsign", "false")

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.root, text=True).strip()

    def check(self, *args, data="", ci=False):
        env = os.environ.copy()
        env["CI"] = "true" if ci else ""
        return subprocess.run([sys.executable, str(SCRIPT), *args], cwd=self.root, text=True,
                              capture_output=True, input=data, env=env)

    def stage(self, filename, text):
        path = self.root / filename
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        self.git("add", "--", filename)
        return path

    def test_staged_content_and_nested_paths(self):
        file = self.stage("docs/doc.md", "## 2026-01-01 · test\n- **当日状态**：Synthetic marker")
        file.write_text("clean working copy", encoding="utf-8")
        result = self.check()
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("Synthetic marker", result.stderr)
        self.git("add", "docs/doc.md")
        self.assertEqual(self.check().returncode, 0)
        self.stage("export/DIARY/old.md", "renamed")
        self.assertIn("reserved private path", self.check().stderr)

    def test_renamed_state_and_credentials(self):
        data = {"initialized_at": "2026-" + "01-01", "pending_followups": ["private fixture"]}
        self.stage("paste.txt", json.dumps(data))
        self.assertIn("populated memory state", self.check().stderr)
        self.stage("paste.txt", "ghp_" + "a" * 36)
        result = self.check()
        self.assertIn("possible credential", result.stderr)
        self.assertNotIn("a" * 36, result.stderr)

    def test_opt_in_prose_overlap_only_outside_ci(self):
        memory = self.root.parent / "sample"
        memory.mkdir()
        (memory / "state.json").write_text("{}", encoding="utf-8")
        body = "A fabricated and sufficiently long phrase about a tiny fictional archive."
        (memory / "profile.md").write_text(body, encoding="utf-8")
        self.stage("guide.md", "> " + body)
        self.assertEqual(self.check().returncode, 0)
        result = self.check("--compare-local", str(memory))
        self.assertIn("possible copy", result.stderr)
        self.assertNotIn(body, result.stderr)
        self.assertNotEqual(self.check("--compare-local", str(memory), ci=True).returncode, 0)

    def test_removed_intermediate_leak_and_main_push(self):
        self.stage("notes.txt", "safe")
        self.git("commit", "-qm", "base")
        base = self.git("rev-parse", "HEAD")
        self.stage("notes.txt", "ghp_" + "z" * 36)
        self.git("commit", "-qm", "flagged")
        self.stage("notes.txt", "safe again")
        self.git("commit", "-qm", "later")
        head = self.git("rev-parse", "HEAD")
        self.assertEqual(self.check().returncode, 0)
        self.assertNotEqual(self.check("--range", base, head).returncode, 0)
        line = f"refs/heads/example {head} refs/heads/main {base}\n"
        self.assertIn("pull request", self.check("--pre-push", "origin", data=line).stderr)
        self.assertIn("possible credential", self.check("--pre-push", "origin",
                      data=line.replace("heads/main", "heads/cat-pr/test")).stderr)


if __name__ == "__main__":
    unittest.main()

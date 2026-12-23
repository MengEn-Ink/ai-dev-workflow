"""Verify TRAE rules and memory sync directions, conflicts and check mode."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ai_workflow.trae_sync import (  # noqa: E402
    SyncEntry,
    check_entries,
    default_entries,
    project_memory_key,
    sync_entries,
)


class TraeSyncTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.repo = self.root / "repo.txt"
        self.external = self.root / "trae.txt"
        self.state = self.root / "state.json"
        self.entry = SyncEntry("demo", self.repo, self.external)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, path, text):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def read(self, path):
        return path.read_text(encoding="utf-8")

    def test_project_memory_key_matches_documented_format(self):
        self.assertEqual(
            project_memory_key(Path("/Users/example/work/ai-dev-workflow")),
            "-Users-example-work-ai-dev-workflow--p2-8b1cb3992f83f3153769",
        )

    def test_public_clone_only_syncs_tracked_user_rules(self):
        names = [entry.name for entry in default_entries(self.root, self.root / "trae-home", cloud=False)]
        self.assertEqual(names, ["user_rules"])

    def test_local_memory_is_included_when_present(self):
        self.write(self.root / "trae/memory/user_profile.md", "private\n")
        names = [entry.name for entry in default_entries(self.root, self.root / "trae-home", cloud=False)]
        self.assertEqual(names, ["user_rules", "user_profile", "project_memory"])

    def test_first_sync_pulls_external_then_pushes_repo_changes(self):
        self.write(self.external, "from-trea\n")
        results = sync_entries([self.entry], self.state, cloud=False)
        self.assertEqual(results[0].action, "pulled")
        self.assertEqual(self.read(self.repo), "from-trea\n")

        results = sync_entries([self.entry], self.state, cloud=False)
        self.assertEqual(results[0].action, "unchanged")

        self.write(self.repo, "repo-change\n")
        results = sync_entries([self.entry], self.state, cloud=False)
        self.assertEqual(results[0].action, "pushed")
        self.assertEqual(self.read(self.external), "repo-change\n")

        self.write(self.external, "trae-change\n")
        results = sync_entries([self.entry], self.state, cloud=False)
        self.assertEqual(results[0].action, "pulled")
        self.assertEqual(self.read(self.repo), "trae-change\n")

    def test_external_missing_pushes_repo(self):
        self.write(self.repo, "repo-only\n")
        results = sync_entries([self.entry], self.state, cloud=False)
        self.assertEqual(results[0].action, "pushed")
        self.assertEqual(self.read(self.external), "repo-only\n")

    def test_two_sided_changes_conflict_without_writing(self):
        self.write(self.repo, "base\n")
        self.write(self.external, "base\n")
        sync_entries([self.entry], self.state, cloud=False)
        self.write(self.repo, "repo-new\n")
        self.write(self.external, "trae-new\n")
        results = sync_entries([self.entry], self.state, cloud=False)
        self.assertEqual(results[0].action, "conflict")
        self.assertEqual(self.read(self.repo), "repo-new\n")
        self.assertEqual(self.read(self.external), "trae-new\n")

    def test_prefer_resolves_conflict(self):
        self.write(self.repo, "base\n")
        self.write(self.external, "base\n")
        sync_entries([self.entry], self.state, cloud=False)
        self.write(self.repo, "repo-new\n")
        self.write(self.external, "trae-new\n")
        results = sync_entries([self.entry], self.state, cloud=False, prefer="repo")
        self.assertEqual(results[0].action, "pushed")
        self.assertEqual(self.read(self.external), "repo-new\n")

        self.write(self.repo, "repo-second\n")
        self.write(self.external, "trae-second\n")
        results = sync_entries([self.entry], self.state, cloud=False, prefer="trae")
        self.assertEqual(results[0].action, "pulled")
        self.assertEqual(self.read(self.repo), "trae-second\n")

    def test_first_sync_without_baseline_and_different_content_conflicts(self):
        self.write(self.repo, "repo\n")
        self.write(self.external, "trae\n")
        results = sync_entries([self.entry], self.state, cloud=False)
        self.assertEqual(results[0].action, "conflict")

    def test_check_detects_equal_missing_and_drift(self):
        self.write(self.repo, "same\n")
        self.write(self.external, "same\n")
        self.assertEqual(check_entries([self.entry], cloud=False)[0].action, "ok")

        self.write(self.external, "different\n")
        self.assertEqual(check_entries([self.entry], cloud=False)[0].action, "drift")

        self.external.unlink()
        self.assertEqual(check_entries([self.entry], cloud=False)[0].action, "drift")

        self.repo.unlink()
        self.assertEqual(check_entries([self.entry], cloud=False)[0].action, "skipped")

    def test_cli_check_skips_without_trae_environment(self):
        result = subprocess.run(
            [
                sys.executable, str(ROOT / "scripts/sync_trae.py"), "check",
                "--root", str(self.root),
                "--trae-home", str(self.root / "missing"),
                "--no-cloud",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("SKIP", result.stdout)

    def test_cli_check_returns_nonzero_on_drift(self):
        repo_file = self.root / "trae/user_rules/ai-development-defaults.md"
        external_home = self.root / "trae-home"
        external_file = external_home / "user_rules/ai-development-defaults.md"
        self.write(repo_file, "repo\n")
        self.write(external_file, "trae\n")
        result = subprocess.run(
            [
                sys.executable, str(ROOT / "scripts/sync_trae.py"), "check",
                "--root", str(self.root),
                "--trae-home", str(external_home),
                "--no-cloud",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("FAIL user_rules", result.stdout)


if __name__ == "__main__":
    unittest.main()

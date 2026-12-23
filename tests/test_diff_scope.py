"""改动范围检查器的公开行为回归，运行真实 git 仓库。"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills" / "dev-agentnative-delivery" / "scripts" / "check_diff_scope.py"


def run_git(repo: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=True,
    )
    return result.stdout


def init_repo(root: Path) -> Path:
    repo = root / "repo"
    repo.mkdir()
    run_git(repo, "init", "-q")
    run_git(repo, "config", "user.email", "tester@example.com")
    run_git(repo, "config", "user.name", "Tester")
    (repo / "src").mkdir()
    (repo / "src" / "base.py").write_text("print('base')\n", encoding="utf-8")
    run_git(repo, "add", "-A")
    run_git(repo, "commit", "-q", "-m", "base")
    return repo


def base_sha(repo: Path) -> str:
    return run_git(repo, "rev-parse", "HEAD").strip()


def commit_all(repo: Path) -> None:
    run_git(repo, "add", "-A")
    run_git(repo, "commit", "-q", "-m", "change")


def run_check(repo: Path, base: str, *extra: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            "--repo",
            str(repo),
            "--base",
            base,
            "--format",
            "json",
            *extra,
        ],
        capture_output=True,
        text=True,
        check=False,
    )


def payload(result: subprocess.CompletedProcess) -> dict:
    return json.loads(result.stdout)


class DiffScopeTest(unittest.TestCase):
    def test_junk_blocks_and_categories_counted(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp))
            base = base_sha(repo)
            (repo / "src" / "app.py").write_text("x = 1\n", encoding="utf-8")
            (repo / "docs").mkdir()
            (repo / "docs" / "guide.md").write_text("# guide\n", encoding="utf-8")
            (repo / "examples").mkdir()
            (repo / "examples" / "demo.py").write_text("print(1)\n", encoding="utf-8")
            (repo / "tests").mkdir()
            (repo / "tests" / "test_x.py").write_text("def test_x():\n    pass\n", encoding="utf-8")
            (repo / ".DS_Store").write_text("junk\n", encoding="utf-8")
            commit_all(repo)

            result = run_check(repo, base)
            data = payload(result)
            self.assertEqual(result.returncode, 1)
            self.assertEqual(data["result"], "FAIL")
            self.assertEqual(
                data["counts"],
                {"source": 1, "test": 1, "example": 1, "doc": 1, "junk": 1, "warn": 2, "fail": 1},
            )
            junk = [item for item in data["findings"] if item["category"] == "junk"]
            self.assertEqual([item["path"] for item in junk], [".DS_Store"])
            self.assertEqual(junk[0]["level"], "FAIL")

    def test_allow_list_clears_warnings(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = init_repo(root)
            base = base_sha(repo)
            (repo / "docs").mkdir()
            (repo / "docs" / "guide.md").write_text("# guide\n", encoding="utf-8")
            (repo / "examples").mkdir()
            (repo / "examples" / "demo.py").write_text("print(1)\n", encoding="utf-8")
            commit_all(repo)

            allow = root / "allow.txt"
            allow.write_text("# 本次允许的产物\n docs/guide.md\nexamples/*\n".replace(" docs", "docs"), encoding="utf-8")
            result = run_check(repo, base, "--allow", str(allow))
            data = payload(result)
            self.assertEqual(result.returncode, 0)
            self.assertEqual(data["result"], "PASS")
            self.assertEqual(data["counts"]["warn"], 0)
            self.assertEqual(data["counts"]["doc"], 1)
            self.assertEqual(data["counts"]["example"], 1)

    def test_strict_turns_warnings_into_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp))
            base = base_sha(repo)
            (repo / "README.md").write_text("# readme\n", encoding="utf-8")
            commit_all(repo)

            relaxed = run_check(repo, base)
            self.assertEqual(relaxed.returncode, 0)
            self.assertEqual(payload(relaxed)["counts"]["warn"], 1)

            strict = run_check(repo, base, "--strict")
            self.assertEqual(strict.returncode, 1)
            self.assertEqual(payload(strict)["result"], "FAIL")

    def test_untracked_junk_warns_and_strict_blocks(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp))
            base = base_sha(repo)
            (repo / "node_modules").mkdir()
            (repo / "node_modules" / "pkg.js").write_text("module.exports = {}\n", encoding="utf-8")

            result = run_check(repo, base)
            data = payload(result)
            self.assertEqual(result.returncode, 0)
            self.assertEqual(data["counts"]["junk"], 1)
            self.assertEqual(data["counts"]["warn"], 1)
            self.assertEqual(data["findings"][0]["path"], "node_modules/pkg.js")
            self.assertEqual(data["findings"][0]["origin"], "untracked")

            strict = run_check(repo, base, "--strict")
            self.assertEqual(strict.returncode, 1)

            ignored = run_check(repo, base, "--no-untracked")
            self.assertEqual(ignored.returncode, 0)
            self.assertEqual(payload(ignored)["counts"]["junk"], 0)

    def test_staged_junk_blocks(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp))
            base = base_sha(repo)
            (repo / ".DS_Store").write_text("junk\n", encoding="utf-8")
            run_git(repo, "add", ".DS_Store")

            result = run_check(repo, base)
            data = payload(result)
            self.assertEqual(result.returncode, 1)
            self.assertEqual(data["findings"][0]["origin"], "staged")
            self.assertEqual(data["findings"][0]["level"], "FAIL")

    def test_source_only_change_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp))
            base = base_sha(repo)
            (repo / "src" / "feature.py").write_text("y = 2\n", encoding="utf-8")
            commit_all(repo)

            result = run_check(repo, base)
            data = payload(result)
            self.assertEqual(result.returncode, 0)
            self.assertEqual(data["counts"]["source"], 1)
            self.assertEqual(data["counts"]["junk"], 0)


if __name__ == "__main__":
    unittest.main()

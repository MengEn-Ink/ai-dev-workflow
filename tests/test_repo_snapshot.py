"""仓库快照脚本的公开行为回归，运行真实 git 仓库。"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills" / "dev-agentnative-delivery" / "scripts" / "repo_snapshot.py"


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


def current_branch(repo: Path) -> str:
    return run_git(repo, "symbolic-ref", "--short", "HEAD").strip()


def head_sha(repo: Path) -> str:
    return run_git(repo, "rev-parse", "HEAD").strip()


def snapshot(repo: Path, *extra: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--repo", str(repo), *extra],
        capture_output=True,
        text=True,
        check=False,
    )


def payload(result: subprocess.CompletedProcess) -> dict:
    return json.loads(result.stdout)


class RepoSnapshotTest(unittest.TestCase):
    def test_clean_repo_reports_branch_head_and_commits(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp))
            result = snapshot(repo, "--format", "json")
            data = payload(result)

            self.assertEqual(result.returncode, 0)
            self.assertEqual(data["branch"], current_branch(repo))
            self.assertEqual(data["head"], head_sha(repo))
            self.assertEqual(data["counts"], {"staged": 0, "modified": 0, "untracked": 0, "total": 0})
            self.assertTrue(data["recent_commits"][0].endswith("base"))

    def test_status_counts_and_text_truncation(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp))
            (repo / "src" / "base.py").write_text("print('changed')\n", encoding="utf-8")
            run_git(repo, "add", "src/base.py")
            (repo / "src" / "base.py").write_text("print('changed again')\n", encoding="utf-8")
            (repo / "notes.txt").write_text("todo\n", encoding="utf-8")

            data = payload(snapshot(repo, "--format", "json"))
            self.assertEqual(data["counts"], {"staged": 1, "modified": 1, "untracked": 1, "total": 2})

            text = snapshot(repo, "--max-status", "1").stdout
            self.assertIn("另有 1 条未显示", text)

    def test_upstream_ahead_and_behind(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp))
            branch = current_branch(repo)
            run_git(repo, "remote", "add", "origin", "https://example.invalid/repo.git")
            run_git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
            run_git(repo, "config", f"branch.{branch}.remote", "origin")
            run_git(repo, "config", f"branch.{branch}.merge", "refs/heads/main")
            (repo / "src" / "base.py").write_text("print('ahead')\n", encoding="utf-8")
            run_git(repo, "add", "-A")
            run_git(repo, "commit", "-q", "-m", "ahead")

            data = payload(snapshot(repo, "--format", "json"))
            self.assertEqual(data["upstream"], "origin/main")
            self.assertEqual(data["ahead"], 1)
            self.assertEqual(data["behind"], 0)

    def test_not_a_repo_returns_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = snapshot(Path(tmp), "--format", "json")
            self.assertEqual(result.returncode, 2)
            self.assertIn("不是可读取的 git 仓库", result.stderr)


if __name__ == "__main__":
    unittest.main()

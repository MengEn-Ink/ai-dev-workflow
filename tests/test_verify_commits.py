"""verify_commits.sh 的公开行为回归，运行真实 git 仓库与本地裸远端。

夹具只放 .txt 文件：脚本按文件类型调用 gofmt、ruff、prettier 等格式化器，
是否安装取决于本机环境，夹具避开这些类型，保证结果只取决于提交结构校验逻辑。
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills" / "dev-agentnative-delivery" / "scripts" / "verify_commits.sh"

SUBJECT = "feat(scope): 补充交付说明"
BODY = (
    "场景：缺少交付说明导致评审无法判断改动范围。\n"
    "改动：补充交付说明文档和入口示例。\n"
    "验证：新增回归用例覆盖说明展示，本地运行通过。"
)
COMMIT1_SUBJECT = "fix(scope): 修正交付说明入口"
COMMIT1_BODY = (
    "场景：交付说明入口缺失，评审看不到改动范围。\n"
    "改动：补上入口说明。\n"
    "验证：新增用例覆盖入口展示。"
)
COMMIT2_SUBJECT = "test(scope): 补充交付说明回归"
COMMIT2_BODY = (
    "场景：说明展示缺少回归保护，改动容易回退。\n"
    "改动：新增回归用例。\n"
    "验证：本地运行用例通过。"
)
COAUTHOR = "Co-Authored-By: Tester <tester@example.com>"


class VerifyCommitsTest(unittest.TestCase):
    """每个用例搭一个“基线 → 两条原子提交 → 可选压缩”的仓库后运行脚本。"""

    def setUp(self) -> None:
        root = Path(tempfile.mkdtemp(prefix="verify-commits-"))
        self.addCleanup(shutil.rmtree, root, ignore_errors=True)
        self.repo = root / "repo"
        self.remote = root / "remote.git"
        # 隔离全局 git 配置：全局提交钩子、签名等本机设置会拖慢夹具，结果也不应依赖它们。
        self.env = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
        self.repo.mkdir()
        self.git("init", "-q")
        self.git("config", "user.email", "tester@example.com")
        self.git("config", "user.name", "Tester")

    def git(self, *args: str) -> str:
        result = subprocess.run(
            ["git", "-C", str(self.repo), *args],
            capture_output=True, text=True, check=True, env=self.env)
        return result.stdout

    def commit(self, name: str, text: str, *message: str) -> None:
        (self.repo / name).write_text(text, encoding="utf-8")
        self.git("add", "-A")
        command = ["commit", "-q"]
        for part in message:
            command += ["-m", part]
        self.git(*command)

    def build(self, *, squash=False, lost_change=False, push=True,
              stale_push=False, dirty=False, base_coauthor=False,
              subject=SUBJECT, body=BODY) -> str:
        """返回整理前 head；默认得到两条原子提交、已推送的理想状态。"""
        base_message = ["build: 建立基线", "场景：提供对比起点，便于校验提交结构。"]
        if base_coauthor:
            base_message.append(COAUTHOR)
        self.commit("a.txt", "base\n", *base_message)
        self.base = self.git("rev-parse", "HEAD").strip()
        self.git("checkout", "-q", "-b", "feature")
        self.commit("a.txt", "base\n改动一\n", COMMIT1_SUBJECT, COMMIT1_BODY)
        self.commit("b.txt", "改动二\n", COMMIT2_SUBJECT, COMMIT2_BODY)
        pre_head = self.git("rev-parse", "HEAD").strip()

        if squash:
            self.git("reset", "-q", "--soft", self.base)
            if lost_change:
                # 模拟重建历史时漏掉第二个文件的改动。
                self.git("rm", "-q", "--cached", "b.txt")
                (self.repo / "b.txt").unlink()
            command = ["commit", "-q", "-m", subject]
            if body:
                command += ["-m", body]
            self.git(*command)

        self.git("init", "-q", "--bare", str(self.remote))
        self.git("remote", "add", "origin", str(self.remote))
        if push:
            self.git("push", "-q", "origin", "feature")
        if stale_push:
            # 推送后又改写提交，模拟本地比远端新一版。
            self.git("commit", "-q", "--amend", "-m", COMMIT2_SUBJECT, "-m", COMMIT2_BODY + "（已更新）")
        if dirty:
            (self.repo / "a.txt").write_text("未提交的修改\n", encoding="utf-8")
        return pre_head

    def verify(self, pre_head: str | None = None) -> subprocess.CompletedProcess:
        command = ["bash", str(SCRIPT), "--base", self.base]
        if pre_head:
            command += ["--pre-head", pre_head]
        return subprocess.run(
            command, cwd=self.repo, capture_output=True, text=True, check=False, env=self.env)

    def test_passes_with_multiple_atomic_commits(self) -> None:
        self.build()

        result = self.verify()

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("相对 base 有 2 条提交", result.stdout)
        self.assertIn("本地校验全部通过。", result.stdout)

    def test_passes_when_history_squashed_and_content_matches(self) -> None:
        pre_head = self.build(squash=True)

        result = self.verify(pre_head)

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("与整理前内容完全一致", result.stdout)

    def test_fails_when_rebuild_drops_a_change(self) -> None:
        pre_head = self.build(squash=True, lost_change=True)

        result = self.verify(pre_head)

        self.assertEqual(result.returncode, 1)
        self.assertIn("[FAIL] 与整理前存在差异", result.stdout)

    def test_fails_on_uncommitted_changes(self) -> None:
        self.build(dirty=True)

        result = self.verify()

        self.assertEqual(result.returncode, 1)
        self.assertIn("[FAIL] 存在未提交改动", result.stdout)

    def test_fails_when_local_head_is_ahead_of_remote(self) -> None:
        self.build(stale_push=True)

        result = self.verify()

        self.assertEqual(result.returncode, 1)
        self.assertIn("不一致，需要 push 或按显式 lease 更新", result.stdout)

    def test_fails_on_process_traces_english_title_and_missing_body(self) -> None:
        self.build(squash=True, subject="fix: round 2 wip", body="")

        result = self.verify()

        self.assertEqual(result.returncode, 1)
        self.assertIn("[FAIL] 提交", result.stdout)
        self.assertIn("标题带有过程痕迹", result.stdout)
        self.assertIn("标题缺少中文说明", result.stdout)
        self.assertIn("正文缺失或过短", result.stdout)

    def test_fails_when_subject_lacks_type_prefix(self) -> None:
        self.build(squash=True, subject="修正交付说明入口")

        result = self.verify()

        self.assertEqual(result.returncode, 1)
        self.assertIn("标题缺少 type 前缀", result.stdout)

    def test_fails_when_body_misses_scenario_and_verification(self) -> None:
        self.build(squash=True, body="改动：补充交付说明文档，调整说明入口的展示顺序。")

        result = self.verify()

        self.assertEqual(result.returncode, 1)
        self.assertIn("正文缺少问题场景", result.stdout)
        self.assertIn("正文缺少验证信息", result.stdout)

    def test_fails_when_repo_convention_requires_coauthor_trailer(self) -> None:
        self.build(base_coauthor=True)

        result = self.verify()

        self.assertEqual(result.returncode, 1)
        self.assertIn("仓库既有提交使用 Co-Authored-By trailer", result.stdout)

    def test_missing_base_exits_with_usage_error(self) -> None:
        result = subprocess.run(
            ["bash", str(SCRIPT)], cwd=self.repo, capture_output=True, text=True,
            check=False, env=self.env)

        self.assertEqual(result.returncode, 2)
        self.assertIn("--base 必须提供", result.stderr)


if __name__ == "__main__":
    unittest.main()

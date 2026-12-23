"""会话效率统计脚本的公开行为回归，使用本地目录模拟 ctx-cli 历史。"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "session_profile.py"
BASE_TS = 1765200000


def turn_file(directory: Path, offset: int, items: list[dict]) -> None:
    """按 TRAE 的命名习惯生成一轮历史文件：前 8 位是十六进制时间戳。"""
    name = f"{BASE_TS + offset:08x}" + "0de03a28977985bf.jsonl"
    lines = [json.dumps(item, ensure_ascii=False) for item in items]
    (directory / name).write_text("\n".join(lines) + "\n", encoding="utf-8")


def assistant(tools: list[tuple[str, str]]) -> dict:
    return {
        "role": "assistant",
        "tool_calls": [{"name": name, "arguments": json.dumps({"command": command})} for name, command in tools],
    }


def tool(content: str) -> dict:
    return {"role": "tool", "content": [content]}


def run(*extra: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *extra],
        capture_output=True,
        text=True,
        check=False,
    )


class SessionProfileTest(unittest.TestCase):
    def make_history(self, root: Path) -> Path:
        history = root / "history"
        busy = history / "session-busy"
        busy.mkdir(parents=True)
        turn_file(
            busy,
            0,
            [
                assistant([("Shell", "git status --short"), ("Read", "")]),
                tool('<shell_exit_code>0</shell_exit_code>'),
            ],
        )
        turn_file(
            busy,
            120,
            [
                assistant([("Shell", "git status --short"), ("Grep", "")]),
                tool('<shell_exit_code>1</shell_exit_code>'),
            ],
        )
        turn_file(
            busy,
            600,
            [assistant([("Shell", "cat README.md"), ("Edit", "")])],
        )
        idle = history / "session-idle"
        idle.mkdir()
        turn_file(idle, 0, [{"role": "assistant", "content": ["done"]}])
        return history

    def test_metrics_counted_per_session(self):
        with tempfile.TemporaryDirectory() as tmp:
            history = self.make_history(Path(tmp))
            result = run("--from-dir", str(history), "--format", "json")
            self.assertEqual(result.returncode, 0, result.stderr)
            data = {item["session"]: item for item in json.loads(result.stdout)}

            busy = data["session-busy"]
            self.assertEqual(busy["turns"], 3)
            self.assertEqual(busy["tool_calls"], 6)
            self.assertEqual(busy["shell_calls"], 3)
            self.assertEqual(busy["readonly_ratio"], round(3 / 3, 3))
            self.assertEqual(busy["duplicate_commands"], 1)
            self.assertEqual(busy["failed_outputs"], 1)
            self.assertEqual(busy["span_minutes"], 10.0)
            # 两段间隔分别为 2 分钟和 8 分钟，都计入活跃时段。
            self.assertEqual(busy["active_minutes"], 10.0)
            self.assertEqual(busy["top_tools"]["Shell"], 3)

            self.assertEqual(data["session-idle"]["tool_calls"], 0)

    def test_text_output_sorted_by_tool_calls(self):
        with tempfile.TemporaryDirectory() as tmp:
            history = self.make_history(Path(tmp))
            result = run("--from-dir", str(history))
            self.assertEqual(result.returncode, 0, result.stderr)
            lines = [line for line in result.stdout.splitlines() if line.strip()]
            self.assertIn("轮次", lines[0])
            self.assertTrue(lines[1].startswith("session-busy"))

    def test_missing_dir_returns_error(self):
        result = run("--from-dir", "/nonexistent/history")
        self.assertEqual(result.returncode, 2)
        self.assertIn("读取会话历史失败", result.stderr)


if __name__ == "__main__":
    unittest.main()

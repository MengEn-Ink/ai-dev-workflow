#!/usr/bin/env python3
"""按同一口径统计会话效率：轮次、活跃时长、只读命令、重复命令和失败输出。

默认从 ctx-cli 读取历史；也支持 `--from-dir` 指向本地目录做离线分析。
只读输入，不写仓库、不联网、不调用模型。
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

READONLY = re.compile(
    r"^\s*(cat|head|tail|sed\s+-n|sed\s+-e|grep|rg|ls|find|wc|stat|file|tree|"
    r"git\s+(status|log|show|diff|branch|remote)|echo|pwd|which|type)\b"
)
FAILED = re.compile(r'shell_exit_code[^0-9]{0,3}[1-9]|exit_code[^0-9]{0,3}[1-9]|exit code [1-9]')
SHELL_TOOLS = ("Shell", "RunCommand")
ACTIVE_GAP_MIN = 10
MIN_TS, MAX_TS = 946684800, 4102444800


def parse_ts(name: str, fallback: float) -> float:
    """文件名前 8 位十六进制是 TRAE 的创建时间；解析失败退回文件修改时间。"""
    match = re.match(r"^([0-9a-f]{8})", name)
    if match:
        value = int(match.group(1), 16)
        if MIN_TS <= value <= MAX_TS:
            return float(value)
    return fallback


def read_items(lines: list[str]) -> list[dict]:
    items = []
    for line in lines:
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict):
            items.append(obj)
    return items


def command_of(call: dict) -> str:
    try:
        return json.loads(call.get("arguments", "{}")).get("command", "")
    except json.JSONDecodeError:
        return ""


def analyze_session(name: str, turns: list[dict]) -> dict:
    """turns 按时间升序，每项含 ts 和 items。"""
    tools: Counter[str] = Counter()
    commands: list[str] = []
    failed = 0
    for turn in turns:
        for obj in turn["items"]:
            role = obj.get("role")
            if role == "assistant":
                for call in obj.get("tool_calls") or []:
                    tool = call.get("name", "?")
                    tools[tool] += 1
                    if tool in SHELL_TOOLS:
                        commands.append(command_of(call))
            elif role == "tool":
                text = "".join(obj.get("content") or [])
                if FAILED.search(text):
                    failed += 1
    gaps = [(turns[i + 1]["ts"] - turns[i]["ts"]) / 60 for i in range(len(turns) - 1)]
    active = sum(gap for gap in gaps if 0 < gap <= ACTIVE_GAP_MIN)
    readonly = sum(1 for cmd in commands if READONLY.match(cmd))
    duplicate = sum(count - 1 for count in Counter(commands).values() if count > 1)
    return {
        "session": name,
        "turns": len(turns),
        "started_at": datetime.fromtimestamp(turns[0]["ts"]).astimezone().isoformat(timespec="seconds"),
        "ended_at": datetime.fromtimestamp(turns[-1]["ts"]).astimezone().isoformat(timespec="seconds"),
        "span_minutes": round((turns[-1]["ts"] - turns[0]["ts"]) / 60, 1),
        "active_minutes": round(active, 1),
        "tool_calls": sum(tools.values()),
        "shell_calls": len(commands),
        "readonly_ratio": round(readonly / len(commands), 3) if commands else 0.0,
        "duplicate_commands": duplicate,
        "failed_outputs": failed,
        "top_tools": dict(tools.most_common(6)),
    }


def from_dir(root: Path) -> list[dict]:
    sessions = []
    for session_dir in sorted(p for p in root.iterdir() if p.is_dir()):
        files = sorted(session_dir.glob("*.jsonl"))
        if not files:
            continue
        turns = []
        for path in files:
            lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
            turns.append({"ts": parse_ts(path.name, path.stat().st_mtime), "items": read_items(lines)})
        turns.sort(key=lambda turn: turn["ts"])
        sessions.append(analyze_session(session_dir.name, turns))
    return sessions


def ctx(args: list[str]) -> str:
    result = subprocess.run(["ctx-cli", *args], capture_output=True, text=True, check=False)
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or f"ctx-cli {' '.join(args)} 失败")
    return result.stdout


def from_ctx(sessions: list[str] | None) -> list[dict]:
    if sessions is None:
        listing = ctx(["ls", "context://history"])
        # ls 同时返回目录和文件；会话是目录名。
        sessions = [line.split()[-1] for line in listing.splitlines() if line.split()[:1] == ["dir"]]
    results = []
    for session in sessions:
        listing = ctx(["ls", f"context://history/{session}"])
        files = sorted(line.split()[-1] for line in listing.splitlines() if line.strip().endswith(".jsonl"))
        turns = []
        for file_name in files:
            raw = ctx(["cat", f"context://history/{session}/{file_name}"])
            turns.append({"ts": parse_ts(file_name, 0.0), "items": read_items(raw.splitlines())})
        turns.sort(key=lambda turn: turn["ts"])
        results.append(analyze_session(session, turns))
    return results


def render(sessions: list[dict]) -> str:
    header = (
        f"{'会话':<24}{'轮次':>5}{'跨度min':>9}{'活跃min':>9}"
        f"{'工具':>7}{'只读%':>7}{'重复':>6}{'失败':>6}"
    )
    lines = [header]
    for item in sessions:
        lines.append(
            f"{item['session']:<24}{item['turns']:>5}{item['span_minutes']:>9.0f}"
            f"{item['active_minutes']:>9.0f}{item['tool_calls']:>7}"
            f"{item['readonly_ratio']:>7.0%}{item['duplicate_commands']:>6}"
            f"{item['failed_outputs']:>6}"
        )
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="按同一口径统计会话效率：轮次、活跃时长、只读命令、重复命令和失败输出"
    )
    parser.add_argument("--session", action="append", help="指定会话 ID，可重复；默认读取全部会话")
    parser.add_argument("--from-dir", type=Path, help="从本地目录读取 <会话>/<轮次>.jsonl，用于离线分析")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    args = parser.parse_args()

    try:
        if args.from_dir:
            sessions = from_dir(args.from_dir.resolve())
        else:
            sessions = from_ctx(args.session)
    except (OSError, RuntimeError) as exc:
        print(f"FAIL: 读取会话历史失败: {exc}", file=sys.stderr)
        return 2

    sessions.sort(key=lambda item: item["tool_calls"], reverse=True)
    if args.format == "json":
        print(json.dumps(sessions, ensure_ascii=False, indent=2))
    else:
        print(render(sessions))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

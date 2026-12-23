#!/usr/bin/env python3
"""一次输出仓库快照：时间、分支、上游、工作区状态和最近提交。

只读 git，不 fetch、不写仓库、不联网。用于替代同一轮里多次调用
git status、git rev-parse 和 date 的重复动作。
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path


def git(repo: Path, *args: str, allow_fail: bool = False) -> str:
    result = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        if allow_fail:
            return ""
        raise RuntimeError(result.stderr.strip() or f"git {' '.join(args)} 失败")
    return result.stdout.rstrip("\n")


def count_status(lines: list[str]) -> dict[str, int]:
    """按 git status --short 的首两列统计暂存、工作区和未跟踪文件。"""
    staged = modified = untracked = 0
    for line in lines:
        code = line[:2]
        if code == "??":
            untracked += 1
            continue
        if code[0] not in " ?":
            staged += 1
        if code[1] not in " ?":
            modified += 1
    return {"staged": staged, "modified": modified, "untracked": untracked, "total": len(lines)}


def read_snapshot(repo: Path, commits: int) -> dict:
    # --show-toplevel 在非仓库目录会失败，用它做入口校验；空仓库的 HEAD 允许不存在。
    top = Path(git(repo, "rev-parse", "--show-toplevel"))
    branch = git(top, "symbolic-ref", "--short", "-q", "HEAD", allow_fail=True) or "HEAD"
    head = git(top, "rev-parse", "HEAD", allow_fail=True) or None
    head_short = git(top, "rev-parse", "--short", "HEAD", allow_fail=True) or None
    upstream = git(top, "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}", allow_fail=True) or None
    ahead = behind = None
    if upstream:
        left, right = git(top, "rev-list", "--left-right", "--count", f"{upstream}...HEAD").split()
        behind, ahead = int(left), int(right)
    status = [line for line in git(top, "status", "--short", "-uall").splitlines() if line.strip()]
    recent = [line for line in git(top, "log", f"-n{commits}", "--oneline", allow_fail=True).splitlines() if line.strip()]
    return {
        "repo": str(top),
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "branch": branch,
        "head": head,
        "head_short": head_short,
        "upstream": upstream,
        "ahead": ahead,
        "behind": behind,
        "counts": count_status(status),
        "status": status,
        "recent_commits": recent,
    }


def render_text(data: dict, max_status: int) -> str:
    tracking = f"{data['branch']} -> {data['upstream'] or '-'}"
    if data["ahead"] is not None:
        tracking += f" (ahead {data['ahead']}, behind {data['behind']})"
    counts = data["counts"]
    lines = [
        f"仓库 {data['repo']}",
        f"时间 {data['generated_at']}",
        f"分支 {tracking}",
        f"HEAD {data['head_short'] or '-'}",
        f"状态 {counts['total']} 个变更（staged {counts['staged']} / modified {counts['modified']} / untracked {counts['untracked']}）",
    ]
    shown = data["status"][:max_status]
    lines.extend(f"  {line}" for line in shown)
    if len(data["status"]) > len(shown):
        lines.append(f"  ... 另有 {len(data['status']) - len(shown)} 条未显示（用 --format json 看全量）")
    lines.append("最近提交")
    if data["recent_commits"]:
        lines.extend(f"  {line}" for line in data["recent_commits"])
    else:
        lines.append("  （无提交）")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="只读输出仓库快照，替代多次 git status、rev-parse 和 date")
    parser.add_argument("--repo", type=Path, default=Path("."), help="目标仓库路径，默认当前目录")
    parser.add_argument("--commits", type=int, default=5, help="最近提交条数，默认 5")
    parser.add_argument("--max-status", type=int, default=40, help="文本输出最多显示的状态行数，默认 40")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    args = parser.parse_args()

    repo = args.repo.resolve()
    try:
        data = read_snapshot(repo, args.commits)
    except RuntimeError as exc:
        print(f"FAIL: 不是可读取的 git 仓库: {exc}", file=sys.stderr)
        return 2

    if args.format == "json":
        print(json.dumps(data, ensure_ascii=False, indent=2))
    else:
        print(render_text(data, max(0, args.max_status)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

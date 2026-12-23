#!/usr/bin/env python3
"""提交前确定性检查：新增文件是否超出本次改动范围。

只读 git 信息，不写仓库、不联网、不调用模型。默认把垃圾文件视为阻断，
文档、示例视为提醒；`--strict` 时提醒也阻断。
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import subprocess
import sys
from pathlib import Path
from typing import Iterable

JUNK_PATTERNS = (
    ".DS_Store",
    "Thumbs.db",
    "*.log",
    "*.tmp",
    "*.bak",
    "*.orig",
    "*.rej",
    "*.swp",
    "*~",
    "*.pyc",
    "__pycache__/*",
    ".pytest_cache/*",
    ".mypy_cache/*",
    "node_modules/*",
    ".venv/*",
    "venv/*",
    "reports/*",
    "*.ipynb_checkpoints/*",
)

TEST_PATTERNS = (
    "test_*.py",
    "*_test.py",
    "*_test.go",
    "*_test.rs",
    "*Test.java",
    "*.test.ts",
    "*.test.tsx",
    "*.test.js",
    "*.spec.ts",
    "*.spec.tsx",
    "*.spec.js",
    "tests/*",
    "test/*",
    "__tests__/*",
    "spec/*",
    "testdata/*",
    "fixtures/*",
    "cypress/*",
    "e2e/*",
)

EXAMPLE_PATTERNS = (
    "example/*",
    "examples/*",
    "demo/*",
    "demos/*",
    "sample/*",
    "samples/*",
    "seed/*",
    "seeds/*",
    "playground/*",
)

DOC_PATTERNS = (
    "*.md",
    "*.mdx",
    "*.rst",
    "docs/*",
    "doc/*",
    "documentation/*",
)

CATEGORIES = (
    ("junk", JUNK_PATTERNS, "FAIL"),
    ("test", TEST_PATTERNS, "NOTE"),
    ("example", EXAMPLE_PATTERNS, "WARN"),
    ("doc", DOC_PATTERNS, "WARN"),
)


def git(repo: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or "git 命令失败")
    return result.stdout


def matches(path: str, patterns: Iterable[str]) -> bool:
    name = Path(path).name
    return any(fnmatch.fnmatch(path, pattern) or fnmatch.fnmatch(name, pattern) for pattern in patterns)


def classify(path: str) -> str:
    for category, patterns, _ in CATEGORIES:
        if matches(path, patterns):
            return category
    return "source"


def level_of(category: str) -> str:
    for name, _, level in CATEGORIES:
        if name == category:
            return level
    return "OK"


def added_in_range(repo: Path, base: str, head: str) -> list[str]:
    output = git(repo, "diff", "--name-only", "--diff-filter=A", f"{base}..{head}")
    return [line for line in output.splitlines() if line.strip()]


def added_in_worktree(repo: Path) -> list[tuple[str, str]]:
    output = git(repo, "status", "--porcelain", "-z", "-uall")
    paths: list[tuple[str, str]] = []
    for entry in output.split("\0"):
        if len(entry) < 4:
            continue
        status, path = entry[:2], entry[3:]
        if status == "??":
            paths.append((path, "untracked"))
        elif status in {"A ", "AM"}:
            paths.append((path, "staged"))
    return paths


def load_allow(path: Path | None) -> list[str]:
    if path is None:
        return []
    lines = path.read_text(encoding="utf-8").splitlines()
    return [line.strip() for line in lines if line.strip() and not line.strip().startswith("#")]


def collect(repo: Path, base: str, head: str, include_untracked: bool) -> list[tuple[str, str]]:
    items: dict[str, str] = {}
    for path in added_in_range(repo, base, head):
        items[path] = "commit"
    if include_untracked:
        for path, origin in added_in_worktree(repo):
            if origin == "staged" or path not in items:
                items[path] = origin
    return sorted(items.items())


def check(files: list[tuple[str, str]], allow: list[str]) -> list[dict[str, str]]:
    findings = []
    for path, origin in files:
        category = classify(path)
        level = level_of(category)
        if level == "FAIL" and origin == "untracked":
            level = "WARN"
        if level != "OK" and matches(path, allow):
            level = "OK"
        findings.append({"path": path, "category": category, "level": level, "origin": origin})
    return findings


def counts(findings: list[dict[str, str]]) -> dict[str, int]:
    summary = {"source": 0, "test": 0, "example": 0, "doc": 0, "junk": 0, "warn": 0, "fail": 0}
    for item in findings:
        summary[item["category"]] += 1
        if item["level"] == "WARN":
            summary["warn"] += 1
        if item["level"] == "FAIL":
            summary["fail"] += 1
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(
        description="检查本次改动新增的文件是否超出范围：垃圾文件阻断，文档与示例提醒"
    )
    parser.add_argument("--repo", type=Path, default=Path("."), help="目标仓库路径，默认当前目录")
    parser.add_argument("--base", required=True, help="对比基线，例如 origin/main 或某个 SHA")
    parser.add_argument("--head", default="HEAD", help="对比终点，默认 HEAD")
    parser.add_argument("--allow", type=Path, help="允许清单文件，每行一个路径或 glob，可用 # 注释")
    parser.add_argument("--no-untracked", action="store_true", help="不检查工作区未跟踪与已暂存的新文件")
    parser.add_argument("--strict", action="store_true", help="文档、示例等提醒也视为阻断")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    args = parser.parse_args()

    repo = args.repo.resolve()
    try:
        files = collect(repo, args.base, args.head, not args.no_untracked)
    except RuntimeError as exc:
        print(f"FAIL: 读取 git 信息失败: {exc}", file=sys.stderr)
        return 2

    findings = check(files, load_allow(args.allow))
    summary = counts(findings)
    blocked = summary["fail"] > 0 or (args.strict and summary["warn"] > 0)

    if args.format == "json":
        print(
            json.dumps(
                {
                    "repo": str(repo),
                    "base": args.base,
                    "head": args.head,
                    "strict": args.strict,
                    "result": "FAIL" if blocked else "PASS",
                    "counts": summary,
                    "findings": findings,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 1 if blocked else 0

    for item in findings:
        if item["level"] != "OK":
            print(f"{item['level']}: {item['category']} [{item['origin']}] {item['path']}")
    print(
        f"新增文件 {len(findings)} 个：源码 {summary['source']} / 测试 {summary['test']} "
        f"/ 文档 {summary['doc']} / 示例 {summary['example']} / 垃圾 {summary['junk']}"
    )
    if blocked:
        print("FAIL: 有垃圾文件或严格模式下有超标产物，先删掉再提交", file=sys.stderr)
        return 1
    print("PASS: 新增文件都在可解释的范围内")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

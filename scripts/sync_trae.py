#!/usr/bin/env python3
"""检查或同步 TRAE 规则与 durable memory；不调用模型，也不执行平台动作。"""
from __future__ import annotations

from dataclasses import asdict
import argparse
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ai_workflow.trae_sync import (  # noqa: E402
    check_entries,
    ctx_cli_available,
    default_entries,
    sync_entries,
)


def _json(results) -> str:
    return json.dumps([asdict(result) for result in results], ensure_ascii=False, indent=2)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("check", "sync"), help="check 只检查漂移；sync 双向同步")
    parser.add_argument("--root", type=Path, default=ROOT, help="仓库根目录")
    parser.add_argument(
        "--trae-home",
        type=Path,
        default=Path(os.environ.get("TRAE_HOME", str(Path.home() / ".trae-cn"))),
        help="TRAE 本机目录，默认 ~/.trae-cn 或 TRAE_HOME",
    )
    parser.add_argument("--state", type=Path, help="同步基线文件，默认 <root>/.git/trae-sync-state.json")
    parser.add_argument("--no-cloud", action="store_true", help="不读写 context:// 云端记忆")
    parser.add_argument("--prefer", choices=("repo", "trae"), help="两侧冲突时保留哪一侧")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    args = parser.parse_args()

    root = args.root.resolve()
    trae_home = args.trae_home.expanduser()
    cloud = not args.no_cloud and ctx_cli_available()
    if not trae_home.exists() and not cloud:
        print("SKIP: 未检测到 TRAE 规则或记忆目录")
        return 0

    entries = default_entries(root, trae_home, cloud=cloud)
    if args.command == "check":
        results = check_entries(entries, cloud=cloud)
        failed = any(result.action == "drift" for result in results)
        if args.json:
            print(_json(results))
        elif failed:
            for result in results:
                if result.action == "drift":
                    print(f"FAIL {result.name}: {result.detail}")
                    print(f"  仓库: {result.repo_path}")
                    print(f"  TRAE: {result.external_path}")
            print("处理: 先核对两侧差异，再运行 make trae-sync；不要直接覆盖。")
        elif all(result.action == "skipped" for result in results):
            print("SKIP: 仓库与 TRAE 都没有可同步文件")
        else:
            print("PASS: TRAE 规则与 durable memory 和仓库一致")
        return 1 if failed else 0

    state_path = args.state or (root / ".git/trae-sync-state.json")
    try:
        results = sync_entries(entries, state_path, cloud=cloud, prefer=args.prefer)
    except (OSError, ValueError) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1

    conflicts = [result for result in results if result.action == "conflict"]
    if args.json:
        print(_json(results))
    else:
        for result in results:
            print(f"{result.action.upper():9} {result.name}: {result.detail}")
        if conflicts:
            print("处理: 手动合并两侧内容后重跑 make trae-sync，或明确使用 --prefer repo|trae。", file=sys.stderr)
        else:
            print("PASS: TRAE 规则与 durable memory 已同步")
    return 1 if conflicts else 0


if __name__ == "__main__":
    raise SystemExit(main())

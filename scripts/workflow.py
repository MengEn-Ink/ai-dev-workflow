#!/usr/bin/env python3
"""Check and inspect workflow contracts; never run skills or platform commands."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ai_workflow import WorkflowRepository
from ai_workflow.feedback import check_context, measure


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT, help="仓库根目录")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("check", help="校验工作流注册")
    for name, help_text in (("plan", "输出离线计划，不执行 Skill 或平台命令"),
                            ("doctor", "仅检查本地 PATH，身份权限保持 UNKNOWN")):
        command = commands.add_parser(name, help=help_text)
        command.add_argument("--mode", default="feature", help="feature/bugfix/review/release/read-only")
        command.add_argument("--adapter", default="local", help="local/github/devx/bytecli/data")
        command.add_argument("--category", help="agentnative/charts；省略时只生成共享计划")
        command.add_argument("--scope", help="LOCAL_PACKAGE/NON_PRODUCTION/MERGE/RELEASE；不授予授权")
        command.add_argument("--asset", help="charts 的 chart/dashboard/dataset/sql/task；需复核影响图")
        command.add_argument("--format", choices=("text", "json"), default="text")
    evaluation = commands.add_parser("eval", help="运行离线路由情景，不评测模型或平台质量")
    evaluation.add_argument("--cases", type=Path, help="情景 JSON 文件，默认读取所选仓库的情景")
    evaluation.add_argument("--format", choices=("text", "json"), default="text")
    for name, help_text in (
        ("context-check", "离线校验来源元数据；不读取平台或推进水位"),
        ("measure", "汇总脱敏真实任务记录；不判定质量提升"),
    ):
        command = commands.add_parser(name, help=help_text)
        command.add_argument("--input", type=Path, required=True, help="仓库外的脱敏 JSON")
        command.add_argument("--format", choices=("text", "json"), default="text")
        command.add_argument("--as-of", help="带时区的固定检查时点，默认当前 UTC")
    args = parser.parse_args()
    repository = WorkflowRepository(args.root)
    if args.command in ("context-check", "measure"):
        try:
            raw = args.input.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            print("FAIL 输入文件读取失败（IO_ERROR）", file=sys.stderr)
            return 1
        try:
            payload = json.loads(raw)
        except ValueError:
            print("FAIL 输入不是有效 JSON（INVALID_JSON）", file=sys.stderr)
            return 1
        try:
            output = (check_context(payload, args.as_of) if args.command == "context-check"
                      else measure(payload, args.as_of))
        except ValueError as exc:
            print(f"FAIL {exc}", file=sys.stderr)
            return 1
        if args.format == "json":
            print(json.dumps(output, ensure_ascii=False, indent=2, allow_nan=False))
        else:
            if args.command == "context-check":
                print(f"来源元数据：{output['metadata_status']}；仍须原文与确认依据复核")
                for name, reasons in output["coverage_reasons"].items():
                    print(f"{name} 检索：{output['coverage'][name]['status']}；"
                          f"{', '.join(reasons) or '未发现元数据过期'}")
                for source in output["sources"]:
                    print(f"{source['source_key']}：{', '.join(source['reasons']) or '未发现元数据变化'}")
            else:
                print(f"任务统计：{output['status']}；排除非真实样本 {output['excluded_samples']}")
                for group in output["groups"]:
                    print(f"{group['work_category']} / {group['scope']} / {group['risk']} / "
                          f"{group['skill_version']}：{group['sample_count']} 个样本")
                    completed = group["completed_elapsed_minutes"]
                    print(f"  提出到交付（分钟）：中位数 {completed['median']}，P95 {completed['p95']}；"
                          f"有效 {completed['observed']}/{group['outcomes']['PASS']} 个已完成，"
                          f"失败 {group['outcomes']['FAIL']}，阻塞 {group['outcomes']['BLOCKED']}")
                    for name, stats in group["metrics"].items():
                        print(f"  {name}：有效 {stats['observed']}，缺失 {stats['missing']}，"
                              f"合计 {stats['sum']}，中位数 {stats['median']}，P95 {stats['p95']}")
            print("仅离线检查导出记录，不验证平台事实、同步正本或判定交付与成效。")
        return 0
    if args.command in ("plan", "doctor"):
        try:
            method = repository.doctor if args.command == "doctor" else repository.plan
            output = method(args.mode, args.adapter, args.category, args.scope, args.asset)
        except ValueError as exc:
            print(f"FAIL {exc}", file=sys.stderr)
            return 1
        if args.format == "json":
            print(json.dumps(output, ensure_ascii=False, indent=2))
        elif args.command == "doctor":
            for cap in output["capabilities"]:
                print(f"{cap['id']}：{cap['entrypoints']}；身份/权限/目标支持 UNKNOWN")
        else:
            print(f"离线计划：{output['mode']} / {output['adapter']} ({output['delivery_mode']})")
            print(f"入口：{output['entrypoint']}")
            print(f"分类：{output['work_category'] or '待判定'}；范围：{output['scope'] or '待确认'}")
            if output["category_contract"]:
                print(f"领域契约：{output['category_contract']}")
                print(f"领域阶段：{', '.join(output['domain_stages'])}（须核对影响图）")
            for index, stage in enumerate(output["stages"], 1):
                print(f"{index}. {stage['title']} [{stage['id']}]")
                print(f"   契约：{stage['contract']}")
                print(f"   Skill：{', '.join(stage['skills'])}")
            if output["optional_skills"]:
                print(f"按需能力：{', '.join(output['optional_skills'])}")
            for cap in output["capabilities"]:
                print(f"候选能力：{cap['id']} [{cap['kind']}] {cap['source']}")
                print(f"   发现：{cap['discovery']}；边界：{cap['limitations']}")
            for action in output["action_bindings"]:
                print(f"动作契约：{action['id']} → {action['provider']}；{action['required_when']}")
                print(f"   授权：{action['authorization']}；回读：{action['readback']}")
            print("本命令只生成计划；动作授权、真实验证与交付终态由 Agent 按契约确认。")
        return 0
    if args.command == "eval":
        path = args.cases or args.root / "evals/ai-development/cases.json"
        try:
            cases = json.loads(path.read_text(encoding="utf-8"))
            output = repository.evaluate(cases)
        except (OSError, ValueError) as exc:
            print(f"FAIL {exc}", file=sys.stderr)
            return 1
        if args.format == "json":
            print(json.dumps(output, ensure_ascii=False, indent=2))
        else:
            for result in output["results"]:
                print(f"{'PASS' if result['passed'] else 'FAIL'} {result['id']}")
                for failure in result["failures"]:
                    print(f"  - {failure}")
            print(f"离线路由评测：{output['passed']}/{output['total']} 通过；不代表模型或平台实测。")
        return 1 if output["failed"] else 0
    errors = repository.check()
    if errors:
        for error in errors:
            print(f"FAIL {error}", file=sys.stderr)
        return 1
    print("PASS 工作流注册校验")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

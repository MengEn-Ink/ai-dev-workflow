#!/usr/bin/env python3
"""Check local platform CLI availability, versions and auth state.

只读检查，不打印 token、cookie 或凭据；不修改任何平台状态。
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional
import argparse
import json
import os
import shutil
import subprocess


CLIS: List[Dict[str, Any]] = [
    {
        "name": "bytedcli",
        "command": "bytedcli",
        "auth": ["auth", "status"],
        "required": True,
        "note": "ByteCloud/Codebase/Bits/工单等统一入口",
    },
    {
        "name": "devx-cli",
        "command": "devx-cli",
        "auth": None,
        "config_path": "~/.devx/config",
        "required": True,
        "note": "DevX/Meego；先 bytedcli auth login，再 devx-cli init",
    },
    {
        "name": "lark-cli",
        "command": "lark-cli",
        "auth": ["auth", "status", "--json"],
        "auth_mode": "json_external",
        "required": True,
        "note": "飞书文档/表格/IM/日历/任务/审批；凭据由插件外部注入",
    },
    {
        "name": "leapcli",
        "command": "leapcli",
        "auth": ["auth", "status"],
        "required": True,
        "note": "DataLeap/Dorado 数据开发",
    },
    {
        "name": "argos",
        "command": "argos",
        "auth": ["auth", "status", "-e", "cn", "--json"],
        "timeout": 45,
        "env": {"ARGOS_SKIP_UPDATE_CHECK": "1"},
        "required": True,
        "note": "日志/指标/APM/GenAI Trace",
    },
    {
        "name": "db-cli",
        "command": "db-cli",
        "auth": ["auth", "status"],
        "required": True,
        "note": "ByteRDS/ByteDoc/ByteRedis 只读查询",
    },
    {
        "name": "gh",
        "command": "gh",
        "auth": ["auth", "status"],
        "required": True,
        "note": "GitHub 仓库/PR/Actions",
    },
    {
        "name": "aeolus",
        "command": "aeolus",
        "auth": None,
        "required": False,
        "note": "风神 BI",
    },
    {
        "name": "magibook",
        "command": "magibook",
        "auth": None,
        "required": False,
        "note": "Magibook adhoc SQL",
    },
    {
        "name": "brain-cli",
        "command": "brain-cli",
        "auth": None,
        "required": False,
        "note": "Coral 元数据/权限",
    },
    {
        "name": "data-app-builder",
        "command": "data-app-builder",
        "auth": None,
        "required": False,
        "note": "数据报告/数据应用",
    },
    {
        "name": "tea",
        "command": "tea",
        "auth": None,
        "required": False,
        "note": "Tea 行为分析；未装时按 data-cli 模块说明安装",
    },
    {
        "name": "libra-cli",
        "command": "libra-cli",
        "auth": None,
        "required": False,
        "note": "Libra AB 实验；未装时按 data-cli 模块说明安装",
    },
    {
        "name": "era-cli",
        "command": "era-cli",
        "auth": None,
        "required": False,
        "note": "ERA Agent 分析；未装时按 data-cli 模块说明安装",
    },
    {
        "name": "ve",
        "command": "ve",
        "auth": ["sts", "GetCallerIdentity"],
        "required": False,
        "note": "火山引擎；未装时按 volcengine-cli 安装",
    },
    {
        "name": "agentbuddy",
        "command": "agentbuddy",
        "auth": None,
        "required": False,
        "note": "JWT 与 Skill 分发",
    },
]


def run(command: List[str], timeout: int, env: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
            env={**os.environ, **env} if env else None,
        )
        return {
            "returncode": result.returncode,
            "stdout": result.stdout,
            "stderr": result.stderr,
        }
    except FileNotFoundError:
        return {"returncode": None, "stdout": "", "stderr": "not found"}
    except subprocess.TimeoutExpired:
        return {"returncode": None, "stdout": "", "stderr": "timeout"}


def first_line(text: str) -> str:
    for line in text.splitlines():
        value = line.strip()
        if value:
            return value[:120]
    return ""


def check_cli(item: Dict[str, Any], timeout: int) -> Dict[str, Any]:
    command = item["command"]
    installed = shutil.which(command) is not None
    version = ""
    auth = "N/A"
    note = item.get("note", "")
    command_timeout = item.get("timeout", timeout)
    command_env = item.get("env")

    if not installed:
        return {
            "name": item["name"],
            "installed": False,
            "version": "",
            "auth": "SKIP",
            "note": note,
        }

    version_result = run([command, "--version"], command_timeout, command_env)
    version = first_line(version_result["stdout"] or version_result["stderr"])

    auth_command = item.get("auth")
    config_path = item.get("config_path")
    if auth_command:
        auth_result = run([command, *auth_command], command_timeout, command_env)
        raw = auth_result["stdout"] or auth_result["stderr"]
        if item.get("auth_mode") == "json_external":
            try:
                payload = json.loads(raw)
            except ValueError:
                payload = {}
            if payload.get("ok") is True:
                auth = "OK"
            elif "provided externally" in json.dumps(payload, ensure_ascii=False):
                auth = "EXTERNAL"
            else:
                auth = "FAIL"
        elif auth_result["returncode"] == 0:
            auth = "OK"
        elif auth_result["returncode"] is None:
            auth = "TIMEOUT" if auth_result["stderr"] == "timeout" else "NO_CMD"
        else:
            auth = "FAIL"
    elif config_path:
        auth = "CONFIGURED" if Path(config_path).expanduser().exists() else "NOT_CONFIGURED"

    return {
        "name": item["name"],
        "installed": True,
        "version": version,
        "auth": auth,
        "note": note,
    }


def print_text(results: List[Dict[str, Any]]) -> None:
    headers = ("CLI", "STATUS", "VERSION", "AUTH", "NOTE")
    rows = []
    for result in results:
        rows.append(
            (
                result["name"],
                "installed" if result["installed"] else "missing",
                result["version"] or "-",
                result["auth"],
                result["note"],
            )
        )
    widths = [len(header) for header in headers]
    for row in rows:
        for index, cell in enumerate(row):
            widths[index] = max(widths[index], len(cell))
    line = "  ".join(header.ljust(widths[index]) for index, header in enumerate(headers))
    print(line)
    print("  ".join("-" * width for width in widths))
    for row in rows:
        print("  ".join(cell.ljust(widths[index]) for index, cell in enumerate(row)))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    parser.add_argument("--strict", action="store_true", help="必需 CLI 缺失或认证失败时返回非零")
    parser.add_argument("--timeout", type=int, default=10, help="单个命令超时秒数")
    args = parser.parse_args()

    results = [check_cli(item, args.timeout) for item in CLIS]
    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
    else:
        print_text(results)

    if args.strict:
        required = {item["name"] for item in CLIS if item.get("required")}
        failed = [
            result
            for result in results
            if result["name"] in required
            and (not result["installed"] or result["auth"] in ("FAIL", "TIMEOUT", "NO_CMD", "NOT_CONFIGURED"))
        ]
        if failed:
            print("\nFAIL: 必需 CLI 缺失或认证未通过：" + ", ".join(item["name"] for item in failed))
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

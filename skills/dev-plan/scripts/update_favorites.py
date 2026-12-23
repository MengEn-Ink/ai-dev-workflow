#!/usr/bin/env python3
"""Refresh the human-readable open-source favorites cache from GitHub."""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

SKILL_DIR = Path(__file__).resolve().parents[1]
DEFAULT_SOURCES = SKILL_DIR / "references" / "favorite-sources.json"
DEFAULT_OUTPUT = Path.home() / ".cache" / "ai-dev-workflow" / "open-source-favorites.md"
REPO_NAME_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
BLOCK_RE = re.compile(
    r"<!-- favorite:(?P<name>[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+):start -->"
    r"(?P<body>.*?)"
    r"<!-- favorite:(?P=name):end -->",
    re.DOTALL,
)
META_RE = re.compile(r"<!-- favorite-meta: (?P<meta>\{.*\}) -->")
REUSE_MODES = {"base", "component", "service", "reference"}
CATEGORY_LABELS = {
    "design-skill": "设计审美 Skills",
    "design-token": "主题与设计令牌",
    "component-system": "组件系统与视觉能力",
    "brand-system": "品牌与行业设计系统",
    "frontend-foundation": "前端底座与视觉验证",
    "product-base": "产品底座",
    "backend-service": "后端能力",
    "delivery-workflow": "需求、Harness 与交付工作流",
}
STAGE_LABELS = {
    "brief": "需求与设计简报",
    "style-card": "视觉抽卡",
    "prototype": "静态原型",
    "frontend": "Mock 前端与前端实现",
    "architecture": "架构选型",
    "backend": "后端实现",
    "harness": "Harness 建设",
    "verification": "验收与视觉验证",
}

Fetcher = Callable[[str], dict[str, Any]]


def load_sources(path: Path) -> list[dict[str, Any]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if payload.get("schema_version") != 2:
        raise ValueError("favorite-sources.json schema_version 必须为 2")
    repositories = payload.get("repositories")
    if not isinstance(repositories, list) or not repositories:
        raise ValueError("favorite-sources.json repositories 必须是非空数组")

    seen: set[str] = set()
    for index, item in enumerate(repositories):
        if not isinstance(item, dict):
            raise ValueError(f"repositories[{index}] 必须是对象")
        full_name = item.get("full_name")
        if not isinstance(full_name, str) or not REPO_NAME_RE.fullmatch(full_name):
            raise ValueError(f"repositories[{index}].full_name 无效")
        key = full_name.casefold()
        if key in seen:
            raise ValueError(f"仓库重复：{full_name}")
        seen.add(key)
        if item.get("reuse_mode") not in REUSE_MODES:
            raise ValueError(f"{full_name} reuse_mode 无效")
        if item.get("category") not in CATEGORY_LABELS:
            raise ValueError(f"{full_name} category 无效")
        if not isinstance(item.get("stages"), list) or not item["stages"]:
            raise ValueError(f"{full_name} stages 必须是非空数组")
        invalid_stages = [stage for stage in item["stages"] if stage not in STAGE_LABELS]
        if invalid_stages:
            raise ValueError(f"{full_name} stages 无效：{', '.join(invalid_stages)}")
        if len(set(item["stages"])) != len(item["stages"]):
            raise ValueError(f"{full_name} stages 不得重复")
        if not isinstance(item.get("tags"), list) or not all(
            isinstance(tag, str) and tag.strip() for tag in item["tags"]
        ):
            raise ValueError(f"{full_name} tags 必须是非空字符串数组")
        for field in ("capabilities", "note"):
            if not isinstance(item.get(field), str) or not item[field].strip():
                raise ValueError(f"{full_name} 缺少 {field}")
    return repositories


def github_fetcher(token: str | None = None) -> Fetcher:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "github-mvp-builder-favorites",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"

    def fetch(full_name: str) -> dict[str, Any]:
        encoded = "/".join(urllib.parse.quote(part, safe="") for part in full_name.split("/"))
        request = urllib.request.Request(
            f"https://api.github.com/repos/{encoded}", headers=headers
        )
        with urllib.request.urlopen(request, timeout=20) as response:
            return json.load(response)

    return fetch


def markdown_text(value: Any, fallback: str = "—") -> str:
    if value is None or value == "":
        return fallback
    return str(value).replace("|", "\\|").replace("\r", " ").replace("\n", " ").strip()


def normalized_metadata(
    source: dict[str, Any], repo: dict[str, Any], checked_at: str | None
) -> dict[str, Any]:
    license_info = repo.get("license") if isinstance(repo.get("license"), dict) else {}
    topics = repo.get("topics") if isinstance(repo.get("topics"), list) else []
    return {
        "full_name": source["full_name"],
        "html_url": repo.get("html_url") or f"https://github.com/{source['full_name']}",
        "description": repo.get("description"),
        "capabilities": source["capabilities"],
        "reuse_mode": source["reuse_mode"],
        "category": source["category"],
        "stages": source["stages"],
        "tags": source["tags"],
        "note": source["note"],
        "archived": repo.get("archived"),
        "license": license_info.get("spdx_id"),
        "language": repo.get("language"),
        "stars": repo.get("stargazers_count"),
        "forks": repo.get("forks_count"),
        "open_issues": repo.get("open_issues_count"),
        "default_branch": repo.get("default_branch"),
        "pushed_at": repo.get("pushed_at"),
        "topics": topics,
        "checked_at": checked_at,
        "metadata_available": bool(repo),
    }


def render_block(
    source: dict[str, Any], repo: dict[str, Any], checked_at: str | None
) -> str:
    meta = normalized_metadata(source, repo, checked_at)
    full_name = source["full_name"]
    status = "archived" if meta["archived"] else (
        "active" if meta["metadata_available"] else "metadata unavailable"
    )
    tags = ", ".join(meta["tags"])
    stages = ", ".join(meta["stages"])
    topics = ", ".join(meta["topics"]) if meta["topics"] else "—"
    machine_meta = json.dumps(meta, ensure_ascii=False, separators=(",", ":"))
    return "\n".join(
        [
            f"<!-- favorite:{full_name}:start -->",
            f"### [{full_name}]({meta['html_url']})",
            f"<!-- favorite-meta: {machine_meta} -->",
            "",
            f"- **分类：** `{meta['category']}`",
            f"- **适用阶段：** {markdown_text(stages)}",
            f"- **适用能力：** {markdown_text(meta['capabilities'])}",
            f"- **推荐复用方式：** `{meta['reuse_mode']}`",
            f"- **策展标签：** {markdown_text(tags)}",
            f"- **策展说明：** {markdown_text(meta['note'])}",
            f"- **项目简介：** {markdown_text(meta['description'])}",
            f"- **状态：** {status}",
            f"- **许可证：** {markdown_text(meta['license'])}",
            f"- **主要语言：** {markdown_text(meta['language'])}",
            f"- **Stars / Forks / Open issues：** {markdown_text(meta['stars'])} / {markdown_text(meta['forks'])} / {markdown_text(meta['open_issues'])}",
            f"- **默认分支：** {markdown_text(meta['default_branch'])}",
            f"- **GitHub Topics：** {markdown_text(topics)}",
            f"- **最近推送：** {markdown_text(meta['pushed_at'])}",
            f"- **元数据检查时间：** {markdown_text(meta['checked_at'])}",
            f"<!-- favorite:{full_name}:end -->",
        ]
    )


def parse_blocks(document: str) -> dict[str, str]:
    return {
        match.group("name").casefold(): match.group(0)
        for match in BLOCK_RE.finditer(document)
    }


def render_document(blocks: list[str]) -> str:
    intro = """# GitHub MVP Builder · 优秀开源项目收藏夹

这是一层按产品阶段分类的策展缓存，不是排行榜或自动采用清单。UI 产品先查视觉抽卡相关分类，选中方向后再查前端实现，Mock 前端通过后才查后端与整体架构。没有满足已确认硬约束的候选时，再实时搜索 GitHub。

收藏夹与普通 MVP 交付独立维护。`favorite-sources.json` 由人工决定收录范围、分类、阶段和标签；本文件由 `scripts/update_favorites.py` 生成，刷新过程只更新 GitHub 公开元数据，不自动新增、删除或改判条目。采用前仍需重新核对许可证、维护状态、安装行为、部署要求和安全相关行为。

分类用于回答“它是什么”，阶段用于回答“现在是否该看它”。可用分类：`design-skill`、`design-token`、`component-system`、`brand-system`、`frontend-foundation`、`product-base`、`backend-service`、`delivery-workflow`。
"""
    grouped: dict[str, list[str]] = {category: [] for category in CATEGORY_LABELS}
    uncategorized: list[str] = []
    for block in blocks:
        meta_match = META_RE.search(block)
        category = None
        if meta_match:
            try:
                category = json.loads(meta_match.group("meta")).get("category")
            except json.JSONDecodeError:
                category = None
        if category in grouped:
            grouped[category].append(block)
        else:
            uncategorized.append(block)

    sections: list[str] = []
    for category, label in CATEGORY_LABELS.items():
        if not grouped[category]:
            continue
        sections.append(
            f"## {label}\n\n分类标识：`{category}`\n\n"
            + "\n\n".join(grouped[category])
        )
    if uncategorized:
        sections.append("## 未分类\n\n" + "\n\n".join(uncategorized))
    return intro.rstrip() + "\n\n" + "\n\n".join(sections) + "\n"


def refresh_sources(
    sources: list[dict[str, Any]],
    previous_document: str,
    fetch: Fetcher | None,
    checked_at: str,
) -> tuple[str, list[str]]:
    previous_blocks = parse_blocks(previous_document)
    blocks: list[str] = []
    errors: list[str] = []
    for source in sources:
        full_name = source["full_name"]
        try:
            if fetch is None:
                raise RuntimeError("offline")
            repo = fetch(full_name)
            blocks.append(render_block(source, repo, checked_at))
        except Exception as exc:  # Preserve last known-good block per repository.
            previous = previous_blocks.get(full_name.casefold())
            if previous:
                blocks.append(previous)
            else:
                blocks.append(render_block(source, {}, None))
            errors.append(f"{full_name}: {exc}")
    return render_document(blocks), errors


def validate_cache(sources: list[dict[str, Any]], document: str) -> list[str]:
    errors: list[str] = []
    matches = list(BLOCK_RE.finditer(document))
    names = [match.group("name") for match in matches]
    expected = [source["full_name"] for source in sources]
    if [name.casefold() for name in names] != [name.casefold() for name in expected]:
        errors.append("收藏夹仓库顺序或集合与 favorite-sources.json 不一致")
    if document.count("<!-- favorite:") != len(matches) * 2:
        errors.append("收藏夹存在未配对或无效的仓库标记")
    expected_by_name = {source["full_name"].casefold(): source for source in sources}
    for match in matches:
        name = match.group("name")
        meta_match = META_RE.search(match.group("body"))
        if not meta_match:
            errors.append(f"{name} 缺少 favorite-meta")
            continue
        try:
            meta = json.loads(meta_match.group("meta"))
        except json.JSONDecodeError as exc:
            errors.append(f"{name} favorite-meta 无效：{exc}")
            continue
        if str(meta.get("full_name", "")).casefold() != name.casefold():
            errors.append(f"{name} favorite-meta.full_name 不一致")
        if meta.get("reuse_mode") not in REUSE_MODES:
            errors.append(f"{name} favorite-meta.reuse_mode 无效")
        if meta.get("category") not in CATEGORY_LABELS:
            errors.append(f"{name} favorite-meta.category 无效")
        stages = meta.get("stages")
        if not isinstance(stages, list) or not stages or any(
            stage not in STAGE_LABELS for stage in stages
        ):
            errors.append(f"{name} favorite-meta.stages 无效")
        source = expected_by_name.get(name.casefold())
        if source and meta.get("category") != source.get("category"):
            errors.append(f"{name} favorite-meta.category 与策展源不一致")
        if source and meta.get("stages") != source.get("stages"):
            errors.append(f"{name} favorite-meta.stages 与策展源不一致")
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sources", type=Path, default=DEFAULT_SOURCES)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--check", action="store_true", help="离线校验缓存，不访问网络")
    parser.add_argument("--offline", action="store_true", help="不访问网络；保留已有块并补齐缺失骨架")
    parser.add_argument("--strict", action="store_true", help="任一仓库刷新失败时返回非零")
    args = parser.parse_args(argv)

    try:
        sources = load_sources(args.sources)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    current = args.output.read_text(encoding="utf-8") if args.output.exists() else ""
    if args.check:
        errors = validate_cache(sources, current) if current else []
        if errors:
            for error in errors:
                print(f"ERROR: {error}", file=sys.stderr)
            return 1
        suffix = "；缓存与策展源一致" if current else "；未生成可读缓存"
        print(f"PASS 策展源有效：{args.sources}{suffix}")
        return 0

    checked_at = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    fetch = None if args.offline else github_fetcher(os.environ.get("GITHUB_TOKEN"))
    updated, errors = refresh_sources(sources, current, fetch, checked_at)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    if updated != current:
        args.output.write_text(updated, encoding="utf-8")
        print(f"UPDATED {args.output}")
    else:
        print(f"UNCHANGED {args.output}")
    for error in errors:
        print(f"WARN: {error}", file=sys.stderr)
    return 1 if args.strict and errors else 0


if __name__ == "__main__":
    raise SystemExit(main())

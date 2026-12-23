#!/usr/bin/env python3
"""Find cache-first open-source candidates, with GitHub Search fallback."""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Callable

SKILL_DIR = Path(__file__).resolve().parents[1]
DEFAULT_CACHE = SKILL_DIR / "references" / "favorite-sources.json"
META_RE = re.compile(r"<!-- favorite-meta: (?P<meta>\{.*\}) -->")
TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9+.#_-]*|[\u4e00-\u9fff]+", re.IGNORECASE)
Searcher = Callable[[str, int], list[dict[str, Any]]]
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
QUERY_ALIASES = {
    "抽卡": ("style-card", "design-skill", "brand-system"),
    "审美": ("design-skill", "visual", "taste"),
    "打磨": ("polish", "critique", "audit", "design-skill"),
    "设计稿": ("style-card", "prototype", "visual"),
    "主题": ("design-token", "theme", "tokens"),
    "主题工厂": ("theme-factory", "artifact-theme", "style-card"),
    "令牌": ("design-token", "tokens", "theme"),
    "品牌": ("brand-system", "brand", "design-system"),
    "苹果设计": ("apple-design", "motion", "gesture"),
    "苹果动效": ("apple-design", "motion", "spring", "gesture"),
    "动效": ("motion", "spring", "animation"),
    "手势": ("gesture", "interaction", "motion"),
    "层级": ("visual-hierarchy", "typography", "design-system"),
    "间距": ("spacing-scale", "design-system", "tokens"),
    "组件": ("component-system", "components"),
    "前端": ("frontend", "frontend-foundation"),
    "后台": ("dashboard", "admin", "enterprise"),
    "图表": ("chart", "visualization", "data-viz"),
    "无障碍": ("accessibility", "accessible"),
    "后端": ("backend", "backend-service"),
    "闭环": ("harness", "verification", "delivery-workflow"),
    "验收": ("verification", "acceptance", "evidence"),
    "验证": ("verification", "harness", "evidence"),
    "回归": ("verification", "regression", "visual-regression"),
    "视觉回归": ("visual-regression", "screenshot-diff", "verification"),
    "联调": ("integration", "harness", "verification"),
    "测试": ("verification", "testing", "test"),
    "稳定性": ("flaky", "flakiness", "testing", "verification"),
    "故障注入": ("fault-injection", "mutation-testing", "verification"),
    "证据": ("verification", "evidence", "screenshot", "trace"),
    "首次用户": ("first-user", "journey", "browser-qa", "verification"),
    "首旅程": ("first-user", "journey", "browser-qa", "verification"),
    "可观测": ("observability", "trace", "harness"),
    "评审": ("review", "code-review", "verification"),
    "性能": ("performance", "react-best-practices"),
    "调试": ("systematic-debugging", "root-cause", "harness"),
    "异常": ("failure-path", "timeout", "concurrency"),
}


def load_candidates(path: Path) -> list[dict[str, Any]]:
    document = path.read_text(encoding="utf-8")
    if document.lstrip().startswith("{"):
        payload = json.loads(document)
        repositories = payload.get("repositories") if isinstance(payload, dict) else None
        if not isinstance(repositories, list):
            raise ValueError("收藏夹源必须是含 repositories 的 JSON 或带 favorite-meta 的 Markdown")
        candidates: list[dict[str, Any]] = []
        for item in repositories:
            if isinstance(item, dict) and isinstance(item.get("full_name"), str) and item["full_name"]:
                row = dict(item)
                row.setdefault("html_url", f"https://github.com/{row['full_name']}")
                candidates.append(row)
        return candidates
    candidates = []
    for match in META_RE.finditer(document):
        value = json.loads(match.group("meta"))
        if isinstance(value, dict) and value.get("full_name"):
            candidates.append(value)
    return candidates


def query_tokens(query: str) -> list[str]:
    folded = query.casefold()
    tokens = [token.casefold() for token in TOKEN_RE.findall(query)]
    for marker, aliases in QUERY_ALIASES.items():
        if marker in folded:
            tokens.extend(aliases)
    return list(dict.fromkeys(tokens))


def score_candidate(query: str, candidate: dict[str, Any]) -> int:
    terms = query_tokens(query)
    if not terms:
        return 0
    name = str(candidate.get("full_name", "")).casefold()
    tags = [str(tag).casefold() for tag in candidate.get("tags", [])]
    category = str(candidate.get("category") or "").casefold()
    stages = [str(stage).casefold() for stage in candidate.get("stages", [])]
    descriptive = " ".join(
        [
            name,
            category,
            " ".join(stages),
            str(candidate.get("description") or ""),
            str(candidate.get("capabilities") or ""),
            str(candidate.get("note") or ""),
            " ".join(str(topic) for topic in candidate.get("topics", [])),
        ]
    ).casefold()
    normalized_query = " ".join(terms)
    score = 10 if normalized_query and normalized_query in descriptive else 0
    for term in terms:
        if term == category:
            score += 8
        if term in stages:
            score += 7
        if term in tags:
            score += 6
        elif any(term in tag for tag in tags):
            score += 4
        if term in name:
            score += 4
        elif term in descriptive:
            score += 2
    return score


def local_matches(
    query: str,
    candidates: list[dict[str, Any]],
    limit: int,
    categories: set[str] | None = None,
    stages: set[str] | None = None,
) -> list[dict[str, Any]]:
    ranked = []
    for candidate in candidates:
        if categories and candidate.get("category") not in categories:
            continue
        candidate_stages = set(candidate.get("stages") or [])
        if stages and not candidate_stages.intersection(stages):
            continue
        score = score_candidate(query, candidate)
        if score:
            row = dict(candidate)
            row["match_score"] = score
            ranked.append(row)
    ranked.sort(
        key=lambda item: (
            -int(item["match_score"]),
            -int(item.get("stars") or 0),
            str(item.get("full_name", "")).casefold(),
        )
    )
    return ranked[:limit]


def github_searcher(token: str | None = None) -> Searcher:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "github-mvp-builder-candidates",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"

    def search(query: str, limit: int) -> list[dict[str, Any]]:
        params = urllib.parse.urlencode(
            {"q": query, "sort": "stars", "order": "desc", "per_page": limit}
        )
        request = urllib.request.Request(
            f"https://api.github.com/search/repositories?{params}", headers=headers
        )
        with urllib.request.urlopen(request, timeout=20) as response:
            payload = json.load(response)
        rows = []
        for repo in payload.get("items", []):
            license_info = repo.get("license") if isinstance(repo.get("license"), dict) else {}
            rows.append(
                {
                    "full_name": repo.get("full_name"),
                    "html_url": repo.get("html_url"),
                    "description": repo.get("description"),
                    "archived": repo.get("archived"),
                    "license": license_info.get("spdx_id"),
                    "language": repo.get("language"),
                    "stars": repo.get("stargazers_count"),
                    "forks": repo.get("forks_count"),
                    "open_issues": repo.get("open_issues_count"),
                    "default_branch": repo.get("default_branch"),
                    "pushed_at": repo.get("pushed_at"),
                    "topics": repo.get("topics") or [],
                    "reuse_mode": None,
                }
            )
        return rows

    return search


def route_candidates(
    query: str,
    cache_path: Path,
    limit: int = 3,
    force_live: bool = False,
    offline: bool = False,
    searcher: Searcher | None = None,
    categories: set[str] | None = None,
    stages: set[str] | None = None,
) -> dict[str, Any]:
    cached = load_candidates(cache_path)
    matches = (
        []
        if force_live
        else local_matches(
            query, cached, limit, categories=categories, stages=stages
        )
    )
    if matches:
        return {
            "query": query,
            "filters": {
                "categories": sorted(categories or []),
                "stages": sorted(stages or []),
            },
            "source": "cache",
            "live_search_used": False,
            "candidates": matches,
        }
    if offline:
        return {
            "query": query,
            "filters": {
                "categories": sorted(categories or []),
                "stages": sorted(stages or []),
            },
            "source": "offline",
            "live_search_used": False,
            "candidates": [],
        }
    active_searcher = searcher or github_searcher(os.environ.get("GITHUB_TOKEN"))
    return {
        "query": query,
        "filters": {
            "categories": sorted(categories or []),
            "stages": sorted(stages or []),
        },
        "source": "github",
        "live_search_used": True,
        "candidates": active_searcher(query, limit),
    }


def print_human(result: dict[str, Any]) -> None:
    print(f"source: {result['source']}")
    if not result["candidates"]:
        print("No candidates found.")
        return
    for index, candidate in enumerate(result["candidates"], start=1):
        print(f"{index}. {candidate.get('full_name')} — {candidate.get('html_url')}")
        if candidate.get("description"):
            print(f"   {candidate['description']}")
        if candidate.get("category"):
            print(
                "   "
                f"category={candidate['category']} "
                f"stages={','.join(candidate.get('stages') or [])}"
            )
        print(
            "   "
            f"license={candidate.get('license') or 'unknown'} "
            f"stars={candidate.get('stars') or 0} "
            f"archived={bool(candidate.get('archived'))}"
        )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("query", nargs="?")
    parser.add_argument("--sources", "--cache", type=Path, default=DEFAULT_CACHE, dest="cache")
    parser.add_argument("--limit", type=int, default=3)
    parser.add_argument(
        "--category", action="append", choices=sorted(CATEGORY_LABELS)
    )
    parser.add_argument("--stage", action="append", choices=sorted(STAGE_LABELS))
    parser.add_argument("--list-taxonomy", action="store_true")
    parser.add_argument("--force-live", action="store_true")
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args(argv)
    if args.list_taxonomy:
        print("categories:")
        for key, label in CATEGORY_LABELS.items():
            print(f"  {key}: {label}")
        print("stages:")
        for key, label in STAGE_LABELS.items():
            print(f"  {key}: {label}")
        return 0
    if args.limit < 1 or args.limit > 10:
        parser.error("--limit 必须在 1 到 10 之间")
    if args.force_live and args.offline:
        parser.error("--force-live 与 --offline 不能同时使用")
    if not args.query or not args.query.strip():
        parser.error("query 不能为空")
    try:
        result = route_candidates(
            args.query,
            args.cache,
            limit=args.limit,
            force_live=args.force_live,
            offline=args.offline,
            categories=set(args.category or []),
            stages=set(args.stage or []),
        )
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    if args.as_json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print_human(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

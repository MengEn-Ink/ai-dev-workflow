from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import ModuleType

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "dev-plan"


def load_module(name: str, path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"无法加载 {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


update = load_module("github_mvp_update_favorites", SKILL / "scripts" / "update_favorites.py")
find = load_module("github_mvp_find_candidates", SKILL / "scripts" / "find_candidates.py")


class GithubMvpFavoritesTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.cache = Path(self.temp.name) / "favorites.md"
        self.source = {
            "full_name": "example/postgres-dashboard",
            "category": "product-base",
            "stages": ["frontend", "architecture", "backend"],
            "tags": ["dashboard", "postgres", "auth"],
            "capabilities": "Postgres 管理后台与认证",
            "reuse_mode": "base",
            "note": "用于测试缓存优先路由。",
        }
        self.repo = {
            "html_url": "https://github.com/example/postgres-dashboard",
            "description": "Admin dashboard for Postgres",
            "archived": False,
            "license": {"spdx_id": "MIT"},
            "language": "TypeScript",
            "stargazers_count": 120,
            "forks_count": 12,
            "open_issues_count": 3,
            "default_branch": "main",
            "pushed_at": "2026-10-29T00:00:00Z",
            "topics": ["dashboard", "postgres"],
        }

    def write_cache(self) -> str:
        block = update.render_block(self.source, self.repo, "2026-10-30T00:00:00+00:00")
        document = update.render_document([block])
        self.cache.write_text(document, encoding="utf-8")
        return document

    def test_failed_refresh_preserves_last_known_good_block(self) -> None:
        previous = self.write_cache()
        previous_block = update.parse_blocks(previous)[self.source["full_name"].casefold()]

        def fail(_full_name: str) -> dict:
            raise RuntimeError("temporary failure")

        refreshed, errors = update.refresh_sources(
            [self.source], previous, fail, "2026-10-31T00:00:00+00:00"
        )
        self.assertIn(previous_block, refreshed)
        self.assertEqual(1, len(errors))
        self.assertEqual([], update.validate_cache([self.source], refreshed))

    def test_cache_validation_detects_source_drift(self) -> None:
        document = self.write_cache()
        extra = dict(self.source, full_name="example/another")
        self.assertTrue(update.validate_cache([self.source, extra], document))

    def test_render_document_groups_entries_by_category(self) -> None:
        document = self.write_cache()
        self.assertIn("## 产品底座", document)
        self.assertIn("分类标识：`product-base`", document)
        self.assertIn("**适用阶段：** frontend, architecture, backend", document)

    def test_markdown_text_strips_remote_whitespace(self) -> None:
        self.assertEqual("remote description", update.markdown_text("remote description \n"))

    def test_local_match_does_not_call_network(self) -> None:
        self.write_cache()

        def forbidden(_query: str, _limit: int) -> list[dict]:
            raise AssertionError("local cache hit must not call GitHub")

        result = find.route_candidates(
            "dashboard postgres auth", self.cache, searcher=forbidden
        )
        self.assertEqual("cache", result["source"])
        self.assertFalse(result["live_search_used"])
        self.assertEqual("example/postgres-dashboard", result["candidates"][0]["full_name"])

    def test_curated_json_source_supports_local_matching(self) -> None:
        def forbidden(_query: str, _limit: int) -> list[dict]:
            raise AssertionError("curated source hit must not call GitHub")

        result = find.route_candidates(
            "theme-factory",
            SKILL / "references" / "favorite-sources.json",
            searcher=forbidden,
        )
        self.assertEqual("cache", result["source"])
        self.assertEqual("anthropics/skills", result["candidates"][0]["full_name"])

    def test_check_passes_without_generated_cache(self) -> None:
        missing = Path(self.temp.name) / "not-generated.md"
        self.assertEqual(0, update.main(["--check", "--output", str(missing)]))

    def test_zero_match_falls_back_to_live_search(self) -> None:
        self.write_cache()
        calls: list[tuple[str, int]] = []

        def live(query: str, limit: int) -> list[dict]:
            calls.append((query, limit))
            return [{"full_name": "example/vector-search", "html_url": "https://github.com/example/vector-search"}]

        result = find.route_candidates("vector database", self.cache, searcher=live)
        self.assertEqual([("vector database", 3)], calls)
        self.assertEqual("github", result["source"])
        self.assertTrue(result["live_search_used"])

    def test_force_live_bypasses_a_cache_match(self) -> None:
        self.write_cache()
        calls = 0

        def live(_query: str, _limit: int) -> list[dict]:
            nonlocal calls
            calls += 1
            return []

        result = find.route_candidates(
            "postgres", self.cache, force_live=True, searcher=live
        )
        self.assertEqual(1, calls)
        self.assertEqual("github", result["source"])

    def test_offline_miss_returns_without_network(self) -> None:
        self.write_cache()
        result = find.route_candidates(
            "vector database", self.cache, offline=True
        )
        self.assertEqual("offline", result["source"])
        self.assertEqual([], result["candidates"])

    def test_category_and_stage_filter_select_design_candidates(self) -> None:
        design_source = {
            "full_name": "example/token-system",
            "category": "design-token",
            "stages": ["style-card", "frontend"],
            "tags": ["design-tokens", "theme"],
            "capabilities": "主题令牌与多品牌设计",
            "reuse_mode": "component",
            "note": "用于测试设计阶段筛选。",
        }
        blocks = [
            update.render_block(self.source, self.repo, "2026-10-30T00:00:00+00:00"),
            update.render_block(
                design_source,
                dict(
                    self.repo,
                    html_url="https://github.com/example/token-system",
                    description="Design token system",
                ),
                "2026-10-30T00:00:00+00:00",
            ),
        ]
        self.cache.write_text(update.render_document(blocks), encoding="utf-8")

        def forbidden(_query: str, _limit: int) -> list[dict]:
            raise AssertionError("filtered cache hit must not call GitHub")

        result = find.route_candidates(
            "企业后台 主题令牌",
            self.cache,
            searcher=forbidden,
            categories={"design-token"},
            stages={"style-card"},
        )
        self.assertEqual("cache", result["source"])
        self.assertEqual("example/token-system", result["candidates"][0]["full_name"])
        self.assertEqual(["design-token"], result["filters"]["categories"])

    def test_chinese_query_expands_design_aliases(self) -> None:
        candidate = {
            "full_name": "example/taste",
            "category": "design-skill",
            "stages": ["style-card"],
            "tags": ["taste"],
            "capabilities": "Visual direction",
        }
        self.assertGreater(find.score_candidate("抽卡提升审美", candidate), 0)

    def test_chinese_query_expands_motion_and_polish_aliases(self) -> None:
        candidate = {
            "full_name": "example/design-craft",
            "category": "design-skill",
            "stages": ["style-card", "frontend", "verification"],
            "tags": [
                "apple-design",
                "motion",
                "spring",
                "gesture",
                "visual-hierarchy",
                "spacing-scale",
                "polish",
            ],
            "capabilities": "Interaction and visual-system review",
        }
        self.assertGreater(find.score_candidate("苹果动效手势", candidate), 0)
        self.assertGreater(find.score_candidate("层级间距打磨", candidate), 0)

    def test_curated_design_skills_preserve_reference_boundaries(self) -> None:
        sources = update.load_sources(SKILL / "references" / "favorite-sources.json")
        by_name = {source["full_name"]: source for source in sources}

        for full_name in ("emilkowalski/skills", "wondelai/skills"):
            self.assertEqual("design-skill", by_name[full_name]["category"])
            self.assertEqual("reference", by_name[full_name]["reuse_mode"])
            self.assertIn("verification", by_name[full_name]["stages"])
        self.assertIn("theme-factory", by_name["anthropics/skills"]["tags"])
        self.assertIn("原书", by_name["wondelai/skills"]["note"])

    def test_chinese_query_expands_engineering_loop_aliases(self) -> None:
        candidate = {
            "full_name": "example/browser-harness",
            "category": "delivery-workflow",
            "stages": ["harness", "verification"],
            "tags": ["visual-regression", "systematic-debugging", "evidence"],
            "capabilities": "Browser verification and root-cause diagnostics",
        }
        self.assertGreater(find.score_candidate("前端验收回归闭环", candidate), 0)
        self.assertGreater(find.score_candidate("异常调试证据", candidate), 0)
        self.assertGreater(find.score_candidate("联调自验证可观测", candidate), 0)

    def test_chinese_query_expands_product_verification_aliases(self) -> None:
        candidate = {
            "full_name": "example/first-user-check",
            "category": "delivery-workflow",
            "stages": ["frontend", "verification"],
            "tags": ["first-user", "browser-qa", "visual-regression", "flakiness"],
            "capabilities": "Clean-context browser journey with evidence",
        }
        self.assertGreater(find.score_candidate("首次用户首旅程", candidate), 0)
        self.assertGreater(find.score_candidate("视觉回归稳定性", candidate), 0)


class PlanningWorkflowContractTest(unittest.TestCase):
    def test_main_flow_links_engineering_loop_contract(self) -> None:
        document = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("references/engineering-loop-contract.md", document)
        self.assertIn("开发 → 本地或隔离预览 → 验证 → 修复", document)

    def test_engineering_loop_requires_fresh_evidence_and_failure_paths(self) -> None:
        document = (SKILL / "references" / "engineering-loop-contract.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("代码 + 证据", document)
        self.assertIn("超时、断网、依赖失败", document)
        self.assertIn("没有新鲜证据不得宣称完成", document)

    def test_verification_contract_is_routed_from_relevant_workflows(self) -> None:
        verification = SKILL / "references" / "verification-contract.md"
        self.assertTrue(verification.is_file())
        for relative_path in (
            "SKILL.md",
            "references/style-card-contract.md",
            "references/harness-contract.md",
            "references/workflow-contract.md",
            "references/engineering-loop-contract.md",
        ):
            document = (SKILL / relative_path).read_text(encoding="utf-8")
            self.assertIn("verification-contract.md", document, relative_path)

    def test_verification_contract_scales_evidence_by_stage_and_risk(self) -> None:
        document = (SKILL / "references" / "verification-contract.md").read_text(
            encoding="utf-8"
        )
        for evidence in ("`deterministic`", "`semantic`", "`visual`", "`runtime`"):
            self.assertIn(evidence, document)
        for stage in (
            "`style-card`",
            "`mock-frontend`",
            "`vertical-slice`",
            "`release-candidate`",
        ):
            self.assertIn(stage, document)
        self.assertIn("不是真实用户研究", document)
        self.assertIn("不要求四个独立 Agent", document)


if __name__ == "__main__":
    unittest.main()

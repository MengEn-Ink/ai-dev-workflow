"""Verify classified plans, capability discovery and fail-closed contracts."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "scripts/workflow.py"


class CategoryTest(unittest.TestCase):
    def cli(self, *args, root=ROOT):
        return subprocess.run([sys.executable, str(CLI), "--root", str(root), *args],
                              capture_output=True, text=True)

    def plan(self, *args):
        result = self.cli("plan", *args, "--format", "json")
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_legacy_plan_requires_classification_without_assuming_project(self):
        plan = self.plan()
        self.assertIsNone(plan["work_category"])
        self.assertEqual(plan["classification_status"], "REQUIRED_BEFORE_EXECUTION")
        self.assertNotIn("dev-charts-delivery", plan["skills"])

    def test_categories_isolate_domain_and_platform(self):
        charts = self.plan("--category", "charts", "--adapter", "data")
        agent = self.plan("--category", "agentnative", "--adapter", "devx")
        self.assertIn("dev-charts-delivery", charts["skills"])
        self.assertNotIn("dev-agentnative-delivery", charts["skill_paths"])
        self.assertEqual(charts["entrypoint"], "skills/dev-charts-delivery/SKILL.md")
        self.assertTrue(all(stage["contract"].startswith("skills/dev-charts-delivery/")
                            for stage in charts["stages"]))
        self.assertNotIn("devx-demand-lane-release", charts["skill_paths"])
        self.assertNotIn("dev-charts-delivery", agent["skill_paths"])
        self.assertEqual(agent["entrypoint"], "skills/dev-agentnative-delivery/SKILL.md")
        self.assertTrue(any(c["id"] == "leap-dev" for c in charts["capabilities"]))
        for args in (("--category", "missing"), ("--category", "charts", "--adapter", "devx"),
                     ("--category", "agentnative", "--adapter", "data"),
                     ("--adapter", "data")):
            self.assertNotEqual(self.cli("plan", *args).returncode, 0)

    def test_consolidated_entrypoints_in_public_plans(self):
        retired = {
            "github-mvp-builder", "grilling", "devx-demand-lane-release",
            "meego-story-creator",
            "planning-work", "diagnosing-bugs", "writing-for-agents",
            "dashboard-demand-to-done",
        }
        for category, adapter in (("agentnative", "devx"), ("charts", "data")):
            plan = self.plan("--category", category, "--adapter", adapter)
            self.assertIn("dev-plan", plan["optional_skills"])
            self.assertIn("dev-agent-docs", plan["optional_skills"])
            self.assertFalse(retired.intersection(plan["skill_paths"]))
            self.assertFalse({"dev-aihero-theme", "dev-comic-guide"}
                             .intersection(plan["skill_paths"]))
        bugfix = self.plan("--mode", "bugfix")
        self.assertIn("dev-debug", bugfix["skills"])
        self.assertNotIn("diagnosing-bugs", bugfix["skill_paths"])

    def test_local_package_omits_remote_stages_and_preserves_domain_control(self):
        plan = self.plan("--category", "charts", "--adapter", "data",
                         "--scope", "LOCAL_PACKAGE", "--asset", "chart")
        self.assertEqual(plan["scope"], "LOCAL_PACKAGE")
        self.assertEqual(plan["domain_stages"], ["metric", "source", "bi", "migration", "verify"])
        self.assertNotIn("warehouse", plan["domain_stages"])
        self.assertEqual({e for s in plan["stages"] for e in s["effects"]},
                         {"read", "code", "build"})
        self.assertIn("dev-charts-delivery", plan["skills"])
        self.assertNotIn("dev-agentnative-delivery", plan["skill_paths"])
        self.assertEqual(plan["impact_status"], "REQUIRES_DEPENDENCY_REVIEW")
        for mode in ("read-only", "release", "review"):
            self.assertNotEqual(self.cli("plan", "--mode", mode,
                                        "--scope", "LOCAL_PACKAGE").returncode, 0)

    def test_readonly_has_no_platform_write_actions(self):
        plan = self.plan("--category", "charts", "--adapter", "data", "--mode", "read-only")
        self.assertEqual({e for s in plan["stages"] for e in s["effects"]}, {"read"})
        self.assertTrue(plan["action_bindings"])
        self.assertTrue(all(a["effect"] == "read" for a in plan["action_bindings"]))

    def test_actions_bind_discovery_support_readback_and_evidence(self):
        plan = self.plan("--category", "charts", "--adapter", "data")
        action = next(a for a in plan["action_bindings"] if a["id"] == "task-read")
        self.assertEqual(action["provider"], "leap-dev")
        self.assertEqual(action["authorization"], "READ_ONLY")
        self.assertTrue(action["readback"])
        self.assertIn("target", action["evidence_fields"])
        capability = next(c for c in plan["capabilities"] if c["id"] == "leap-dev")
        self.assertEqual(capability["entrypoints"], ["leapcli"])
        self.assertIn("HSQL", capability["limitations"])
        self.assertIn("source", capability)
        self.assertNotIn("execute", plan)

    def test_doctor_only_checks_local_entrypoints_never_claims_authorization(self):
        result = self.cli("doctor", "--category", "charts", "--adapter", "data", "--format", "json")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["kind"], "local-discovery")
        self.assertTrue(report["capabilities"])
        for cap in report["capabilities"]:
            self.assertEqual(cap["identity"], "UNKNOWN")
            self.assertEqual(cap["permissions"], "UNKNOWN")
            self.assertEqual(cap["target_support"], "UNKNOWN")
            self.assertTrue(all(item["status"] in ("FOUND", "MISSING")
                                for item in cap["entrypoints"]))

    def test_malformed_capabilities_and_unknown_action_provider_fail_closed(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for name in ("workflows", "adapters", "skills"):
                shutil.copytree(ROOT / name, root / name)
            path = root / "workflows/ai-development.json"
            original = json.loads(path.read_text())
            for mutate in (
                lambda w: w["capabilities"]["leap-dev"].update(group=[]),
                lambda w: w["actions"]["task-read"].update(provider={}),
                lambda w: w["actions"]["task-read"].update(effect=[]),
                lambda w: w["capabilities"]["leap-dev"].update(kind="shell"),
                lambda w: w["capabilities"]["leap-dev"].update(entrypoints="leapcli"),
                lambda w: w["actions"]["task-read"].update(provider="unknown"),
                lambda w: w["categories"]["charts"].update(skills=["dev-tdd"]),
                lambda w: w["categories"]["charts"].update(entrypoint="dev-aihero-theme"),
            ):
                workflow = json.loads(json.dumps(original))
                mutate(workflow)
                path.write_text(json.dumps(workflow))
                result = self.cli("check", root=root)
                self.assertNotEqual(result.returncode, 0, result.stdout)
                self.assertNotIn("Traceback", result.stderr)

    def test_invalid_public_parameter_types_report_value_error(self):
        sys.path.insert(0, str(ROOT / "src"))
        from ai_workflow import WorkflowRepository
        repository = WorkflowRepository(ROOT)
        for kwargs in ({"category": []}, {"scope": {}}, {"asset": []}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                repository.plan(**kwargs)

    def test_evaluation_does_not_ignore_misspelled_classification(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "cases.json"
            path.write_text(json.dumps({"schema_version": 1, "kind": "offline-routing", "cases": [
                {"id": "typo", "mode": "feature", "adapter": "local", "catgory": "charts",
                 "expect": {"required_skills": ["dev-agentnative-delivery"]}}
            ]}))
            result = self.cli("eval", "--cases", str(path))
            self.assertNotEqual(result.returncode, 0)

    def test_action_effects_cannot_leak_across_release_and_feature_modes(self):
        sys.path.insert(0, str(ROOT / "src"))
        from ai_workflow.capabilities import bindings
        workflow = json.loads((ROOT / "workflows/ai-development.json").read_text())
        base = dict(workflow["actions"]["document-read"])
        workflow["actions"]["unexpected-code"] = dict(base, effect="code")
        workflow["actions"]["unexpected-release"] = dict(base, effect="release")
        adapter = {"capabilities": ["lark"]}
        _, release = bindings(workflow, adapter, ["intake", "close"], "agentnative", "release", "RELEASE")
        self.assertFalse(any(a["effect"] == "code" for a in release))
        _, feature = bindings(workflow, adapter, ["intake", "close"], "agentnative", "feature", "NON_PRODUCTION")
        self.assertFalse(any(a["effect"] == "release" for a in feature))


if __name__ == "__main__":
    unittest.main()

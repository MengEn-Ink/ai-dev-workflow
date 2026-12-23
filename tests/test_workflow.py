"""Exercise the public CLI against real, isolated workflow registrations."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "scripts/workflow.py"


class WorkflowTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.workflow = {
            "schema_version": 1,
            "id": "ai-development",
            "entrypoint": "delivery",
            "skills": {
                "delivery": {"role": "core", "path": "skills/delivery/SKILL.md"},
                "testing": {"role": "core", "path": "skills/testing/SKILL.md"},
                "debugging": {"role": "core", "path": "skills/debugging/SKILL.md"},
                "product": {"role": "extension", "path": "skills/product/SKILL.md"},
                "platform": {"role": "platform", "path": "skills/platform/SKILL.md"},
            },
            "stages": [
                self.stage("intake", ["read"]),
                self.stage("diagnose", ["read"], ["debugging"]),
                self.stage("implement", ["code"], ["testing"]),
                self.stage("release", ["release"]),
                self.stage("close", ["read"]),
            ],
            "modes": {
                "feature": self.mode(["intake", "implement", "close"]),
                "bugfix": self.mode(["intake", "diagnose", "implement", "close"]),
                "review": self.mode(["intake", "implement", "close"], "MR_CLOSURE"),
                "release": self.mode(["intake", "release", "close"], "DEPLOY_VALIDATE"),
                "read-only": self.mode(["intake", "close"], "READ_ONLY"),
            },
        }
        for skill in self.workflow["skills"].values():
            path = self.root / skill["path"]
            path.parent.mkdir(parents=True)
            path.write_text("# Test skill\n", encoding="utf-8")
        self.adapter = {
            "schema_version": 1,
            "id": "local",
            "description": "Repository commands supplied by the current Agent",
            "supported_modes": list(self.workflow["modes"]),
            "bindings": {},
            "optional_bindings": {},
            "external_tools": [],
            "contract": "skills/delivery/SKILL.md",
        }
        self.save()

    @staticmethod
    def stage(name, effects, skills=None):
        return {
            "id": name,
            "title": name,
            "skills": skills or ["delivery"],
            "optional_skills": [],
            "effects": effects,
            "contract": "skills/delivery/SKILL.md",
        }

    @staticmethod
    def mode(stages, delivery_mode="DEMAND_DELIVERY"):
        return {"delivery_mode": delivery_mode, "stages": stages}

    def write_json(self, path, value):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(value), encoding="utf-8")

    def save(self):
        self.write_json("workflows/ai-development.json", self.workflow)
        self.write_json("adapters/local.json", self.adapter)

    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, str(CLI), "--root", str(self.root), *args],
            text=True, capture_output=True, check=False,
        )

    def test_valid_registration_checks_successfully(self):
        result = self.run_cli("check")
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)

    def plan(self, mode="feature", adapter="local"):
        result = self.run_cli("plan", "--mode", mode, "--adapter", adapter, "--format", "json")
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        return json.loads(result.stdout)

    def test_default_plan_loads_only_required_core_skills(self):
        self.workflow["stages"][2]["optional_skills"] = ["debugging"]
        self.save()
        plan = self.plan()
        self.assertEqual(plan["kind"], "offline-plan")
        self.assertEqual(plan["skills"], ["delivery", "testing"])
        self.assertEqual(plan["optional_skills"], ["debugging"])
        self.assertNotIn("product", plan["skill_paths"])
        self.assertNotIn("platform", plan["skill_paths"])
        self.assertEqual(plan["entrypoint"], "skills/delivery/SKILL.md")

    def test_bugfix_selects_diagnosis_before_implementation(self):
        plan = self.plan("bugfix")
        self.assertEqual([stage["id"] for stage in plan["stages"]],
                         ["intake", "diagnose", "implement", "close"])
        self.assertIn("debugging", plan["skills"])

    def test_read_only_and_release_have_distinct_scope(self):
        read_only = self.plan("read-only")
        self.assertEqual(read_only["delivery_mode"], "READ_ONLY")
        self.assertEqual({effect for stage in read_only["stages"] for effect in stage["effects"]},
                         {"read"})
        release = self.plan("release")
        self.assertNotIn("implement", [stage["id"] for stage in release["stages"]])
        self.assertEqual(release["delivery_mode"], "DEPLOY_VALIDATE")

    def test_adapter_binds_platform_skill_only_to_selected_stages(self):
        self.adapter["bindings"] = {"implement": ["platform"]}
        self.save()
        self.assertIn("platform", self.plan()["skills"])
        self.assertNotIn("platform", self.plan("read-only")["skills"])

    def test_unknown_mode_adapter_and_unsupported_mode_are_rejected(self):
        for mode, adapter in (("missing", "local"), ("feature", "missing")):
            with self.subTest(mode=mode, adapter=adapter):
                result = self.run_cli("plan", "--mode", mode, "--adapter", adapter)
                self.assertNotEqual(result.returncode, 0)
                self.assertNotIn("Traceback", result.stderr)
        self.adapter["supported_modes"].remove("release")
        self.save()
        result = self.run_cli("plan", "--mode", "release")
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("Traceback", result.stderr)

    def assert_invalid(self):
        self.save()
        for args in (("check",), ("plan", "--format", "json")):
            result = self.run_cli(*args)
            self.assertNotEqual(result.returncode, 0, result.stdout)
            self.assertNotIn("Traceback", result.stderr)
            self.assertIn("FAIL", result.stderr)

    def test_invalid_stage_order_duplicates_and_references_are_rejected(self):
        original = list(self.workflow["modes"]["feature"]["stages"])
        for stages in (["close", "intake"], ["intake", "intake", "close"],
                       ["intake", "missing", "close"]):
            with self.subTest(stages=stages):
                self.workflow["modes"]["feature"]["stages"] = stages
                self.assert_invalid()
        self.workflow["modes"]["feature"]["stages"] = original
        self.workflow["stages"].append(dict(self.workflow["stages"][0]))
        self.assert_invalid()

    def test_effects_cannot_bypass_read_only_or_release_boundaries(self):
        self.workflow["modes"]["read-only"]["stages"] = ["intake", "implement", "close"]
        self.assert_invalid()
        self.workflow["modes"]["read-only"]["stages"] = ["intake", "close"]
        self.workflow["modes"]["release"]["stages"] = ["intake", "implement", "release", "close"]
        self.assert_invalid()

    def test_unknown_effect_and_wrong_delivery_mode_are_rejected(self):
        self.workflow["stages"][2]["effects"] = ["unknown"]
        self.assert_invalid()
        self.workflow["stages"][2]["effects"] = ["code"]
        self.workflow["modes"]["read-only"]["delivery_mode"] = "DEMAND_DELIVERY"
        self.assert_invalid()

    def test_optional_extensions_do_not_enter_core_through_stage_or_entrypoint(self):
        self.workflow["stages"][0]["optional_skills"] = ["product"]
        self.assert_invalid()
        self.workflow["stages"][0]["optional_skills"] = []
        self.workflow["entrypoint"] = "product"
        self.assert_invalid()

    def test_missing_escaping_and_external_symlink_paths_are_rejected(self):
        self.workflow["stages"][0]["contract"] = "missing.md"
        self.assert_invalid()
        self.workflow["stages"][0]["contract"] = "../outside.md"
        self.assert_invalid()
        self.workflow["stages"][0]["contract"] = str(ROOT / "AGENTS.md")
        self.assert_invalid()
        with tempfile.TemporaryDirectory() as outside:
            target = Path(outside) / "outside.md"
            target.write_text("# Outside\n")
            (self.root / "escaped.md").symlink_to(target)
            self.workflow["stages"][0]["contract"] = "escaped.md"
            self.assert_invalid()

    def test_adapter_registration_rejects_unknown_modes_bindings_and_identity(self):
        self.adapter["id"] = "different"
        self.assert_invalid()
        self.adapter["id"] = "local"
        self.adapter["supported_modes"].append("missing")
        self.assert_invalid()
        self.adapter["supported_modes"].pop()
        self.adapter["bindings"] = {"missing": ["platform"]}
        self.assert_invalid()
        self.adapter["bindings"] = {"implement": ["product"]}
        self.assert_invalid()
        self.adapter["bindings"] = {"intake": ["platform"]}
        self.assert_invalid()

    def test_malformed_and_empty_registration_reports_errors_without_traceback(self):
        valid = json.loads(json.dumps(self.workflow))
        for field, value in (("skills", None), ("stages", []), ("stages", [None]),
                             ("modes", []), ("schema_version", True), ("skills", {"bad": []})):
            with self.subTest(field=field, value=value):
                self.workflow = json.loads(json.dumps(valid))
                self.workflow[field] = value
                self.assert_invalid()
        self.workflow = valid
        self.save()
        (self.root / "workflows/ai-development.json").write_text("{broken")
        result = self.run_cli("check")
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("Traceback", result.stderr)
        self.save()
        (self.root / "adapters/local.json").unlink()
        result = self.run_cli("check")
        self.assertNotEqual(result.returncode, 0)

    def evaluation(self, cases):
        self.write_json("evals/ai-development/cases.json", {
            "schema_version": 1, "kind": "offline-routing", "cases": cases,
        })
        return self.run_cli("eval", "--format", "json")

    def test_evaluation_checks_real_plans_and_expected_rejections(self):
        result = self.evaluation([
            {"id": "bug", "mode": "bugfix", "adapter": "local", "expect": {
                "required_stages": ["diagnose", "implement"],
                "required_skills": ["debugging"],
                "forbidden_skills": ["product"],
            }},
            {"id": "readonly", "mode": "read-only", "adapter": "local", "expect": {
                "delivery_mode": "READ_ONLY", "forbidden_effects": ["code", "deploy"],
            }},
            {"id": "missing", "mode": "missing", "adapter": "local", "expect_error": "未知任务模式"},
        ])
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        report = json.loads(result.stdout)
        self.assertEqual(report["kind"], "offline-routing")
        self.assertEqual((report["passed"], report["failed"]), (3, 0))

    def test_batch_uses_one_registration_snapshot_and_refreshes_on_next_call(self):
        from unittest.mock import patch
        sys.path.insert(0, str(ROOT / "src"))
        from ai_workflow import WorkflowRepository
        repo = WorkflowRepository(self.root)
        cases = {"schema_version": 1, "kind": "offline-routing", "cases": [
            {"id": name, "mode": "feature", "adapter": "local", "expect": {"required_skills": ["delivery"]}}
            for name in ("first", "second")]}
        with patch.object(repo, "_registrations", wraps=repo._registrations) as load:
            self.assertEqual(repo.evaluate(cases)["passed"], 2)
            self.assertEqual(load.call_count, 1)
        self.adapter["supported_modes"].remove("feature")
        self.save()
        self.assertEqual(repo.evaluate(cases)["failed"], 2)
        with self.assertRaises(ValueError):
            repo.plan()

    def test_evaluation_failure_is_nonzero_and_describes_mismatch(self):
        result = self.evaluation([{
            "id": "leak", "mode": "feature", "adapter": "local",
            "expect": {"forbidden_skills": ["testing"]},
        }])
        self.assertEqual(result.returncode, 1)
        report = json.loads(result.stdout)
        self.assertEqual(report["failed"], 1)
        self.assertIn("testing", " ".join(report["results"][0]["failures"]))

    def test_empty_duplicate_or_misspelled_evaluation_cannot_report_pass(self):
        for cases in ([], [
            {"id": "same", "mode": "feature", "adapter": "local", "expect": {"required_skills": ["delivery"]}},
            {"id": "same", "mode": "feature", "adapter": "local", "expect_error": "unknown"},
        ], [{"id": "typo", "mode": "feature", "adapter": "local", "expect": {"required_skil": ["testing"]}}],
                [{"id": "empty", "mode": "feature", "adapter": "local", "expect": {}}],
                [{"id": "invalid-type", "mode": "feature", "adapter": "local",
                  "expect": {"delivery_mode": []}}]):
            with self.subTest(cases=cases):
                result = self.evaluation(cases)
                self.assertNotEqual(result.returncode, 0)
                self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()

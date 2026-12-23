"""Domain progress must not become a separate global delivery decision."""
import importlib.util
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "skills/dev-charts-delivery/scripts/validate_package.py"
spec = importlib.util.spec_from_file_location("dashboard_package", SCRIPT)
package = importlib.util.module_from_spec(spec)
spec.loader.exec_module(package)
sql_spec = importlib.util.spec_from_file_location(
    "dashboard_sql", SCRIPT.with_name("validate_sql_contract.py"))
sql = importlib.util.module_from_spec(sql_spec)
import sys
sys.modules[sql_spec.name] = sql
sql_spec.loader.exec_module(sql)
bi_spec = importlib.util.spec_from_file_location(
    "dashboard_bi", SCRIPT.with_name("validate_bi_contract.py"))
bi = importlib.util.module_from_spec(bi_spec)
bi_spec.loader.exec_module(bi)


class DashboardScopeTest(unittest.TestCase):
    def test_handoff_requires_identifiable_evidence_and_typed_references(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            package._write_valid_package(root)
            path = root / "evidence.yaml"
            original = path.read_text()
            for field in ("invalidated_evidence_ids", "local_validation_ids", "code_asset_ids", "validation_id"):
                with self.subTest(field=field):
                    evidence = json.loads(original)
                    if field == "validation_id":
                        evidence["local_validation"][0]["id"] = []
                    elif field == "invalidated_evidence_ids":
                        evidence["conclusion"][field] = None
                    else:
                        evidence["conclusion"][field].append({})
                    package._write_json(path, evidence)
                    package._refresh_manifest(root)
                    self.assertTrue(package.validate_package(root))

    def test_new_package_rejects_conflicting_domain_stage_and_scope(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            package._write_valid_package(root)
            path = root / "evidence.yaml"
            evidence = json.loads(path.read_text())
            evidence.update(work_category="charts", delivery_scope="LOCAL_PACKAGE",
                            domain_stage="BI_SPEC_READY")
            package._write_json(path, evidence)
            package._refresh_manifest(root)
            self.assertTrue(any("domain_stage" in e for e in package.validate_package(root)))
            evidence["domain_stage"] = "HANDOFF_READY"
            evidence["delivery_scope"] = "READ_ONLY_PACKAGE"
            package._write_json(path, evidence)
            package._refresh_manifest(root)
            self.assertTrue(any("delivery_scope" in e for e in package.validate_package(root)))

    def test_new_package_binds_domain_fact_without_asserting_global_closure(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            package._write_valid_package(root)
            path = root / "evidence.yaml"
            evidence = json.loads(path.read_text())
            evidence.update(work_category="charts", delivery_scope="LOCAL_PACKAGE",
                            domain_stage="HANDOFF_READY")
            package._write_json(path, evidence)
            package._refresh_manifest(root)
            self.assertEqual(package.validate_package(root), [])

    def test_chart_package_reuses_extraction_snapshot_without_warehouse_or_tasks(self):
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp)
            root = repo / "package"
            root.mkdir()
            package._write_valid_package(root)
            def read(name):
                return json.loads((root / name).read_text())
            def write(name, value):
                package._write_json(root / name, value)
            write("dorado-task-spec.yaml", dict(schema_version=1, requirement_id="REQ-1", tasks=[]))
            write("field-mapping.yaml", dict(schema_version=1, requirement_id="REQ-1", fields=[]))
            lineage = read("lineage.yaml")
            lineage["edges"] = []
            write("lineage.yaml", lineage)
            extraction = repo / "existing-extract.sql"
            extraction.write_text("SELECT order_count FROM analytics.orders WHERE dt = '${date}'")
            asset_doc = read("asset-inventory.yaml")
            asset_doc["assets"][1].update(repo_path=None, content_sha256=None,
                                         environment="PRODUCTION", status="VERIFIED")
            for asset_id, path in (("asset.bi", root / "aeolus-spec.yaml"),
                                   ("asset.extract", extraction)):
                asset_doc["assets"].append(dict(
                    id=asset_id, kind="BI_SPEC" if asset_id == "asset.bi" else "SQL_SNAPSHOT",
                    repo_path=path.relative_to(repo).as_posix(), content_sha256="",
                    environment="LOCAL_PACKAGE", status="LOCAL_VERIFIED"))
            aeolus = read("aeolus-spec.yaml")
            dataset = aeolus["datasets"][0]
            dataset.update(action="REUSE", extract_sql_asset_id="asset.extract",
                           extract_sql_path="existing-extract.sql")
            dataset["fields"][0].pop("field_mapping_id")
            write("aeolus-spec.yaml", aeolus)
            for asset in asset_doc["assets"][2:]:
                asset["content_sha256"] = hashlib.sha256((repo / asset["repo_path"]).read_bytes()).hexdigest()
            write("asset-inventory.yaml", asset_doc)
            evidence = read("evidence.yaml")
            evidence.update(work_category="charts", delivery_scope="LOCAL_PACKAGE",
                            domain_stage="HANDOFF_READY", applicable_stages=["metric", "source", "bi", "verify"])
            evidence["conclusion"]["code_asset_ids"] = ["asset.bi"]
            for validation in evidence["local_validation"]:
                validation["code_asset_ids"] = ["asset.bi"]
            write("evidence.yaml", evidence)
            package._refresh_manifest(root)
            self.assertEqual(package.validate_package(root), [])
            contract, errors = sql.load_package_contract(root)
            self.assertEqual(errors + sql.validate_sql_contract(contract, repo), [])
            self.assertEqual(bi.validate_bi_contract(root), [])
            self.assertFalse((repo / "database").exists())
            self.assertFalse((repo / "dorado").exists())
            # A current Dataset config snapshot also supports reuse without a SQL file.
            aeolus = read("aeolus-spec.yaml")
            dataset = aeolus["datasets"][0]
            dataset.pop("extract_sql_asset_id")
            dataset.pop("extract_sql_path")
            dataset["sql_validation"] = dict(status="REUSED", reason="Only Chart presentation changes",
                                             evidence_id="evidence.bi-config", source_config_hash="d" * 64,
                                             config_version="rev-1")
            dataset.update(platform_identifier="dataset-example", config_version="rev-1")
            write("aeolus-spec.yaml", aeolus)
            asset_doc["assets"] = [a for a in asset_doc["assets"] if a["id"] != "asset.extract"]
            asset_doc["assets"][-1]["content_sha256"] = hashlib.sha256((root / "aeolus-spec.yaml").read_bytes()).hexdigest()
            write("asset-inventory.yaml", asset_doc)
            evidence = read("evidence.yaml")
            evidence["platform_evidence"].append(dict(
                id="evidence.bi-config", kind="DATASET_CONFIG_SNAPSHOT", platform="Aeolus",
                subject_asset_ids=["asset.orders"], source_locator="aeolus://example/dataset",
                dataset_id="dataset.orders", platform_identifier="dataset-example", config_version="rev-1",
                captured_at="2026-11-24T00:00:00Z", status="VERIFIED", content_sha256="d" * 64))
            write("evidence.yaml", evidence)
            extraction.unlink()
            package._refresh_manifest(root)
            self.assertEqual(package.validate_package(root), [])
            contract, errors = sql.load_package_contract(root)
            self.assertEqual(errors + sql.validate_sql_contract(contract, repo), [])
            self.assertEqual(bi.validate_bi_contract(root), [])

    def test_package_and_independent_validators_reject_external_symlinks(self):
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp)
            root = repo / "package"
            root.mkdir()
            package._write_valid_package(root)
            outside = repo / "outside.json"
            outside.write_text(json.dumps({"requirement_id": "PRIVATE_SENTINEL", "metrics": [],
                                           "datasets": [], "charts": [], "dashboards": []}))
            for name in ("metric-contract.yaml", "aeolus-spec.yaml"):
                (root / name).unlink()
                (root / name).symlink_to(outside)
            for errors in (package.validate_package(root), bi.validate_bi_contract(root),
                           sql.load_package_contract(root)[1]):
                self.assertTrue(any("escapes" in e for e in errors), errors)
                self.assertNotIn("PRIVATE_SENTINEL", " ".join(errors))
            (root / "linked-dir").symlink_to(repo, target_is_directory=True)
            self.assertTrue(any("linked-dir" in e for e in package.validate_package(root)))

    def test_bi_sql_reuse_requires_matching_current_evidence_and_reuse_action(self):
        contract = {"tasks": [], "assets": [], "field_mappings": [],
                    "datasets": [{"id": "dataset.old", "platform_identifier": "remote-example",
                                  "config_version": "rev-1", "action": "REUSE",
                                  "sql_validation": {"status": "REUSED", "reason": "Display-only change",
                                                     "evidence_id": "e.current", "source_config_hash": "a" * 64,
                                                     "config_version": "rev-1"}}],
                    "platform_evidence": [{"id": "e.current", "status": "VERIFIED", "kind": "DATASET_CONFIG_SNAPSHOT",
                                          "dataset_id": "dataset.old", "platform_identifier": "remote-example",
                                          "config_version": "rev-1",
                                          "content_sha256": "a" * 64, "captured_at": "2026-11-24T00:00:00Z"}],
                    "invalidated_evidence_ids": []}
        with tempfile.TemporaryDirectory() as temp:
            self.assertEqual(sql.validate_sql_contract(contract, Path(temp)), [])
            contract["platform_evidence"][0]["content_sha256"] = "b" * 64
            self.assertTrue(any("reuse evidence" in e for e in sql.validate_sql_contract(contract, Path(temp))))
            contract["datasets"][0]["action"] = "REUSE"
            contract["platform_evidence"][0]["content_sha256"] = "a" * 64
            contract["platform_evidence"][0]["kind"] = "UNRELATED_SCHEMA"
            self.assertTrue(any("reuse evidence" in e for e in sql.validate_sql_contract(contract, Path(temp))))
            contract["platform_evidence"][0]["kind"] = "DATASET_CONFIG_SNAPSHOT"
            contract["datasets"][0]["action"] = "MODIFY"
            self.assertTrue(any("reuse evidence" in e for e in sql.validate_sql_contract(contract, Path(temp))))
            contract["datasets"][0]["action"] = "REUSE"
            record = contract["platform_evidence"][0]
            for key, value in (("dataset_id", "dataset.other"), ("config_version", "rev-2"),
                               ("platform_identifier", "remote-other"), ("id", None)):
                original = record[key]
                record[key] = value
                self.assertTrue(any("reuse evidence" in e for e in sql.validate_sql_contract(contract, Path(temp))))
                record[key] = original
            record.pop("id")
            contract["datasets"][0]["sql_validation"].pop("evidence_id")
            self.assertTrue(any("reuse evidence" in e for e in sql.validate_sql_contract(contract, Path(temp))))


if __name__ == "__main__":
    unittest.main()

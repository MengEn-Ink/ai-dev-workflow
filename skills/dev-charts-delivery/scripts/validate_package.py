#!/usr/bin/env python3

import argparse
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path
from typing import Optional


REQUIRED_FILES = (
    "metric-contract.yaml",
    "asset-inventory.yaml",
    "lineage.yaml",
    "field-mapping.yaml",
    "dorado-task-spec.yaml",
    "aeolus-spec.yaml",
    "acceptance.yaml",
    "evidence.yaml",
    "handoff.md",
    "manifest.json",
)
OPTIONAL_FILES = ("migration.yaml",)
VALIDATED_FILES = REQUIRED_FILES + OPTIONAL_FILES
HANDOFF_SECTIONS = (
    "## 结论",
    "## 指标与范围",
    "## 资产变更",
    "## 人工执行顺序",
    "## 验证步骤",
    "## 回滚步骤",
    "## 待执行与阻塞项",
    "## 证据索引",
)
TOP_LEVEL_SCHEMAS = {
    "metric-contract.yaml": {
        "title": str,
        "mode": str,
        "business_question": str,
        "scope": list,
        "non_goals": list,
        "metrics": list,
    },
    "asset-inventory.yaml": {"assets": list},
    "lineage.yaml": {"edges": list},
    "field-mapping.yaml": {"fields": list},
    "dorado-task-spec.yaml": {"tasks": list},
    "aeolus-spec.yaml": {
        "datasets": list,
        "charts": list,
        "dashboards": list,
    },
    "acceptance.yaml": {"cases": list},
    "evidence.yaml": {
        "platform_evidence": list,
        "local_validation": list,
        "conclusion": dict,
    },
    "migration.yaml": {
        "datasets": list,
        "shared_references": list,
        "cutover": dict,
        "rollback": dict,
    },
}
PLACEHOLDER_PATTERN = re.compile(
    r"__REQUIRED__|(?<![A-Za-z0-9_])(?:TODO|TBD)(?![A-Za-z0-9_])"
)
SHA256_PATTERN = re.compile(r"[0-9a-f]{64}")
REQUIRED_HANDOFF_VALIDATION_KINDS = {
    "PACKAGE_VALIDATION",
    "SQL_CONTRACT_VALIDATION",
    "BI_CONTRACT_VALIDATION",
    "REPOSITORY_TEST",
}


def load_structured(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def collect_ids(value: object, ids: dict[str, set[str]]) -> None:
    """Collect string IDs and reject duplicates within each array category."""

    def walk(current: object, category: str) -> None:
        if isinstance(current, dict):
            item_id = current.get("id")
            if isinstance(item_id, str):
                category_ids = ids.setdefault(category, set())
                if item_id in category_ids:
                    raise ValueError(f"duplicate id in {category}: {item_id}")
                category_ids.add(item_id)
            for key, child in current.items():
                child_category = (
                    key if isinstance(child, list) else category
                )
                if (
                    category == "datasets"
                    and key == "fields"
                    and isinstance(child, list)
                    and isinstance(item_id, str)
                ):
                    child_category = f"dataset {item_id} fields"
                walk(child, child_category)
        elif isinstance(current, list):
            for child in current:
                walk(child, category)

    walk(value, "root")


def _item_ids(document: dict, key: str) -> set[str]:
    items = document.get(key)
    if not isinstance(items, list):
        return set()
    return {
        item["id"]
        for item in items
        if isinstance(item, dict) and isinstance(item.get("id"), str)
    }


def build_reference_targets(
    documents: list[tuple[str, dict]],
) -> dict[str, set[str]]:
    by_name = dict(documents)
    metric_contract = by_name.get("metric-contract.yaml", {})
    asset_inventory = by_name.get("asset-inventory.yaml", {})
    field_mapping = by_name.get("field-mapping.yaml", {})
    task_spec = by_name.get("dorado-task-spec.yaml", {})
    aeolus_spec = by_name.get("aeolus-spec.yaml", {})
    acceptance = by_name.get("acceptance.yaml", {})
    evidence = by_name.get("evidence.yaml", {})
    platform_evidence = _item_ids(evidence, "platform_evidence")
    local_validation = _item_ids(evidence, "local_validation")
    return {
        "assets": _item_ids(asset_inventory, "assets"),
        "metrics": _item_ids(metric_contract, "metrics"),
        "field_mappings": _item_ids(field_mapping, "fields"),
        "tasks": _item_ids(task_spec, "tasks"),
        "datasets": _item_ids(aeolus_spec, "datasets"),
        "charts": _item_ids(aeolus_spec, "charts"),
        "dashboards": _item_ids(aeolus_spec, "dashboards"),
        "cases": _item_ids(acceptance, "cases"),
        "platform_evidence": platform_evidence,
        "local_validation": local_validation,
        "evidence": platform_evidence | local_validation,
    }


def _reference_target(
    name: str,
    key: str,
    targets: dict[str, set[str]],
) -> Optional[set[str]]:
    asset_keys = {
        "asset_id",
        "producer_asset_id",
        "from_asset_id",
        "to_asset_id",
        "source_asset_id",
        "target_asset_id",
        "ddl_asset_id",
        "writer_asset_id",
        "extract_sql_asset_id",
        "output_asset_ids",
        "target_asset_ids",
        "subject_asset_ids",
        "code_asset_id",
        "code_asset_ids",
    }
    if key in asset_keys:
        return targets["assets"]
    if key == "metric_id" or key == "metric_ids":
        return targets["metrics"]
    if (
        name != "migration.yaml"
        and key in {"field_mapping_id", "field_mapping_ids"}
    ):
        return targets["field_mappings"]
    if key == "acceptance_id" or key.endswith("acceptance_ids"):
        return targets["cases"]
    if name != "migration.yaml" and key in {"dataset_id", "dataset_ids"}:
        return targets["datasets"]
    if (
        key in {"chart_id", "chart_ids"}
        or key.endswith("_chart_id")
        or key.endswith("_chart_ids")
    ):
        return targets["charts"]
    if (
        key in {"dashboard_id", "dashboard_ids"}
        or key.endswith("_dashboard_id")
        or key.endswith("_dashboard_ids")
    ):
        return targets["dashboards"]
    if (
        key in {"task_id", "task_ids"}
        or key.endswith("_task_id")
        or key.endswith("_task_ids")
    ):
        return targets["tasks"]
    if key in {"local_validation_id", "local_validation_ids"}:
        return targets["local_validation"]
    if key in {
        "source_snapshot_evidence_id",
        "platform_evidence_id",
        "platform_evidence_ids",
    }:
        return targets["platform_evidence"]
    if (
        key in {"evidence_id", "evidence_ids"}
        or key.endswith("_evidence_id")
        or key.endswith("_evidence_ids")
    ):
        return targets["evidence"]
    return None


def validate_typed_references(
    name: str,
    value: object,
    targets: dict[str, set[str]],
) -> list[str]:
    errors = []
    if isinstance(value, dict):
        for key, child in value.items():
            target_ids = _reference_target(name, key, targets)
            if target_ids is not None:
                references = (
                    [child]
                    if isinstance(child, str)
                    else child
                    if isinstance(child, list)
                    else []
                )
                errors.extend(
                    f"dangling reference: {key}={reference}"
                    for reference in references
                    if isinstance(reference, str)
                    and reference not in target_ids
                )
            errors.extend(validate_typed_references(name, child, targets))
    elif isinstance(value, list):
        for child in value:
            errors.extend(validate_typed_references(name, child, targets))
    return errors


def compute_manifest(package_dir: Path) -> dict[str, str]:
    """Compute SHA-256 hashes for every file except manifest.json."""
    manifest = {}
    for path in sorted(package_dir.rglob("*")):
        relative_path = path.relative_to(package_dir)
        if not path.resolve().is_relative_to(package_dir.resolve()):
            raise ValueError(f"package path escapes root: {relative_path.as_posix()}")
        if path.is_file() and relative_path.as_posix() != "manifest.json":
            manifest[relative_path.as_posix()] = hashlib.sha256(
                path.read_bytes()
            ).hexdigest()
    return manifest


def validate_top_level_schema(name: str, document: dict) -> list[str]:
    errors = []
    for key, expected_type in TOP_LEVEL_SCHEMAS[name].items():
        if key not in document:
            errors.append(f"missing top-level key in {name}: {key}")
        elif type(document[key]) is not expected_type:
            errors.append(
                f"invalid top-level type in {name}: {key}: "
                f"expected {expected_type.__name__}"
            )
    return errors


def validate_handoff(path: Path) -> list[str]:
    lines = path.read_text(encoding="utf-8").splitlines()
    errors = [
        f"missing handoff section: {section}"
        for section in HANDOFF_SECTIONS
        if section not in lines
    ]
    errors.extend(
        f"duplicate handoff section: {section}"
        for section in HANDOFF_SECTIONS
        if lines.count(section) > 1
    )
    if not errors:
        positions = [lines.index(section) for section in HANDOFF_SECTIONS]
        if positions != sorted(positions):
            errors.append("handoff sections out of order")
        else:
            for index, section in enumerate(HANDOFF_SECTIONS):
                end = (
                    positions[index + 1]
                    if index + 1 < len(positions)
                    else len(lines)
                )
                if not any(
                    line.strip()
                    for line in lines[positions[index] + 1 : end]
                ):
                    errors.append(f"empty handoff section: {section}")
    return errors


def validate_handoff_ready(
    evidence: dict,
    package_dir: Path,
    assets: dict[str, dict],
) -> list[str]:
    conclusion = evidence.get("conclusion")
    if not isinstance(conclusion, dict):
        return []
    if conclusion.get("state") != "HANDOFF_READY":
        return []
    errors = []
    if conclusion.get("status") != "PASS":
        errors.append("HANDOFF_READY requires conclusion status PASS")
    for field in ("invalidated_evidence_ids", "local_validation_ids", "code_asset_ids"):
        values = conclusion.get(field, [])
        if not isinstance(values, list) or not all(isinstance(v, str) and v.strip() for v in values):
            return errors + [f"HANDOFF_READY {field} must be a list of non-empty IDs"]
    invalidated_ids = set(conclusion.get("invalidated_evidence_ids", []))
    local_validation = evidence.get("local_validation")
    if not isinstance(local_validation, list):
        return errors  # Top-level schema reports the invalid list.
    passed = []
    for row in local_validation:
        if isinstance(row, dict) and row.get("status") == "PASS":
            if not isinstance(row.get("id"), str) or not row["id"].strip():
                errors.append("HANDOFF_READY PASS local_validation requires a non-empty ID")
            elif row["id"] not in invalidated_ids:
                passed.append(row)
    if not passed:
        errors.append("HANDOFF_READY requires at least one PASS local_validation")
    pass_validation_ids = {row["id"] for row in passed}
    pass_validation_kinds = {row["kind"] for row in passed if isinstance(row.get("kind"), str)}
    missing_validation_kinds = sorted(
        REQUIRED_HANDOFF_VALIDATION_KINDS - pass_validation_kinds
    )
    if missing_validation_kinds:
        errors.append(
            "HANDOFF_READY missing required PASS local_validation kinds: "
            + ", ".join(missing_validation_kinds)
        )
    if pass_validation_ids and pass_validation_ids.isdisjoint(conclusion.get("local_validation_ids", [])):
        errors.append("HANDOFF_READY requires at least one cited PASS local_validation")
    resolved_root = package_dir.resolve()
    for validation in passed:
        output_hash = validation.get("output_sha256")
        if (
            not isinstance(output_hash, str)
            or SHA256_PATTERN.fullmatch(output_hash) is None
        ):
            errors.append(
                "HANDOFF_READY local_validation "
                f"{validation.get('id')} requires a valid output_sha256"
            )
            continue
        output_path = validation.get("output_path")
        if not isinstance(output_path, str) or not output_path:
            errors.append(
                "HANDOFF_READY local_validation "
                f"{validation.get('id')} requires output_path"
            )
            continue
        resolved_output = (resolved_root / output_path).resolve()
        if not resolved_output.is_relative_to(resolved_root):
            errors.append(
                "HANDOFF_READY local_validation "
                f"{validation.get('id')} output_path escapes package"
            )
            continue
        if not resolved_output.is_file():
            errors.append(
                "HANDOFF_READY local_validation "
                f"{validation.get('id')} output_path does not exist"
            )
            continue
        actual_output_hash = hashlib.sha256(
            resolved_output.read_bytes()
        ).hexdigest()
        if actual_output_hash != output_hash:
            errors.append(
                "HANDOFF_READY local_validation "
                f"{validation.get('id')} output_sha256 mismatch"
            )
    metric_hash = conclusion.get("metric_contract_hash")
    if (
        not isinstance(metric_hash, str)
        or SHA256_PATTERN.fullmatch(metric_hash) is None
    ):
        errors.append(
            "HANDOFF_READY requires a valid metric_contract_hash"
        )
    else:
        metric_path = package_dir / "metric-contract.yaml"
        if metric_path.is_file():
            actual_metric_hash = hashlib.sha256(
                metric_path.read_bytes()
            ).hexdigest()
            if metric_hash != actual_metric_hash:
                errors.append(
                    "HANDOFF_READY metric_contract_hash does not match "
                    "metric-contract.yaml"
                )
    code_asset_ids = conclusion.get("code_asset_ids", [])
    if not code_asset_ids:
        errors.append("HANDOFF_READY requires at least one code_asset_id")
    else:
        for asset_id in code_asset_ids:
            asset = assets.get(asset_id)
            if asset is None:
                continue
            content_hash = asset.get("content_sha256")
            if (
                not isinstance(content_hash, str)
                or SHA256_PATTERN.fullmatch(content_hash) is None
            ):
                errors.append(
                    f"HANDOFF_READY code asset {asset_id} requires a "
                    "valid content_sha256"
                )
    next_action = conclusion.get("next_action")
    if not isinstance(next_action, str) or not next_action.strip():
        errors.append(
            "HANDOFF_READY requires exactly one non-empty next_action"
        )
    return errors


def validate_package(package_dir: Path) -> list[str]:
    escapes = [f"package path escapes root: {path.relative_to(package_dir).as_posix()}"
               for path in package_dir.rglob("*")
               if not path.resolve().is_relative_to(package_dir.resolve())]
    if escapes:
        return sorted(escapes)
    errors = [
        f"missing required file: {name}"
        for name in REQUIRED_FILES
        if not (package_dir / name).is_file()
    ]
    ids: dict[str, set[str]] = {}
    documents: list[tuple[str, dict]] = []
    for name in VALIDATED_FILES:
        path = package_dir / name
        if path.suffix != ".yaml" or not path.is_file():
            continue
        try:
            document = load_structured(path)
        except json.JSONDecodeError as error:
            errors.append(f"invalid structured file: {name}: {error.msg}")
            continue
        if not isinstance(document, dict):
            errors.append(
                f"invalid structured file: {name}: expected JSON object"
            )
            continue
        if (
            type(document.get("schema_version")) is not int
            or document["schema_version"] != 1
        ):
            errors.append(f"invalid schema_version in {name}: expected 1")
        errors.extend(validate_top_level_schema(name, document))
        if (
            name == "metric-contract.yaml"
            and isinstance(document.get("mode"), str)
            and document["mode"] not in {"NEW", "MIGRATION"}
        ):
            errors.append(
                "invalid metric mode: expected NEW or MIGRATION, "
                f"got {document['mode']}"
            )
        documents.append((name, document))
        try:
            collect_ids(document, ids)
        except ValueError as error:
            errors.append(str(error))
    # Validated files are read in contract order, with metric-contract.yaml first.
    requirement_id = next((value for _, doc in documents
                           if isinstance(value := doc.get("requirement_id"), str) and value), None)
    for name, document in documents:
        document_requirement_id = document.get("requirement_id")
        if not isinstance(document_requirement_id, str) or not document_requirement_id:
            errors.append(f"missing requirement_id: {name}")
        elif (
            requirement_id is not None
            and document_requirement_id != requirement_id
        ):
            errors.append(
                "requirement_id mismatch: "
                f"{name}={document_requirement_id}, expected {requirement_id}"
            )
    documents_by_name = dict(documents)
    metric_contract = documents_by_name.get("metric-contract.yaml", {})
    if (
        "migration.yaml" in documents_by_name
        and metric_contract.get("mode") != "MIGRATION"
    ):
        errors.append("migration.yaml requires metric mode MIGRATION")
    elif (
        "migration.yaml" not in documents_by_name
        and metric_contract.get("mode") == "MIGRATION"
    ):
        errors.append("metric mode MIGRATION requires migration.yaml")
    handoff_path = package_dir / "handoff.md"
    if handoff_path.is_file():
        errors.extend(validate_handoff(handoff_path))
    evidence = documents_by_name.get("evidence.yaml")
    asset_inventory = documents_by_name.get("asset-inventory.yaml", {})
    assets = {
        asset["id"]: asset
        for asset in asset_inventory.get("assets", [])
        if isinstance(asset, dict) and isinstance(asset.get("id"), str)
    } if isinstance(asset_inventory.get("assets"), list) else {}
    if evidence is not None:
        classified = any(key in evidence for key in ("work_category", "delivery_scope", "domain_stage"))
        if classified:
            if evidence.get("work_category") != "charts":
                errors.append("work_category must be charts")
            if not isinstance(evidence.get("delivery_scope"), str) or evidence["delivery_scope"] not in {"LOCAL_PACKAGE", "NON_PRODUCTION", "MERGE", "RELEASE"}:
                errors.append("invalid delivery_scope")
            conclusion = evidence.get("conclusion", {})
            if not isinstance(conclusion, dict) or evidence.get("domain_stage") != conclusion.get("state"):
                errors.append("domain_stage must match legacy conclusion.state")
        errors.extend(
            validate_handoff_ready(evidence, package_dir, assets)
        )
    global_id_categories: dict[str, set[str]] = {}
    for category, category_ids in ids.items():
        if category.startswith("dataset ") and category.endswith(" fields"):
            continue
        for item_id in category_ids:
            global_id_categories.setdefault(item_id, set()).add(category)
    errors.extend(
        f"duplicate global id {item_id}: "
        f"{', '.join(sorted(categories))}"
        for item_id, categories in global_id_categories.items()
        if len(categories) > 1
    )
    reference_targets = build_reference_targets(documents)
    for name, document in documents:
        errors.extend(
            validate_typed_references(name, document, reference_targets)
        )
    for name in VALIDATED_FILES:
        path = package_dir / name
        if not path.is_file():
            continue
        markers = set(PLACEHOLDER_PATTERN.findall(path.read_text(encoding="utf-8")))
        errors.extend(
            f"unresolved placeholder in {name}: {marker}"
            for marker in sorted(markers)
        )
    manifest_path = package_dir / "manifest.json"
    if manifest_path.is_file():
        try:
            expected_manifest = load_structured(manifest_path)
        except json.JSONDecodeError as error:
            errors.append(
                f"invalid structured file: manifest.json: {error.msg}"
            )
        else:
            if not isinstance(expected_manifest, dict):
                errors.append(
                    "invalid structured file: manifest.json: expected JSON object"
                )
            else:
                actual_manifest = compute_manifest(package_dir)
                expected_paths = set(expected_manifest)
                actual_paths = set(actual_manifest)
                errors.extend(
                    f"manifest missing path: {path}"
                    for path in sorted(actual_paths - expected_paths)
                )
                errors.extend(
                    f"manifest unexpected path: {path}"
                    for path in sorted(expected_paths - actual_paths)
                )
                errors.extend(
                    f"manifest hash mismatch: {path}"
                    for path in sorted(actual_paths & expected_paths)
                    if actual_manifest[path] != expected_manifest[path]
                )
    return sorted(errors)


def _write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def _refresh_manifest(
    package_dir: Path, update_metric_hash: bool = True
) -> None:
    evidence_path = package_dir / "evidence.yaml"
    metric_path = package_dir / "metric-contract.yaml"
    if update_metric_hash and evidence_path.is_file() and metric_path.is_file():
        evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
        conclusion = evidence.get("conclusion")
        if isinstance(conclusion, dict):
            conclusion["metric_contract_hash"] = hashlib.sha256(
                metric_path.read_bytes()
            ).hexdigest()
            _write_json(evidence_path, evidence)
    manifest = {}
    for path in sorted(package_dir.rglob("*")):
        if path.is_file() and path.name != "manifest.json":
            relative_path = path.relative_to(package_dir).as_posix()
            manifest[relative_path] = hashlib.sha256(path.read_bytes()).hexdigest()
    _write_json(package_dir / "manifest.json", manifest)


def _write_valid_package(package_dir: Path) -> None:
    requirement_id = "REQ-1"
    code_hash = "a" * 64
    evidence_hash = "b" * 64
    output_hash = hashlib.sha256(b"PASS\n").hexdigest()
    documents = {
        "metric-contract.yaml": {
            "schema_version": 1,
            "requirement_id": requirement_id,
            "title": "Orders dashboard",
            "mode": "NEW",
            "business_question": "How many orders were delivered?",
            "scope": ["Delivered orders"],
            "non_goals": [],
            "metrics": [
                {
                    "id": "metric.orders",
                    "name": "Delivered orders",
                    "kind": "ATOMIC",
                    "grain": [],
                    "dimensions": [],
                    "formula": "SUM(order_count)",
                    "numerator": None,
                    "denominator": None,
                    "aggregation": "SUM",
                    "dedup_keys": ["order_id"],
                    "time": {
                        "event_field": "delivered_at",
                        "timezone": "UTC",
                        "window": "DAY",
                        "snapshot": "T+1",
                    },
                    "null_semantics": "Treat as zero",
                    "zero_semantics": "Display zero",
                    "unit": "orders",
                    "producer_asset_id": "asset.orders",
                    "acceptance_ids": ["acceptance.orders"],
                }
            ],
        },
        "asset-inventory.yaml": {
            "schema_version": 1,
            "requirement_id": requirement_id,
            "assets": [
                {
                    "id": "asset.source",
                    "name": "Orders source",
                    "kind": "HIVE_TABLE",
                    "platform": "Hive",
                    "platform_identifier": "source.orders",
                    "environment": "PRODUCTION",
                    "layer": "DWD",
                    "physical_name": "source.orders",
                    "owner": "data-owner",
                    "repo_path": None,
                    "content_sha256": None,
                    "partition_fields": ["dt"],
                    "access": {
                        "read": "GRANTED",
                        "write": "READ_ONLY",
                        "sensitive_data": "NONE",
                    },
                    "freshness": {
                        "expectation": "T+1",
                        "observed_at": "2026-11-13T00:00:00Z",
                    },
                    "evidence_ids": ["evidence.source"],
                    "status": "VERIFIED",
                },
                {
                    "id": "asset.orders",
                    "name": "Orders aggregate",
                    "kind": "HIVE_TABLE",
                    "platform": "Hive",
                    "platform_identifier": None,
                    "environment": "LOCAL_PACKAGE",
                    "layer": "DWS",
                    "physical_name": "analytics.orders",
                    "owner": "data-owner",
                    "repo_path": "database/orders.sql",
                    "content_sha256": code_hash,
                    "partition_fields": ["dt"],
                    "access": {
                        "read": "PENDING_OPERATOR_EXECUTION",
                        "write": "PENDING_OPERATOR_EXECUTION",
                        "sensitive_data": "NONE",
                    },
                    "freshness": {
                        "expectation": "T+1",
                        "observed_at": None,
                    },
                    "evidence_ids": ["validation.package"],
                    "status": "LOCAL_VERIFIED",
                },
            ],
        },
        "lineage.yaml": {
            "schema_version": 1,
            "requirement_id": requirement_id,
            "edges": [
                {
                    "id": "lineage.orders",
                    "from_asset_id": "asset.source",
                    "to_asset_id": "asset.orders",
                    "field_mapping_ids": ["mapping.order_count"],
                    "metric_ids": ["metric.orders"],
                    "task_id": "task.orders",
                    "relation": "TRANSFORMS",
                    "cardinality": "MANY_TO_ONE",
                    "join_keys": ["team_id"],
                    "row_count_invariant": "One row per team and date",
                    "transformation": "Aggregate delivered orders",
                    "evidence_ids": ["validation.package"],
                }
            ],
        },
        "field-mapping.yaml": {
            "schema_version": 1,
            "requirement_id": requirement_id,
            "fields": [
                {
                    "id": "mapping.order_count",
                    "source_asset_id": "asset.source",
                    "source_field": "order_id",
                    "source_type": "STRING",
                    "target_asset_id": "asset.orders",
                    "target_field": "order_count",
                    "target_type": "BIGINT",
                    "dataset_field_id": "order_count",
                    "metric_ids": ["metric.orders"],
                    "ordinal": 1,
                    "partition": False,
                    "transformation": "COUNT(DISTINCT order_id)",
                    "null_semantics": "Ignore null IDs",
                    "compatibility": "NEW_FIELD",
                    "evidence_ids": ["validation.package"],
                }
            ],
        },
        "dorado-task-spec.yaml": {
            "schema_version": 1,
            "requirement_id": requirement_id,
            "tasks": [
                {
                    "id": "task.orders",
                    "name": "Build orders aggregate",
                    "task_type": "HIVE_SQL",
                    "action": "CREATE",
                    "platform_identifier": None,
                    "project_identifier": "example-project",
                    "project_key": "example-project-key",
                    "directory": "dashboard/orders",
                    "owner": "data-owner",
                    "environment": "PRODUCTION",
                    "repo_path": "dorado/orders.sql",
                    "ddl_path": "database/orders.sql",
                    "ddl_asset_id": "asset.orders",
                    "writer_asset_id": "asset.orders",
                    "target_asset_id": "asset.orders",
                    "target_table": "analytics.orders",
                    "target_layer": "DWS",
                    "field_mapping_ids": ["mapping.order_count"],
                    "schedule": {
                        "frequency": "DAILY",
                        "cron": "0 1 * * *",
                        "data_date": "${date}",
                        "timezone": "UTC",
                        "start_boundary": "2026-11-13",
                        "freeze_semantics": "T+1",
                    },
                    "dependencies": [],
                    "output_asset_ids": ["asset.orders"],
                    "partition": {
                        "field": "dt",
                        "expression": "${date}",
                        "idempotent": True,
                    },
                    "resources": {
                        "queue": "root.analytics",
                        "driver": "2 cores",
                        "executors": 5,
                        "executor_memory": "8 GiB",
                    },
                    "retry": {
                        "max_attempts": 2,
                        "timeout": "2h",
                    },
                    "backfill": {
                        "supported": True,
                        "semantics": "Partition overwrite",
                    },
                    "recovery": {
                        "strategy": "Rerun failed partition",
                        "idempotency": "Partition overwrite",
                    },
                    "status": "PENDING_OPERATOR_EXECUTION",
                }
            ],
        },
        "aeolus-spec.yaml": {
            "schema_version": 1,
            "requirement_id": requirement_id,
            "datasets": [
                {
                    "id": "dataset.orders",
                    "name": "Orders dataset",
                    "action": "CREATE",
                    "platform_identifier": None,
                    "source_asset_id": "asset.orders",
                    "source_table": "analytics.orders",
                    "connection_mode": "EXTRACT",
                    "extract_sql_asset_id": "asset.orders",
                    "extract_sql_path": "dorado/orders.sql",
                    "partition_filter": "dt = '${date}'",
                    "sync": {
                        "frequency": "DAILY",
                        "timezone": "UTC",
                        "freshness_expectation": "T+1",
                    },
                    "permissions": {
                        "scope": "PROJECT",
                        "owner": "data-owner",
                    },
                    "fields": [
                        {
                            "id": "order_count",
                            "name": "Order count",
                            "platform_identifier": None,
                            "field_mapping_id": "mapping.order_count",
                            "source_field": "order_count",
                            "data_type": "BIGINT",
                            "role": "MEASURE",
                            "aggregation": "SUM",
                            "calculation": None,
                            "format": "0",
                            "null_semantics": "Display zero",
                            "quality_field": False,
                            "metric_ids": ["metric.orders"],
                        }
                    ],
                }
            ],
            "charts": [
                {
                    "id": "chart.orders",
                    "name": "Delivered orders",
                    "platform_identifier": None,
                    "dataset_id": "dataset.orders",
                    "business_question": "How many orders were delivered?",
                    "audience": "Operations",
                    "grain_field_ids": [],
                    "dimension_field_ids": [],
                    "measures": [
                        {
                            "id": "measure.orders",
                            "field_id": "order_count",
                            "metric_id": "metric.orders",
                            "aggregation": "SUM",
                        }
                    ],
                    "filters": [],
                    "sort_field_ids": [],
                    "chart_type": "NUMBER",
                    "unit": "orders",
                    "precision": 0,
                    "empty_state": "Display zero",
                    "drill_field_ids": [],
                    "acceptance_ids": ["acceptance.orders"],
                }
            ],
            "dashboards": [
                {
                    "id": "dashboard.orders",
                    "name": "Orders dashboard",
                    "platform_identifier": None,
                    "chart_ids": ["chart.orders"],
                    "sections": [
                        {
                            "id": "section.orders",
                            "title": "Delivery",
                            "chart_ids": ["chart.orders"],
                        }
                    ],
                    "filters": [],
                    "interactions": [],
                    "freshness_field_id": "order_count",
                    "quality_field_ids": [],
                    "exception_state": "Show freshness warning",
                    "permissions": {
                        "scope": "PROJECT",
                        "owner": "data-owner",
                    },
                    "acceptance_ids": ["acceptance.orders"],
                }
            ],
        },
        "acceptance.yaml": {
            "schema_version": 1,
            "requirement_id": requirement_id,
            "cases": [
                {
                    "id": "acceptance.orders",
                    "title": "Delivered order count",
                    "category": "METRIC",
                    "kind": "POSITIVE",
                    "priority": "P0",
                    "metric_ids": ["metric.orders"],
                    "target_asset_ids": ["asset.orders"],
                    "field_ids": ["order_count"],
                    "fixture_path": "tests/orders.json",
                    "precondition": "Local fixture is available",
                    "input": "Known delivered orders",
                    "assertion": "Count distinct order IDs",
                    "expected": "Matches fixture expectation",
                    "execution_mode": "LOCAL",
                    "owner": "data-owner",
                    "status": "PASS",
                    "evidence_ids": ["validation.package"],
                }
            ],
        },
        "evidence.yaml": {
            "schema_version": 1,
            "requirement_id": requirement_id,
            "platform_evidence": [
                {
                    "id": "evidence.source",
                    "platform": "Coral",
                    "kind": "SCHEMA_SNAPSHOT",
                    "subject_asset_ids": ["asset.source"],
                    "source_locator": "coral://source.orders",
                    "captured_at": "2026-11-13T00:00:00Z",
                    "content_sha256": evidence_hash,
                    "expires_at": None,
                    "status": "CURRENT",
                }
            ],
            "local_validation": [
                {
                    "id": "validation.package",
                    "kind": "PACKAGE_VALIDATION",
                    "command": "python3 validate_package.py package",
                    "executed_at": "2026-11-13T00:00:00Z",
                    "acceptance_ids": ["acceptance.orders"],
                    "code_asset_ids": ["asset.orders"],
                    "output_path": "tests/output.txt",
                    "output_sha256": output_hash,
                    "status": "PASS",
                },
                {
                    "id": "validation.sql",
                    "kind": "SQL_CONTRACT_VALIDATION",
                    "command": "python3 validate_sql_contract.py package",
                    "executed_at": "2026-11-13T00:00:00Z",
                    "acceptance_ids": ["acceptance.orders"],
                    "code_asset_ids": ["asset.orders"],
                    "output_path": "tests/sql-output.txt",
                    "output_sha256": output_hash,
                    "status": "PASS",
                },
                {
                    "id": "validation.bi",
                    "kind": "BI_CONTRACT_VALIDATION",
                    "command": "python3 validate_bi_contract.py package",
                    "executed_at": "2026-11-13T00:00:00Z",
                    "acceptance_ids": ["acceptance.orders"],
                    "code_asset_ids": ["asset.orders"],
                    "output_path": "tests/bi-output.txt",
                    "output_sha256": output_hash,
                    "status": "PASS",
                },
                {
                    "id": "validation.repository",
                    "kind": "REPOSITORY_TEST",
                    "command": "python3 -m unittest tests.test_orders",
                    "executed_at": "2026-11-13T00:00:00Z",
                    "acceptance_ids": ["acceptance.orders"],
                    "code_asset_ids": ["asset.orders"],
                    "output_path": "tests/repository-output.txt",
                    "output_sha256": output_hash,
                    "status": "PASS",
                },
            ],
            "conclusion": {
                "state": "HANDOFF_READY",
                "status": "PASS",
                "metric_contract_hash": "",
                "source_snapshot_evidence_id": "evidence.source",
                "code_asset_ids": ["asset.orders"],
                "platform_evidence_ids": ["evidence.source"],
                "local_validation_ids": [
                    "validation.package",
                    "validation.sql",
                    "validation.bi",
                    "validation.repository",
                ],
                "invalidated_evidence_ids": [],
                "owner": "data-owner",
                "next_action": "Operator executes the documented delivery steps",
            },
        },
    }
    for name, document in documents.items():
        _write_json(package_dir / name, document)
    output_dir = package_dir / "tests"
    output_dir.mkdir()
    for name in (
        "output.txt",
        "sql-output.txt",
        "bi-output.txt",
        "repository-output.txt",
    ):
        (output_dir / name).write_text("PASS\n", encoding="utf-8")
    metric_contract_path = package_dir / "metric-contract.yaml"
    documents["evidence.yaml"]["conclusion"]["metric_contract_hash"] = (
        hashlib.sha256(metric_contract_path.read_bytes()).hexdigest()
    )
    _write_json(package_dir / "evidence.yaml", documents["evidence.yaml"])
    (package_dir / "handoff.md").write_text(
        "# Orders dashboard delivery handoff\n\n"
        "## 结论\nLocal package is ready for operator execution.\n\n"
        "## 指标与范围\nDelivered order count at daily grain.\n\n"
        "## 资产变更\nCreate the documented aggregate and BI assets.\n\n"
        "## 人工执行顺序\nExecute DDL, task, dataset, chart, then dashboard.\n\n"
        "## 验证步骤\nRun acceptance cases and compare expected values.\n\n"
        "## 回滚步骤\nDisable new assets and restore prior references.\n\n"
        "## 待执行与阻塞项\nAll remote actions remain pending operator execution.\n\n"
        "## 证据索引\nSee evidence.yaml and manifest.json.\n",
        encoding="utf-8",
    )
    _refresh_manifest(package_dir)


def _write_valid_migration(package_dir: Path) -> None:
    aeolus_path = package_dir / "aeolus-spec.yaml"
    aeolus = json.loads(aeolus_path.read_text(encoding="utf-8"))
    new_dataset = json.loads(json.dumps(aeolus["datasets"][0]))
    new_dataset["id"] = "dataset.orders_v2"
    new_dataset["name"] = "Orders dataset v2"
    aeolus["datasets"].append(new_dataset)
    aeolus["charts"][0]["dataset_id"] = "dataset.orders_v2"
    _write_json(aeolus_path, aeolus)

    metric_path = package_dir / "metric-contract.yaml"
    metric_contract = json.loads(metric_path.read_text(encoding="utf-8"))
    metric_contract["mode"] = "MIGRATION"
    _write_json(metric_path, metric_contract)

    _write_json(
        package_dir / "migration.yaml",
        {
            "schema_version": 1,
            "requirement_id": "REQ-1",
            "datasets": [
                {
                    "id": "migration.orders",
                    "old_dataset_id": "dataset.orders",
                    "new_dataset_id": "dataset.orders_v2",
                    "strategy": "PRESERVE_FIELD_IDS",
                    "field_mapping_ids": ["mapping.order_count"],
                    "preserved_field_ids": ["order_count"],
                    "dual_run_acceptance_ids": ["acceptance.orders"],
                    "difference_evidence_ids": ["validation.package"],
                    "owner": "data-owner",
                    "status": "LOCAL_VERIFIED",
                }
            ],
            "shared_references": [
                {
                    "id": "shared.chart.orders",
                    "consumer_asset_id": "chart.orders",
                    "old_field_id": "order_count",
                    "new_field_id": "order_count",
                    "strategy": "REBIND",
                    "validation_acceptance_ids": ["acceptance.orders"],
                    "owner": "data-owner",
                    "status": "LOCAL_VERIFIED",
                }
            ],
            "cutover": {
                "freeze_at": "2026-11-14T00:00:00Z",
                "entry_acceptance_ids": ["acceptance.orders"],
                "steps": [
                    {
                        "id": "cutover.orders",
                        "sequence": 1,
                        "action": "Rebind chart to the new dataset",
                        "target_asset_ids": ["asset.orders"],
                        "owner": "data-owner",
                        "status": "PENDING_OPERATOR_EXECUTION",
                    }
                ],
                "observation_window": "24h",
                "exit_acceptance_ids": ["acceptance.orders"],
                "owner": "data-owner",
                "status": "PENDING_OPERATOR_EXECUTION",
            },
            "rollback": {
                "trigger_acceptance_ids": ["acceptance.orders"],
                "steps": [
                    {
                        "id": "rollback.orders",
                        "sequence": 1,
                        "action": "Restore the old dataset binding",
                        "target_asset_ids": ["asset.orders"],
                        "owner": "data-owner",
                        "status": "PENDING_OPERATOR_EXECUTION",
                    }
                ],
                "recovery_acceptance_ids": ["acceptance.orders"],
                "owner": "data-owner",
                "status": "PENDING_OPERATOR_EXECUTION",
            },
        },
    )
    _refresh_manifest(package_dir)


@contextmanager
def _sample_package():
    """Build an isolated valid package for each mutation in the self-test."""
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        _write_valid_package(root)
        yield root


def run_self_tests() -> None:
    with _sample_package() as package_dir:
        (package_dir / "aeolus-spec.yaml").unlink()
        _refresh_manifest(package_dir)

        errors = validate_package(package_dir)
        assert "missing required file: aeolus-spec.yaml" in errors

    with _sample_package() as package_dir:
        (package_dir / "metric-contract.yaml").unlink()
        _refresh_manifest(package_dir)
        assert (
            "missing required file: metric-contract.yaml"
            in validate_package(package_dir)
        )

    with _sample_package() as package_dir:
        assert validate_package(package_dir) == []
        result = subprocess.run(
            [sys.executable, __file__, str(package_dir)],
            capture_output=True,
            check=False,
            text=True,
        )
        assert result.returncode == 0, result
        assert result.stdout == "PASS\n", result
        assert result.stderr == "", result
        path = package_dir / "evidence.yaml"
        document = json.loads(path.read_text(encoding="utf-8"))
        document["conclusion"]["invalidated_evidence_ids"] = [
            item["id"] for item in document["local_validation"]
        ]
        _write_json(path, document)
        _refresh_manifest(package_dir, update_metric_hash=False)
        assert any(
            "missing required PASS local_validation kinds" in error
            for error in validate_package(package_dir)
        )

    with _sample_package() as package_dir:
        path = package_dir / "evidence.yaml"
        document = json.loads(path.read_text(encoding="utf-8"))
        document["local_validation"][0]["output_path"] = "missing-output.txt"
        _write_json(path, document)
        _refresh_manifest(package_dir, update_metric_hash=False)
        assert any(
            "local_validation validation.package output_path does not exist"
            in error
            for error in validate_package(package_dir)
        )

    with _sample_package() as package_dir:
        path = package_dir / "evidence.yaml"
        document = json.loads(path.read_text(encoding="utf-8"))
        document["local_validation"] = [
            document["local_validation"][0]
        ]
        document["conclusion"]["local_validation_ids"] = [
            document["local_validation"][0]["id"]
        ]
        _write_json(path, document)
        _refresh_manifest(package_dir, update_metric_hash=False)
        assert validate_package(package_dir) == [
            "HANDOFF_READY missing required PASS local_validation kinds: "
            "BI_CONTRACT_VALIDATION, REPOSITORY_TEST, SQL_CONTRACT_VALIDATION"
        ]

    for name in REQUIRED_FILES:
        if not name.endswith(".yaml"):
            continue
        with _sample_package() as package_dir:
            path = package_dir / name
            document = json.loads(path.read_text(encoding="utf-8"))
            document["schema_version"] = 2
            _write_json(path, document)
            _refresh_manifest(package_dir)
            assert validate_package(package_dir) == [
                f"invalid schema_version in {name}: expected 1"
            ]

    expected_shapes = {
        "metric-contract.yaml": {
            "title": str,
            "mode": str,
            "business_question": str,
            "scope": list,
            "non_goals": list,
            "metrics": list,
        },
        "asset-inventory.yaml": {"assets": list},
        "lineage.yaml": {"edges": list},
        "field-mapping.yaml": {"fields": list},
        "dorado-task-spec.yaml": {"tasks": list},
        "aeolus-spec.yaml": {
            "datasets": list,
            "charts": list,
            "dashboards": list,
        },
        "acceptance.yaml": {"cases": list},
        "evidence.yaml": {
            "platform_evidence": list,
            "local_validation": list,
            "conclusion": dict,
        },
    }
    invalid_values = {str: [], list: {}, dict: []}
    for name, shape in expected_shapes.items():
        for key, expected_type in shape.items():
            with _sample_package() as package_dir:
                path = package_dir / name
                document = json.loads(path.read_text(encoding="utf-8"))
                del document[key]
                _write_json(path, document)
                _refresh_manifest(package_dir)
                errors = validate_package(package_dir)
                assert f"missing top-level key in {name}: {key}" in errors

            with _sample_package() as package_dir:
                path = package_dir / name
                document = json.loads(path.read_text(encoding="utf-8"))
                document[key] = invalid_values[expected_type]
                _write_json(path, document)
                _refresh_manifest(package_dir)
                errors = validate_package(package_dir)
                assert (
                    f"invalid top-level type in {name}: {key}: "
                    f"expected {expected_type.__name__}"
                    in errors
                )

    with _sample_package() as package_dir:
        path = package_dir / "metric-contract.yaml"
        document = json.loads(path.read_text(encoding="utf-8"))
        document["mode"] = "LEGACY"
        _write_json(path, document)
        _refresh_manifest(package_dir)
        assert validate_package(package_dir) == [
            "invalid metric mode: expected NEW or MIGRATION, got LEGACY"
        ]

    for section in HANDOFF_SECTIONS:
        with _sample_package() as package_dir:
            path = package_dir / "handoff.md"
            content = path.read_text(encoding="utf-8")
            path.write_text(
                content.replace(f"{section}\n", "", 1),
                encoding="utf-8",
            )
            _refresh_manifest(package_dir)
            assert validate_package(package_dir) == [
                f"missing handoff section: {section}"
            ]

    with _sample_package() as package_dir:
        path = package_dir / "handoff.md"
        content = path.read_text(encoding="utf-8")
        content = content.replace("## 结论\n", "## TEMP\n", 1)
        content = content.replace("## 指标与范围\n", "## 结论\n", 1)
        content = content.replace("## TEMP\n", "## 指标与范围\n", 1)
        path.write_text(content, encoding="utf-8")
        _refresh_manifest(package_dir)
        assert validate_package(package_dir) == [
            "handoff sections out of order"
        ]

    with _sample_package() as package_dir:
        path = package_dir / "handoff.md"
        content = path.read_text(encoding="utf-8")
        content = re.sub(
            r"(## 结论\n).*?(\n## 指标与范围)",
            r"\1\n\2",
            content,
            count=1,
            flags=re.DOTALL,
        )
        path.write_text(content, encoding="utf-8")
        _refresh_manifest(package_dir)
        assert validate_package(package_dir) == [
            "empty handoff section: ## 结论"
        ]

    with _sample_package() as package_dir:
        path = package_dir / "handoff.md"
        path.write_text(
            path.read_text(encoding="utf-8")
            + "\n## 结论\nConflicting conclusion.\n",
            encoding="utf-8",
        )
        _refresh_manifest(package_dir)
        assert validate_package(package_dir) == [
            "duplicate handoff section: ## 结论"
        ]

    with _sample_package() as package_dir:
        path = package_dir / "evidence.yaml"
        document = json.loads(path.read_text(encoding="utf-8"))
        document["local_validation"] = []
        document["conclusion"]["local_validation_ids"] = []
        _write_json(path, document)
        _refresh_manifest(package_dir)
        assert (
            "HANDOFF_READY requires at least one PASS local_validation"
            in validate_package(package_dir)
        )

    with _sample_package() as package_dir:
        path = package_dir / "evidence.yaml"
        document = json.loads(path.read_text(encoding="utf-8"))
        document["local_validation"][0]["status"] = "FAIL"
        _write_json(path, document)
        _refresh_manifest(package_dir)
        assert validate_package(package_dir) == [
            "HANDOFF_READY missing required PASS local_validation kinds: "
            "PACKAGE_VALIDATION"
        ]

    for metric_hash, expected_error in (
        ("", "HANDOFF_READY requires a valid metric_contract_hash"),
        (
            "0" * 64,
            "HANDOFF_READY metric_contract_hash does not match "
            "metric-contract.yaml",
        ),
    ):
        with _sample_package() as package_dir:
            path = package_dir / "evidence.yaml"
            document = json.loads(path.read_text(encoding="utf-8"))
            document["conclusion"]["metric_contract_hash"] = metric_hash
            _write_json(path, document)
            _refresh_manifest(package_dir, update_metric_hash=False)
            assert validate_package(package_dir) == [expected_error]

    with _sample_package() as package_dir:
        path = package_dir / "evidence.yaml"
        document = json.loads(path.read_text(encoding="utf-8"))
        document["conclusion"]["code_asset_ids"] = []
        _write_json(path, document)
        _refresh_manifest(package_dir)
        assert validate_package(package_dir) == [
            "HANDOFF_READY requires at least one code_asset_id"
        ]

    with _sample_package() as package_dir:
        path = package_dir / "asset-inventory.yaml"
        document = json.loads(path.read_text(encoding="utf-8"))
        document["assets"][1]["content_sha256"] = ""
        _write_json(path, document)
        _refresh_manifest(package_dir)
        assert validate_package(package_dir) == [
            "HANDOFF_READY code asset asset.orders requires a valid "
            "content_sha256"
        ]

    for next_action in ("", ["run", "verify"]):
        with _sample_package() as package_dir:
            path = package_dir / "evidence.yaml"
            document = json.loads(path.read_text(encoding="utf-8"))
            document["conclusion"]["next_action"] = next_action
            _write_json(path, document)
            _refresh_manifest(package_dir)
            assert validate_package(package_dir) == [
                "HANDOFF_READY requires exactly one non-empty next_action"
            ]

    with _sample_package() as package_dir:
        path = package_dir / "evidence.yaml"
        document = json.loads(path.read_text(encoding="utf-8"))
        document["conclusion"]["local_validation_ids"] = []
        _write_json(path, document)
        _refresh_manifest(package_dir)
        assert validate_package(package_dir) == [
            "HANDOFF_READY requires at least one cited PASS local_validation"
        ]

    with _sample_package() as package_dir:
        path = package_dir / "evidence.yaml"
        document = json.loads(path.read_text(encoding="utf-8"))
        document["conclusion"]["status"] = "FAIL"
        _write_json(path, document)
        _refresh_manifest(package_dir)
        assert validate_package(package_dir) == [
            "HANDOFF_READY requires conclusion status PASS"
        ]

    with _sample_package() as package_dir:
        path = package_dir / "evidence.yaml"
        document = json.loads(path.read_text(encoding="utf-8"))
        document["local_validation"][0]["output_sha256"] = ""
        _write_json(path, document)
        _refresh_manifest(package_dir)
        assert validate_package(package_dir) == [
            "HANDOFF_READY local_validation validation.package requires a "
            "valid output_sha256"
        ]

    with _sample_package() as package_dir:
        path = package_dir / "aeolus-spec.yaml"
        document = json.loads(path.read_text(encoding="utf-8"))
        reused_field_dataset = json.loads(
            json.dumps(document["datasets"][0])
        )
        reused_field_dataset["id"] = "dataset.orders_copy"
        reused_field_dataset["name"] = "Orders dataset copy"
        document["datasets"].append(reused_field_dataset)
        _write_json(path, document)
        _refresh_manifest(package_dir)
        assert validate_package(package_dir) == []

    with _sample_package() as package_dir:
        path = package_dir / "aeolus-spec.yaml"
        document = json.loads(path.read_text(encoding="utf-8"))
        document["datasets"][0]["fields"].append(
            json.loads(json.dumps(document["datasets"][0]["fields"][0]))
        )
        _write_json(path, document)
        _refresh_manifest(package_dir)
        assert (
            "duplicate id in dataset dataset.orders fields: order_count"
            in validate_package(package_dir)
        )

    with _sample_package() as package_dir:
        path = package_dir / "metric-contract.yaml"
        document = json.loads(path.read_text(encoding="utf-8"))
        document["metrics"].append({"id": "asset.orders"})
        _write_json(path, document)
        _refresh_manifest(package_dir)
        assert validate_package(package_dir) == [
            "duplicate global id asset.orders: assets, metrics"
        ]

    wrong_type_references = (
        (
            "metric-contract.yaml",
            ("metrics", 0, "producer_asset_id"),
            "metric.orders",
            "producer_asset_id=metric.orders",
        ),
        (
            "metric-contract.yaml",
            ("metrics", 0, "acceptance_ids"),
            ["asset.orders"],
            "acceptance_ids=asset.orders",
        ),
        (
            "field-mapping.yaml",
            ("fields", 0, "metric_ids"),
            ["asset.orders"],
            "metric_ids=asset.orders",
        ),
        (
            "aeolus-spec.yaml",
            ("datasets", 0, "fields", 0, "field_mapping_id"),
            "metric.orders",
            "field_mapping_id=metric.orders",
        ),
        (
            "lineage.yaml",
            ("edges", 0, "field_mapping_ids"),
            ["metric.orders"],
            "field_mapping_ids=metric.orders",
        ),
        (
            "aeolus-spec.yaml",
            ("charts", 0, "dataset_id"),
            "asset.orders",
            "dataset_id=asset.orders",
        ),
        (
            "aeolus-spec.yaml",
            ("dashboards", 0, "chart_ids"),
            ["asset.orders"],
            "chart_ids=asset.orders",
        ),
        (
            "acceptance.yaml",
            ("cases", 0, "dashboard_ids"),
            ["asset.orders"],
            "dashboard_ids=asset.orders",
        ),
        (
            "lineage.yaml",
            ("edges", 0, "task_id"),
            "asset.orders",
            "task_id=asset.orders",
        ),
        (
            "asset-inventory.yaml",
            ("assets", 0, "evidence_ids"),
            ["asset.orders"],
            "evidence_ids=asset.orders",
        ),
        (
            "evidence.yaml",
            ("conclusion", "local_validation_ids"),
            ["asset.orders"],
            "local_validation_ids=asset.orders",
        ),
        (
            "evidence.yaml",
            ("conclusion", "code_asset_ids"),
            ["metric.orders"],
            "code_asset_ids=metric.orders",
        ),
    )
    for name, key_path, wrong_value, expected_reference in (
        wrong_type_references
    ):
        with _sample_package() as package_dir:
            path = package_dir / name
            document = json.loads(path.read_text(encoding="utf-8"))
            target = document
            for key in key_path[:-1]:
                target = target[key]
            target[key_path[-1]] = wrong_value
            _write_json(path, document)
            _refresh_manifest(package_dir)
            assert (
                f"dangling reference: {expected_reference}"
                in validate_package(package_dir)
            )

    with _sample_package() as package_dir:
        _write_valid_migration(package_dir)
        assert validate_package(package_dir) == []

        path = package_dir / "metric-contract.yaml"
        document = json.loads(path.read_text(encoding="utf-8"))
        document["mode"] = "NEW"
        _write_json(path, document)
        _refresh_manifest(package_dir)
        assert validate_package(package_dir) == [
            "migration.yaml requires metric mode MIGRATION"
        ]

    with _sample_package() as package_dir:
        path = package_dir / "metric-contract.yaml"
        document = json.loads(path.read_text(encoding="utf-8"))
        document["mode"] = "MIGRATION"
        _write_json(path, document)
        _refresh_manifest(package_dir)
        assert validate_package(package_dir) == [
            "metric mode MIGRATION requires migration.yaml"
        ]

    with _sample_package() as package_dir:
        path = package_dir / "aeolus-spec.yaml"
        document = json.loads(path.read_text(encoding="utf-8"))
        document["charts"][0]["measures"][0]["field_id"] = "field.missing"
        document["dashboards"][0]["freshness_field_id"] = "field.missing"
        _write_json(path, document)
        _refresh_manifest(package_dir)
        assert validate_package(package_dir) == []

    with _sample_package() as package_dir:
        _write_valid_migration(package_dir)
        path = package_dir / "migration.yaml"
        document = json.loads(path.read_text(encoding="utf-8"))
        document["datasets"][0]["old_dataset_id"] = "dataset.missing"
        document["datasets"][0]["field_mapping_ids"] = ["mapping.missing"]
        document["datasets"][0]["preserved_field_ids"] = ["field.missing"]
        document["shared_references"][0][
            "consumer_asset_id"
        ] = "chart.missing"
        document["shared_references"][0]["old_field_id"] = "field.old"
        document["shared_references"][0]["new_field_id"] = "field.new"
        _write_json(path, document)
        _refresh_manifest(package_dir)
        assert validate_package(package_dir) == []

    with _sample_package() as package_dir:
        _write_valid_migration(package_dir)
        path = package_dir / "migration.yaml"
        document = json.loads(path.read_text(encoding="utf-8"))
        document["schema_version"] = 2
        _write_json(path, document)
        _refresh_manifest(package_dir)
        assert validate_package(package_dir) == [
            "invalid schema_version in migration.yaml: expected 1"
        ]

    for key, expected_type in TOP_LEVEL_SCHEMAS["migration.yaml"].items():
        with _sample_package() as package_dir:
            _write_valid_migration(package_dir)
            path = package_dir / "migration.yaml"
            document = json.loads(path.read_text(encoding="utf-8"))
            del document[key]
            _write_json(path, document)
            _refresh_manifest(package_dir)
            assert (
                f"missing top-level key in migration.yaml: {key}"
                in validate_package(package_dir)
            )

        with _sample_package() as package_dir:
            _write_valid_migration(package_dir)
            path = package_dir / "migration.yaml"
            document = json.loads(path.read_text(encoding="utf-8"))
            document[key] = invalid_values[expected_type]
            _write_json(path, document)
            _refresh_manifest(package_dir)
            assert (
                f"invalid top-level type in migration.yaml: {key}: "
                f"expected {expected_type.__name__}"
                in validate_package(package_dir)
            )

    migration_reference_cases = (
        (
            ("datasets", 0, "dual_run_acceptance_ids"),
            ["asset.orders"],
            "dual_run_acceptance_ids=asset.orders",
        ),
        (
            ("datasets", 0, "difference_evidence_ids"),
            ["asset.orders"],
            "difference_evidence_ids=asset.orders",
        ),
        (
            ("cutover", "steps", 0, "target_asset_ids"),
            ["metric.orders"],
            "target_asset_ids=metric.orders",
        ),
    )
    for key_path, wrong_value, expected_reference in (
        migration_reference_cases
    ):
        with _sample_package() as package_dir:
            _write_valid_migration(package_dir)
            path = package_dir / "migration.yaml"
            document = json.loads(path.read_text(encoding="utf-8"))
            target = document
            for key in key_path[:-1]:
                target = target[key]
            target[key_path[-1]] = wrong_value
            _write_json(path, document)
            _refresh_manifest(package_dir)
            assert (
                f"dangling reference: {expected_reference}"
                in validate_package(package_dir)
            )

    with tempfile.TemporaryDirectory() as temp_dir:
        package_dir = Path(temp_dir)
        expected_errors = validate_package(package_dir)
        result = subprocess.run(
            [sys.executable, __file__, str(package_dir)],
            capture_output=True,
            check=False,
            text=True,
        )
        assert result.returncode == 1, result
        assert result.stdout == "\n".join(expected_errors) + "\n", result
        assert result.stderr == "", result

    result = subprocess.run(
        [sys.executable, __file__],
        capture_output=True,
        check=False,
        text=True,
    )
    assert result.returncode == 2, result
    assert result.stdout == "", result
    assert "usage:" in result.stderr, result
    assert "required: package_dir" in result.stderr, result

    with _sample_package() as package_dir:
        _write_valid_migration(package_dir)
        _write_json(
            package_dir / "migration.yaml",
            {
                "schema_version": 1,
                "requirement_id": "REQ-2",
                "datasets": [],
                "shared_references": [],
                "cutover": {},
                "rollback": {},
                "steps": [
                    {
                        "id": "migration.orders",
                        "depends_on_id": "migration.orders",
                        "asset_id": "asset.missing",
                        "owner": "__REQUIRED__",
                    }
                ],
            },
        )
        _refresh_manifest(package_dir)
        assert validate_package(package_dir) == [
            "dangling reference: asset_id=asset.missing",
            "requirement_id mismatch: migration.yaml=REQ-2, expected REQ-1",
            "unresolved placeholder in migration.yaml: __REQUIRED__",
        ]

    with _sample_package() as package_dir:
        path = package_dir / "metric-contract.yaml"
        document = json.loads(path.read_text(encoding="utf-8"))
        document["metrics"].append({"id": "metric.orders"})
        _write_json(path, document)
        _refresh_manifest(package_dir)
        assert validate_package(package_dir) == [
            "duplicate id in metrics: metric.orders"
        ]

    with _sample_package() as package_dir:
        path = package_dir / "aeolus-spec.yaml"
        document = json.loads(path.read_text(encoding="utf-8"))
        document["charts"].append(
            {
                "id": "chart.broken",
                "measures": [
                    {"id": "measure.broken", "metric_id": "metric.missing"}
                ],
            }
        )
        _write_json(path, document)
        _refresh_manifest(package_dir)
        assert validate_package(package_dir) == [
            "dangling reference: metric_id=metric.missing"
        ]

    for marker in ("__REQUIRED__", "TODO", "TBD"):
        with _sample_package() as package_dir:
            path = package_dir / "metric-contract.yaml"
            document = json.loads(path.read_text(encoding="utf-8"))
            document["title"] = marker
            _write_json(path, document)
            _refresh_manifest(package_dir)
            assert validate_package(package_dir) == [
                f"unresolved placeholder in metric-contract.yaml: {marker}"
            ]

    with _sample_package() as package_dir:
        path = package_dir / "handoff.md"
        path.write_text(
            path.read_text(encoding="utf-8").replace(
                "# Orders dashboard delivery handoff",
                "# Changed delivery handoff",
            ),
            encoding="utf-8",
        )
        assert validate_package(package_dir) == [
            "manifest hash mismatch: handoff.md"
        ]

    with _sample_package() as package_dir:
        _write_valid_migration(package_dir)
        with (package_dir / "migration.yaml").open("a", encoding="utf-8") as file:
            file.write("\n")
        assert validate_package(package_dir) == [
            "manifest hash mismatch: migration.yaml"
        ]

    for name in ("lineage.yaml", "migration.yaml", "manifest.json"):
        with _sample_package() as package_dir:
            (package_dir / name).write_text("{", encoding="utf-8")
            if name != "manifest.json":
                _refresh_manifest(package_dir)
            assert validate_package(package_dir) == [
                "invalid structured file: "
                f"{name}: Expecting property name enclosed in double quotes"
            ]

    for name in ("lineage.yaml", "migration.yaml", "manifest.json"):
        with _sample_package() as package_dir:
            (package_dir / name).write_text("[]", encoding="utf-8")
            if name != "manifest.json":
                _refresh_manifest(package_dir)
            assert validate_package(package_dir) == [
                f"invalid structured file: {name}: expected JSON object"
            ]

    with _sample_package() as package_dir:
        path = package_dir / "asset-inventory.yaml"
        document = json.loads(path.read_text(encoding="utf-8"))
        document["requirement_id"] = "REQ-2"
        _write_json(path, document)
        _refresh_manifest(package_dir)
        assert validate_package(package_dir) == [
            "requirement_id mismatch: asset-inventory.yaml=REQ-2, expected REQ-1"
        ]

    with _sample_package() as package_dir:
        path = package_dir / "lineage.yaml"
        document = json.loads(path.read_text(encoding="utf-8"))
        del document["requirement_id"]
        _write_json(path, document)
        _refresh_manifest(package_dir)
        assert validate_package(package_dir) == [
            "missing requirement_id: lineage.yaml"
        ]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("package_dir", nargs="?")
    args = parser.parse_args()
    if args.self_test:
        run_self_tests()
        print("PASS validate_package self-tests")
        return
    if args.package_dir is None:
        parser.error("the following arguments are required: package_dir")
    errors = validate_package(Path(args.package_dir))
    if errors:
        for error in errors:
            print(error)
        raise SystemExit(1)
    print("PASS")


if __name__ == "__main__":
    main()

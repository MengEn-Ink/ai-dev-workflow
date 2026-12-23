#!/usr/bin/env python3

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path


def _object_list(
    document: dict,
    key: str,
    owner: str,
    errors: list[str],
) -> list[dict]:
    value = document.get(key, [])
    if not isinstance(value, list):
        errors.append(f"invalid {owner} {key}: expected list")
        return []
    objects = []
    for index, item in enumerate(value):
        if not isinstance(item, dict):
            errors.append(
                f"invalid {owner} {key} at index {index}: expected object"
            )
        else:
            objects.append(item)
    return objects


def _label(value: object, fallback: str) -> str:
    return value if isinstance(value, str) and value else fallback


def _dataset_index(spec: dict) -> dict[str, dict]:
    datasets = spec.get("datasets", [])
    if not isinstance(datasets, list):
        return {}
    return {
        dataset["id"]: dataset
        for dataset in datasets
        if isinstance(dataset, dict)
        and isinstance(dataset.get("id"), str)
        and dataset["id"]
    }


def _chart_index(spec: dict) -> dict[str, dict]:
    charts = spec.get("charts", [])
    if not isinstance(charts, list):
        return {}
    return {
        chart["id"]: chart
        for chart in charts
        if isinstance(chart, dict)
        and isinstance(chart.get("id"), str)
        and chart["id"]
    }


def _field_index(dataset: dict | None) -> dict[str, dict]:
    if not isinstance(dataset, dict):
        return {}
    fields = dataset.get("fields", [])
    if not isinstance(fields, list):
        return {}
    return {
        field["id"]: field
        for field in fields
        if isinstance(field, dict)
        and isinstance(field.get("id"), str)
        and field["id"]
    }


def validate_dataset_fields(spec: dict) -> list[str]:
    """Check Dataset logical and platform field identifiers for uniqueness."""
    errors: list[str] = []
    datasets = _object_list(spec, "datasets", "spec", errors)
    dataset_ids: set[str] = set()
    for dataset_index, dataset in enumerate(datasets):
        dataset_id = _label(
            dataset.get("id"), f"dataset[{dataset_index}]"
        )
        if dataset_id in dataset_ids:
            errors.append(f"duplicate dataset id {dataset_id}")
        dataset_ids.add(dataset_id)

        fields = _object_list(
            dataset, "fields", f"dataset {dataset_id}", errors
        )
        field_ids: set[str] = set()
        platform_identifiers: set[str] = set()
        for field_index, field in enumerate(fields):
            field_id = _label(
                field.get("id"), f"field[{field_index}]"
            )
            if field_id in field_ids:
                errors.append(
                    f"dataset {dataset_id} has duplicate field id {field_id}"
                )
            field_ids.add(field_id)

            platform_identifier = field.get("platform_identifier")
            if not isinstance(platform_identifier, str) or not platform_identifier:
                continue
            if platform_identifier in platform_identifiers:
                errors.append(
                    "dataset "
                    f"{dataset_id} has duplicate field platform_identifier "
                    f"{platform_identifier}"
                )
            platform_identifiers.add(platform_identifier)
    return sorted(set(errors))


def _chart_field_references(
    chart: dict, chart_id: str, errors: list[str]
) -> set[str]:
    references: set[str] = set()
    for key in (
        "grain_field_ids",
        "dimension_field_ids",
        "sort_field_ids",
        "drill_field_ids",
    ):
        values = chart.get(key, [])
        if not isinstance(values, list):
            errors.append(f"invalid chart {chart_id} {key}: expected list")
            continue
        references.update(
            value for value in values if isinstance(value, str) and value
        )
    for key in ("measures", "filters"):
        for item in _object_list(chart, key, f"chart {chart_id}", errors):
            field_id = item.get("field_id")
            if isinstance(field_id, str) and field_id:
                references.add(field_id)
    return references


def _validate_dashboard_field(
    dashboard_id: str,
    reference_label: str,
    field_id: object,
    scope_chart_ids: list[object],
    charts: dict[str, dict],
    datasets: dict[str, dict],
) -> list[str]:
    if not isinstance(field_id, str) or not field_id:
        return []
    errors = []
    for scope_chart_id in scope_chart_ids:
        if not isinstance(scope_chart_id, str):
            continue
        chart = charts.get(scope_chart_id)
        if chart is None:
            continue
        dataset = datasets.get(chart.get("dataset_id"))
        if dataset is not None and field_id not in _field_index(dataset):
            errors.append(
                f"dashboard {dashboard_id} {reference_label} references "
                f"missing field {field_id} for chart {scope_chart_id}"
            )
    return errors


def validate_chart_references(spec: dict) -> list[str]:
    """Check Chart, Dashboard filter, and interaction references."""
    errors: list[str] = []
    datasets = _dataset_index(spec)
    charts = _chart_index(spec)
    chart_items = _object_list(spec, "charts", "spec", errors)
    seen_chart_ids: set[str] = set()
    for chart_index, chart in enumerate(chart_items):
        chart_id = _label(chart.get("id"), f"chart[{chart_index}]")
        if chart_id in seen_chart_ids:
            errors.append(f"duplicate chart id {chart_id}")
        seen_chart_ids.add(chart_id)
        dataset_id = chart.get("dataset_id")
        dataset = datasets.get(dataset_id)
        if dataset is None:
            errors.append(
                f"chart {chart_id} references missing dataset {dataset_id}"
            )
            continue
        fields = _field_index(dataset)
        errors.extend(
            f"chart {chart_id} references missing field {field_id}"
            for field_id in _chart_field_references(
                chart, chart_id, errors
            )
            if field_id not in fields
        )

    dashboard_items = _object_list(spec, "dashboards", "spec", errors)
    for dashboard_index, dashboard in enumerate(dashboard_items):
        dashboard_id = _label(
            dashboard.get("id"), f"dashboard[{dashboard_index}]"
        )
        dashboard_chart_ids = dashboard.get("chart_ids", [])
        if not isinstance(dashboard_chart_ids, list):
            errors.append(
                f"invalid dashboard {dashboard_id} chart_ids: expected list"
            )
            dashboard_chart_ids = []
        errors.extend(
            f"dashboard {dashboard_id} references missing chart {chart_id}"
            for chart_id in dashboard_chart_ids
            if isinstance(chart_id, str) and chart_id not in charts
        )
        for section in _object_list(
            dashboard, "sections", f"dashboard {dashboard_id}", errors
        ):
            section_id = _label(section.get("id"), "section")
            section_chart_ids = section.get("chart_ids", [])
            if not isinstance(section_chart_ids, list):
                errors.append(
                    f"invalid section {section_id} chart_ids: expected list"
                )
                continue
            errors.extend(
                f"section {section_id} references missing chart {chart_id}"
                for chart_id in section_chart_ids
                if isinstance(chart_id, str) and chart_id not in charts
            )

        for dashboard_filter in _object_list(
            dashboard, "filters", f"dashboard {dashboard_id}", errors
        ):
            filter_id = _label(dashboard_filter.get("id"), "filter")
            scope_chart_ids = dashboard_filter.get(
                "scope_chart_ids", dashboard_chart_ids
            )
            if not isinstance(scope_chart_ids, list):
                errors.append(
                    f"invalid filter {filter_id} scope_chart_ids: expected list"
                )
                continue
            if not scope_chart_ids:
                scope_chart_ids = dashboard_chart_ids
            errors.extend(
                f"filter {filter_id} references missing chart {chart_id}"
                for chart_id in scope_chart_ids
                if isinstance(chart_id, str) and chart_id not in charts
            )
            errors.extend(
                _validate_dashboard_field(
                    dashboard_id,
                    f"filter {filter_id}",
                    dashboard_filter.get("field_id"),
                    scope_chart_ids,
                    charts,
                    datasets,
                )
            )

        errors.extend(
            _validate_dashboard_field(
                dashboard_id,
                "freshness field",
                dashboard.get("freshness_field_id"),
                dashboard_chart_ids,
                charts,
                datasets,
            )
        )
        quality_field_ids = dashboard.get("quality_field_ids", [])
        if not isinstance(quality_field_ids, list):
            errors.append(
                f"invalid dashboard {dashboard_id} quality_field_ids: "
                "expected list"
            )
        else:
            for quality_field_id in quality_field_ids:
                errors.extend(
                    _validate_dashboard_field(
                        dashboard_id,
                        "quality field",
                        quality_field_id,
                        dashboard_chart_ids,
                        charts,
                        datasets,
                    )
                )

        for interaction in _object_list(
            dashboard, "interactions", f"dashboard {dashboard_id}", errors
        ):
            interaction_id = _label(
                interaction.get("id"), "interaction"
            )
            for key in ("source_chart_id", "target_chart_id"):
                chart_id = interaction.get(key)
                if isinstance(chart_id, str) and chart_id not in charts:
                    errors.append(
                        f"interaction {interaction_id} references "
                        f"missing chart {chart_id}"
                    )
    return sorted(set(errors))


def _metric_kind(metric: dict) -> str:
    kind = str(metric.get("kind", "")).upper()
    if kind in {"RATIO", "RATE", "PERCENTAGE"} or (
        metric.get("numerator") is not None
        and metric.get("denominator") is not None
    ):
        return "ratio"
    aggregation = str(metric.get("aggregation", "")).upper()
    formula = str(metric.get("formula", "")).lower()
    if (
        "PERCENTILE" in kind
        or "QUANTILE" in kind
        or (
            aggregation.startswith("P")
            and aggregation[1:].isdigit()
        )
        or "percentile" in formula
        or "quantile" in formula
    ):
        return "percentile"
    return "other"


def _is_average(value: object) -> bool:
    return str(value).upper() in {"AVG", "AVERAGE", "MEAN"}


def _aggregation_errors(
    owner: str,
    aggregation: object,
    metric_id: str,
    metric: dict,
) -> list[str]:
    if not _is_average(aggregation):
        return []
    kind = _metric_kind(metric)
    if kind == "ratio":
        return [f"{owner} cannot AVG ratio metric {metric_id}"]
    if kind == "percentile":
        return [f"{owner} cannot AVG percentile metric {metric_id}"]
    return []


def validate_metric_aggregation(
    metric_contract: dict, spec: dict
) -> list[str]:
    """Reject invalid BI aggregation, recomputation, and grain loss."""
    errors: list[str] = []
    metric_items = _object_list(
        metric_contract, "metrics", "metric contract", errors
    )
    metrics: dict[str, dict] = {}
    for metric_index, metric in enumerate(metric_items):
        metric_id = _label(
            metric.get("id"), f"metric[{metric_index}]"
        )
        if metric_id in metrics:
            errors.append(f"duplicate metric id {metric_id}")
        else:
            metrics[metric_id] = metric

    for metric_id, metric in metrics.items():
        if _metric_kind(metric) != "ratio":
            continue
        for key in ("numerator", "denominator"):
            dependency = metric.get(key)
            if not isinstance(dependency, str) or dependency not in metrics:
                errors.append(
                    f"ratio metric {metric_id} references missing "
                    f"{key} metric {dependency}"
                )

    datasets = _dataset_index(spec)
    for dataset_id, dataset in datasets.items():
        fields = _object_list(
            dataset, "fields", f"dataset {dataset_id}", errors
        )
        for field_index, field in enumerate(fields):
            field_id = _label(
                field.get("id"), f"field[{field_index}]"
            )
            metric_ids = field.get("metric_ids", [])
            if not isinstance(metric_ids, list):
                errors.append(
                    f"invalid dataset {dataset_id} field {field_id} "
                    "metric_ids: expected list"
                )
                metric_ids = []
            calculation = field.get("calculation")
            if calculation not in (None, "") and not metric_ids:
                errors.append(
                    f"dataset {dataset_id} field {field_id} has "
                    "unregistered consumer calculation"
                )
            for metric_id in metric_ids:
                if not isinstance(metric_id, str):
                    continue
                metric = metrics.get(metric_id)
                if metric is None:
                    errors.append(
                        f"dataset {dataset_id} field {field_id} references "
                        f"missing metric {metric_id}"
                    )
                    continue
                errors.extend(
                    _aggregation_errors(
                        f"dataset {dataset_id} field {field_id}",
                        field.get("aggregation"),
                        metric_id,
                        metric,
                    )
                )
                if (
                    calculation not in (None, "")
                    and metric.get("producer_asset_id") != dataset_id
                ):
                    errors.append(
                        f"dataset {dataset_id} field {field_id} recomputes "
                        f"metric {metric_id} outside registered producer "
                        f"{metric.get('producer_asset_id')}"
                    )

    for chart_index, chart in enumerate(
        _object_list(spec, "charts", "spec", errors)
    ):
        chart_id = _label(chart.get("id"), f"chart[{chart_index}]")
        dataset = datasets.get(chart.get("dataset_id"))
        fields = _field_index(dataset)
        grain_field_ids = chart.get("grain_field_ids", [])
        if not isinstance(grain_field_ids, list):
            errors.append(
                f"invalid chart {chart_id} grain_field_ids: expected list"
            )
            grain_field_ids = []
        chart_grain = {
            field_id
            for field_id in grain_field_ids
            if isinstance(field_id, str)
        }
        dimension_field_ids = chart.get("dimension_field_ids", [])
        if not isinstance(dimension_field_ids, list):
            errors.append(
                f"invalid chart {chart_id} dimension_field_ids: expected list"
            )
            dimension_field_ids = []
        chart_dimensions = {
            field_id
            for field_id in dimension_field_ids
            if isinstance(field_id, str)
        }
        for measure in _object_list(
            chart, "measures", f"chart {chart_id}", errors
        ):
            measure_id = _label(measure.get("id"), "measure")
            metric_id = measure.get("metric_id")
            if not isinstance(metric_id, str) or metric_id not in metrics:
                errors.append(
                    f"chart {chart_id} measure {measure_id} references "
                    f"missing metric {metric_id}"
                )
                continue
            metric = metrics[metric_id]
            errors.extend(
                _aggregation_errors(
                    f"chart {chart_id} measure {measure_id}",
                    measure.get("aggregation"),
                    metric_id,
                    metric,
                )
            )
            field_id = measure.get("field_id")
            field = fields.get(field_id)
            if field is not None:
                field_metric_ids = field.get("metric_ids", [])
                if (
                    isinstance(field_metric_ids, list)
                    and metric_id not in field_metric_ids
                ):
                    errors.append(
                        f"chart {chart_id} measure {measure_id} field "
                        f"{field_id} is not registered for metric {metric_id}"
                    )
            metric_grain = metric.get("grain", [])
            if not isinstance(metric_grain, list):
                errors.append(
                    f"invalid metric {metric_id} grain: expected list"
                )
                continue
            missing_grain = sorted(
                {
                    field_id
                    for field_id in metric_grain
                    if isinstance(field_id, str)
                }
                - chart_grain
            )
            if missing_grain:
                errors.append(
                    f"chart {chart_id} grain drops metric {metric_id} "
                    f"fields {', '.join(missing_grain)}"
                )
            metric_dimensions = metric.get("dimensions")
            if metric_dimensions is None:
                metric_dimensions = metric_grain
            elif not isinstance(metric_dimensions, list):
                errors.append(
                    f"invalid metric {metric_id} dimensions: expected list"
                )
                metric_dimensions = []
            missing_dimensions = sorted(
                {
                    field_id
                    for field_id in metric_dimensions
                    if isinstance(field_id, str)
                }
                - chart_dimensions
            )
            if missing_dimensions:
                errors.append(
                    f"chart {chart_id} dimensions drop metric {metric_id} "
                    f"fields {', '.join(missing_dimensions)}"
                )
    return sorted(set(errors))


def validate_migration(
    spec: dict, migration: dict | None
) -> list[str]:
    """Check migration Dataset fields and shared consumer references."""
    if migration is None:
        return []
    errors: list[str] = []
    datasets = _dataset_index(spec)
    charts = _chart_index(spec)
    dashboards = {
        dashboard["id"]: dashboard
        for dashboard in spec.get("dashboards", [])
        if isinstance(dashboard, dict)
        and isinstance(dashboard.get("id"), str)
    } if isinstance(spec.get("dashboards", []), list) else {}
    consumer_assets = set(datasets) | set(charts) | set(dashboards)
    old_fields: set[str] = set()
    new_fields: set[str] = set()
    old_field_mappings: dict[str, set[str]] = {}
    new_field_mappings: dict[str, set[str]] = {}
    registered_mapping_ids: set[str] = set()
    expected_consumers: dict[str, str] = {}

    for migration_index, dataset_migration in enumerate(
        _object_list(migration, "datasets", "migration", errors)
    ):
        migration_id = _label(
            dataset_migration.get("id"), f"migration[{migration_index}]"
        )
        old_dataset_id = dataset_migration.get("old_dataset_id")
        new_dataset_id = dataset_migration.get("new_dataset_id")
        old_dataset = datasets.get(old_dataset_id)
        new_dataset = datasets.get(new_dataset_id)
        if old_dataset is None:
            errors.append(
                f"migration {migration_id} references missing old dataset "
                f"{old_dataset_id}"
            )
        if new_dataset is None:
            errors.append(
                f"migration {migration_id} references missing new dataset "
                f"{new_dataset_id}"
            )
        if old_dataset is None or new_dataset is None:
            continue
        old_field_index = _field_index(old_dataset)
        new_field_index = _field_index(new_dataset)
        old_fields.update(old_field_index)
        new_fields.update(new_field_index)
        for field_id, field in old_field_index.items():
            field_mapping_id = field.get("field_mapping_id")
            if isinstance(field_mapping_id, str):
                old_field_mappings.setdefault(field_id, set()).add(
                    field_mapping_id
                )
        for field_id, field in new_field_index.items():
            field_mapping_id = field.get("field_mapping_id")
            if isinstance(field_mapping_id, str):
                new_field_mappings.setdefault(field_id, set()).add(
                    field_mapping_id
                )
        old_mapping_ids = {
            field.get("field_mapping_id")
            for field in old_field_index.values()
            if isinstance(field.get("field_mapping_id"), str)
        }
        new_mapping_ids = {
            field.get("field_mapping_id")
            for field in new_field_index.values()
            if isinstance(field.get("field_mapping_id"), str)
        }
        field_mapping_ids = dataset_migration.get(
            "field_mapping_ids", []
        )
        if not isinstance(field_mapping_ids, list):
            errors.append(
                f"invalid migration {migration_id} field_mapping_ids: "
                "expected list"
            )
            field_mapping_ids = []
        registered_mapping_ids.update(
            field_mapping_id
            for field_mapping_id in field_mapping_ids
            if isinstance(field_mapping_id, str)
        )
        for field_mapping_id in field_mapping_ids:
            if field_mapping_id not in old_mapping_ids:
                errors.append(
                    f"migration {migration_id} field mapping "
                    f"{field_mapping_id} is missing from old dataset"
                )
            if field_mapping_id not in new_mapping_ids:
                errors.append(
                    f"migration {migration_id} field mapping "
                    f"{field_mapping_id} is missing from new dataset"
                )
        preserved_field_ids = dataset_migration.get(
            "preserved_field_ids", []
        )
        if not isinstance(preserved_field_ids, list):
            errors.append(
                f"invalid migration {migration_id} preserved_field_ids: "
                "expected list"
            )
            preserved_field_ids = []
        strategy = str(dataset_migration.get("strategy", "")).upper()
        if strategy == "PRESERVE_FIELD_IDS" and not preserved_field_ids:
            errors.append(
                f"migration {migration_id} strategy PRESERVE_FIELD_IDS "
                "requires preserved_field_ids"
            )
        for field_id in preserved_field_ids:
            if field_id not in old_field_index:
                errors.append(
                    f"migration {migration_id} preserved field {field_id} "
                    "is missing from old dataset"
                )
            if field_id not in new_field_index:
                errors.append(
                    f"migration {migration_id} preserved field {field_id} "
                    "is missing from new dataset"
                )
            if field_id in old_field_index and field_id in new_field_index:
                old_platform_id = old_field_index[field_id].get(
                    "platform_identifier"
                )
                new_platform_id = new_field_index[field_id].get(
                    "platform_identifier"
                )
                if (
                    not isinstance(old_platform_id, str)
                    or not old_platform_id
                    or old_platform_id != new_platform_id
                ):
                    errors.append(
                        f"migration {migration_id} preserved field "
                        f"{field_id} changes platform_identifier"
                    )
        expected_consumer_asset_ids = dataset_migration.get(
            "expected_consumer_asset_ids", []
        )
        if not isinstance(expected_consumer_asset_ids, list):
            errors.append(
                f"invalid migration {migration_id} "
                "expected_consumer_asset_ids: expected list"
            )
            expected_consumer_asset_ids = []
        if not expected_consumer_asset_ids:
            errors.append(
                f"migration {migration_id} expected_consumer_asset_ids "
                "must not be empty"
            )
        for consumer_asset_id in expected_consumer_asset_ids:
            if not isinstance(consumer_asset_id, str):
                continue
            expected_consumers[consumer_asset_id] = migration_id
            if consumer_asset_id not in consumer_assets:
                errors.append(
                    f"migration {migration_id} expected consumer "
                    f"{consumer_asset_id} is missing from BI spec"
                )
        old_chart_ids = {
            chart_id
            for chart_id, chart in charts.items()
            if chart.get("dataset_id") == old_dataset_id
        }
        actual_consumers = set(old_chart_ids)
        for dashboard_id, dashboard in dashboards.items():
            dashboard_chart_ids = set(
                chart_id
                for chart_id in dashboard.get("chart_ids", [])
                if isinstance(chart_id, str)
            )
            for section in dashboard.get("sections", []):
                if isinstance(section, dict):
                    dashboard_chart_ids.update(
                        chart_id
                        for chart_id in section.get("chart_ids", [])
                        if isinstance(chart_id, str)
                    )
            for dashboard_filter in dashboard.get("filters", []):
                if isinstance(dashboard_filter, dict):
                    dashboard_chart_ids.update(
                        chart_id
                        for chart_id in dashboard_filter.get(
                            "scope_chart_ids", []
                        )
                        if isinstance(chart_id, str)
                    )
            for interaction in dashboard.get("interactions", []):
                if not isinstance(interaction, dict):
                    continue
                dashboard_chart_ids.update(
                    chart_id
                    for chart_id in (
                        interaction.get("source_chart_id"),
                        interaction.get("target_chart_id"),
                    )
                    if isinstance(chart_id, str)
                )
            if dashboard_chart_ids & old_chart_ids:
                actual_consumers.add(dashboard_id)
        errors.extend(
            f"migration {migration_id} actual consumer {consumer_asset_id} "
            "is missing from expected_consumer_asset_ids"
            for consumer_asset_id in sorted(
                actual_consumers - set(expected_consumer_asset_ids)
            )
        )

    referenced_consumers: set[str] = set()
    for reference_index, reference in enumerate(
        _object_list(
            migration, "shared_references", "migration", errors
        )
    ):
        reference_id = _label(
            reference.get("id"), f"shared_reference[{reference_index}]"
        )
        consumer_asset_id = reference.get("consumer_asset_id")
        if isinstance(consumer_asset_id, str):
            referenced_consumers.add(consumer_asset_id)
        if consumer_asset_id not in consumer_assets:
            errors.append(
                f"shared reference {reference_id} has missing consumer "
                f"asset {consumer_asset_id}"
            )
        old_field_id = reference.get("old_field_id")
        if old_field_id not in old_fields:
            errors.append(
                f"shared reference {reference_id} has missing old field "
                f"{old_field_id}"
            )
        new_field_id = reference.get("new_field_id")
        if new_field_id not in new_fields:
            errors.append(
                f"shared reference {reference_id} has missing new field "
                f"{new_field_id}"
            )
        if old_field_id in old_fields and new_field_id in new_fields:
            closed_mapping_ids = (
                old_field_mappings.get(old_field_id, set())
                & new_field_mappings.get(new_field_id, set())
                & registered_mapping_ids
            )
            if not closed_mapping_ids:
                errors.append(
                    f"shared reference {reference_id} does not close "
                    f"field mapping from {old_field_id} to {new_field_id}"
                )
        consumer_chart = charts.get(consumer_asset_id)
        if (
            consumer_chart is not None
            and new_field_id in new_fields
            and new_field_id
            not in _field_index(
                datasets.get(consumer_chart.get("dataset_id"))
            )
        ):
            errors.append(
                f"shared reference {reference_id} new field {new_field_id} "
                f"is not available to consumer {consumer_asset_id}"
            )
    errors.extend(
        f"migration {migration_id} expected consumer {consumer_asset_id} "
        "is missing from shared_references"
        for consumer_asset_id, migration_id in expected_consumers.items()
        if consumer_asset_id not in referenced_consumers
    )
    return sorted(set(errors))


def _load_document(
    package_dir: Path,
    name: str,
    required: bool,
    errors: list[str],
) -> dict | None:
    path = package_dir / name
    if not path.resolve().is_relative_to(package_dir.resolve()):
        errors.append(f"package path escapes root: {name}")
        return None
    if not path.is_file():
        if required:
            errors.append(f"missing required file: {name}")
        return None
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        errors.append(f"invalid structured file: {name}: {error.msg}")
        return None
    except (OSError, UnicodeError) as error:
        errors.append(f"cannot read structured file: {name}: {error}")
        return None
    if not isinstance(document, dict):
        errors.append(
            f"invalid structured file: {name}: expected JSON object"
        )
        return None
    return document


def validate_bi_contract(package_dir: Path) -> list[str]:
    """Return stable, sorted BI contract errors for a delivery package."""
    package_dir = Path(package_dir)
    errors: list[str] = []
    metric_contract = _load_document(
        package_dir, "metric-contract.yaml", True, errors
    )
    spec = _load_document(
        package_dir, "aeolus-spec.yaml", True, errors
    )
    migration = _load_document(
        package_dir, "migration.yaml", False, errors
    )
    if spec is not None:
        mode = (
            str(metric_contract.get("mode", "")).upper()
            if metric_contract is not None
            else ""
        )
        if mode == "MIGRATION" and migration is None:
            errors.append("metric mode MIGRATION requires migration.yaml")
        for dataset in _object_list(spec, "datasets", "spec", errors):
            action = str(dataset.get("action", "")).upper()
            if action in {"UPDATE", "MIGRATE", "MIGRATION"} and migration is None:
                errors.append(
                    f"dataset action {action} requires migration.yaml"
                )
        errors.extend(validate_dataset_fields(spec))
        errors.extend(validate_chart_references(spec))
        if metric_contract is not None:
            errors.extend(
                validate_metric_aggregation(metric_contract, spec)
            )
        errors.extend(validate_migration(spec, migration))
    return sorted(set(errors))


def _assert_has_error(errors: list[str], expected: str) -> None:
    assert any(expected in error for error in errors), errors


def _field(
    field_id: str,
    platform_identifier: str,
    metric_ids: list[str] | None = None,
) -> dict:
    return {
        "id": field_id,
        "platform_identifier": platform_identifier,
        "field_mapping_id": f"mapping.{field_id}",
        "source_field": field_id,
        "role": "MEASURE" if metric_ids else "DIMENSION",
        "aggregation": "SUM" if metric_ids else "NONE",
        "calculation": None,
        "metric_ids": metric_ids or [],
    }


def _valid_contract() -> tuple[dict, dict]:
    metric_contract = {
        "metrics": [
            {
                "id": "metric.delivered_count",
                "kind": "ATOMIC",
                "grain": ["team_id"],
                "aggregation": "SUM",
                "producer_asset_id": "asset.delivery",
            }
        ]
    }
    spec = {
        "datasets": [
            {
                "id": "dataset.delivery",
                "platform_identifier": "dataset-1",
                "source_asset_id": "asset.delivery",
                "fields": [
                    _field("team_id", "field-1"),
                    _field(
                        "delivered_count",
                        "field-2",
                        ["metric.delivered_count"],
                    ),
                ],
            }
        ],
        "charts": [
            {
                "id": "chart.delivered_count",
                "dataset_id": "dataset.delivery",
                "grain_field_ids": ["team_id"],
                "dimension_field_ids": ["team_id"],
                "measures": [
                    {
                        "id": "measure.delivered_count",
                        "field_id": "delivered_count",
                        "metric_id": "metric.delivered_count",
                        "aggregation": "SUM",
                    }
                ],
                "filters": [],
                "sort_field_ids": ["delivered_count"],
                "drill_field_ids": ["team_id"],
            }
        ],
        "dashboards": [
            {
                "id": "dashboard.delivery",
                "chart_ids": ["chart.delivered_count"],
                "sections": [
                    {
                        "id": "section.delivery",
                        "chart_ids": ["chart.delivered_count"],
                    }
                ],
                "filters": [
                    {
                        "id": "filter.team",
                        "field_id": "team_id",
                        "scope_chart_ids": ["chart.delivered_count"],
                    }
                ],
                "interactions": [],
                "freshness_field_id": "team_id",
                "quality_field_ids": [],
            }
        ],
    }
    return metric_contract, spec


def _migration_contract() -> tuple[dict, dict]:
    spec = {
        "datasets": [
            {
                "id": "dataset.old",
                "fields": [
                    {
                        **_field("team_id", "old-team"),
                        "field_mapping_id": "mapping.team",
                    },
                    {
                        **_field("old_count", "old-count"),
                        "field_mapping_id": "mapping.count",
                    },
                ],
            },
            {
                "id": "dataset.new",
                "fields": [
                    {
                        **_field("team_id", "old-team"),
                        "field_mapping_id": "mapping.team",
                    },
                    {
                        **_field("new_count", "new-count"),
                        "field_mapping_id": "mapping.count",
                    },
                ],
            },
        ],
        "charts": [
            {
                "id": "chart.count",
                "dataset_id": "dataset.new",
                "grain_field_ids": ["team_id"],
                "dimension_field_ids": ["team_id"],
                "measures": [
                    {
                        "id": "measure.count",
                        "field_id": "new_count",
                        "metric_id": "metric.count",
                        "aggregation": "SUM",
                    }
                ],
                "filters": [],
                "sort_field_ids": [],
                "drill_field_ids": [],
            }
        ],
        "dashboards": [],
    }
    migration = {
        "datasets": [
            {
                "id": "migration.delivery",
                "old_dataset_id": "dataset.old",
                "new_dataset_id": "dataset.new",
                "field_mapping_ids": ["mapping.team", "mapping.count"],
                "preserved_field_ids": ["team_id"],
                "expected_consumer_asset_ids": ["chart.count"],
            }
        ],
        "shared_references": [
            {
                "id": "shared.chart.count",
                "consumer_asset_id": "chart.count",
                "old_field_id": "old_count",
                "new_field_id": "new_count",
            }
        ],
    }
    return spec, migration


def _write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def run_self_tests() -> None:
    missing_field_spec = {
        "datasets": [
            {
                "id": "dataset.delivery",
                "fields": [{"id": "delivered_count"}],
            }
        ],
        "charts": [
            {
                "id": "chart.delivery_rate",
                "dataset_id": "dataset.delivery",
                "measures": [
                    {
                        "id": "measure.delivery_rate",
                        "field_id": "delivery_rate",
                    }
                ],
            }
        ],
        "dashboards": [],
    }
    assert validate_chart_references(missing_field_spec) == [
        "chart chart.delivery_rate references missing field delivery_rate"
    ]

    metric_contract, spec = _valid_contract()
    assert validate_dataset_fields(spec) == []
    assert validate_chart_references(spec) == []
    assert validate_metric_aggregation(metric_contract, spec) == []
    assert validate_migration(spec, None) == []

    duplicate_spec = {
        "datasets": [
            {
                "id": "dataset.delivery",
                "fields": [
                    _field("delivered_count", "field-1"),
                    _field("delivered_count", "field-2"),
                    _field("attempted_count", "field-1"),
                ],
            }
        ]
    }
    duplicate_errors = validate_dataset_fields(duplicate_spec)
    _assert_has_error(
        duplicate_errors, "duplicate field id delivered_count"
    )
    _assert_has_error(
        duplicate_errors, "duplicate field platform_identifier field-1"
    )

    ratio_contract, ratio_spec = _valid_contract()
    ratio_contract["metrics"].append(
        {
            "id": "metric.delivery_rate",
            "kind": "RATIO",
            "grain": ["team_id"],
            "numerator": "metric.delivered_count",
            "denominator": "metric.attempted_count",
            "aggregation": "NONE",
            "producer_asset_id": "asset.delivery",
        }
    )
    ratio_contract["metrics"].append(
        {
            "id": "metric.attempted_count",
            "kind": "ATOMIC",
            "grain": ["team_id"],
            "aggregation": "SUM",
            "producer_asset_id": "asset.delivery",
        }
    )
    ratio_spec["datasets"][0]["fields"].append(
        _field("delivery_rate", "field-3", ["metric.delivery_rate"])
    )
    ratio_spec["charts"][0]["measures"] = [
        {
            "id": "measure.delivery_rate",
            "field_id": "delivery_rate",
            "metric_id": "metric.delivery_rate",
            "aggregation": "AVG",
        }
    ]
    _assert_has_error(
        validate_metric_aggregation(ratio_contract, ratio_spec),
        "cannot AVG ratio metric metric.delivery_rate",
    )

    percentile_contract, percentile_spec = _valid_contract()
    percentile_contract["metrics"].append(
        {
            "id": "metric.lead_time_p90",
            "kind": "PERCENTILE",
            "grain": ["team_id"],
            "aggregation": "P90",
            "producer_asset_id": "asset.delivery",
        }
    )
    percentile_spec["datasets"][0]["fields"].append(
        _field(
            "lead_time_p90",
            "field-3",
            ["metric.lead_time_p90"],
        )
    )
    percentile_spec["charts"][0]["measures"] = [
        {
            "id": "measure.lead_time_p90",
            "field_id": "lead_time_p90",
            "metric_id": "metric.lead_time_p90",
            "aggregation": "AVG",
        }
    ]
    _assert_has_error(
        validate_metric_aggregation(percentile_contract, percentile_spec),
        "cannot AVG percentile metric metric.lead_time_p90",
    )

    inferred_percentile_contract, inferred_percentile_spec = _valid_contract()
    inferred_percentile_contract["metrics"].append(
        {
            "id": "metric.lead_time_p90",
            "kind": "ATOMIC",
            "grain": ["team_id"],
            "aggregation": "P90",
            "formula": "percentile_approx(lead_time, 0.9)",
            "producer_asset_id": "asset.delivery",
        }
    )
    inferred_percentile_spec["datasets"][0]["fields"].append(
        _field(
            "lead_time_p90",
            "field-3",
            ["metric.lead_time_p90"],
        )
    )
    inferred_percentile_spec["charts"][0]["measures"] = [
        {
            "id": "measure.lead_time_p90",
            "field_id": "lead_time_p90",
            "metric_id": "metric.lead_time_p90",
            "aggregation": "AVG",
        }
    ]
    _assert_has_error(
        validate_metric_aggregation(
            inferred_percentile_contract, inferred_percentile_spec
        ),
        "cannot AVG percentile metric metric.lead_time_p90",
    )

    dangling_filter_spec = _valid_contract()[1]
    dangling_filter_spec["dashboards"][0]["filters"][0][
        "field_id"
    ] = "missing_team"
    _assert_has_error(
        validate_chart_references(dangling_filter_spec),
        "filter filter.team references missing field missing_team",
    )

    interaction_spec = _valid_contract()[1]
    interaction_spec["dashboards"][0]["interactions"].append(
        {
            "id": "interaction.detail",
            "source_chart_id": "chart.delivered_count",
            "target_chart_id": "chart.missing",
            "action": "FILTER",
        }
    )
    _assert_has_error(
        validate_chart_references(interaction_spec),
        "interaction interaction.detail references missing chart chart.missing",
    )

    recalculation_contract, recalculation_spec = _valid_contract()
    recalculation_spec["datasets"][0]["fields"][1][
        "calculation"
    ] = "SUM(delivered_count)"
    _assert_has_error(
        validate_metric_aggregation(
            recalculation_contract, recalculation_spec
        ),
        "recomputes metric metric.delivered_count outside registered producer",
    )

    grain_contract, grain_spec = _valid_contract()
    grain_spec["charts"][0]["grain_field_ids"] = []
    _assert_has_error(
        validate_metric_aggregation(grain_contract, grain_spec),
        "grain drops metric metric.delivered_count fields team_id",
    )

    dimension_contract, dimension_spec = _valid_contract()
    dimension_spec["charts"][0]["dimension_field_ids"] = []
    _assert_has_error(
        validate_metric_aggregation(dimension_contract, dimension_spec),
        "dimensions drop metric metric.delivered_count fields team_id",
    )

    contract_dimensions, spec_dimensions = _valid_contract()
    contract_dimensions["metrics"][0]["dimensions"] = [
        "team_id",
        "region_id",
    ]
    spec_dimensions["datasets"][0]["fields"].append(
        _field("region_id", "field-region")
    )
    _assert_has_error(
        validate_metric_aggregation(contract_dimensions, spec_dimensions),
        "dimensions drop metric metric.delivered_count fields region_id",
    )

    migration_spec, migration = _migration_contract()
    assert validate_migration(migration_spec, migration) == []
    platform_spec, platform_migration = _migration_contract()
    platform_spec["datasets"][1]["fields"][0][
        "platform_identifier"
    ] = "new-team"
    _assert_has_error(
        validate_migration(platform_spec, platform_migration),
        "preserved field team_id changes platform_identifier",
    )
    incomplete_spec, incomplete_migration = _migration_contract()
    incomplete_migration["shared_references"] = []
    _assert_has_error(
        validate_migration(incomplete_spec, incomplete_migration),
        "expected consumer chart.count is missing from shared_references",
    )
    inferred_spec, inferred_migration = _migration_contract()
    inferred_spec["charts"].append(
        {
            "id": "chart.legacy",
            "dataset_id": "dataset.old",
            "grain_field_ids": ["team_id"],
            "dimension_field_ids": ["team_id"],
            "measures": [],
            "filters": [],
            "sort_field_ids": [],
            "drill_field_ids": [],
        }
    )
    _assert_has_error(
        validate_migration(inferred_spec, inferred_migration),
        "actual consumer chart.legacy is missing from "
        "expected_consumer_asset_ids",
    )
    preserve_spec, preserve_migration = _migration_contract()
    preserve_migration["datasets"][0]["strategy"] = "PRESERVE_FIELD_IDS"
    preserve_migration["datasets"][0]["preserved_field_ids"] = []
    _assert_has_error(
        validate_migration(preserve_spec, preserve_migration),
        "strategy PRESERVE_FIELD_IDS requires preserved_field_ids",
    )

    interaction_spec, interaction_migration = _migration_contract()
    interaction_spec["charts"].append(
        {
            "id": "chart.legacy",
            "dataset_id": "dataset.old",
            "grain_field_ids": ["team_id"],
            "dimension_field_ids": ["team_id"],
            "measures": [],
            "filters": [],
            "sort_field_ids": [],
            "drill_field_ids": [],
        }
    )
    interaction_spec["dashboards"].append(
        {
            "id": "dashboard.interaction",
            "chart_ids": [],
            "sections": [],
            "filters": [],
            "interactions": [
                {
                    "id": "interaction.legacy",
                    "source_chart_id": "chart.count",
                    "target_chart_id": "chart.legacy",
                }
            ],
        }
    )
    interaction_migration["datasets"][0][
        "expected_consumer_asset_ids"
    ].append("chart.legacy")
    interaction_migration["shared_references"].append(
        {
            "id": "shared.chart.legacy",
            "consumer_asset_id": "chart.legacy",
            "old_field_id": "old_count",
            "new_field_id": "new_count",
        }
    )
    _assert_has_error(
        validate_migration(interaction_spec, interaction_migration),
        "actual consumer dashboard.interaction is missing from "
        "expected_consumer_asset_ids",
    )
    migration["shared_references"][0][
        "consumer_asset_id"
    ] = "chart.missing"
    migration["shared_references"][0]["new_field_id"] = "missing_count"
    migration_errors = validate_migration(migration_spec, migration)
    _assert_has_error(
        migration_errors,
        "shared reference shared.chart.count has missing consumer asset chart.missing",
    )
    _assert_has_error(
        migration_errors,
        "shared reference shared.chart.count has missing new field missing_count",
    )

    mismatched_spec, mismatched_migration = _migration_contract()
    mismatched_migration["shared_references"][0][
        "new_field_id"
    ] = "team_id"
    _assert_has_error(
        validate_migration(mismatched_spec, mismatched_migration),
        "shared reference shared.chart.count does not close field mapping",
    )

    with tempfile.TemporaryDirectory() as temp_dir:
        package_dir = Path(temp_dir)
        metric_contract, spec = _valid_contract()
        _write_json(package_dir / "metric-contract.yaml", metric_contract)
        _write_json(package_dir / "aeolus-spec.yaml", spec)
        assert validate_bi_contract(package_dir) == []

        metric_contract["mode"] = "MIGRATION"
        _write_json(package_dir / "metric-contract.yaml", metric_contract)
        _assert_has_error(
            validate_bi_contract(package_dir),
            "metric mode MIGRATION requires migration.yaml",
        )

        metric_contract["mode"] = "NEW"
        spec["datasets"][0]["action"] = "UPDATE"
        _write_json(package_dir / "metric-contract.yaml", metric_contract)
        _write_json(package_dir / "aeolus-spec.yaml", spec)
        _assert_has_error(
            validate_bi_contract(package_dir),
            "dataset action UPDATE requires migration.yaml",
        )

        spec["datasets"][0]["action"] = "CREATE"
        _write_json(package_dir / "aeolus-spec.yaml", spec)
        result = subprocess.run(
            [sys.executable, __file__, str(package_dir)],
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 0, result
        assert result.stdout.strip() == "PASS", result

        (package_dir / "aeolus-spec.yaml").unlink()
        assert validate_bi_contract(package_dir) == [
            "missing required file: aeolus-spec.yaml"
        ]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("package_dir", nargs="?")
    args = parser.parse_args()
    if args.self_test:
        run_self_tests()
        print("PASS validate_bi_contract self-tests")
        return
    if args.package_dir is None:
        parser.error("the following arguments are required: package_dir")
    errors = validate_bi_contract(Path(args.package_dir))
    if errors:
        for error in errors:
            print(error)
        raise SystemExit(1)
    print("PASS")


if __name__ == "__main__":
    main()

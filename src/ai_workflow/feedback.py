"""Inspect exported metadata and measurements offline; never advance source state."""
from datetime import datetime, timezone
import math
import os
import re
from statistics import median
from urllib.parse import parse_qs, urlsplit

CATEGORIES = {"agentnative", "charts"}
DOC_HOST = os.environ.get("AI_WORKFLOW_DOC_HOST", "docs.example.com")
CHAT_HOST = os.environ.get("AI_WORKFLOW_CHAT_HOST", "chat.example.com")
METRICS = (
    "elapsed_minutes", "human_minutes", "wait_minutes", "rework_minutes",
    "review_rounds", "retries", "duplicate_actions", "rollbacks", "incidents",
)


def fields(value, expected, label):
    if not isinstance(value, dict) or set(value) != set(expected):
        raise ValueError(f"{label} 字段缺失或不在白名单内")


def choice(value, allowed, label):
    if not isinstance(value, str) or value not in allowed:
        raise ValueError(f"{label} 不在允许集合内")


def text(value, label):
    if not isinstance(value, str) or not value.strip() or len(value) > 128:
        raise ValueError(f"{label} 必须是非空短文本")


def timestamp(value, label):
    if not isinstance(value, str):
        raise ValueError(f"{label} 必须是带时区时间")
    try:
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise ValueError(f"{label} 时间格式错误") from None
    if result.tzinfo is None or result.utcoffset() is None:
        raise ValueError(f"{label} 缺少时区")
    try:
        return result.astimezone(timezone.utc)
    except (OverflowError, ValueError):
        raise ValueError(f"{label} 超出可归一化时间范围") from None


def reference(value, label):
    if not isinstance(value, str):
        raise ValueError(f"{label} 必须是受控文档链接")
    try:
        url = urlsplit(value)
        allowed = (
            url.scheme == "https" and not url.username and not url.password
            and url.port is None and not url.fragment
            and (
                (url.hostname == DOC_HOST
                 and re.fullmatch(r"/(?:docx|wiki|sheets)/[A-Za-z0-9]+", url.path)
                 and set(parse_qs(url.query, keep_blank_values=True)) <= {"sheet"})
                or (url.hostname == CHAT_HOST
                    and url.path == "/client/chat/open"
                    and set(parse_qs(url.query, keep_blank_values=True)) <= {"chat_id", "position"})
            )
        )
    except ValueError:
        allowed = False
    if not allowed:
        raise ValueError(f"{label} 不符合受控链接白名单")


def key(value, label, minimum=16):
    if not isinstance(value, str) or not re.fullmatch(rf"[a-f0-9]{{{minimum},64}}", value):
        raise ValueError(f"{label} 必须是匿名哈希或版本哈希")


def envelope(payload, kind, expected):
    fields(payload, expected, "输入")
    if type(payload["schema_version"]) is not int or payload["schema_version"] != 1:
        raise ValueError("不支持的 schema_version")
    choice(payload["kind"], {kind}, "kind")


def check_context(payload, as_of=None):
    envelope(payload, "context-refresh", {
        "schema_version", "kind", "work_category", "coverage", "search_reference", "sources",
    })
    choice(payload["work_category"], CATEGORIES, "work_category")
    reference(payload["search_reference"], "search_reference")
    fields(payload["coverage"], {"documents", "p2p", "group"}, "coverage")
    if not isinstance(payload["sources"], list):
        raise ValueError("sources 必须是列表")
    now = timestamp(as_of, "as_of") if as_of is not None else datetime.now(timezone.utc)
    coverage_reasons = {}
    for source_type, coverage in payload["coverage"].items():
        fields(coverage, {"status", "observed_at", "review_after"}, "coverage")
        choice(coverage["status"], {"COMPLETE", "NONE", "PARTIAL", "BLOCKED"}, "coverage.status")
        observed = timestamp(coverage["observed_at"], "coverage.observed_at")
        review = timestamp(coverage["review_after"], "coverage.review_after")
        if observed > now or review < observed:
            raise ValueError("覆盖检查时间超前或复审时间早于检查时间")
        coverage_reasons[source_type] = ["REVIEW_EXPIRED"] if review <= now else []
    checked, seen, source_types = [], set(), set()
    for source in payload["sources"]:
        fields(source, {
            "source_key", "source_type", "source_ref", "source_revision", "background_revision",
            "observed_at", "review_after",
        }, "source")
        key(source["source_key"], "source_key")
        if source["source_key"] in seen:
            raise ValueError("来源检查点重复")
        seen.add(source["source_key"])
        choice(source["source_type"], {"documents", "p2p", "group"}, "source_type")
        source_types.add(source["source_type"])
        reference(source["source_ref"], "source_ref")
        text(source["source_revision"], "source_revision")
        text(source["background_revision"], "background_revision")
        observed = timestamp(source["observed_at"], "observed_at")
        review = timestamp(source["review_after"], "review_after")
        if observed > now or review < observed:
            raise ValueError("来源检查时间超前或复审时间早于检查时间")
        reasons = []
        if review <= now:
            reasons.append("REVIEW_EXPIRED")
        if source["source_revision"] != source["background_revision"]:
            reasons.append("REVISION_CHANGED")
        checked.append({"source_key": source["source_key"], "reasons": reasons})
    for source_type, coverage in payload["coverage"].items():
        if coverage["status"] == "COMPLETE" and source_type not in source_types:
            raise ValueError("COMPLETE 覆盖缺少对应来源检查点")
        if coverage["status"] == "NONE" and source_type in source_types:
            raise ValueError("NONE 覆盖不能同时存在对应来源绑定")
    incomplete = any(v["status"] in {"PARTIAL", "BLOCKED"} for v in payload["coverage"].values())
    status = "INCOMPLETE" if incomplete else (
        "REFRESH_REQUIRED" if (any(item["reasons"] for item in checked)
                               or any(coverage_reasons.values())) else "FRESH"
    )
    return {
        "kind": "offline-context-check", "work_category": payload["work_category"],
        "as_of": now.isoformat(), "metadata_status": status,
        "coverage": payload["coverage"], "coverage_reasons": coverage_reasons, "sources": checked,
        "semantic_review": "REQUIRED", "watermark_advanced": False,
    }


def number(value, name):
    if value is None:
        return
    if type(value) not in (int, float):
        raise ValueError(f"{name} 必须是非负数或 null")
    if not 0 <= value <= 1e12 or (not name.endswith("_minutes") and type(value) is not int):
        raise ValueError(f"{name} 数值无效")


def statistics(values):
    observed = sorted(value for value in values if value is not None)
    count = len(observed)
    if not count:
        return {"observed": 0, "missing": len(values), "sum": None, "median": None, "p95": None}
    position = (count - 1) * 0.95
    lower, upper = math.floor(position), math.ceil(position)
    p95 = observed[lower] + (observed[upper] - observed[lower]) * (position - lower)
    return {
        "observed": count, "missing": len(values) - count, "sum": sum(observed),
        "median": median(observed), "p95": p95,
    }


def measure(payload, as_of=None):
    envelope(payload, "delivery-measurements", {
        "schema_version", "kind", "window_start", "window_end", "records",
    })
    start = timestamp(payload["window_start"], "window_start")
    end = timestamp(payload["window_end"], "window_end")
    if start >= end or not isinstance(payload["records"], list):
        raise ValueError("统计窗口或 records 无效")
    now = timestamp(as_of, "as_of") if as_of is not None else datetime.now(timezone.utc)
    groups, seen, excluded = {}, set(), 0
    for record in payload["records"]:
        # A v1 record without a request timestamp still supports intake-to-checkpoint metrics.
        if isinstance(record, dict):
            record = {"requested_at": None, **record}
        fields(record, {
            "task_key", "work_category", "scope", "risk", "skill_version", "sample_kind",
            "outcome", "evidence_ref", "requested_at", "finished_at", *METRICS,
        }, "record")
        key(record["task_key"], "task_key")
        if record["task_key"] in seen:
            raise ValueError("同一交付单元重复记录，须先按原正本合并")
        seen.add(record["task_key"])
        choice(record["work_category"], CATEGORIES, "work_category")
        choice(record["scope"], {"LOCAL_PACKAGE", "NON_PRODUCTION", "MERGE", "RELEASE"}, "scope")
        choice(record["risk"], {"LOW", "MEDIUM", "HIGH"}, "risk")
        key(record["skill_version"], "skill_version", 7)
        choice(record["sample_kind"], {"REAL", "LOCAL", "SYNTHETIC"}, "sample_kind")
        choice(record["outcome"], {"PASS", "FAIL", "BLOCKED"}, "outcome")
        reference(record["evidence_ref"], "evidence_ref")
        finished = timestamp(record["finished_at"], "finished_at")
        requested = record["requested_at"]
        if requested is not None:
            requested = timestamp(requested, "requested_at")
            if requested > finished:
                raise ValueError("提出需求晚于测量截止时间")
        record["request_to_finish"] = (
            (finished - requested).total_seconds() / 60 if requested is not None else None
        )
        if finished > now:
            raise ValueError("测量截止晚于检查时点")
        if not start <= finished < end:
            raise ValueError("记录检查点不在统计窗口内")
        for name in METRICS:
            number(record[name], name)
        wait, elapsed = record["wait_minutes"], record["elapsed_minutes"]
        if wait is not None and elapsed is not None and wait > elapsed:
            raise ValueError("wait_minutes 不能超过 elapsed_minutes")
        if record["sample_kind"] != "REAL":
            excluded += 1
            continue
        group = tuple(record[name] for name in ("work_category", "scope", "risk", "skill_version"))
        groups.setdefault(group, []).append(record)
    output = []
    for group, records in sorted(groups.items()):
        output.append({
            **dict(zip(("work_category", "scope", "risk", "skill_version"), group)),
            "sample_count": len(records),
            "outcomes": {state: sum(r["outcome"] == state for r in records)
                         for state in ("PASS", "FAIL", "BLOCKED")},
            "completed_elapsed_minutes": statistics([r["request_to_finish"] for r in records
                                                     if r["outcome"] == "PASS"]),
            "metrics": {name: statistics([r[name] for r in records]) for name in METRICS},
        })
    return {
        "kind": "offline-delivery-measurements",
        "status": "DESCRIPTIVE_ONLY" if output else "NO_REAL_SAMPLES",
        "as_of": now.isoformat(),
        "window_start": start.isoformat(), "window_end": end.isoformat(),
        "excluded_samples": excluded, "groups": output,
        "evidence_verified": False, "improvement_claim": "NOT_ESTABLISHED",
    }

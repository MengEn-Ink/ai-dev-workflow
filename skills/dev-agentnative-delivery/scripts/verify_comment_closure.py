#!/usr/bin/env python3
"""校验事件复核或严格三循环模式的 MR 评论闭环证据。"""

from __future__ import annotations

import argparse
import datetime
import json
import sys
from pathlib import Path
from typing import Any


REQUIRED_FIELDS = {
    "captured_at",
    "target_sha",
    "head_sha",
    "merge_base_sha",
    "has_conflicts",
    "mr_version",
    "mr_updated_at",
    "thread_summary_open",
    "all_query_root_open",
    "open_query_total",
    "open_thread_ids",
    "comments_complete",
    "comment_count",
    "comment_watermark",
    "review_status",
    "review_commit",
    "review_blocking",
    "review_watermark",
    "checks_complete",
    "checks_pending",
    "checks_failed",
    "checks_watermark",
    "activity_watermark",
}

STABLE_FIELDS = REQUIRED_FIELDS - {"captured_at"}

ACCEPTED_REVIEWS = {"approved", "passed", "dismissed_confirmed"}

SETTLE_FIELDS = {
    "settled_at",
    "quiet_since",
    "elapsed_seconds",
    "watermarks_unchanged",
    "activity_watermark",
    "comment_watermark",
    "review_watermark",
    "checks_watermark",
    "open_query_total",
    "checks_pending",
    "checks_failed",
}

MIN_SETTLE_SECONDS = 60


def fail(errors: list[str], message: str) -> None:
    errors.append(message)


def validate_snapshot(snapshot: Any, index: int, errors: list[str]) -> None:
    prefix = f"snapshot[{index}]"
    if not isinstance(snapshot, dict):
        fail(errors, f"{prefix} 必须是对象")
        return

    missing = sorted(REQUIRED_FIELDS - snapshot.keys())
    if missing:
        fail(errors, f"{prefix} 缺少字段: {', '.join(missing)}")
        return

    if not isinstance(snapshot["target_sha"], str) or not snapshot["target_sha"].strip():
        fail(errors, f"{prefix}.target_sha 不能为空")
    if not isinstance(snapshot["head_sha"], str) or not snapshot["head_sha"].strip():
        fail(errors, f"{prefix}.head_sha 不能为空")
    if snapshot["merge_base_sha"] != snapshot["target_sha"]:
        fail(errors, f"{prefix} source 未 rebase 到最新 target")
    if snapshot["has_conflicts"] is not False:
        fail(errors, f"{prefix}.has_conflicts 必须为 false")
    if snapshot["review_commit"] != snapshot["head_sha"]:
        fail(errors, f"{prefix} review_commit 未绑定最终 head")

    counts = ("thread_summary_open", "all_query_root_open", "open_query_total", "checks_pending", "checks_failed")
    for field in counts:
        if type(snapshot[field]) is not int or snapshot[field] != 0:
            fail(errors, f"{prefix}.{field} 必须为 0，实际为 {snapshot[field]!r}")

    if snapshot["open_thread_ids"] != []:
        fail(errors, f"{prefix}.open_thread_ids 必须为空")
    if snapshot["comments_complete"] is not True:
        fail(errors, f"{prefix}.comments_complete 必须为 true")
    if type(snapshot["comment_count"]) is not int or snapshot["comment_count"] < 0:
        fail(errors, f"{prefix}.comment_count 必须是非负整数")

    review_status = str(snapshot["review_status"]).lower()
    if review_status not in ACCEPTED_REVIEWS:
        fail(errors, f"{prefix}.review_status 未闭环: {review_status}")
    if snapshot["review_blocking"] is not False:
        fail(errors, f"{prefix}.review_blocking 必须为 false")

    if snapshot["checks_complete"] is not True:
        fail(errors, f"{prefix}.checks_complete 必须为 true")

    for field in (
        "captured_at",
        "mr_version",
        "mr_updated_at",
        "comment_watermark",
        "review_watermark",
        "checks_watermark",
        "activity_watermark",
    ):
        value = snapshot[field]
        if type(value) not in (str, int) or str(value).strip() == "":
            fail(errors, f"{prefix}.{field} 不能为空")


def validate_stability(snapshots: list[dict[str, Any]], errors: list[str]) -> None:
    baseline = snapshots[0]
    for index, snapshot in enumerate(snapshots[1:], start=2):
        for field in sorted(STABLE_FIELDS):
            if snapshot.get(field) != baseline.get(field):
                fail(errors, f"snapshot[{index}].{field} 与 snapshot[1] 不一致: "
                     f"{snapshot.get(field)!r} != {baseline.get(field)!r}")

    captured = [parse_time(item.get("captured_at")) for item in snapshots]
    if any(value is None for value in captured):
        fail(errors, "captured_at 必须是带时区的有效时间")
    elif any(left >= right for left, right in zip(captured, captured[1:])):
        fail(errors, "各次 captured_at 必须严格递增且互不相同")


def parse_time(value: Any) -> datetime.datetime | None:
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.datetime.fromisoformat(value.replace("Z", "+00:00"))
        return parsed if parsed.utcoffset() is not None else None
    except ValueError:
        return None


def validate_settle(
    payload: dict[str, Any], snapshots: list[dict[str, Any]], errors: list[str]
) -> None:
    settle = payload.get("settle")
    if not isinstance(settle, dict):
        fail(errors, "缺少 settle 事后观察块：三个循环不能证明扫描完成后 60 秒内没有新事件")
        return

    missing = sorted(SETTLE_FIELDS - settle.keys())
    if missing:
        fail(errors, f"settle 缺少字段: {', '.join(missing)}")
        return

    if settle["watermarks_unchanged"] is not True:
        fail(errors, "settle.watermarks_unchanged 必须为 true")

    elapsed = settle["elapsed_seconds"]
    if type(elapsed) not in (int, float) or not MIN_SETTLE_SECONDS <= elapsed < float("inf"):
        fail(errors, f"settle.elapsed_seconds 必须 >= {MIN_SETTLE_SECONDS}，实际为 {elapsed!r}")

    final = snapshots[-1]
    for field in ("activity_watermark", "comment_watermark", "review_watermark", "checks_watermark"):
        if type(settle[field]) is not type(final[field]) or settle[field] != final[field]:
            fail(errors, f"settle.{field} 与循环 3 不一致，观察期内发生活动")

    for field in ("open_query_total", "checks_pending", "checks_failed"):
        if type(settle[field]) is not int or settle[field] != 0:
            fail(errors, f"settle.{field} 必须为 0，实际为 {settle[field]!r}")

    settled = parse_time(settle["settled_at"])
    captured = parse_time(final["captured_at"])
    quiet = parse_time(settle["quiet_since"])
    if settled is None or captured is None or quiet is None:
        fail(errors, "settle.settled_at / quiet_since 或循环 3 captured_at 无法解析为时间")
        return
    if settled <= captured:
        fail(errors, "settle.settled_at 必须晚于循环 3 快照时间")
    if (settled - max(captured, quiet)).total_seconds() < MIN_SETTLE_SECONDS:
        fail(errors, "settle 观察间隔不足 60 秒")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="校验事件复核（两次无固定等待）或严格模式（三次加 settle）的 MR 闭环"
    )
    parser.add_argument("evidence", type=Path, help="包含 snapshots 数组的 JSON 文件")
    args = parser.parse_args()

    try:
        payload = json.loads(args.evidence.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"FAIL: 无法读取证据文件: {exc}", file=sys.stderr)
        return 2

    if not isinstance(payload, dict):
        print("FAIL: evidence 必须是对象", file=sys.stderr)
        return 1
    # Old evidence retains its original three-scan/settle contract.
    policy = payload.get("policy", "strict")
    if policy not in ("event", "strict"):
        print("FAIL: evidence.policy 必须是 event 或 strict", file=sys.stderr)
        return 1
    required_count = 2 if policy == "event" else 3
    snapshots = payload.get("snapshots")
    if not isinstance(snapshots, list) or len(snapshots) != required_count:
        print(f"FAIL: {policy} 模式必须恰好包含 {required_count} 个独立快照", file=sys.stderr)
        return 1

    errors: list[str] = []
    for index, snapshot in enumerate(snapshots, start=1):
        validate_snapshot(snapshot, index, errors)

    if not errors:
        validate_stability(snapshots, errors)
    if not errors and policy == "strict":
        validate_settle(payload, snapshots, errors)

    if errors:
        print("FAIL: 评论闭环证据未通过", file=sys.stderr)
        for error in errors:
            print(f"- {error}", file=sys.stderr)
        return 1

    final = snapshots[-1]
    print(
        f"PASS: 评论闭环证据稳定 policy={policy} scans={required_count} "
        f"head={final['head_sha']} version={final['mr_version']} "
        f"comments={final['comment_count']} review={final['review_status']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

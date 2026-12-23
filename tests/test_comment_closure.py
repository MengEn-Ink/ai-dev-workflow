"""Exercise closure policies through the public evidence validator."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "skills/dev-agentnative-delivery/scripts/verify_comment_closure.py"


class CommentClosureTest(unittest.TestCase):
    def setUp(self):
        self.snapshot = {
            "captured_at": "2026-11-25T10:00:00+00:00",
            "target_sha": "target", "head_sha": "head", "merge_base_sha": "target",
            "has_conflicts": False, "mr_version": "4",
            "mr_updated_at": "2026-11-25T09:59:00+00:00",
            "thread_summary_open": 0, "all_query_root_open": 0, "open_query_total": 0,
            "open_thread_ids": [], "comments_complete": True, "comment_count": 5,
            "comment_watermark": "comments", "review_status": "passed",
            "review_commit": "head", "review_blocking": False, "review_watermark": "review",
            "checks_complete": True, "checks_pending": 0, "checks_failed": 0,
            "checks_watermark": "checks", "activity_watermark": "activity",
        }

    def evidence(self, policy="event", count=2):
        snapshots = [deepcopy(self.snapshot) for _ in range(count)]
        for index, snapshot in enumerate(snapshots):
            snapshot["captured_at"] = f"2026-11-25T10:00:0{index}+00:00"
        value = {"snapshots": snapshots}
        if policy is not None:
            value["policy"] = policy
        return value

    def settle(self, payload):
        payload["settle"] = {
            "settled_at": "2026-11-25T10:01:02+00:00",
            "quiet_since": "2026-11-25T09:59:00+00:00", "elapsed_seconds": 60,
            "watermarks_unchanged": True,
            **{key: self.snapshot[key] for key in (
                "activity_watermark", "comment_watermark", "review_watermark",
                "checks_watermark", "open_query_total", "checks_pending", "checks_failed")},
        }
        return payload

    def run_cli(self, payload):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "evidence.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            return subprocess.run([sys.executable, str(CLI), str(path)],
                                  capture_output=True, text=True, check=False)

    def assert_result(self, payload, passed):
        result = self.run_cli(payload)
        self.assertEqual(result.returncode == 0, passed, result.stdout + result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_event_two_fresh_scans_need_no_fixed_wait(self):
        self.assert_result(self.evidence(), True)

    def test_strict_policy_keeps_three_scans_and_settle(self):
        self.assert_result(self.settle(self.evidence("strict", 3)), True)
        self.assert_result(self.evidence("strict", 3), False)
        self.assert_result(self.settle(self.evidence("strict", 2)), False)

    def test_legacy_evidence_is_not_silently_downgraded(self):
        self.assert_result(self.settle(self.evidence(None, 3)), True)
        self.assert_result(self.evidence(None, 3), False)
        self.assert_result(self.evidence(None, 2), False)

    def test_unknown_policy_and_wrong_scan_counts_fail(self):
        for policy, count in (("quick", 2), ("event", 1), ("event", 3)):
            with self.subTest(policy=policy, count=count):
                self.assert_result(self.evidence(policy, count), False)

    def test_new_comment_or_incomplete_pagination_blocks(self):
        for key, value in (
            ("thread_summary_open", 1), ("all_query_root_open", 1),
            ("open_query_total", 1), ("open_thread_ids", ["new"]),
            ("comments_complete", False),
        ):
            payload = self.evidence()
            payload["snapshots"][-1][key] = value
            with self.subTest(key=key):
                self.assert_result(payload, False)

    def test_review_or_ci_blockers_are_not_optimized_away(self):
        for key, value in (
            ("review_status", "disapproved"), ("review_blocking", True),
            ("review_commit", "previous-head"), ("checks_pending", 1),
            ("checks_failed", 1), ("checks_complete", False),
        ):
            payload = self.evidence()
            payload["snapshots"][-1][key] = value
            with self.subTest(key=key):
                self.assert_result(payload, False)

    def test_identity_and_activity_drift_invalidate_closure(self):
        for key in ("head_sha", "target_sha", "mr_version", "mr_updated_at",
                    "comment_watermark", "review_watermark", "checks_watermark",
                    "activity_watermark"):
            payload = self.evidence()
            payload["snapshots"][-1][key] = "changed"
            with self.subTest(key=key):
                self.assert_result(payload, False)

    def test_missing_fields_cannot_be_filled_as_zero(self):
        payload = self.evidence()
        del payload["snapshots"][-1]["open_query_total"]
        self.assert_result(payload, False)

    def test_duplicated_reversed_or_invalid_times_fail(self):
        for captured in ("2026-11-25T10:00:00+00:00", "2026-11-25T09:59:59+00:00",
                         "invalid", "2026-11-25T10:00:01"):
            payload = self.evidence()
            payload["snapshots"][-1]["captured_at"] = captured
            with self.subTest(captured=captured):
                self.assert_result(payload, False)

    def test_strict_short_or_changed_settle_fails(self):
        for key, value in (("elapsed_seconds", 59), ("watermarks_unchanged", False),
                           ("activity_watermark", "changed"),
                           ("settled_at", "2026-11-25T10:00:03+00:00")):
            payload = self.settle(self.evidence("strict", 3))
            payload["settle"][key] = value
            with self.subTest(key=key):
                self.assert_result(payload, False)

    def test_snapshot_counts_and_watermarks_do_not_accept_booleans(self):
        for key, value in (("comment_count", True), ("checks_pending", False),
                           ("thread_summary_open", 0.0), ("review_watermark", False)):
            with self.subTest(key=key):
                payload = self.evidence()
                for snap in payload["snapshots"]:
                    snap[key] = value
                self.assert_result(payload, False)

    def test_invalid_observation_numbers_fail(self):
        for key, value in (("elapsed_seconds", float("nan")), ("elapsed_seconds", float("inf")),
                           ("checks_failed", False)):
            with self.subTest(key=key, value=value):
                payload = self.settle(self.evidence("strict", 3))
                payload["settle"][key] = value
                self.assert_result(payload, False)

    def test_non_object_payload_fails_without_crashing(self):
        self.assert_result([], False)


if __name__ == "__main__":
    unittest.main()

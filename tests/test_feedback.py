"""Exercise offline feedback commands with fixed time and independent samples."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
REF = "https://docs.example.com/docx/EXAMPLE"
AS_OF = "2026-11-24T12:00:00+00:00"


def context():
    return {
        "schema_version": 1, "kind": "context-refresh", "work_category": "charts",
        "coverage": {
            name: {"status": status, "observed_at": "2026-11-24T11:00:00Z",
                   "review_after": "2026-11-25T11:00:00Z"}
            for name, status in [("documents", "COMPLETE"), ("p2p", "NONE"), ("group", "NONE")]
        },
        "search_reference": REF,
        "sources": [{
            "source_key": "0000000000000000", "source_type": "documents", "source_ref": REF,
            "source_revision": "78", "background_revision": "78",
            "observed_at": "2026-11-24T11:00:00+00:00",
            "review_after": "2026-11-25T11:00:00+00:00",
        }],
    }


def measurements():
    return {
        "schema_version": 1, "kind": "delivery-measurements",
        "window_start": "2026-11-01T00:00:00+00:00",
        "window_end": "2026-12-01T00:00:00+00:00",
        "records": [{
            "task_key": "0000000000000000", "work_category": "charts",
            "scope": "LOCAL_PACKAGE", "risk": "LOW", "skill_version": "ebf8a6c",
            "sample_kind": "REAL", "outcome": "PASS", "evidence_ref": REF,
            "finished_at": AS_OF, "elapsed_minutes": 0, "human_minutes": None,
            "wait_minutes": None, "rework_minutes": None, "review_rounds": 0,
            "retries": 0, "duplicate_actions": 0, "rollbacks": None, "incidents": None,
        }],
    }


class FeedbackTest(unittest.TestCase):
    def cli(self, command, payload, *args):
        if command == "measure" and "--as-of" not in args:
            args = (*args, "--as-of", AS_OF)
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "input.json"
            source.write_text(json.dumps(payload), encoding="utf-8")
            before = source.read_bytes()
            result = subprocess.run(
                [sys.executable, str(ROOT / "scripts/workflow.py"), command,
                 "--input", str(source), "--format", "json", *args],
                capture_output=True, text=True,
            )
            self.assertEqual(source.read_bytes(), before)
            return result

    def output(self, command, payload, *args):
        result = self.cli(command, payload, *args)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_context_fresh_is_metadata_only(self):
        result = self.output("context-check", context(), "--as-of", AS_OF)
        self.assertEqual(result["metadata_status"], "FRESH")
        self.assertEqual(result["semantic_review"], "REQUIRED")
        self.assertFalse(result["watermark_advanced"])

    def test_context_expired_changed_and_incomplete_are_not_fresh(self):
        for field, value, expected in [
            ("review_after", AS_OF, "REFRESH_REQUIRED"),
            ("background_revision", "77", "REFRESH_REQUIRED"),
        ]:
            payload = context()
            payload["sources"][0][field] = value
            self.assertEqual(self.output("context-check", payload, "--as-of", AS_OF)
                             ["metadata_status"], expected)
        payload = context()
        payload["coverage"]["group"]["status"] = "PARTIAL"
        self.assertEqual(self.output("context-check", payload, "--as-of", AS_OF)
                         ["metadata_status"], "INCOMPLETE")

    def test_context_rejects_future_naive_empty_and_unknown_metadata(self):
        variants = []
        for field, value in [("observed_at", "2027-01-01T00:00:00Z"),
                             ("observed_at", "2026-11-24T11:00:00"),
                             ("review_after", "2026-11-23T11:00:00Z"),
                             ("source_ref", "https://example.invalid/private")]:
            payload = context()
            payload["sources"][0][field] = value
            variants.append(payload)
        payload = context()
        payload["sources"] = []
        variants.append(payload)
        payload = context()
        payload["private_raw"] = "DO_NOT_PRINT_PRIVATE_TEXT"
        variants.append(payload)
        for payload in variants:
            result = self.cli("context-check", payload, "--as-of", AS_OF)
            self.assertNotEqual(result.returncode, 0)
            self.assertNotIn("Traceback", result.stderr)
            self.assertNotIn("DO_NOT_PRINT_PRIVATE_TEXT", result.stderr)

    def test_none_coverage_cannot_have_bound_sources(self):
        payload = context()
        payload["coverage"]["documents"]["status"] = "NONE"
        result = self.cli("context-check", payload, "--as-of", AS_OF)
        self.assertNotEqual(result.returncode, 0)

    def test_none_search_is_not_fresh_forever(self):
        payload = context()
        for coverage in payload["coverage"].values():
            coverage["status"] = "NONE"
        payload["sources"] = []
        result = self.output("context-check", payload, "--as-of", "2099-01-01T00:00:00Z")
        self.assertEqual(result["metadata_status"], "REFRESH_REQUIRED")

    def test_timestamp_normalization_overflow_is_a_validation_error(self):
        for date in ["0001-01-01T00:00:00+14:00", "9999-12-31T23:59:59-14:00"]:
            payload = context()
            payload["sources"][0]["observed_at"] = date
            result = self.cli("context-check", payload, "--as-of", AS_OF)
            self.assertNotEqual(result.returncode, 0)
            self.assertNotIn("Traceback", result.stderr)

    def test_file_read_failure_does_not_echo_input_path(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "DO_NOT_PRINT_PRIVATE_CUSTOMER_TOKEN.json"
            result = subprocess.run(
                [sys.executable, str(ROOT / "scripts/workflow.py"), "measure",
                 "--input", str(path)], capture_output=True, text=True,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertNotIn("DO_NOT_PRINT", result.stderr)
            self.assertNotIn(temp, result.stderr)

    def test_metrics_null_is_not_zero_and_percentiles_use_raw_samples(self):
        payload = measurements()
        other = copy.deepcopy(payload["records"][0])
        other.update(task_key="1111111111111111", elapsed_minutes=100)
        payload["records"].append(other)
        result = self.output("measure", payload)
        group = result["groups"][0]
        self.assertEqual(group["sample_count"], 2)
        elapsed = group["metrics"]["elapsed_minutes"]
        self.assertEqual(elapsed["sum"], 100)
        self.assertEqual(elapsed["median"], 50)
        self.assertEqual(elapsed["p95"], 95)
        human = group["metrics"]["human_minutes"]
        self.assertEqual(human["observed"], 0)
        self.assertEqual(human["missing"], 2)
        self.assertIsNone(human["sum"])

    def test_delivery_time_excludes_failed_and_blocked_checkpoints_but_counts_them(self):
        payload = measurements()
        first = payload["records"][0]
        first.update(requested_at="2026-11-24T10:20:00Z", elapsed_minutes=90)
        for i, (outcome, minutes) in enumerate([("FAIL", 2), ("BLOCKED", 1), ("PASS", 12)], 1):
            payload["records"].append(dict(first, task_key=f"{i:016x}", outcome=outcome,
                                           elapsed_minutes=minutes))
        del payload["records"][-1]["requested_at"]  # Legacy record, despite a known intake duration.
        group = self.output("measure", payload)["groups"][0]
        self.assertEqual(group["outcomes"], {"PASS": 2, "FAIL": 1, "BLOCKED": 1})
        self.assertEqual(group["metrics"]["elapsed_minutes"]["median"], 7)
        self.assertEqual(group["completed_elapsed_minutes"],
                         {"observed": 1, "missing": 1, "sum": 100, "median": 100, "p95": 100})
        first["outcome"] = "BLOCKED"
        payload["records"].pop()
        self.assertIsNone(self.output("measure", payload)["groups"][0]["completed_elapsed_minutes"]["p95"])

    def test_request_time_can_precede_window_but_not_follow_checkpoint(self):
        payload = measurements()
        row = payload["records"][0]
        row["requested_at"] = "2026-10-31T20:00:00+08:00"
        self.assertEqual(self.output("measure", payload)["groups"][0]
                         ["completed_elapsed_minutes"]["median"], 24 * 24 * 60)
        row["requested_at"] = "2026-11-24T20:00:00+08:00"
        self.assertEqual(self.output("measure", payload)["groups"][0]["completed_elapsed_minutes"]["sum"], 0)
        row["requested_at"] = "2026-11-24T20:00:01+08:00"
        self.assertNotEqual(self.cli("measure", payload).returncode, 0)
        row["requested_at"] = None
        self.assertEqual(self.output("measure", payload)["groups"][0]["completed_elapsed_minutes"]["missing"], 1)

    def test_wait_cannot_exceed_elapsed_but_person_minutes_can(self):
        payload = measurements()
        row = payload["records"][0]
        row.update(elapsed_minutes=10, wait_minutes=10, human_minutes=30)
        self.output("measure", payload)
        row["wait_minutes"] = 11
        self.assertNotEqual(self.cli("measure", payload).returncode, 0)
        row["elapsed_minutes"] = None
        self.output("measure", payload)

    def test_metrics_separate_category_scope_risk_and_version(self):
        payload = measurements()
        for index, patch in enumerate([
            {"work_category": "agentnative"}, {"scope": "NON_PRODUCTION"},
            {"risk": "HIGH"}, {"skill_version": "824fdd0"},
        ]):
            other = copy.deepcopy(payload["records"][0])
            other.update(task_key=f"{index + 1:016x}", **patch)
            payload["records"].append(other)
        self.assertEqual(len(self.output("measure", payload)["groups"]), 5)

    def test_metrics_local_and_synthetic_do_not_become_real_samples(self):
        for kind in ["LOCAL", "SYNTHETIC"]:
            payload = measurements()
            payload["records"][0]["sample_kind"] = kind
            result = self.output("measure", payload)
            self.assertEqual(result["status"], "NO_REAL_SAMPLES")
            self.assertEqual(result["excluded_samples"], 1)
            self.assertEqual(result["groups"], [])

    def test_metrics_reject_duplicates_numbers_time_and_sensitive_fields(self):
        variants = []
        payload = measurements()
        payload["records"].append(copy.deepcopy(payload["records"][0]))
        variants.append(payload)
        for field, value in [("elapsed_minutes", -1), ("human_minutes", True),
                             ("elapsed_minutes", float("nan")), ("retries", 1.5),
                             ("finished_at", "2026-12-02T00:00:00Z"),
                             ("evidence_ref", REF + "?access_token=DO_NOT_PRINT"),
                             ("raw_content", "DO_NOT_PRINT_PRIVATE_TEXT")]:
            payload = measurements()
            payload["records"][0][field] = value
            variants.append(payload)
        for payload in variants:
            result = self.cli("measure", payload)
            self.assertNotEqual(result.returncode, 0)
            self.assertNotIn("Traceback", result.stderr)
            self.assertNotIn("DO_NOT_PRINT", result.stdout + result.stderr)

    def test_future_real_measurement_is_rejected_at_fixed_check_time(self):
        payload = measurements()
        payload["window_start"] = "2099-11-01T00:00:00Z"
        payload["window_end"] = "2099-12-01T00:00:00Z"
        payload["records"][0]["finished_at"] = "2099-11-24T12:00:00Z"
        result = self.cli("measure", payload, "--as-of", AS_OF)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("测量截止晚于检查时点", result.stderr)


if __name__ == "__main__":
    unittest.main()

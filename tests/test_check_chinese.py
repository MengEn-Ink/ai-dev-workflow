from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SKILL = Path(__file__).resolve().parents[1] / "skills" / "dev-agent-docs"
SCRIPT = SKILL / "scripts" / "check_chinese.py"


class CheckChineseTest(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)
        self.draft = self.directory / "draft.md"

    def run_scan(self, text: str, *options: str) -> subprocess.CompletedProcess[str]:
        self.draft.write_text(text, encoding="utf-8")
        return subprocess.run(
            [sys.executable, str(SCRIPT), *options, str(self.draft)],
            capture_output=True,
            text=True,
            check=False,
        )

    def test_reports_chinese_punctuation_with_original_position(self) -> None:
        result = self.run_scan("# 进度\n\n本地通过,预发未运行。\n", "--json")
        self.assertEqual(1, result.returncode, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(
            [(3, 5, "halfwidth-punctuation", "error")],
            [(item["line"], item["column"], item["code"], item["severity"])
             for item in report["findings"]],
        )
        self.assertEqual(str(self.draft), report["findings"][0]["file"])
        self.assertEqual("# 进度\n\n本地通过,预发未运行。\n",
                         self.draft.read_text(encoding="utf-8"))

    def test_checks_colon_parentheses_and_sentence_period(self) -> None:
        result = self.run_scan("结果:本地通过(预发未验)。稍后确认.\n", "--json")
        self.assertEqual(1, result.returncode, result.stderr)
        self.assertEqual(4, len(json.loads(result.stdout)["findings"]))

    def test_english_numbers_identifiers_and_urls_remain_intact(self) -> None:
        text = (
            "本地 12 项通过，窗口为 2026-11-24，数值为 12.5%，时间为 12:30。\n"
            "接口 export_rows，路径 /tmp/draft.md，版本 v1.2.3。\n"
            "See API docs: https://example.invalid/api?q=a,b&ratio=1:2.\n"
            "[依据](https://example.invalid/api?q=a,b&ratio=1:2)已核对。\n"
            "链接 https://example.invalid/api?q=a,b，预发未运行。\n"
        )
        result = self.run_scan(text, "--json")
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual([], json.loads(result.stdout)["findings"])

    def test_protects_fenced_code_inline_code_and_quotations(self) -> None:
        text = (
            "````python\nprint('你好,世界!')\n```\n````\n"
            "~~~text\n结果:未验。\n~~~\n"
            "命令 `结果:未验。`，标识 ``中文,示例``。\n"
            "原话：“你好,世界!”。保留「结果:未验」和 \"今天,先别发\"。\n"
            "> 原文：今天,先别发。\n"
            "\n后续正文,需要检查。\n"
        )
        result = self.run_scan(text, "--json")
        self.assertEqual(1, result.returncode, result.stderr)
        findings = json.loads(result.stdout)["findings"]
        self.assertEqual([(12, 5)], [(item["line"], item["column"]) for item in findings])

    def test_unclosed_code_fence_protects_the_remaining_literal(self) -> None:
        result = self.run_scan("```text\n中文,示例\n", "--json")
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual([], json.loads(result.stdout)["findings"])

    def test_markdown_table_cells_are_checked_but_syntax_is_preserved(self) -> None:
        result = self.run_scan(
            "| 场景 | 结果 |\n|---|---|\n| 导出 | 本地通过,预发未验。 |\n", "--json"
        )
        self.assertEqual(1, result.returncode, result.stderr)
        self.assertEqual(3, json.loads(result.stdout)["findings"][0]["line"])

    def test_frontmatter_and_ordered_list_markers_are_protected(self) -> None:
        result = self.run_scan(
            "---\nname: sample\ndescription: 中文说明。\n---\n\n"
            "1. 本地通过。\n2) 预发未验。\n3. 后续正文,需要检查。\n", "--json"
        )
        self.assertEqual(1, result.returncode, result.stderr)
        findings = json.loads(result.stdout)["findings"]
        self.assertEqual([(8, 8)], [(item["line"], item["column"]) for item in findings])

    def test_separate_list_items_do_not_merge_into_a_long_paragraph(self) -> None:
        result = self.run_scan(
            "".join(f"{index}. " + "本地通过，预发未验。" * 4 + "\n"
                    for index in range(1, 7)),
            "--json",
        )
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual([], json.loads(result.stdout)["findings"])

    def test_style_and_paragraph_hints_do_not_fail_the_check(self) -> None:
        text = "值得注意的是，预发还没运行。\n\n" + "本地检查已完成，预发仍需核对。" * 20 + "\n"
        result = self.run_scan(text, "--json")
        self.assertEqual(0, result.returncode, result.stderr)
        findings = json.loads(result.stdout)["findings"]
        self.assertEqual({"stock-phrase", "long-paragraph"}, {item["code"] for item in findings})
        self.assertTrue(all(item["severity"] == "hint" for item in findings))

    def test_multiple_inputs_are_all_checked(self) -> None:
        clean = self.directory / "clean.md"
        clean.write_text("预发尚未运行。\n", encoding="utf-8")
        result = self.run_scan("预发,未验。\n", "--json", str(clean))
        self.assertEqual(1, result.returncode, result.stderr)
        self.assertEqual([str(clean), str(self.draft)], json.loads(result.stdout)["files"])

    def test_missing_or_invalid_utf8_input_returns_usage_error(self) -> None:
        for name, contents in (("missing.md", None), ("invalid.md", b"\xff\xfe")):
            with self.subTest(name=name):
                path = self.directory / name
                if contents is not None:
                    path.write_bytes(contents)
                result = subprocess.run(
                    [sys.executable, str(SCRIPT), str(path)],
                    capture_output=True, text=True, check=False,
                )
                self.assertEqual(2, result.returncode)
                self.assertIn(name, result.stderr)
                self.assertNotIn("Traceback", result.stderr)

    def test_text_output_locates_issue_without_claiming_semantic_validation(self) -> None:
        result = self.run_scan("预发,未验。\n")
        self.assertEqual(1, result.returncode, result.stderr)
        self.assertIn(f"{self.draft}:1:3", result.stdout)
        self.assertIn("halfwidth-punctuation", result.stdout)
        self.assertNotIn("保真通过", result.stdout)

    def test_script_runs_in_isolation_without_external_skill_or_packages(self) -> None:
        isolated = self.directory / "check_chinese.py"
        shutil.copyfile(SCRIPT, isolated)
        self.draft.write_text("本地 12 项通过。预发未运行。\n", encoding="utf-8")
        result = subprocess.run(
            [sys.executable, "-I", str(isolated), "--json", str(self.draft)],
            cwd=self.directory,
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual([], json.loads(result.stdout)["findings"])


if __name__ == "__main__":
    unittest.main()

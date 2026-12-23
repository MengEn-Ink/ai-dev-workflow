from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from scripts.validate_skills import validate_skill


STANDARD = """---
name: dev-sample
description: 校验项目 Skill 的目录和元数据。用于验证仓库格式规则。
metadata:
  author: tester
  category: development
---

# 示例校验
"""


class ValidateSkillsTest(unittest.TestCase):
    def make_skill(self, body: str, with_ignore: bool = True, name: str = "dev-sample") -> Path:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        skill = Path(temp.name) / name
        skill.mkdir()
        (skill / "SKILL.md").write_text(body, encoding="utf-8")
        if with_ignore:
            (skill / ".skillignore").write_text("temp_data/\n", encoding="utf-8")
        return skill

    def test_valid_skill(self) -> None:
        self.assertEqual([], validate_skill(self.make_skill(STANDARD)))

    def test_existing_identifier_shapes_are_valid(self) -> None:
        for name in ("dev-tdd", "dev-pr2-check", "dev-agentnative-delivery"):
            with self.subTest(name=name):
                skill = self.make_skill(STANDARD.replace("dev-sample", name), name=name)
                self.assertEqual([], validate_skill(skill))

    def test_rejects_names_outside_project_limit(self) -> None:
        for name in ("a", "a" * 33, "a-b-c-d-e", "2fa-check", "tdd"):
            with self.subTest(name=name):
                skill = self.make_skill(STANDARD.replace("dev-sample", name), name=name)
                self.assertTrue(any("name" in error for error in validate_skill(skill)))

    def test_rejects_noncanonical_project_metadata(self) -> None:
        for old, new in (
            ("metadata:", "author: tester\nmetadata:"),
            ("  author: tester", "  author: tester\n  author: other"),
            ("  category: development\n", ""),
            ("  category: development", "  category: Development"),
            ("  category: development", "    category: development"),
            ("name: dev-sample", 'name: "dev-sample"'),
            ("description: 校验", 'description: "校验'),
            ("description: 校验", "description: - 校验"),
            ("校验项目 Skill", "示例: 校验项目 Skill"),
            ("author: tester", "author: [tester]"),
        ):
            with self.subTest(new=new):
                errors = validate_skill(self.make_skill(STANDARD.replace(old, new)))
                self.assertTrue(any("frontmatter" in error for error in errors))

    def test_rejects_description_over_project_limit(self) -> None:
        skill = self.make_skill(STANDARD.replace("校验项目", "校验" * 81))
        self.assertTrue(any("description" in error for error in validate_skill(skill)))

    def test_detects_name_mismatch_and_missing_ignore(self) -> None:
        skill = self.make_skill("""---
name: wrong-name
description: 用于验证错误目录名称能够被校验器准确识别。
author: tester
---
# Sample
""", with_ignore=False)
        errors = validate_skill(skill)
        self.assertTrue(any("目录名" in error for error in errors))
        self.assertIn("缺少 .skillignore", errors)

    def test_detects_missing_reference(self) -> None:
        skill = self.make_skill("""---
name: dev-sample
description: 用于验证失效的本地引用路径能够被准确识别。
author: tester
---
# Sample
参见 [说明](references/missing.md)。
""")
        self.assertTrue(any("引用路径不存在" in error for error in validate_skill(skill)))

    def test_reports_broken_link_in_nested_reference_with_line_number(self) -> None:
        skill = self.make_skill(STANDARD)
        reference = skill / "references" / "nested" / "guide.md"
        reference.parent.mkdir(parents=True)
        reference.write_text("# Guide\n[命令](../../scripts/check.py#L10)\n", encoding="utf-8")
        errors = validate_skill(skill)
        self.assertEqual(1, len(errors))
        self.assertIn("references/nested/guide.md:2", errors[0])
        self.assertIn("../../scripts/check.py", errors[0])

    def test_checks_real_file_links_without_checking_examples_or_remote_urls(self) -> None:
        skill = self.make_skill(STANDARD + """
```markdown
[示例](missing.example)
```
`[示例](also-missing.example)`
[站点](https://example.invalid/docs)
[锚点](#section)
[参考](references/guide.md)
""")
        references = skill / "references"
        references.mkdir()
        (references / "含 空格.md").touch()
        (references / "guide.md").write_text(
            '~~~markdown\n[示例](missing.example)\n~~~\n'
            '[正确路径](<含 空格.md> "标题")\n'
            '[编码路径](%E5%90%AB%20%E7%A9%BA%E6%A0%BC.md#section)\n'
            '[语法示例](<url>)\n',
            encoding="utf-8",
        )
        self.assertEqual([], validate_skill(skill))


if __name__ == "__main__":
    unittest.main()

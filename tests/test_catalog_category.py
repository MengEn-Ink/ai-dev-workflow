"""分类迁移兼容回归，运行真实索引生成入口。"""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class CatalogCategoryTest(unittest.TestCase):
    def test_category_compatibility(self):
        cases = (
            ('category: legacy', 'legacy'),
            ('metadata:\n  category: delivery', 'delivery'),
            ('category: legacy\nmetadata:\n  category: delivery', 'delivery'),
            ('metadata:\n  owner: tester', 'other'),
            ('metadata:\n  category: delivery\ncategory: legacy', 'delivery'),
        )
        for fields, expected in cases:
            with self.subTest(fields=fields), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp) / 'skills'
                skill = root / 'sample'
                skill.mkdir(parents=True)
                (skill / 'SKILL.md').write_text('---\nname: sample\n' + fields + '\n---\n# Sample\n')
                output = Path(tmp) / 'catalog.yaml'
                subprocess.run([sys.executable, str(ROOT / 'scripts/build_catalog.py'), '--root', str(root), '--output', str(output)], check=True)
                self.assertIn('category: ' + json.dumps(expected), output.read_text())


if __name__ == '__main__':
    unittest.main()

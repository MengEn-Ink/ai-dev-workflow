"""Sequence diagram component: parse Mermaid sequence blocks and render HTML/CSS."""

from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "work-context" / "scripts" / "build_site.py"


def load_build_site():
    spec = importlib.util.spec_from_file_location("build_site", MODULE)
    module = importlib.util.module_from_spec(spec)
    sys.modules["build_site"] = module
    spec.loader.exec_module(module)
    return module


build_site = load_build_site()

SAMPLE = """sequenceDiagram
  autonumber
  participant S as 调度侧
  participant R as 校验器
  S->>R: emit-plan
  R-->>S: PLANNED
  alt 已经采纳
    R->>R: 读缓存
  else 首次采纳
    R->>R: 写结果
  end
"""


class SequenceDiagramTest(unittest.TestCase):
    def test_parse_sequence_builds_participants_and_steps(self):
        participants, steps, autonumber = build_site.parse_sequence(SAMPLE)
        self.assertEqual(participants, ["调度侧", "校验器"])
        self.assertTrue(autonumber)
        self.assertEqual(
            [step[0] for step in steps],
            ["call", "reply", "alt", "call", "else", "call", "end"],
        )
        self.assertEqual(steps[0], ("call", 0, 1, "emit-plan"))

    def test_parse_sequence_rejects_unsupported_syntax(self):
        self.assertIsNone(build_site.parse_sequence("flowchart LR\n  A --> B"))
        note = "sequenceDiagram\n  A->>B: hi\n  Note over A,B: note"
        self.assertIsNone(build_site.parse_sequence(note))

    def test_render_code_renders_sequence_and_keeps_source(self):
        html = build_site.render_code("mermaid", SAMPLE)
        self.assertIn('class="diagram-card seq-card"', html)
        self.assertIn('class="seq-step"', html)
        self.assertIn('class="seq-branch"', html)
        self.assertIn('class="mermaid-source"', html)

    def test_render_code_keeps_flowchart_source_only(self):
        html = build_site.render_code("mermaid", "flowchart LR\n  A --> B")
        self.assertNotIn("seq-card", html)
        self.assertIn('class="mermaid-source"', html)


if __name__ == "__main__":
    unittest.main()

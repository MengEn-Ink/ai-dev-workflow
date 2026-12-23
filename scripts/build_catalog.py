#!/usr/bin/env python3
"""Build catalog.yaml from Skill frontmatter."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from validate_skills import parse_frontmatter


def quote(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default="skills")
    parser.add_argument("--output", default="catalog.yaml")
    args = parser.parse_args()
    root = Path(args.root)
    rows = []
    for skill_dir in sorted(p for p in root.iterdir() if p.is_dir() and (p / "SKILL.md").is_file()):
        metadata, errors = parse_frontmatter(skill_dir / "SKILL.md")
        if errors:
            raise SystemExit(f"{skill_dir}: {'; '.join(errors)}")
        rows.append({
            "name": metadata.get("name", skill_dir.name),
            "category": metadata.get("metadata.category", metadata.get("category", "other")),
            "description": metadata.get("description", ""),
            "path": skill_dir.as_posix(),
        })
    lines = ["# 此文件由 scripts/build_catalog.py 生成，请勿手工修改。", "version: 1", "skills:"]
    for row in rows:
        lines.extend([
            f"  - name: {quote(row['name'])}",
            f"    category: {quote(row['category'])}",
            f"    description: {quote(row['description'])}",
            f"    path: {quote(row['path'])}",
        ])
    if not rows:
        lines[-1] = "skills: []"
    Path(args.output).write_text("\n".join(lines) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

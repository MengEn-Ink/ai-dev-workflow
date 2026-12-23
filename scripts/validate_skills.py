#!/usr/bin/env python3
"""Validate every Skill in the repository using only the Python standard library."""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from urllib.parse import unquote

NAME_RE = re.compile(r"[a-z][a-z0-9]*(?:-[a-z0-9]+){0,3}")
LINK_RE = re.compile(r"""\[[^\]\n]*\]\(\s*(?:<([^<>\n]+)>|([^\s()<>]+))
    (?:\s+(?:"[^"\n]*"|'[^'\n]*'|\([^()\n]*\)))?\s*\)""", re.X)
FENCE_RE = re.compile(r"^[ \t]*(`{3,}|~{3,})(.*)$")
INLINE_CODE_RE = re.compile(r"(?<!`)(`+)(?!`).*?(?<!`)\1(?!`)")
URI_SCHEME_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")
PROJECT_HEADER = (
    ("name", "name: "),
    ("description", "description: "),
    ("metadata", "metadata:"),
    ("metadata.author", "  author: "),
    ("metadata.category", "  category: "),
)
NON_PLAIN_RE = re.compile(r"""^["'!&*{}\[\],>|%@`#]|^[?:-](?:\s|$)|:(?:\s|$)|\s#|[<>]""")


def check_local_links(skill_dir: Path, document: Path, lines: list[str]) -> list[str]:
    errors: list[str] = []
    fence = ""
    for number, line in enumerate(lines, 1):
        marker = FENCE_RE.match(line)
        if fence:
            if (marker and marker[1][0] == fence[0] and len(marker[1]) >= len(fence)
                    and not marker[2].strip()):
                fence = ""
            continue
        if marker:
            fence = marker[1]
            continue
        for match in LINK_RE.finditer(INLINE_CODE_RE.sub("", line)):
            angle_target, plain_target = match.groups()
            target = angle_target or plain_target
            if target.startswith(("/", "#")) or URI_SCHEME_RE.match(target):
                continue
            if angle_target and target == "url":
                continue  # Documentation placeholder: [label](<url>).
            relative = unquote(re.split(r"[?#]", target, maxsplit=1)[0])
            if relative and not (document.parent / relative).exists():
                source = document.relative_to(skill_dir)
                errors.append(f"{source}:{number} 引用路径不存在：{target}")
    return errors


def parse_frontmatter(path: Path) -> tuple[dict[str, str], list[str]]:
    lines = path.read_text(encoding="utf-8").splitlines()
    errors: list[str] = []
    if not lines or lines[0].strip() != "---":
        return {}, ["缺少 YAML frontmatter 起始标记"]
    try:
        end = lines.index("---", 1)
    except ValueError:
        return {}, ["缺少 YAML frontmatter 结束标记"]
    metadata: dict[str, str] = {}
    section = ""
    for line in lines[1:end]:
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if ":" not in line:
            errors.append(f"无法解析 frontmatter 行：{line}")
            continue
        key, value = line.split(":", 1)
        key = key.strip()
        value = value.strip().strip("\"'")
        if line[0].isspace():
            if section == "metadata":
                metadata[f"metadata.{key}"] = value
        else:
            section = key if not value else ""
            metadata[key] = value
    return metadata, errors


def validate_skill(skill_dir: Path) -> list[str]:
    errors: list[str] = []
    skill_file = skill_dir / "SKILL.md"
    ignore_file = skill_dir / ".skillignore"
    if not skill_file.is_file():
        return ["缺少 SKILL.md"]
    if not ignore_file.is_file():
        errors.append("缺少 .skillignore")
    lines = skill_file.read_text(encoding="utf-8").splitlines()
    if len(lines) > 500:
        errors.append(f"SKILL.md 共 {len(lines)} 行，超过 500 行")
    metadata, parse_errors = parse_frontmatter(skill_file)
    errors.extend(parse_errors)
    if not parse_errors:
        expected = [prefix + metadata.get(field, "") for field, prefix in PROJECT_HEADER]
        if lines[:len(expected) + 2] != ["---", *expected, "---"]:
            errors.append("frontmatter 须依次填写 name、description、metadata.author/category，使用两空格缩进且不重复")
        for field in ("name", "description", "metadata.author", "metadata.category"):
            if not metadata.get(field):
                errors.append(f"frontmatter 缺少 {field}")
    name = metadata.get("name", "")
    if name and name != skill_dir.name:
        errors.append(f"name={name!r} 与目录名 {skill_dir.name!r} 不一致")
    if name and (not 2 <= len(name) <= 32 or not NAME_RE.fullmatch(name)):
        errors.append("name 须以小写字母开头，2–32 字符、1–4 段，只用小写字母、数字和单连字符")
    if name and not name.startswith("dev-"):
        errors.append("name 须以 dev- 开头")
    category = metadata.get("metadata.category", "")
    if category and not NAME_RE.fullmatch(category):
        errors.append("frontmatter metadata.category 须使用小写连字符格式")
    description = metadata.get("description", "")
    if description and not 20 <= len(description) <= 160:
        errors.append("description 须为 20–160 字符，说明能力与触发场景")
    for field in ("description", "metadata.author"):
        if NON_PLAIN_RE.search(metadata.get(field, "")):
            errors.append(f"frontmatter {field} 须使用单行纯文本，不使用 YAML 集合、注释或尖括号")
    nested = [p for p in skill_dir.rglob("SKILL.md") if p != skill_file]
    if nested:
        errors.append("Skill 目录中只能存在一个 SKILL.md")
    errors.extend(check_local_links(skill_dir, skill_file, lines))
    for document in sorted((skill_dir / "references").rglob("*.md")):
        if document.is_file() and not document.is_symlink():
            errors.extend(check_local_links(
                skill_dir, document, document.read_text(encoding="utf-8").splitlines()))
    return errors


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default="skills", help="Skill 根目录")
    args = parser.parse_args()
    root = Path(args.root)
    if not root.is_dir():
        print(f"错误：目录不存在：{root}", file=sys.stderr)
        return 2
    skill_dirs = sorted(p for p in root.iterdir() if p.is_dir() and not p.name.startswith("."))
    failures = 0
    for skill_dir in skill_dirs:
        errors = validate_skill(skill_dir)
        if errors:
            failures += 1
            print(f"FAIL {skill_dir}")
            for error in errors:
                print(f"  - {error}")
        else:
            print(f"PASS {skill_dir}")
    print(f"校验完成：{len(skill_dirs)} 个 Skill，{failures} 个失败")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())

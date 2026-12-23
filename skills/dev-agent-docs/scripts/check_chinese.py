#!/usr/bin/env python3
"""Conservative Chinese draft lint. Uses only the standard library; never edits input."""

from __future__ import annotations

import argparse
from bisect import bisect_right
import json
from pathlib import Path
import re
import sys
from typing import Dict, List


CJK = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff]")
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
BOUNDARY = re.compile(r"^\s*(?:#{1,6}\s|[-*+]\s|\d+[.)]\s|[>|])")
LIST_ITEM = re.compile(r"^[ \t]*(?:[-*+]\s|\d+[.)]\s)")
STOCK_PHRASE = re.compile(r"值得注意的是|不难看出|综上所述|深度赋能|全面赋能")
PUNCTUATION = {
    ",": "，", ":": "：", ";": "；", "!": "！", "?": "？",
    "(": "（", ")": "）", ".": "。",
}
# Masking preserves offsets and line breaks. A sentinel prevents looking across
# a protected span when checking punctuation next to Chinese prose.
MASK = "\0"
PROTECTED_PATTERNS = (
    r"\A\ufeff?---\r?\n[\s\S]*?\r?\n(?:---|\.\.\.)[ \t]*(?:\r?\n|\Z)",
    r"(?m)^[ \t]*\d+[.)][ \t]+",
    r"(`+)(?!`)[\s\S]*?(?<!`)\1(?!`)",
    r"\]\((?:\\.|[^)\\\n])*\)",
    r"(?:https?://|mailto:)[^\s<>\"'`，。！？；：（）“”‘’「」『』]+",
    r"<[^>\n]+>",
    r"“[^”]*”|‘[^’]*’|「[^」]*」|『[^』]*』",
    r'"(?:\\.|[^"\\\n])*"',
    r"(?<!\w)'(?:\\.|[^'\\\n])*'(?!\w)",
    r"(?<!\w)(?:/|\./|\.\./)[A-Za-z0-9_./@+%=-]+",
    r"[A-Za-z_][A-Za-z0-9_]*(?:[._/@-][A-Za-z0-9_]+)+",
    r"(?<![A-Za-z0-9_])\d+(?:[.,:/+-]\d+)*(?:%|‰)?",
)


def mask_literals(text: str) -> str:
    characters = list(text)

    def protect(start: int, end: int) -> None:
        for index in range(start, end):
            if characters[index] not in "\r\n":
                characters[index] = MASK

    fence_marker = ""
    fence_size = 0
    offset = 0
    for line in text.splitlines(keepends=True):
        stripped = line.rstrip("\r\n")
        if fence_marker:
            protect(offset, offset + len(line))
            if re.fullmatch(r" {0,3}" + re.escape(fence_marker)
                            + "{" + str(fence_size) + r",}\s*", stripped):
                fence_marker = ""
        else:
            opening = FENCE.match(stripped)
            if opening:
                fence_marker = opening.group(1)[0]
                fence_size = len(opening.group(1))
                protect(offset, offset + len(line))
            elif re.match(r"^\s*>", stripped):
                protect(offset, offset + len(line))
        offset += len(line)

    for pattern in PROTECTED_PATTERNS:
        masked = "".join(characters)
        for match in re.finditer(pattern, masked):
            protect(match.start(), match.end())
    return "".join(characters)


def scan(text: str, filename: str) -> List[Dict[str, object]]:
    masked = mask_literals(text)
    line_starts = [0] + [match.end() for match in re.finditer("\n", text)]
    findings: List[Dict[str, object]] = []

    def add(offset: int, code: str, severity: str, message: str) -> None:
        line_index = bisect_right(line_starts, offset) - 1
        findings.append({
            "file": filename,
            "line": line_index + 1,
            "column": offset - line_starts[line_index] + 1,
            "code": code,
            "severity": severity,
            "message": message,
        })

    for index, character in enumerate(masked):
        if character not in PUNCTUATION:
            continue
        before = index - 1
        after = index + 1
        while before >= 0 and masked[before] in " \t":
            before -= 1
        while after < len(masked) and masked[after] in " \t":
            after += 1
        left_chinese = before >= 0 and CJK.fullmatch(masked[before]) is not None
        right_chinese = after < len(masked) and CJK.fullmatch(masked[after]) is not None
        if left_chinese or right_chinese:
            add(index, "halfwidth-punctuation", "error",
                f"中文正文中的 {character!r}；确认后改用 {PUNCTUATION[character]!r}。")

    for match in STOCK_PHRASE.finditer(masked):
        add(match.start(), "stock-phrase", "hint",
            "核对这句是否说明了具体事实；若只是引导或评价，可删去或写明对象与动作。")

    paragraph_start = 0
    paragraph_cjk = 0

    def finish_paragraph() -> None:
        if paragraph_cjk >= 180:
            add(paragraph_start, "long-paragraph", "hint",
                "这一段含至少 180 个汉字；按读者问题拆段，并核对限制与下一步仍然可见。")

    offset = 0
    for original_line, line in zip(text.splitlines(keepends=True),
                                   masked.splitlines(keepends=True)):
        if not line.strip(MASK + " \t\r\n") or BOUNDARY.match(original_line):
            finish_paragraph()
            paragraph_cjk = 0
            if LIST_ITEM.match(original_line):
                paragraph_start = offset
                paragraph_cjk = len(CJK.findall(line))
        else:
            if paragraph_cjk == 0:
                paragraph_start = offset
            paragraph_cjk += len(CJK.findall(line))
        offset += len(line)
    finish_paragraph()
    return sorted(findings, key=lambda item: (item["line"], item["column"], item["code"]))


def main() -> int:
    parser = argparse.ArgumentParser(
        description="检查 UTF-8 中文稿件的标点与表达提示；只读文件，不判断事实或原意。"
    )
    parser.add_argument("files", nargs="+", type=Path, help="要检查的 Markdown 或纯文本文件")
    parser.add_argument("--json", action="store_true", help="输出带文件、行列和严重度的 JSON")
    arguments = parser.parse_args()

    findings: List[Dict[str, object]] = []
    for path in arguments.files:
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as error:
            print(f"{path}: 无法读取 UTF-8 稿件：{error}", file=sys.stderr)
            return 2
        findings.extend(scan(text, str(path)))

    errors = sum(item["severity"] == "error" for item in findings)
    hints = len(findings) - errors
    if arguments.json:
        print(json.dumps({
            "files": [str(path) for path in arguments.files],
            "findings": findings,
            "errors": errors,
            "hints": hints,
        }, ensure_ascii=False, indent=2))
    else:
        for item in findings:
            print(f"{item['file']}:{item['line']}:{item['column']}: "
                  f"{item['severity']} {item['code']}: {item['message']}")
        print(f"扫描完成：{errors} 个标点问题，{hints} 个表达提示；事实与原意需回读核对。")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())

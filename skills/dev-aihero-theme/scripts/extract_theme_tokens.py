#!/usr/bin/env python3
"""Re-extract AI Hero theme tokens from the live site.

Fetches the page HTML, follows the Next.js CSS chunks, and prints the semantic
light (:root) and dark (.dark) custom properties plus the font stacks, so the
static snapshot in references/tokens.css can be diffed against production.

Usage:
    python3 scripts/extract_theme_tokens.py [--url URL] [--json] [--out FILE]
Only uses the Python standard library.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.request
from urllib.parse import urljoin

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/126 Safari/537.36"
SEMANTIC_KEYS = (
    "--page-background", "--background", "--foreground", "--card", "--primary",
    "--primary-foreground", "--accent-fill", "--accent-fill-hover", "--muted",
    "--muted-foreground", "--border", "--input", "--ring", "--radius", "--destructive",
)


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read().decode("utf-8", errors="replace")


def parse_vars(block: str) -> dict[str, str]:
    return {k.strip(): v.strip() for k, v in re.findall(r"(--[\w-]+)\s*:\s*([^;]*)", block)}


def extract(url: str) -> dict:
    html = fetch(url)
    css_paths = sorted(set(re.findall(r'(/_next/static/[^"\']+?\.css)', html)))
    if not css_paths:
        raise RuntimeError("页面中未找到 CSS chunk，站点结构可能已变化")
    css = "\n".join(fetch(urljoin(url, p)) for p in css_paths)

    light, dark = {}, {}
    # Semantic blocks are the ones that declare --background.
    for selector, body in re.findall(r"(:root|\.dark)\s*\{([^}]*--background:[^}]*)\}", css):
        (dark if selector == ".dark" else light).update(parse_vars(body))
    if not light or not dark:
        raise RuntimeError("未解析到 :root/.dark 语义令牌块")

    theme = {}
    m = re.search(r":root,:host\{([^}]*--font-sans[^}]*)\}", css)
    if m:
        theme = {k: v for k, v in parse_vars(m.group(1)).items()
                 if k.startswith(("--font-", "--ease-", "--radius-", "--animate-", "--breakpoint-desk"))}

    faces = sorted(set(re.findall(r"media/([a-z_]+?)_(?:core|ext)_", css)))
    return {
        "url": url,
        "css_chunks": css_paths,
        "font_files": faces,
        "theme": theme,
        "light": light,
        "dark": dark,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="https://www.aihero.dev/skills")
    ap.add_argument("--json", action="store_true", help="输出完整 JSON")
    ap.add_argument("--out", help="把完整 JSON 写入文件")
    args = ap.parse_args()
    try:
        data = extract(args.url)
    except Exception as exc:  # network / structure errors are reported, not hidden
        print(f"错误：{exc}", file=sys.stderr)
        return 1
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=2)
    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return 0
    print(f"来源：{data['url']}  CSS chunks: {len(data['css_chunks'])}")
    print(f"字体文件族：{', '.join(data['font_files'])}")
    print(f"{'token':<24}{'light':<16}dark")
    for key in SEMANTIC_KEYS:
        print(f"{key:<24}{data['light'].get(key, '-'):<16}{data['dark'].get(key, '-')}")
    print(f"共 light {len(data['light'])} / dark {len(data['dark'])} 个变量；--json 查看全部")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

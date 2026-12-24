#!/usr/bin/env python3
"""从任务卡 front-matter 生成 context/tasks/README.md 索引。

默认只打印到标准输出；加 --write 才覆盖 context/tasks/README.md。
仓库里的 README 有人工润色的「一句话」，重写前先比对再决定是否覆盖。
"""
import argparse
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TASKS = ROOT / "context" / "tasks"


def parse(path):
    text = path.read_text(encoding="utf-8")
    fm = dict(re.findall(r"^(task|category|status|period):\s*(.+)$", text, re.M))
    m = re.search(r"## 一句话结论\s*\n+(.+?)(?:\n\n|\Z)", text, re.S)
    summary = re.sub(r"\s+", " ", m.group(1)).strip() if m else ""
    summary = summary.replace("|", "｜")
    if len(summary) > 70:
        summary = summary[:68] + "…"
    return fm, summary


ORDER = {"阻塞": 0, "进行中": 1, "待验收": 2, "已上线": 3, "已关闭": 4}


def sort_key(fm):
    status = fm.get("status", "")
    rank = next((v for k, v in ORDER.items() if status.startswith(k)), 9)
    return (fm.get("category", ""), rank, fm.get("task", ""))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="覆盖 context/tasks/README.md")
    args = parser.parse_args()

    rows = [(p, *parse(p)) for p in sorted(TASKS.glob("*.md"))
            if p.name != "README.md"]
    rows.sort(key=lambda r: sort_key(r[1]))

    lines = ["# 任务索引", "",
             f"共 {len(rows)} 张任务卡。状态和结论都带日期，动手前回读平台当前值。", "",
             "| 任务 | 分类 | 状态 | 周期 | 一句话 |", "|---|---|---|---|---|"]
    for p, fm, summary in rows:
        lines.append(f"| [{fm.get('task', p.stem)}]({p.name}) | {fm.get('category', '')} "
                     f"| {fm.get('status', '')} | {fm.get('period', '')} | {summary} |")

    by_cat = {}
    for p, fm, _ in rows:
        by_cat.setdefault(fm.get("category", "未分类"), []).append(p)
    lines += ["", "## 按分类", ""]
    for cat, items in sorted(by_cat.items()):
        lines.append(f"- **{cat}**（{len(items)}）：" +
                     "、".join(i.stem for i in items))

    output = "\n".join(lines) + "\n"
    if args.write:
        (TASKS / "README.md").write_text(output, encoding="utf-8")
        print(f"tasks={len(rows)} categories={sorted(by_cat)}")
    else:
        print(output)


if __name__ == "__main__":
    main()

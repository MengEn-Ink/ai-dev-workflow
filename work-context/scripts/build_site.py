#!/usr/bin/env python3
"""Build the offline DeliveryAI knowledge site from work-context Markdown docs."""

from __future__ import annotations

import html
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
SITE = ROOT / "site"
ASSETS = SITE / "assets"


def cjk_count(text: str) -> int:
    return len(re.findall(r"[\u4e00-\u9fff]", text))


def esc(text: str) -> str:
    return html.escape(text, quote=False)


def join_lines(lines: list[str]) -> str:
    out = ""
    for line in lines:
        line = line.strip()
        if not out:
            out = line
        elif re.search(r"[A-Za-z0-9]$", out) and re.match(r"[A-Za-z0-9]", line):
            out += " " + line
        else:
            out += line
    return out


DOC_TO_PAGE = {
    "docs/interview/evaluation-flow.md": "evaluation.html",
    "docs/interview/evaluation-qa.md": "evaluation-qa.html",
    "docs/interview/agent-evaluation-practices.md": "evaluation-practices.html",
    "docs/interview/agent-eval-public-update-2026-12.md": "evaluation-practices-2026.html",
    "docs/interview/e2e-flow.md": "e2e.html",
    "docs/interview/e2e-qa.md": "e2e-qa.html",
    "docs/projects/e2e.md": "e2e-project.html",
    "docs/architecture/deliveryai-architecture.md": "architecture.html",
    "docs/projects/deliveryai.md": "architecture-project.html",
    "docs/research/ai-customer-service-practice.md": "customer-service.html",
    "docs/research/rag-knowledge-retrieval-dialogue.md": "customer-service-rag.html",
    "docs/research/customer-service-landscape-2026.md": "customer-service-landscape.html",
    "docs/research/ai-workflow-platform-shift.md": "customer-service-platform-shift.html",
    "docs/interview/interview-cheatsheet.md": "interview.html",
    "docs/glossary.md": "glossary.html",
    "docs/knowledge/tech-glossary.md": "glossary.html",
    "docs/knowledge/tech-background.md": "tech-background.html",
}


def resolve_link(url: str, source_path: Path) -> tuple[str, bool]:
    if not url or url.startswith("#"):
        return url, False
    if url.startswith(("http://", "https://", "mailto:")):
        return url, True
    path_part, _, anchor = url.partition("#")
    if not path_part:
        return "#" + anchor, False
    target = (source_path.parent / path_part).resolve()
    try:
        rel = target.relative_to(ROOT.resolve()).as_posix()
    except ValueError:
        return url, False
    page = DOC_TO_PAGE.get(rel)
    if page:
        return page + (("#" + anchor) if anchor else ""), False
    try:
        site_rel = target.relative_to(SITE.resolve()).as_posix()
        return site_rel + (("#" + anchor) if anchor else ""), False
    except ValueError:
        pass
    # Local source files that are not part of the site remain reachable.
    try:
        rel_from_site = Path("..") / target.relative_to(ROOT.resolve())
        return rel_from_site.as_posix() + (("#" + anchor) if anchor else ""), False
    except ValueError:
        return url, False


def inline_md(text: str, source_path: Path) -> str:
    code_spans: list[str] = []

    def stash_code(match: re.Match[str]) -> str:
        idx = len(code_spans)
        code_spans.append(f"<code>{esc(match.group(1))}</code>")
        return f"\x00CODE{idx}\x00"

    text = re.sub(r"`([^`]+)`", stash_code, text)
    text = esc(text)

    def link_repl(match: re.Match[str]) -> str:
        label = match.group(1)
        raw_url = match.group(2)
        href, external = resolve_link(raw_url, source_path)
        target = ' target="_blank" rel="noreferrer"' if external else ""
        return f'<a href="{html.escape(href, quote=True)}"{target}>{label}</a>'

    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", link_repl, text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", text)
    for idx, code in enumerate(code_spans):
        text = text.replace(f"\x00CODE{idx}\x00", code)
    return text


def strip_frontmatter(text: str) -> str:
    if text.startswith("---\n"):
        end = text.find("\n---\n", 4)
        if end != -1:
            return text[end + 5 :]
    return text


def first_h1(text: str) -> tuple[str | None, str]:
    lines = text.splitlines()
    for i, line in enumerate(lines):
        m = re.match(r"^#\s+(.+)$", line)
        if m:
            return m.group(1).strip(), "\n".join(lines[:i] + lines[i + 1 :])
    return None, text


def is_block_start(lines: list[str], i: int) -> bool:
    line = lines[i]
    if not line.strip():
        return True
    if line.lstrip().startswith("```"):
        return True
    if re.match(r"^#{1,4}\s+", line):
        return True
    if re.match(r"^\s*(-{3,}|\*{3,})\s*$", line):
        return True
    if line.lstrip().startswith(">"):
        return True
    if line.startswith("|") and i + 1 < len(lines) and re.match(r"^\s*\|?[\s:|-]+\|?\s*$", lines[i + 1]):
        return True
    if re.match(r"^\s*([-*]|\d+\.)\s+", line):
        return True
    return False


def render_table(lines: list[str], i: int, source_path: Path) -> tuple[str, int]:
    rows: list[list[str]] = []
    while i < len(lines) and lines[i].strip().startswith("|"):
        raw = lines[i].strip().strip("|")
        cells = [c.strip() for c in raw.split("|")]
        rows.append(cells)
        i += 1
    if len(rows) < 2:
        return "", i
    header = rows[0]
    body = [r for r in rows[2:] if any(c.strip() for c in r)]
    out = ['<div class="table-wrap"><table><thead><tr>']
    for cell in header:
        out.append(f"<th>{inline_md(cell, source_path)}</th>")
    out.append("</tr></thead><tbody>")
    for row in body:
        out.append("<tr>")
        for idx, cell in enumerate(row):
            tag = "th" if idx == 0 else "td"
            out.append(f"<{tag}>{inline_md(cell, source_path)}</{tag}>")
        out.append("</tr>")
    out.append("</tbody></table></div>")
    return "".join(out), i


def parse_list_items(lines: list[str], i: int) -> tuple[list[tuple[int, bool, str]], int]:
    items: list[tuple[int, bool, str]] = []
    while i < len(lines):
        m = re.match(r"^(\s*)([-*]|\d+\.)\s+(.*)$", lines[i])
        if not m:
            if items and lines[i].strip() and lines[i].startswith("  "):
                indent, ordered, text = items[-1]
                items[-1] = (indent, ordered, text + " " + lines[i].strip())
                i += 1
                continue
            break
        indent = len(m.group(1))
        ordered = m.group(2) not in {"-", "*"}
        items.append((indent, ordered, m.group(3).strip()))
        i += 1
    return items, i


def build_list_html(items: list[tuple[int, bool, str]], start: int, source_path: Path) -> tuple[str, int]:
    if start >= len(items):
        return "", start
    base_indent, ordered = items[start][0], items[start][1]
    tag = "ol" if ordered else "ul"
    out = [f'<{tag} class="md-list">']
    i = start
    while i < len(items) and items[i][0] == base_indent and items[i][1] == ordered:
        _, _, text = items[i]
        i += 1
        out.append(f"<li>{inline_md(text, source_path)}")
        if i < len(items) and items[i][0] > base_indent:
            child, i = build_list_html(items, i, source_path)
            out.append(child)
        out.append("</li>")
    out.append(f"</{tag}>")
    return "".join(out), i


def render_code(lang: str, code: str) -> str:
    if lang.lower() == "mermaid":
        return (
            '<details class="mermaid-source"><summary>Mermaid 图示源码</summary>'
            f'<pre><code class="language-mermaid">{esc(code)}</code></pre></details>'
        )
    cls = f' class="language-{esc(lang)}"' if lang else ""
    return f'<div class="code-wrap"><pre><code{cls}>{esc(code)}</code></pre></div>'


def render_markdown(
    text: str,
    source_path: Path,
    heading_start: int = 1,
) -> tuple[str, list[tuple[int, str, str]], int]:
    text = strip_frontmatter(text)
    lines = text.splitlines()
    out: list[str] = []
    toc: list[tuple[int, str, str]] = []
    heading_no = heading_start
    i = 0
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
            continue
        if line.lstrip().startswith("```"):
            lang = line.strip()[3:].strip()
            i += 1
            code_lines: list[str] = []
            while i < len(lines) and not lines[i].lstrip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            i += 1
            out.append(render_code(lang, "\n".join(code_lines)))
            continue
        heading = re.match(r"^(#{1,4})\s+(.*)$", line)
        if heading:
            level = len(heading.group(1))
            title = heading.group(2).strip()
            if level == 1:
                i += 1
                continue
            hid = f"sec-{heading_no}"
            heading_no += 1
            toc.append((level, title, hid))
            out.append(f'<h{level} id="{hid}">{inline_md(title, source_path)}</h{level}>')
            i += 1
            continue
        if re.match(r"^\s*(-{3,}|\*{3,})\s*$", line):
            out.append("<hr>")
            i += 1
            continue
        if line.startswith("|") and i + 1 < len(lines) and re.match(r"^\s*\|?[\s:|-]+\|?\s*$", lines[i + 1]):
            table_html, i = render_table(lines, i, source_path)
            out.append(table_html)
            continue
        if line.lstrip().startswith(">"):
            quote_lines: list[str] = []
            while i < len(lines) and lines[i].lstrip().startswith(">"):
                quote_lines.append(lines[i].lstrip()[1:].lstrip())
                i += 1
            quote_html, quote_toc, heading_no = render_markdown(
                "\n".join(quote_lines), source_path, heading_no
            )
            out.append(f"<blockquote>{quote_html}</blockquote>")
            toc.extend(quote_toc)
            continue
        if re.match(r"^\s*([-*]|\d+\.)\s+", line):
            items, i = parse_list_items(lines, i)
            list_html, consumed = build_list_html(items, 0, source_path)
            out.append(list_html)
            continue
        para: list[str] = []
        while i < len(lines) and not is_block_start(lines, i):
            para.append(lines[i].strip())
            i += 1
        if para:
            out.append(f"<p>{inline_md(join_lines(para), source_path)}</p>")
    return "\n".join(out), toc, heading_no


@dataclass
class SourcePart:
    path: Path
    title: str | None = None
    sections: list[str] | None = None


def extract_sections(text: str, prefixes: list[str]) -> str:
    lines = text.splitlines()
    out: list[str] = []
    current = False
    for line in lines:
        if line.startswith("## "):
            heading = line[3:].strip()
            current = any(heading.startswith(prefix) for prefix in prefixes)
        if current:
            out.append(line)
    return "\n".join(out).strip()


def render_source(part: SourcePart, heading_start: int) -> tuple[str, list[tuple[int, str, str]], int, str]:
    raw = part.path.read_text(encoding="utf-8")
    title, body = first_h1(raw)
    if part.sections is not None:
        body = extract_sections(body, part.sections)
    part_title = part.title or title or part.path.stem
    body_html, toc, next_heading = render_markdown(body, part.path, heading_start)
    return part_title, body_html, toc, next_heading


def node(kicker: str, title: str, desc: str, color: str = "teal") -> str:
    return (
        f'<div class="flow-node accent-{color}">'
        f'<span class="node-kicker">{esc(kicker)}</span>'
        f'<strong>{esc(title)}</strong>'
        f'<span class="node-desc">{esc(desc)}</span>'
        "</div>"
    )


def arrow(direction: str = "right", label: str = "") -> str:
    symbol = "→" if direction == "right" else "↓"
    label_html = f'<span class="arrow-label">{esc(label)}</span>' if label else ""
    return f'<div class="flow-arrow" aria-hidden="true">{symbol}{label_html}</div>'


def diagram(title: str, kicker: str, body: str, caption: str, badge: str = "") -> str:
    badge_html = f'<span class="diagram-badge">{esc(badge)}</span>' if badge else ""
    return (
        '<section class="diagram-card">'
        '<div class="diagram-head"><div>'
        f'<span class="diagram-kicker">{esc(kicker)}</span>'
        f"<h2>{esc(title)}</h2>"
        f"</div>{badge_html}</div>"
        f'<div class="diagram-body">{body}</div>'
        f'<p class="diagram-caption">{esc(caption)}</p>'
        "</section>"
    )


def eval_diagrams() -> str:
    systems = (
        '<div class="compare-grid three">'
        + '<div class="compare-col accent-amber"><span class="col-kicker">事后 / 批量</span><h3>离线评测中心</h3><p>评测集、评估器、实验、Case、报告；把结果沉淀为可复跑的数据。</p></div>'
        + '<div class="compare-col accent-rose"><span class="col-kicker">执行中 / 门禁</span><h3>工作流节点评估</h3><p>节点级 gate：检查交付是否满足冻结要求，产出 passed / failed 与处置。</p></div>'
        + '<div class="compare-col accent-teal"><span class="col-kicker">人工发起 / 改进</span><h3>评测优化系统</h3><p>问题池 → 评测集 → 基线 / 候选 → 报告 → 人工采纳，把分数接到改动。</p></div>'
        + "</div>"
    )
    loop = (
        '<div class="flow-wrap">'
        + '<div class="flow-row">'
        + node("1", "问题池", "人工录入 · 节点反馈 · 对话添加", "amber")
        + arrow("right")
        + node("2", "优化任务", "冻结题目 · 模板版本 · 仓库上下文", "amber")
        + arrow("right")
        + node("3", "评测集", "Harbor zip · 校验 · 导入", "teal")
        + arrow("right")
        + node("4", "基线评测", "baseline-evaluation", "teal")
        + "</div>"
        + '<div class="flow-row">'
        + node("5", "诊断报告", "analyze-report · findings", "blue")
        + arrow("right")
        + node("6", "优化候选", "optimize-candidate · 独立候选", "blue")
        + arrow("right")
        + node("7", "候选复评", "evaluate-candidate", "teal")
        + arrow("right")
        + node("8", "最终报告", "comparison · gate_pass_rate · patch", "teal")
        + arrow("right")
        + node("9", "人工采纳", "改名 · eval→custom · 写回 ID", "rose")
        + "</div>"
        + "</div>"
    )
    graders = (
        '<div class="compare-grid three">'
        + '<div class="compare-col accent-teal"><span class="col-kicker">确定性</span><h3>代码评分</h3><p>测试、状态检查、格式、工具参数、静态分析。快、可复现，但对合理变体容易误杀。</p></div>'
        + '<div class="compare-col accent-blue"><span class="col-kicker">开放式</span><h3>模型裁判</h3><p>Rubric、自然语言断言、成对比较。能处理主观质量，但需要校准偏差和多次运行。</p></div>'
        + '<div class="compare-col accent-amber"><span class="col-kicker">校准</span><h3>人工评分</h3><p>专家抽检、争议仲裁、校准裁判模型。最接近真实判断，但慢且贵。</p></div>'
        + "</div>"
    )
    return (
        diagram("三套评测系统，别混在一起", "图 01", systems, "离线评测负责打分，节点评估负责执行中的门禁，评测优化负责把问题接到改动与采纳。", "边界")
        + diagram("评测优化的端到端闭环", "图 02", loop, "每一步都有冻结输入和状态；报告由后端生成，comparison 只列 delta，最后由人决定是否采纳。", "闭环")
        + diagram("评分器组合", "图 03", graders, "代码优先、模型补主观、人工做校准；没有一种评分器能单独覆盖 Agent 的全部行为。", "方法")
    )


def e2e_diagrams() -> str:
    layers = (
        '<div class="stack">'
        + '<div class="stack-layer accent-teal"><span class="layer-index">01</span><div><strong>事实源</strong><p>IDL pin · Action scope · EnvRegistry · Ginkgo labels · UI manifest / profile</p></div></div>'
        + '<div class="stack-layer accent-blue"><span class="layer-index">02</span><div><strong>执行</strong><p>API Ginkgo · UI agent-browser · quality-gate DAG · probe</p></div></div>'
        + '<div class="stack-layer accent-amber"><span class="layer-index">03</span><div><strong>证据</strong><p>JUnit / JSON · 截图 · 日志 · fixture / cleanup 账本</p></div></div>'
        + '<div class="stack-layer accent-rose"><span class="layer-index">04</span><div><strong>判定</strong><p>FINAL_VERDICT · 失败归因 · RELEASE_DECISION · 固定报告</p></div></div>'
        + "</div>"
    )
    ui = (
        '<div class="flow-wrap">'
        + '<div class="flow-row">'
        + node("调度侧", "emit-plan", "预检 · 写 plan/index.json · 绝不产出 PASSED", "teal")
        + arrow("right", "指令包")
        + node("执行位", "Agent 执行", "按队列串行操作真实页面 · 逐步断言 · 写证据", "amber")
        + arrow("right", "emit-result")
        + node("调度侧", "collect", "复用 validate_result · 汇总 summary · 退出码", "blue")
        + "</div>"
        + '<div class="branch-note"><span>缺结果 → BLOCKED（退出码 20）</span><span>非法结果 / 伪造 PASSED → FAILED（退出码 1）</span><span>PASSED 必须有本轮证据</span></div>'
        + "</div>"
    )
    dag = (
        '<div class="dag">'
        '<div class="dag-row"><div class="dag-node accent-teal">gate-static-readonly</div></div>'
        '<div class="dag-connector">↓</div>'
        '<div class="dag-row two"><div class="dag-node accent-amber">gate-write</div><div class="dag-node accent-amber">gate-l3</div></div>'
        '<div class="dag-connector">↓</div>'
        '<div class="dag-row"><div class="dag-node accent-blue">gate-journey</div></div>'
        '<div class="dag-connector">↓</div>'
        '<div class="dag-row"><div class="dag-node accent-rose">gate-aggregate</div></div>'
        "</div>"
    )
    verdict = (
        '<div class="verdict-grid">'
        '<div class="verdict-box accent-teal"><span class="col-kicker">测试事实</span><h3>FINAL_VERDICT</h3><p>PASS / FAIL / BLOCKED / FLAKY / SKIPPED + 覆盖完整度</p></div>'
        '<div class="verdict-arrow">→</div>'
        '<div class="verdict-box accent-amber"><span class="col-kicker">异常归因</span><h3>release_assessment</h3><p>product / environment / test_issue / unconfirmed</p></div>'
        '<div class="verdict-arrow">→</div>'
        '<div class="verdict-box accent-rose"><span class="col-kicker">发布判断</span><h3>RELEASE_DECISION</h3><p>只有带本轮证据的 confirmed_product_bug 阻塞发布</p></div>'
        "</div>"
    )
    return (
        diagram("E2E 的四层结构", "图 01", layers, "测试不是“跑一下”，而是事实源、执行、证据和判定的完整链路。", "分层")
        + diagram("UI 两段式 Agent 协议", "图 02", ui, "调度器不能同步 exec 一个 Agent，所以用文件交接；runner 只校验，不补写 PASS。", "协议")
        + diagram("固定质量门禁 DAG", "图 03", dag, "required 节点只有 PASSED 放行；gate-aggregate 无条件执行并保留上游失败原因。", "门禁")
        + diagram("测试事实与发布判断分离", "图 04", verdict, "环境问题、测试问题和待核查项保留原始异常，不自动阻塞；只有确认产品缺陷阻塞发布。", "双层")
    )


def arch_diagrams() -> str:
    control = (
        '<div class="flow-wrap">'
        + '<div class="flow-row">'
        + node("入口", "Web / 桌面 / CLI / E2E", "统一 Action 网关 · 鉴权 · 查询", "teal")
        + arrow("right")
        + node("控制面", "API Server", "领域状态 · 幂等 · 权限 · 查询", "blue")
        + arrow("right")
        + node("后台推进", "Orchestrator", "工作流 · 调度 · 事件 · 评估", "blue")
        + "</div>"
        + '<div class="flow-row">'
        + node("执行面", "Daemon", "心跳 · Claim · Lease · 事件", "amber")
        + arrow("right")
        + node("执行面", "Sandbox / 代理服务", "Agent 进程 · Skill · MCP · 工具", "amber")
        + arrow("right")
        + node("依赖", "模型 / 对象存储 / MySQL", "模型网关 · 产物 · 快照 · 队列", "rose")
        + "</div>"
        + "</div>"
    )
    domain = (
        '<div class="flow-wrap">'
        + '<div class="flow-row">'
        + node("业务入口", "Task / 自动化 / 对话", "创建或触发工作流实例", "amber")
        + arrow("right")
        + node("编排", "WorkflowInstance", "DAG · 节点 · 执行 attempt", "teal")
        + arrow("right")
        + node("执行", "AgentSession", "连续 Workspace · 冻结 BootstrapSpec", "blue")
        + arrow("right")
        + node("一次调用", "AgentTurn", "Prompt · 输入 · Lease · 终态", "blue")
        + "</div>"
        + '<div class="branch-note"><span>Workflow → Agent 单向依赖</span><span>Turn → SessionEvent / Artifact / Gate</span><span>Session 内 EventSeq 严格递增</span></div>'
        + "</div>"
    )
    turn = (
        '<div class="state-flow">'
        '<span class="state-pill accent-amber">pending</span><span class="state-arrow">→</span>'
        '<span class="state-pill accent-teal">ready</span><span class="state-arrow">→</span>'
        '<span class="state-pill accent-blue">running</span><span class="state-arrow">→</span>'
        '<span class="state-pill accent-green">succeeded</span>'
        '<div class="state-branch"><span>↳ cancel_requested → cancelled</span><span>↳ lease 过期 → ready / failed</span><span>↳ 回传失败 → failed</span></div>'
        "</div>"
    )
    tenant = (
        '<div class="tenant-grid">'
        '<div class="tenant-box accent-rose"><span class="col-kicker">一级边界</span><h3>Account</h3><p>认证 Principal 绑定 AccountID；所有租户查询强制带 account_id。</p></div>'
        '<div class="tenant-box accent-amber"><span class="col-kicker">空间边界</span><h3>Product</h3><p>Product 子资源同时带 account_id + product_id；成员与角色决定动作。</p></div>'
        '<div class="tenant-box accent-teal"><span class="col-kicker">资源边界</span><h3>Action / Resource</h3><p>Repository 作用域查询 + Service 授权；异步任务恢复租户上下文。</p></div>'
        "</div>"
    )
    return (
        diagram("控制面与执行面", "图 01", control, "API 不直接跑长任务；Orchestrator、Daemon、Sandbox 和模型服务各管一段生命周期。", "全景")
        + diagram("从需求到 Agent Turn", "图 02", domain, "工作流是统一执行载体；Workflow 保存 AgentSession / Turn 的 ID，Agent 领域不反向感知 Workflow。", "领域")
        + diagram("Agent Turn 状态与 Lease", "图 03", turn, "Claim 成功才进入 running；取消、失联、超时都通过 lease fencing 和状态机收敛。", "状态机")
        + diagram("多租户三层边界", "图 04", tenant, "AccountID 是一级租户，ProductID 是空间隔离，Action 和 Repository 共同守住资源边界。", "隔离")
    )


def cs_diagrams() -> str:
    rag = (
        '<div class="flow-wrap">'
        + '<div class="flow-row">'
        + node("用户", "Query / 卡片 / 选择器", "口语化 · 省略 · 多诉求", "teal")
        + arrow("right")
        + node("接入", "业务接入层", "鉴权 · 风控 · 消息聚合 · 会话映射", "blue")
        + arrow("right")
        + node("执行底座", "Harness", "历史 · 检查点 · Skill · 工具 · 观测", "blue")
        + "</div>"
        + '<div class="flow-row">'
        + node("知识", "多路召回", "订单 · 商家知识 · 挖掘答案 · SOP · 错题本", "amber")
        + arrow("right")
        + node("模型", "生成与决策", "意图 · 澄清 · 方案 · 工具调用", "amber")
        + arrow("right")
        + node("出口", "风控与结果选择", "转人工 · 业务采纳 · 回写", "rose")
        + "</div>"
        + "</div>"
    )
    stages = (
        '<div class="timeline">'
        '<div class="timeline-item accent-teal"><span class="timeline-dot"></span><div><span class="col-kicker">探索期</span><h3>安全评测守底线</h3><p>多类别风险测试集、风控拦截与止损，先压线上风险浓度。</p></div></div>'
        '<div class="timeline-item accent-amber"><span class="timeline-dot"></span><div><span class="col-kicker">增长期</span><h3>对话效果评测</h3><p>UserAgent 多轮预演、1:1 工程环境复刻、裁判模型元评估与人工校准。</p></div></div>'
        '<div class="timeline-item accent-rose"><span class="timeline-dot"></span><div><span class="col-kicker">爆发期</span><h3>多 Agent 复用</h3><p>语音客服、自动化工作流等场景复用评测框架、方法论和工程链路。</p></div></div>'
        "</div>"
    )
    tools = (
        '<div class="flow-wrap">'
        + '<div class="flow-row">'
        + node("信息层", "虚拟工具", "授权校验 · 信息采集 · 信息核对", "teal")
        + arrow("right", "确认")
        + node("交互层", "用户确认 / 二次确认", "写操作前必须明确确认", "amber")
        + arrow("right")
        + node("执行层", "实体工具", "下单 · 退款 · 转人工", "rose")
        + "</div>"
        + '<div class="branch-note"><span>宁可多问一次</span><span>不要误操作一次</span><span>工具失败要可回退</span></div>'
        + "</div>"
    )
    return (
        diagram("从 RAG 到生产级 Harness", "图 01", rag, "RAG 解决知识供给，Harness 解决上下文、工具、澄清、观测和灰度；两者缺一不可。", "链路")
        + diagram("客服评测体系三阶段", "图 02", stages, "先安全、再效果、再复用；评测框架和工程链路最终要服务多个场景。", "演进")
        + diagram("虚拟工具与实体工具", "图 03", tools, "信息核验可以反复调用；产生真实业务影响的工具必须用户确认后执行。", "工具")
    )


def interview_diagrams() -> str:
    map_html = (
        '<div class="topic-grid four">'
        '<a class="topic-card accent-teal" href="evaluation.html"><span class="topic-index">01</span><h3>Agent 评测</h3><p>问题池、评测集、基线 / 候选、报告、采纳</p><span class="topic-meta">44 问</span></a>'
        '<a class="topic-card accent-amber" href="e2e.html"><span class="topic-index">02</span><h3>端到端测试</h3><p>API / UI、两段式协议、固定 DAG、发布判断</p><span class="topic-meta">61 问</span></a>'
        '<a class="topic-card accent-blue" href="architecture.html"><span class="topic-index">03</span><h3>技术架构</h3><p>控制面 / 执行面、Workflow、Turn、租户隔离</p><span class="topic-meta">架构</span></a>'
        '<a class="topic-card accent-rose" href="customer-service.html"><span class="topic-index">04</span><h3>智能客服</h3><p>RAG、Harness、工具、评测、沙箱</p><span class="topic-meta">研究</span></a>'
        "</div>"
    )
    answer = (
        '<div class="flow-wrap">'
        + '<div class="flow-row">'
        + node("第一步", "结论", "一句话回答是什么 / 为什么", "teal")
        + arrow("right")
        + node("第二步", "背景", "边界 · 参与方 · 约束", "blue")
        + arrow("right")
        + node("第三步", "实现", "状态机 / 数据流 / 例子", "amber")
        + arrow("right")
        + node("第四步", "验证", "验收 · 恢复 · 取舍", "rose")
        + "</div>"
        + "</div>"
    )
    return (
        diagram("四条主题线与 105 个问答", "图 01", map_html, "先选主题，再按“结论 → 背景 → 实现 → 验证”展开；不要从接口名开始背。", "地图")
        + diagram("面试答题四步法", "图 02", answer, "被追问方案取舍时，先讲目标、约束和代价，再讲当前选择。", "模板")
    )


def eval_optimization_diagrams() -> str:
    stages = (
        '<div class="flow-wrap"><div class="flow-row">'
        + node("阶段 1", "baseline-evaluation", "基线评测 · 冻结评测集", "teal")
        + arrow("right")
        + node("阶段 2", "analyze-report", "诊断报告 · findings", "blue")
        + arrow("right")
        + node("阶段 3", "optimize-candidate", "候选工作流 · 编辑提案", "amber")
        + arrow("right")
        + node("阶段 4", "evaluate-candidate", "候选复评 · 最终报告", "rose")
        + "</div></div>"
    )
    comparable = (
        '<div class="compare-grid three">'
        '<div class="compare-col accent-teal"><span class="col-kicker">前提 1</span><h3>同 Benchmark</h3><p>benchmark ID + 版本一致，case 数和 case 集合一致。</p></div>'
        '<div class="compare-col accent-amber"><span class="col-kicker">前提 2</span><h3>报告可用</h3><p>两边都有 task / experiment / run，cases 数量正确且 item_key 唯一。</p></div>'
        '<div class="compare-col accent-rose"><span class="col-kicker">结果</span><h3>只列 Delta</h3><p>comparison 给 baseline / candidate / delta，不替人判断好坏。</p></div>'
        "</div>"
    )
    return (
        diagram("工作流优化四阶段", "图 01", stages, "四阶段在一个工作流实例里顺序推进；源工作流只读，优化只作用于独立候选。", "阶段")
        + diagram("报告可比性校验", "图 02", comparable, "不可比就不生成 comparison，保留原始报告；未取到的值写 null，不估算。", "报告")
    )


def e2e_ui_diagrams() -> str:
    body = (
        '<div class="flow-wrap"><div class="flow-row">'
        + node("第一段", "emit-plan", "会话预检 · 生成 plan/index.json · 绝不产出 PASSED", "teal")
        + arrow("right", "指令包")
        + node("第二段", "Agent 执行", "按队列串行操作真实页面 · 写证据 · emit-result", "amber")
        + arrow("right", "回传")
        + node("第三段", "collect", "同一 RunID / profile · validate_result · summary", "blue")
        + "</div>"
        + '<div class="branch-note"><span>缺结果 → BLOCKED / 退出码 20</span><span>非法结果 → FAILED / 退出码 1</span><span>PASSED 必须有本轮证据</span></div>'
        + "</div>"
    )
    return diagram("UI 两段式 Agent 协议", "图 01", body, "调度器不能同步 exec 一个 Agent，所以用文件交接；runner 只调度和校验，不补写 PASS。", "协议")


def e2e_gate_diagrams() -> str:
    dag = (
        '<div class="dag">'
        '<div class="dag-row"><div class="dag-node accent-teal">gate-static-readonly</div></div>'
        '<div class="dag-connector">↓</div>'
        '<div class="dag-row two"><div class="dag-node accent-amber">gate-write</div><div class="dag-node accent-amber">gate-l3</div></div>'
        '<div class="dag-connector">↓</div>'
        '<div class="dag-row"><div class="dag-node accent-blue">gate-journey</div></div>'
        '<div class="dag-connector">↓</div>'
        '<div class="dag-row"><div class="dag-node accent-rose">gate-aggregate</div></div>'
        "</div>"
    )
    verdict = (
        '<div class="verdict-grid">'
        '<div class="verdict-box accent-teal"><span class="col-kicker">测试事实</span><h3>FINAL_VERDICT</h3><p>PASS / FAIL / BLOCKED / FLAKY / SKIPPED</p></div>'
        '<div class="verdict-arrow">→</div>'
        '<div class="verdict-box accent-amber"><span class="col-kicker">异常归因</span><h3>release_assessment</h3><p>product / environment / test_issue / unconfirmed</p></div>'
        '<div class="verdict-arrow">→</div>'
        '<div class="verdict-box accent-rose"><span class="col-kicker">发布判断</span><h3>RELEASE_DECISION</h3><p>只有 confirmed_product_bug 阻塞发布</p></div>'
        "</div>"
    )
    return (
        diagram("固定质量门禁 DAG", "图 01", dag, "required 节点只有 PASSED 放行；gate-aggregate 无条件执行并保留上游失败原因。", "门禁")
        + diagram("测试事实与发布判断", "图 02", verdict, "环境问题、测试问题和待核查项保留原始异常，不自动阻塞。", "双层")
    )


def arch_execution_diagrams() -> str:
    domain = (
        '<div class="flow-wrap"><div class="flow-row">'
        + node("业务入口", "Task / 自动化 / 对话", "创建工作流实例", "amber")
        + arrow("right")
        + node("编排", "WorkflowInstance", "DAG · Node · NodeExecution", "teal")
        + arrow("right")
        + node("会话", "AgentSession", "连续 Workspace · 冻结 BootstrapSpec", "blue")
        + arrow("right")
        + node("一次调用", "AgentTurn", "Prompt · Lease · Event · 终态", "blue")
        + "</div></div>"
    )
    turn = (
        '<div class="state-flow">'
        '<span class="state-pill accent-amber">pending</span><span class="state-arrow">→</span>'
        '<span class="state-pill accent-teal">ready</span><span class="state-arrow">→</span>'
        '<span class="state-pill accent-blue">running</span><span class="state-arrow">→</span>'
        '<span class="state-pill accent-green">succeeded</span>'
        '<div class="state-branch"><span>↳ cancel_requested → cancelled</span><span>↳ lease 过期 → ready / failed</span><span>↳ 回传失败 → failed</span></div>'
        "</div>"
    )
    return (
        diagram("从业务入口到 Agent Turn", "图 01", domain, "Workflow 保存 AgentSession / Turn 的 ID，Agent 领域不反向感知 Workflow。", "领域")
        + diagram("Agent Turn 状态与 Lease", "图 02", turn, "Claim 成功才进入 running；取消、失联、超时都通过 lease fencing 和状态机收敛。", "状态机")
    )


def arch_platform_diagrams() -> str:
    tenant = (
        '<div class="tenant-grid">'
        '<div class="tenant-box accent-rose"><span class="col-kicker">一级边界</span><h3>Account</h3><p>认证 Principal 绑定 AccountID；租户查询强制带 account_id。</p></div>'
        '<div class="tenant-box accent-amber"><span class="col-kicker">空间边界</span><h3>Product</h3><p>Product 子资源同时带 account_id + product_id。</p></div>'
        '<div class="tenant-box accent-teal"><span class="col-kicker">资源边界</span><h3>Action / Resource</h3><p>Service 授权 + Repository 作用域 + 异步上下文恢复。</p></div>'
        "</div>"
    )
    reliability = (
        '<div class="flow-wrap"><div class="flow-row">'
        + node("1", "业务状态 + Outbox", "同一事务写状态和待发事件", "teal")
        + arrow("right")
        + node("2", "异步投递 / Reconciler", "重试、对账、补偿", "blue")
        + arrow("right")
        + node("3", "外部副作用", "创建、回收、通知", "amber")
        + "</div>"
        + '<div class="branch-note"><span>幂等键防重复</span><span>CAS / 行锁防并发</span><span>Lease Fencing 防旧执行者</span><span>Checksum 防内容漂移</span></div>'
        + "</div>"
    )
    return (
        diagram("多租户三层边界", "图 01", tenant, "AccountID 是一级租户，ProductID 是空间隔离，Action 和 Repository 共同守住资源边界。", "隔离")
        + diagram("可靠性的四个动作", "图 02", reliability, "外部副作用不放进数据库事务；先写意图，再异步执行、对账和补偿。", "可靠性")
    )


def cs_practice_diagrams() -> str:
    diff = (
        '<div class="compare-grid two">'
        '<div class="compare-col accent-teal"><span class="col-kicker">电商</span><h3>实物商品与标准售后</h3><p>货架 → 下单 → 发货 → 收货 → 售后；知识来自平台、商家、挖掘和 SOP。</p></div>'
        '<div class="compare-col accent-amber"><span class="col-kicker">本地生活</span><h3>到店服务与非标履约</h3><p>买券 → 预约 → 到店 → 核销/退款；行业差异大，需要按行业和场景分机器人。</p></div>'
        "</div>"
    )
    stages = (
        '<div class="timeline">'
        '<div class="timeline-item accent-teal"><span class="timeline-dot"></span><div><span class="col-kicker">探索期</span><h3>安全评测</h3><p>多类别风险测试集、风控拦截与止损。</p></div></div>'
        '<div class="timeline-item accent-amber"><span class="timeline-dot"></span><div><span class="col-kicker">增长期</span><h3>对话效果评测</h3><p>UserAgent 多轮预演、1:1 环境、裁判元评估。</p></div></div>'
        '<div class="timeline-item accent-rose"><span class="timeline-dot"></span><div><span class="col-kicker">爆发期</span><h3>多 Agent 复用</h3><p>框架、方法论和工程链路复用。</p></div></div>'
        "</div>"
    )
    return (
        diagram("电商与本地生活的交易链路差异", "图 01", diff, "平台统一的是底座，不是一套话术；知识和流程要按行业与场景分开。", "差异")
        + diagram("客服评测三阶段", "图 02", stages, "先安全、再效果、再复用；评测框架最终服务多个场景。", "演进")
    )


def knowledge_diagrams() -> str:
    stack = (
        '<div class="stack">'
        '<div class="stack-layer accent-teal"><span class="layer-index">01</span><div><strong>基础设施</strong><p>FaaS · 容器 · 沙箱 · 对象存储 · MySQL · Kafka · Hive</p></div></div>'
        '<div class="stack-layer accent-blue"><span class="layer-index">02</span><div><strong>执行与编排</strong><p>Workflow · DAG · NodeExecution · AgentSession · AgentTurn · Daemon · Lease</p></div></div>'
        '<div class="stack-layer accent-amber"><span class="layer-index">03</span><div><strong>Agent 能力</strong><p>Prompt · Skill · MCP · Tool · Context · Memory · Harness · Model Gateway</p></div></div>'
        '<div class="stack-layer accent-rose"><span class="layer-index">04</span><div><strong>质量与决策</strong><p>RAG · Benchmark · Rubric · Judge · E2E · Quality Gate · Release Decision</p></div></div>'
        "</div>"
    )
    flow = (
        '<div class="flow-wrap"><div class="flow-row">'
        + node("请求", "用户 / 任务", "输入 · 上下文 · 权限", "teal")
        + arrow("right")
        + node("编排", "Workflow", "DAG · 节点 · 执行", "blue")
        + arrow("right")
        + node("执行", "AgentTurn", "Session · Sandbox · 工具", "amber")
        + arrow("right")
        + node("结果", "Artifact / Event", "证据 · 快照 · 产物", "rose")
        + "</div></div>"
    )
    return (
        diagram("技术概念的四层结构", "图 01", stack, "从基础设施到执行、Agent 能力，再到质量与决策；先定位层次，再记名词。", "分层")
        + diagram("一条请求怎么穿过系统", "图 02", flow, "FaaS 是短函数，沙箱是隔离环境，Agent 是执行体，Turn 是一次调用。", "链路")
    )


def glossary_diagrams() -> str:
    body = (
        '<div class="topic-grid four">'
        '<a class="topic-card accent-teal" href="tech-background.html"><span class="topic-index">01</span><h3>基础设施</h3><p>FaaS、容器、沙箱、对象存储、Kafka、Hive、HTTP/RPC</p></a>'
        '<a class="topic-card accent-amber" href="architecture-execution.html"><span class="topic-index">02</span><h3>Agent 与工作流</h3><p>Workflow、DAG、Session、Turn、Daemon、Lease、Skill、MCP</p></a>'
        '<a class="topic-card accent-blue" href="evaluation.html"><span class="topic-index">03</span><h3>评测与门禁</h3><p>Benchmark、Case、Rubric、Judge、pass@k、E2E、Release Decision</p></a>'
        '<a class="topic-card accent-rose" href="customer-service.html"><span class="topic-index">04</span><h3>智能客服</h3><p>RAG、知识库、UserAgent、SOP、虚拟工具/实体工具、转人工</p></a>'
        "</div>"
    )
    return diagram("名词表的五个入口", "图 01", body, "按主题进入，不要按字母背；先理解概念在系统里的位置。", "索引")


def build_home() -> tuple[str, list[tuple[int, str, str]], str]:
    body = """
<div class="home-intro">
  <div class="hero-copy">
    <span class="eyebrow">WORK CONTEXT · 2026-12-23</span>
    <h1>DeliveryAI 工作上下文与知识地图</h1>
    <p>把最近的项目内容按主题整理成可检索、可面试、可复盘的资料站：Agent 评测、端到端测试、DeliveryAI 技术架构、智能客服和面试速查。</p>
  </div>
  <div class="hero-stats">
    <div class="stat"><strong>61,000+</strong><span>中文字符</span></div>
    <div class="stat"><strong>5</strong><span>主题页面</span></div>
    <div class="stat"><strong>105</strong><span>专题问答</span></div>
    <div class="stat"><strong>20+</strong><span>图示与流程图</span></div>
  </div>
</div>

<section class="section-block">
  <div class="section-head"><div><span class="eyebrow">TOPICS</span><h2>从哪一块开始看</h2></div><span class="section-note">点击卡片进入专题页</span></div>
  <div class="topic-grid">
    <a class="topic-card accent-teal" href="evaluation.html">
      <span class="topic-index">01</span>
      <h3>Agent 评测</h3>
      <p>评测中心、工作流节点评估、评测优化闭环；问题池 → 评测集 → 基线 / 候选 → 报告 → 采纳。</p>
      <span class="topic-meta">14,000+ 字 · 44 问 · 5 张图</span>
    </a>
    <a class="topic-card accent-amber" href="e2e.html">
      <span class="topic-index">02</span>
      <h3>端到端测试</h3>
      <p>API / UI 分层、两段式 UI Agent 协议、固定质量门禁 DAG、测试事实与发布判断分离。</p>
      <span class="topic-meta">12,000+ 字 · 61 问 · 4 张图</span>
    </a>
    <a class="topic-card accent-blue" href="architecture.html">
      <span class="topic-index">03</span>
      <h3>DeliveryAI 技术架构</h3>
      <p>六仓地图、控制面 / 执行面、Workflow、AgentSession / Turn、Daemon、模型网关、多租户与产物。</p>
      <span class="topic-meta">10,000+ 字 · 4 张图 · 16 个章节</span>
    </a>
    <a class="topic-card accent-rose" href="customer-service.html">
      <span class="topic-index">04</span>
      <h3>智能客服</h3>
      <p>从规则机器人到生成式服务：RAG、Harness、工具权限、评测体系、长短期记忆与沙箱。</p>
      <span class="topic-meta">14,900+ 字 · 13 张原始图</span>
    </a>
    <a class="topic-card accent-green" href="interview.html">
      <span class="topic-index">05</span>
      <h3>面试速查</h3>
      <p>30 秒 / 2 分钟介绍、四步答题法、高频问题速答、数字与事实速查。</p>
      <span class="topic-meta">105 个问答索引</span>
    </a>
  </div>
</section>

<section class="section-block">
  <div class="section-head"><div><span class="eyebrow">READING PATHS</span><h2>按场景阅读</h2></div></div>
  <div class="path-grid">
    <div class="path-card"><span class="path-tag">30 分钟</span><h3>面试前快速过一遍</h3><p>先看面试速查的 30 秒 / 2 分钟介绍，再看评测和 E2E 的问答速答表。</p><a href="interview.html">进入面试速查 →</a></div>
    <div class="path-card"><span class="path-tag">1 小时</span><h3>准备项目深挖</h3><p>按“评测 → E2E → 技术架构”顺序读三篇全流程，重点看状态机、边界和失败恢复。</p><a href="evaluation.html">从评测开始 →</a></div>
    <div class="path-card"><span class="path-tag">2 小时+</span><h3>架构 / 方案评审</h3><p>先读技术架构，再回看评测和 E2E 如何接入；最后看智能客服的 Harness 和评测经验。</p><a href="architecture.html">进入技术架构 →</a></div>
  </div>
</section>

<section class="section-block">
  <div class="section-head"><div><span class="eyebrow">RECENT</span><h2>最近更新</h2></div><span class="section-note">截至 2026-12-23</span></div>
  <div class="timeline compact">
    <div class="timeline-item accent-teal"><span class="timeline-dot"></span><div><span class="col-kicker">2026-12-23</span><h3>评测优化与 E2E 资料补齐</h3><p>补充评测优化全流程、44 个实现问答、其他项目评测经验、E2E 61 个问答和两段式 UI 协议。</p></div></div>
    <div class="timeline-item accent-amber"><span class="timeline-dot"></span><div><span class="col-kicker">2026-12-23</span><h3>DeliveryAI 技术架构长文</h3><p>整理六仓边界、控制面 / 执行面、Workflow / AgentSession / Turn / Daemon、模型网关、多租户和 Artifact。</p></div></div>
    <div class="timeline-item accent-rose"><span class="timeline-dot"></span><div><span class="col-kicker">2026-12-21</span><h3>智能客服研究</h3><p>从规则机器人到生成式服务：RAG、生产级 Harness、工具权限、评测、记忆和沙箱。</p></div></div>
  </div>
</section>

<section class="section-block callout-section">
  <div class="callout accent-teal">
    <div><span class="eyebrow">NOTE</span><h2>关于这份站点</h2></div>
    <p>站点由 <code>work-context/scripts/build_site.py</code> 从 Markdown 文档生成，离线可打开。所有资料已脱敏；内部链接、系统 ID、工单号和人员信息不在正文中出现。具体数字和状态均带日期，动态数量以仓库最新命令或报告为准。</p>
  </div>
</section>
"""
    return body, [], "home"


def build_page(
    slug: str,
    title: str,
    eyebrow: str,
    description: str,
    sources: list[SourcePart],
    diagrams_html: str,
    stats: list[tuple[str, str]],
) -> tuple[str, list[tuple[int, str, str]], str]:
    body_parts: list[str] = []
    toc: list[tuple[int, str, str]] = []
    heading_no = 1
    for idx, source in enumerate(sources, 1):
        part_title, part_html, part_toc, heading_no = render_source(source, heading_no)
        if len(sources) > 1:
            part_id = f"part-{idx}"
            toc.append((2, part_title, part_id))
            body_parts.append(
                f'<section class="doc-part"><h2 class="part-title" id="{part_id}">{esc(part_title)}</h2>{part_html}</section>'
            )
        else:
            body_parts.append(f'<section class="doc-part">{part_html}</section>')
        toc.extend(part_toc)

    stats_html = "".join(
        f'<div class="stat"><strong>{esc(value)}</strong><span>{esc(label)}</span></div>'
        for value, label in stats
    )
    header = (
        '<header class="page-header">'
        f'<span class="eyebrow">{esc(eyebrow)}</span>'
        f"<h1>{esc(title)}</h1>"
        f'<p class="page-lead">{esc(description)}</p>'
        f'<div class="hero-stats compact">{stats_html}</div>'
        "</header>"
    )
    body = header + diagrams_html + "\n".join(body_parts)
    return body, toc, slug


def toc_html(toc: Iterable[tuple[int, str, str]]) -> str:
    items = list(toc)
    if not items:
        return ""
    out = ['<nav class="toc" aria-label="本页目录"><div class="toc-title">本页目录</div><ul>']
    for level, title, hid in items:
        if level > 3:
            continue
        clean_title = title.replace("`", "").replace("**", "")
        if level == 3 and re.match(r"^Q\d+[.、]", clean_title):
            continue
        out.append(f'<li class="toc-l{level}"><a href="#{hid}">{esc(clean_title)}</a></li>')
    out.append("</ul></nav>")
    return "".join(out)


NAV = [
    ("index.html", "总览", "home"),
    ("evaluation.html", "Agent 评测", "evaluation"),
    ("e2e.html", "端到端测试", "e2e"),
    ("architecture.html", "技术架构", "architecture"),
    ("customer-service.html", "智能客服", "customer-service"),
    ("interview.html", "面试速查", "interview"),
]


def page_shell(slug: str, body: str, toc: str, page_title: str, page_desc: str) -> str:
    nav = "".join(
        f'<a class="nav-link{" active" if key == slug else ""}" href="{href}">{label}</a>'
        for href, label, key in NAV
    )
    toc_block = f'<aside class="sidebar" id="sidebar"><div class="sidebar-inner">{toc}</div></aside>' if toc.strip() else ""
    shell_class = "page-shell no-sidebar" if not toc.strip() else "page-shell"
    full_title = page_title if slug == "index" else f"{page_title} · DeliveryAI 工作上下文"
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description" content="{html.escape(page_desc, quote=True)}">
  <title>{html.escape(full_title)}</title>
  <link rel="stylesheet" href="assets/style.css">
</head>
<body data-page="{slug}">
  <div class="reading-progress" id="readingProgress"></div>
  <header class="topbar">
    <div class="topbar-inner">
      <a class="brand" href="index.html" aria-label="回到总览">
        <span class="brand-mark" aria-hidden="true">D</span>
        <span class="brand-text"><strong>DeliveryAI</strong><span>工作上下文</span></span>
      </a>
      <button class="icon-button menu-button" id="menuButton" type="button" aria-label="打开目录">☰</button>
      <nav class="nav-links" aria-label="主导航">{nav}</nav>
      <div class="search-wrap">
        <input id="searchInput" type="search" placeholder="搜索页面、章节、关键词…" autocomplete="off" aria-label="搜索资料">
        <div id="searchResults" class="search-results" hidden></div>
      </div>
      <div class="topbar-actions">
        <button class="icon-button" id="themeButton" type="button" aria-label="切换主题">◐</button>
        <button class="icon-button" id="printButton" type="button" aria-label="打印本页">⎙</button>
      </div>
    </div>
  </header>
  <div class="{shell_class}">
    {toc_block}
    <main class="content" id="mainContent">
      {body}
      <footer class="page-footer">
        <span>DeliveryAI 工作上下文 · 资料已脱敏 · 更新于 2026-12-23</span>
        <a href="index.html">回到总览</a>
      </footer>
    </main>
  </div>
  <button class="back-to-top" id="backToTop" type="button" aria-label="回到顶部">↑</button>
  <script src="assets/search-index.js"></script>
  <script src="assets/app.js"></script>
</body>
</html>
"""


def build_search_index(pages: list[tuple[str, str, list[tuple[int, str, str]]]]) -> str:
    entries: list[dict[str, str]] = []
    for slug, title, toc in pages:
        entries.append({"page": slug, "title": title, "heading": title, "href": slug + ".html", "level": "0"})
        for level, heading, hid in toc:
            if level > 3:
                continue
            entries.append(
                {
                    "page": slug,
                    "title": title,
                    "heading": heading,
                    "href": f"{slug}.html#{hid}",
                    "level": str(level),
                }
            )
    return "window.SEARCH_INDEX = " + json.dumps(entries, ensure_ascii=False, indent=2) + ";\n"


def main() -> None:
    SITE.mkdir(parents=True, exist_ok=True)
    ASSETS.mkdir(parents=True, exist_ok=True)

    pages: list[tuple[str, str, str, str, str]] = []

    home_body, home_toc, _ = build_home()
    pages.append(("index", "DeliveryAI 工作上下文", home_body, "", "DeliveryAI 工作上下文、Agent 评测、端到端测试、技术架构、智能客服与面试速查。"))

    eval_body, eval_toc, _ = build_page(
        "evaluation",
        "Agent 评测：从评测中心到评测优化闭环",
        "EVALUATION · AGENT EVALS",
        "三套评测系统的边界、评测优化全流程、报告与可比性、评分器组合，以及 44 个实现问答和其他项目经验对照。",
        [
            SourcePart(DOCS / "interview/evaluation-flow.md"),
            SourcePart(DOCS / "interview/evaluation-qa.md"),
            SourcePart(DOCS / "interview/agent-evaluation-practices.md"),
        ],
        eval_diagrams(),
        [("3", "套评测系统"), ("44", "个实现问答"), ("4", "个优化阶段"), ("5", "张图示")],
    )
    pages.append(("evaluation", "Agent 评测", eval_body, toc_html(eval_toc), "评测优化系统、离线评测中心、节点评估、评分器和项目实践对照。"))

    e2e_body, e2e_toc, _ = build_page(
        "e2e",
        "端到端测试：真实链路、质量门禁与发布判断",
        "E2E · QUALITY GATE",
        "API / UI 分层、两段式 UI Agent 协议、固定质量门禁 DAG、固定报告、探针与 SLO，以及 61 个实现问答和项目资料。",
        [
            SourcePart(DOCS / "interview/e2e-flow.md"),
            SourcePart(DOCS / "interview/e2e-qa.md"),
            SourcePart(DOCS / "projects/e2e.md"),
        ],
        e2e_diagrams(),
        [("4", "层结构"), ("61", "个实现问答"), ("4", "节点 DAG"), ("6", "个探针退出码")],
    )
    pages.append(("e2e", "端到端测试", e2e_body, toc_html(e2e_toc), "DeliveryAI E2E 的架构、执行、证据、质量门禁、报告与发布判断。"))

    arch_body, arch_toc, _ = build_page(
        "architecture",
        "DeliveryAI 技术架构与实现细节",
        "ARCHITECTURE · PLATFORM",
        "从六仓地图、控制面 / 执行面到 Workflow、AgentSession / Turn、Daemon、模型网关、多租户、Artifact 和评测 / E2E 接入。",
        [
            SourcePart(DOCS / "architecture/deliveryai-architecture.md"),
            SourcePart(DOCS / "projects/deliveryai.md"),
        ],
        arch_diagrams(),
        [("6", "个核心仓库"), ("4", "层执行对象"), ("3", "层租户边界"), ("16", "个章节")],
    )
    pages.append(("architecture", "技术架构", arch_body, toc_html(arch_toc), "DeliveryAI 技术架构、领域模型、工作流、Agent 执行、模型网关和多租户实现。"))

    cs_body, cs_toc, _ = build_page(
        "customer-service",
        "智能客服：从 RAG 到生产级 Harness",
        "RESEARCH · CUSTOMER SERVICE",
        "智能客服四阶段演进、多源知识与 RAG、生产级 Harness、工具权限、评测体系、长短期记忆和沙箱。",
        [SourcePart(DOCS / "research/ai-customer-service-practice.md")],
        cs_diagrams(),
        [("4", "个演进阶段"), ("3", "个评测阶段"), ("13", "张原始图"), ("14,900+", "中文字符")],
    )
    pages.append(("customer-service", "智能客服", cs_body, toc_html(cs_toc), "智能客服的演进、RAG、Harness、工具、评测、记忆和沙箱实践。"))

    interview_body, interview_toc, _ = build_page(
        "interview",
        "面试速查与答题地图",
        "INTERVIEW · CHEATSHEET",
        "把评测、E2E、技术架构和智能客服四条线串成一套可讲叙事：30 秒 / 2 分钟介绍、高频问答、答题模板和数字速查。",
        [
            SourcePart(DOCS / "interview/interview-cheatsheet.md"),
            SourcePart(DOCS / "glossary.md"),
        ],
        interview_diagrams(),
        [("105", "个专题问答"), ("4", "条主题线"), ("4", "步答题法"), ("30s", "快速介绍")],
    )
    pages.append(("interview", "面试速查", interview_body, toc_html(interview_toc), "DeliveryAI 面试速查、答题模板、高频问题和术语表。"))

    search_pages: list[tuple[str, str, list[tuple[int, str, str]]]] = []
    for slug, title, body, toc, desc in pages:
        if slug == "index":
            html_doc = page_shell(slug, body, "", title, desc)
            search_pages.append((slug, title, home_toc))
        elif slug == "evaluation":
            html_doc = page_shell(slug, body, toc, title, desc)
            search_pages.append((slug, title, eval_toc))
        elif slug == "e2e":
            html_doc = page_shell(slug, body, toc, title, desc)
            search_pages.append((slug, title, e2e_toc))
        elif slug == "architecture":
            html_doc = page_shell(slug, body, toc, title, desc)
            search_pages.append((slug, title, arch_toc))
        elif slug == "customer-service":
            html_doc = page_shell(slug, body, toc, title, desc)
            search_pages.append((slug, title, cs_toc))
        else:
            html_doc = page_shell(slug, body, toc, title, desc)
            search_pages.append((slug, title, interview_toc))
        html_doc = "\n".join(line.rstrip() for line in html_doc.splitlines()) + "\n"
        (SITE / f"{slug}.html").write_text(html_doc, encoding="utf-8")

    (ASSETS / "search-index.js").write_text(build_search_index(search_pages), encoding="utf-8")

    total_cjk = sum(cjk_count(p.read_text(encoding="utf-8")) for p in DOCS.rglob("*.md"))
    print(f"Built {len(pages)} pages into {SITE}")
    print(f"Docs CJK characters: {total_cjk}")


def build_home_v2() -> tuple[str, list[tuple[int, str, str]]]:
    body = """
<section class="hero-grid">
  <div class="hero-copy">
    <span class="eyebrow">WORK CONTEXT / 2026-12-24</span>
    <h1>DeliveryAI 知识体系</h1>
    <p>把最近的项目内容拆成可检索、可面试、可复盘的功能页面：Agent 评测、端到端测试、DeliveryAI 技术架构、智能客服、背景技术和名词表。</p>
    <div class="hero-actions">
      <a class="cta-gold" href="evaluation.html">从评测开始 →</a>
      <a class="text-link" href="tech-background.html">先补背景技术</a>
    </div>
  </div>
  <aside class="quick-panel">
    <span class="mono-label">KNOWLEDGE SYSTEM</span>
    <div class="quick-stats">
      <div><strong>24</strong><span>功能页面</span></div>
      <div><strong>100,000+</strong><span>中文字符</span></div>
      <div><strong>105</strong><span>专题问答</span></div>
      <div><strong>50+</strong><span>技术名词</span></div>
    </div>
  </aside>
</section>

<section class="section-band">
  <div class="band-intro">
    <span class="band-index">01</span>
    <h2>按功能进入</h2>
    <p>每个功能点单独成页，先看全景，再按问题深入。</p>
    <span class="mono-note">Start with /evaluation</span>
  </div>
  <div class="index-list">
    <a class="index-row" href="evaluation.html"><span class="row-num">01</span><span class="row-main"><strong>Agent 评测</strong><span>评测全景 · 优化与报告 · 44 个问答 · 项目经验 · 公开资料补编</span></span><span class="row-arrow">→</span></a>
    <a class="index-row" href="e2e.html"><span class="row-num">02</span><span class="row-main"><strong>端到端测试</strong><span>E2E 全景 · UI 两段式协议 · 门禁与报告 · 61 个问答 · 项目资料</span></span><span class="row-arrow">→</span></a>
    <a class="index-row" href="architecture.html"><span class="row-num">03</span><span class="row-main"><strong>DeliveryAI 技术架构</strong><span>架构全景 · 执行链路 · 平台与数据 · 架构问答 · 项目介绍</span></span><span class="row-arrow">→</span></a>
    <a class="index-row" href="customer-service.html"><span class="row-num">04</span><span class="row-main"><strong>智能客服</strong><span>演进 · RAG 链路 · 产品格局 · 平台退潮 · 业务与底座</span></span><span class="row-arrow">→</span></a>
    <a class="index-row" href="tech-background.html"><span class="row-num">05</span><span class="row-main"><strong>知识库</strong><span>背景技术：FaaS、沙箱、Turn、Lease、Outbox、RAG 等</span></span><span class="row-arrow">→</span></a>
    <a class="index-row" href="glossary.html"><span class="row-num">06</span><span class="row-main"><strong>技术名词表</strong><span>按平台、Agent、评测、可靠性、智能客服分类的 50+ 名词</span></span><span class="row-arrow">→</span></a>
    <a class="index-row" href="interview.html"><span class="row-num">07</span><span class="row-main"><strong>面试速查</strong><span>30 秒 / 2 分钟介绍、四步答题法、105 个问答索引</span></span><span class="row-arrow">→</span></a>
  </div>
</section>

<section class="section-band">
  <div class="band-intro">
    <span class="band-index">02</span>
    <h2>按场景阅读</h2>
    <p>时间不同，阅读顺序不同。</p>
  </div>
  <div class="path-grid">
    <div class="path-card"><span class="path-tag">30 MIN</span><h3>面试前快速过一遍</h3><p>先看面试速查的 30 秒 / 2 分钟介绍，再看评测和 E2E 的速答表。</p><a href="interview.html">进入面试速查 →</a></div>
    <div class="path-card"><span class="path-tag">1 HOUR</span><h3>准备项目深挖</h3><p>按“评测 → E2E → 技术架构”顺序读三篇全景，重点看状态机、边界和失败恢复。</p><a href="evaluation.html">从评测开始 →</a></div>
    <div class="path-card"><span class="path-tag">2 HOURS+</span><h3>架构 / 方案评审</h3><p>先补背景技术和名词，再读技术架构；最后看评测与 E2E 如何接入。</p><a href="tech-background.html">先补背景 →</a></div>
  </div>
</section>

<section class="section-band">
  <div class="band-intro">
    <span class="band-index">03</span>
    <h2>最近更新</h2>
    <p>截至 2026-12-24。</p>
  </div>
  <div class="timeline compact">
    <div class="timeline-item accent-teal"><span class="timeline-dot"></span><div><span class="col-kicker">2026-12-24</span><h3>评测与智能客服补编</h3><p>补充 RAG 检索链路、2026 智能客服产品格局、AI 工作流平台退潮和评测公开资料补编，新增 4 个功能页。</p></div></div>
    <div class="timeline-item accent-teal"><span class="timeline-dot"></span><div><span class="col-kicker">2026-12-23</span><h3>评测与 E2E 分功能拆分</h3><p>把评测、E2E 和架构拆成独立功能页，补充背景技术和 50+ 名词解释。</p></div></div>
    <div class="timeline-item accent-amber"><span class="timeline-dot"></span><div><span class="col-kicker">2026-12-23</span><h3>AI Hero 主题站点</h3><p>改用墨色 + 琥珀金主题，增加 62px 顶栏、264px 侧栏、搜索、目录和深色模式。</p></div></div>
    <div class="timeline-item accent-rose"><span class="timeline-dot"></span><div><span class="col-kicker">2026-12-21</span><h3>智能客服研究</h3><p>RAG、生产级 Harness、工具权限、评测、记忆和沙箱。</p></div></div>
  </div>
</section>

<section class="section-band">
  <div class="callout accent-teal">
    <div><span class="eyebrow">NOTE</span><h2>内容管理约定</h2></div>
    <p>站点由 <code>work-context/scripts/build_site.py</code> 从 Markdown 生成，离线可打开。页面按功能拆分，源文档保持单一事实源；所有资料已脱敏，数字和状态带日期。</p>
  </div>
</section>
"""
    return body, []


def build_page_v2(
    slug: str,
    title: str,
    eyebrow: str,
    description: str,
    sources: list[SourcePart],
    diagrams_html: str,
    stats: list[tuple[str, str]],
) -> tuple[str, list[tuple[int, str, str]]]:
    body_parts: list[str] = []
    toc: list[tuple[int, str, str]] = []
    heading_no = 1
    for idx, source in enumerate(sources, 1):
        part_title, part_html, part_toc, heading_no = render_source(source, heading_no)
        if len(sources) > 1:
            part_id = f"part-{idx}"
            toc.append((2, part_title, part_id))
            body_parts.append(
                f'<section class="doc-part"><h2 class="part-title" id="{part_id}">{esc(part_title)}</h2>{part_html}</section>'
            )
        else:
            body_parts.append(f'<section class="doc-part">{part_html}</section>')
        toc.extend(part_toc)

    quick_stats = "".join(
        f'<div><strong>{esc(value)}</strong><span>{esc(label)}</span></div>'
        for value, label in stats
    )
    header = (
        '<header class="page-header hero-grid compact">'
        '<div class="hero-copy">'
        f'<span class="eyebrow">{esc(eyebrow)}</span>'
        f"<h1>{esc(title)}</h1>"
        f'<p class="page-lead">{esc(description)}</p>'
        "</div>"
        '<aside class="quick-panel">'
        '<span class="mono-label">AT A GLANCE</span>'
        f'<div class="quick-stats">{quick_stats}</div>'
        "</aside>"
        "</header>"
    )
    return header + diagrams_html + "\n".join(body_parts), toc


def toc_html_v2(toc: Iterable[tuple[int, str, str]]) -> str:
    items = list(toc)
    if not items:
        return ""
    out = ['<nav class="toc" aria-label="本页目录"><div class="toc-title">本页目录</div><ul>']
    for level, title, hid in items:
        if level > 3:
            continue
        clean_title = title.replace("`", "").replace("**", "")
        if level == 3 and re.match(r"^Q\d+[.、]", clean_title):
            continue
        out.append(f'<li class="toc-l{level}"><a href="#{hid}">{esc(clean_title)}</a></li>')
    out.append("</ul></nav>")
    return "".join(out)


NAV_GROUPS = [
    {
        "key": "home",
        "label": "总览",
        "pages": [("index.html", "知识总览")],
    },
    {
        "key": "evaluation",
        "label": "Agent 评测",
        "pages": [
            ("evaluation.html", "评测全景"),
            ("evaluation-optimization.html", "优化与报告"),
            ("evaluation-qa.html", "44 个问答"),
            ("evaluation-practices.html", "项目经验"),
            ("evaluation-practices-2026.html", "评测资料补编"),
        ],
    },
    {
        "key": "e2e",
        "label": "端到端测试",
        "pages": [
            ("e2e.html", "E2E 全景"),
            ("e2e-ui.html", "UI 两段式协议"),
            ("e2e-gate.html", "门禁与报告"),
            ("e2e-qa.html", "61 个问答"),
            ("e2e-project.html", "项目资料"),
        ],
    },
    {
        "key": "architecture",
        "label": "技术架构",
        "pages": [
            ("architecture.html", "架构全景"),
            ("architecture-execution.html", "执行链路"),
            ("architecture-platform.html", "平台与数据"),
            ("architecture-qa.html", "架构问答"),
            ("architecture-project.html", "项目介绍"),
        ],
    },
    {
        "key": "customer-service",
        "label": "智能客服",
        "pages": [
            ("customer-service.html", "客服全景"),
            ("customer-service-practice.html", "业务与底座"),
            ("customer-service-rag.html", "RAG 链路"),
            ("customer-service-landscape.html", "产品格局"),
            ("customer-service-platform-shift.html", "平台退潮"),
        ],
    },
    {
        "key": "knowledge",
        "label": "知识库",
        "pages": [
            ("tech-background.html", "背景技术"),
            ("glossary.html", "名词表"),
        ],
    },
    {
        "key": "interview",
        "label": "面试",
        "pages": [("interview.html", "面试速查")],
    },
]


def side_nav_html(active_slug: str) -> str:
    out = ['<nav class="side-nav" aria-label="知识体系导航">']
    for group in NAV_GROUPS:
        out.append('<div class="side-group">')
        out.append(f'<div class="side-group-title">{esc(group["label"])}</div>')
        for href, label in group["pages"]:
            active = " active" if href == active_slug else ""
            out.append(f'<a class="side-link{active}" href="{href}">{esc(label)}</a>')
        out.append("</div>")
    out.append("</nav>")
    return "".join(out)


def top_nav_html(active_key: str) -> str:
    out = []
    for group in NAV_GROUPS:
        href = group["pages"][0][0]
        active = " active" if group["key"] == active_key else ""
        out.append(f'<a class="nav-link{active}" href="{href}">{esc(group["label"])}</a>')
    return "".join(out)


def page_shell_v2(
    slug: str,
    nav_key: str,
    body: str,
    toc: str,
    page_title: str,
    page_desc: str,
) -> str:
    nav = top_nav_html(nav_key)
    side = side_nav_html(slug)
    toc_block = f'<div class="toc-block">{toc}</div>' if toc.strip() else ""
    full_title = page_title if slug == "index" else f"{page_title} · DeliveryAI 知识体系"
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description" content="{html.escape(page_desc, quote=True)}">
  <title>{html.escape(full_title)}</title>
  <link rel="stylesheet" href="assets/style.css">
  <link rel="stylesheet" href="assets/aihero-theme.css">
</head>
<body data-page="{slug}">
  <div class="reading-progress" id="readingProgress"></div>
  <header class="topbar">
    <div class="topbar-inner">
      <a class="brand" href="index.html" aria-label="回到总览">
        <span class="brand-mark" aria-hidden="true">D</span>
        <span class="brand-text"><strong>DeliveryAI</strong><span>/knowledge</span></span>
      </a>
      <button class="icon-button menu-button" id="menuButton" type="button" aria-label="打开导航">☰</button>
      <nav class="nav-links" aria-label="主导航">{nav}</nav>
      <div class="search-wrap">
        <input id="searchInput" type="search" placeholder="搜索页面、章节、关键词…" autocomplete="off" aria-label="搜索资料">
        <div id="searchResults" class="search-results" hidden></div>
      </div>
      <div class="topbar-actions">
        <button class="icon-button" id="themeButton" type="button" aria-label="切换主题">◐</button>
        <button class="icon-button" id="printButton" type="button" aria-label="打印本页">⎙</button>
      </div>
    </div>
  </header>
  <div class="page-shell">
    <aside class="sidebar" id="sidebar">
      <div class="sidebar-inner">
        {side}
        {toc_block}
      </div>
    </aside>
    <main class="content" id="mainContent">
      {body}
      <footer class="page-footer">
        <span>DeliveryAI 知识体系 · 资料已脱敏 · 更新于 2026-12-24</span>
        <a href="index.html">回到总览</a>
      </footer>
    </main>
  </div>
  <button class="back-to-top" id="backToTop" type="button" aria-label="回到顶部">↑</button>
  <script src="assets/search-index.js"></script>
  <script src="assets/app.js"></script>
</body>
</html>
"""


def main_v2() -> None:
    SITE.mkdir(parents=True, exist_ok=True)
    ASSETS.mkdir(parents=True, exist_ok=True)

    records: list[tuple[str, str, str, list[tuple[int, str, str]], str, str]] = []

    def add(
        slug: str,
        nav_key: str,
        title: str,
        eyebrow: str,
        description: str,
        sources: list[SourcePart],
        diagrams_html: str,
        stats: list[tuple[str, str]],
    ) -> None:
        body, toc = build_page_v2(slug, title, eyebrow, description, sources, diagrams_html, stats)
        records.append((slug, nav_key, title, body, toc, description))

    home_body, home_toc = build_home_v2()
    records.append(("index", "home", "DeliveryAI 知识体系", home_body, home_toc, "DeliveryAI 知识体系总览：评测、E2E、架构、智能客服、背景技术和面试速查。"))

    add(
        "evaluation",
        "evaluation",
        "评测全景：三套系统与优化链路",
        "EVALUATION / OVERVIEW",
        "先分清离线评测、节点评估和评测优化三套系统，再看问题池、优化任务和端到端链路。",
        [SourcePart(DOCS / "interview/evaluation-flow.md", sections=["1. ", "2. ", "3. ", "8. ", "11. "])],
        eval_diagrams(),
        [("3", "套评测系统"), ("4", "个优化阶段"), ("44", "个实现问答"), ("5", "张图示")],
    )
    add(
        "evaluation-optimization",
        "evaluation",
        "优化与报告：从优化任务到人工采纳",
        "EVALUATION / OPTIMIZATION",
        "优化任务状态机、生成与导入、四阶段工作流优化、报告可比性、门禁通过率和采纳事务。",
        [SourcePart(DOCS / "interview/evaluation-flow.md", sections=["4. ", "5. ", "6. ", "7. ", "9. ", "10. "])],
        eval_optimization_diagrams(),
        [("7", "个任务状态"), ("4", "个工作流阶段"), ("2", "层报告"), ("3", "张数据表")],
    )
    add(
        "evaluation-qa",
        "evaluation",
        "评测实现细节：44 个问答",
        "EVALUATION / FAQ",
        "按模块整理评测优化的实现细节：问题池、优化任务、评测集、报告、门禁通过率、采纳与开放题。",
        [SourcePart(DOCS / "interview/evaluation-qa.md")],
        eval_optimization_diagrams(),
        [("44", "个问答"), ("8", "个模块"), ("2", "个开放题"), ("1", "张速查表")],
    )
    add(
        "evaluation-practices",
        "evaluation",
        "其他项目评测经验与公开实践",
        "EVALUATION / PRACTICES",
        "客服平台、离线评测中心、节点评分器池、评测优化、E2E 门禁，以及公开 Agent 评测项目的共性做法。",
        [SourcePart(DOCS / "interview/agent-evaluation-practices.md")],
        "",
        [("5", "类内部实践"), ("6", "类公开框架"), ("8", "条原则"), ("5", "张图示")],
    )
    add(
        "evaluation-practices-2026",
        "evaluation",
        "评测公开资料补编：EDD、Judge 元评估与轨迹基准",
        "EVALUATION / PUBLIC PRACTICE 2026",
        "公众号与平台 2026 年新增评测资料：评测驱动开发、Judge 偏差校准、轨迹与动态基准、RAG 路由评测、可观测和发布门禁。",
        [SourcePart(DOCS / "interview/agent-eval-public-update-2026-12.md")],
        "",
        [("6", "条增量结论"), ("4", "类 Judge 偏差"), ("4", "项动态基准"), ("3", "级推进")],
    )

    add(
        "e2e",
        "e2e",
        "E2E 全景：API、环境与核心链路",
        "E2E / OVERVIEW",
        "E2E 的定位、仓库分层、API 执行链路、环境认证、核心业务闭环、当前状态和快速命令。",
        [SourcePart(DOCS / "interview/e2e-flow.md", sections=["1. ", "2. ", "3. ", "7. ", "8. ", "10. ", "12. "])],
        e2e_diagrams(),
        [("4", "层结构"), ("4", "节点 DAG"), ("6", "个退出码"), ("61", "个问答")],
    )
    add(
        "e2e-ui",
        "e2e",
        "UI 两段式 Agent 协议",
        "E2E / UI PROTOCOL",
        "为什么自然语言 UI 用例需要两段式执行、emit-plan / emit-result / collect 的边界、结果契约和退出码。",
        [SourcePart(DOCS / "interview/e2e-flow.md", sections=["4. "])],
        e2e_ui_diagrams(),
        [("3", "段协议"), ("3", "种结果"), ("4", "个退出码"), ("2", "次安全重试")],
    )
    add(
        "e2e-gate",
        "e2e",
        "质量门禁、归因与探针",
        "E2E / QUALITY GATE",
        "固定质量门禁 DAG、fail-closed、测试事实与发布判断分离、固定报告、探针退出码和 SLO 晋级。",
        [SourcePart(DOCS / "interview/e2e-flow.md", sections=["5. ", "6. ", "9. ", "11. "])],
        e2e_gate_diagrams(),
        [("4", "类归因"), ("4", "个 DAG 节点"), ("4", "个 SLO 指标"), ("3", "个晋级阶段")],
    )
    add(
        "e2e-qa",
        "e2e",
        "E2E 实现细节：61 个问答",
        "E2E / FAQ",
        "边界、认证隔离、API / UI、质量门禁、归因、当前状态和面试追问，共 61 个问答。",
        [SourcePart(DOCS / "interview/e2e-qa.md")],
        e2e_ui_diagrams(),
        [("61", "个问答"), ("10", "个章节"), ("6", "个退出码"), ("4", "类归因")],
    )
    add(
        "e2e-project",
        "e2e",
        "端到端测试项目资料",
        "E2E / PROJECT",
        "项目背景、目标边界、关键实现、难点取舍、当前状态和缺口。",
        [SourcePart(DOCS / "projects/e2e.md")],
        e2e_gate_diagrams(),
        [("4", "层架构"), ("4", "个模块"), ("6", "类缺口"), ("4", "类归因")],
    )

    add(
        "architecture",
        "architecture",
        "DeliveryAI 架构全景：六仓与领域模型",
        "ARCHITECTURE / OVERVIEW",
        "从产品全景、六仓地图到核心领域模型、请求入口、进程分工和关键不变量。",
        [SourcePart(DOCS / "architecture/deliveryai-architecture.md", sections=["1. ", "2. ", "3. ", "4. "])],
        arch_diagrams(),
        [("6", "个核心仓库"), ("4", "组领域对象"), ("4", "层结构"), ("16", "个章节")],
    )
    add(
        "architecture-execution",
        "architecture",
        "执行链路：Workflow、Session、Turn 与 Daemon",
        "ARCHITECTURE / EXECUTION",
        "工作流执行主链路、节点门禁、AgentSession / Turn、Daemon Claim、Lease、Sandbox 和模型网关。",
        [SourcePart(DOCS / "architecture/deliveryai-architecture.md", sections=["5. ", "6. ", "7. "])],
        arch_execution_diagrams(),
        [("4", "层执行对象"), ("3", "个进程"), ("4", "个状态"), ("1", "个事务边界")],
    )
    add(
        "architecture-platform",
        "architecture",
        "平台与数据：多租户、Artifact 与可靠性",
        "ARCHITECTURE / PLATFORM",
        "多租户与权限、数据与 Artifact、幂等与 Outbox、前端架构、评测 / E2E 接入和关键模块实现清单。",
        [SourcePart(DOCS / "architecture/deliveryai-architecture.md", sections=["8. ", "9. ", "10. ", "11. ", "12. ", "13. "])],
        arch_platform_diagrams(),
        [("3", "层租户边界"), ("5", "种 Artifact"), ("4", "个可靠性动作"), ("6", "个模块")],
    )
    add(
        "architecture-qa",
        "architecture",
        "架构问答与取舍",
        "ARCHITECTURE / FAQ",
        "架构取舍、当前风险、12 个架构面试问答和参考来源。",
        [SourcePart(DOCS / "architecture/deliveryai-architecture.md", sections=["14. ", "15. ", "16. "])],
        "",
        [("12", "个问答"), ("5", "个取舍"), ("6", "类风险"), ("1", "张架构图")],
    )
    add(
        "architecture-project",
        "architecture",
        "DeliveryAI 项目介绍",
        "ARCHITECTURE / PROJECT",
        "产品定位、核心概念、角色权限、模块地图、参与范围、技术亮点和当前状态。",
        [SourcePart(DOCS / "projects/deliveryai.md")],
        "",
        [("9", "个章节"), ("3", "类角色"), ("8", "个亮点"), ("3", "类状态")],
    )

    add(
        "customer-service",
        "customer-service",
        "智能客服全景：从 RAG 到 Harness",
        "CUSTOMER SERVICE / OVERVIEW",
        "智能客服的四阶段演进、多源知识与 RAG、生产级 Harness、工具调用、澄清续接和可观测性。",
        [SourcePart(DOCS / "research/ai-customer-service-practice.md", sections=["一、", "二、", "三、"])],
        cs_diagrams(),
        [("4", "个演进阶段"), ("4", "路知识"), ("3", "层风控"), ("2.0", "Harness")],
    )
    add(
        "customer-service-practice",
        "customer-service",
        "客服业务与共建底座",
        "CUSTOMER SERVICE / PRACTICE",
        "电商与本地生活差异、智能客服评测体系、长短期记忆、沙箱和跨业务共建。",
        [SourcePart(DOCS / "research/ai-customer-service-practice.md", sections=["四、", "五、", "六、"])],
        cs_practice_diagrams(),
        [("2", "类业务"), ("3", "个评测阶段"), ("3", "个底座"), ("2", "类差异")],
    )
    add(
        "customer-service-rag",
        "customer-service",
        "RAG 知识检索与对话链路拆解",
        "CUSTOMER SERVICE / RAG PIPELINE",
        "从对话入口到检索服务：主流程、ES 三索引、多场景检索与 Rerank、复杂问题拆解、角标溯源、缓存与降级。",
        [SourcePart(DOCS / "research/rag-knowledge-retrieval-dialogue.md")],
        "",
        [("3", "类知识索引"), ("10", "个章节"), ("4", "类核对疑点"), ("6", "条工程要点")],
    )
    add(
        "customer-service-landscape",
        "customer-service",
        "2026 智能客服产品格局与工程落地现状",
        "CUSTOMER SERVICE / LANDSCAPE 2026",
        "行业数据与口径、四类玩家对比、能力边界、十项评测指标、落地节奏，以及与本仓库项目的对照。",
        [SourcePart(DOCS / "research/customer-service-landscape-2026.md")],
        "",
        [("4", "类玩家"), ("10", "项评测指标"), ("3", "类能力边界"), ("6", "条项目建议")],
    )
    add(
        "customer-service-platform-shift",
        "customer-service",
        "从 Coze 企业版下线看 AI 工作流平台退潮",
        "CUSTOMER SERVICE / PLATFORM SHIFT",
        "视频观点核对、Coze 时间线、同类平台对比与选型，落到智能客服项目的 Workflow + Agent 分层和资产可迁移性。",
        [SourcePart(DOCS / "research/ai-workflow-platform-shift.md")],
        "",
        [("10+", "同类平台"), ("6", "条观点核对"), ("6", "条落地启示"), ("3", "条口径冲突")],
    )

    add(
        "tech-background",
        "knowledge",
        "背景技术：FaaS、沙箱、Turn 与评测",
        "KNOWLEDGE / BACKGROUND",
        "从 FaaS、沙箱、Agent、Harness、Workflow、Turn、Lease、RAG 到评测和发布判断的技术背景。",
        [SourcePart(DOCS / "knowledge/tech-background.md")],
        knowledge_diagrams(),
        [("18", "个主题"), ("16", "个核心概念"), ("3", "句话记住"), ("2", "张图")],
    )
    add(
        "glossary",
        "knowledge",
        "技术名词表",
        "KNOWLEDGE / GLOSSARY",
        "按平台、Agent、评测、可靠性和智能客服分类的名词解释：定义、项目用法和常见误区。",
        [SourcePart(DOCS / "knowledge/tech-glossary.md")],
        glossary_diagrams(),
        [("5", "个分类"), ("50+", "个名词"), ("3", "条记忆法"), ("1", "张索引图")],
    )

    add(
        "interview",
        "interview",
        "面试速查与答题地图",
        "INTERVIEW / CHEATSHEET",
        "把评测、E2E、技术架构和智能客服四条线串成一套可讲叙事：30 秒 / 2 分钟介绍、高频问答和数字速查。",
        [SourcePart(DOCS / "interview/interview-cheatsheet.md")],
        interview_diagrams(),
        [("105", "个专题问答"), ("4", "条主题线"), ("4", "步答题法"), ("30s", "快速介绍")],
    )

    search_pages: list[tuple[str, str, list[tuple[int, str, str]]]] = []
    for slug, nav_key, title, body, toc, desc in records:
        html_doc = page_shell_v2(slug, nav_key, body, toc_html_v2(toc), title, desc)
        html_doc = "\n".join(line.rstrip() for line in html_doc.splitlines()) + "\n"
        (SITE / f"{slug}.html").write_text(html_doc, encoding="utf-8")
        search_pages.append((slug, title, toc))

    (ASSETS / "search-index.js").write_text(build_search_index(search_pages), encoding="utf-8")
    total_cjk = sum(cjk_count(p.read_text(encoding="utf-8")) for p in DOCS.rglob("*.md"))
    print(f"Built {len(records)} pages into {SITE}")
    print(f"Docs CJK characters: {total_cjk}")


if __name__ == "__main__":
    main_v2()

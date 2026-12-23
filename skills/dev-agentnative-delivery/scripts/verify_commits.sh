#!/usr/bin/env bash
# 交付前提交结构校验：确认提交按原子任务拆分、逐条自包含、标题格式统一。
# 检查项：1)工作区干净 2)base..HEAD 至少一条提交，逐条校验标题格式、问题场景与验证信息
#        3)传入 --pre-head 时核对整理前后内容完全一致 4)已推送远端
#        5)改动的代码文件全部通过对应格式化器
# 不强制压缩为一条提交；仅当仓库要求单提交或用户明确要求时才压缩，再用 --pre-head 核内容。
# 只做本地 git/格式校验；评论线程数、review 状态、远端 checks、测试结果需通过 MR 平台与测试命令单独确认。
#
# 用法：
#   bash scripts/verify_commits.sh --base <base-commit-or-branch> [--pre-head <整理前-head>] [--remote origin]
#
# 退出码：0 全部通过；1 存在未通过项；2 参数或环境错误。

set -uo pipefail

BASE=""
PRE_HEAD=""
REMOTE="origin"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --base)     BASE="${2:-}"; shift 2 ;;
    --pre-head) PRE_HEAD="${2:-}"; shift 2 ;;
    --remote)   REMOTE="${2:-origin}"; shift 2 ;;
    -h|--help)
      grep '^#' "$0" | sed 's/^# \{0,1\}//'
      exit 0 ;;
    *)
      echo "未知参数：$1" >&2
      exit 2 ;;
  esac
done

if [[ -z "$BASE" ]]; then
  echo "缺少参数：--base 必须提供" >&2
  echo "示例：bash scripts/verify_commits.sh --base <remote>/<target-branch> [--pre-head <整理前-head>]" >&2
  exit 2
fi

if ! git rev-parse --git-dir >/dev/null 2>&1; then
  echo "当前目录不是 git 仓库" >&2
  exit 2
fi

for ref in "$BASE" ${PRE_HEAD:+"$PRE_HEAD"}; do
  if ! git rev-parse --verify --quiet "$ref" >/dev/null; then
    echo "无法解析引用：$ref" >&2
    exit 2
  fi
done

FAILED=0
pass() { printf '  [PASS] %s\n' "$1"; }
fail() { printf '  [FAIL] %s\n' "$1"; FAILED=1; }
warn() { printf '  [WARN] %s\n' "$1"; }

BRANCH="$(git rev-parse --abbrev-ref HEAD)"
echo "分支：$BRANCH"
if [[ -n "$PRE_HEAD" ]]; then
  echo "base：$BASE($(git rev-parse --short "$BASE"))  整理前 head：$(git rev-parse --short "$PRE_HEAD")"
else
  echo "base：$BASE($(git rev-parse --short "$BASE"))"
fi
echo

echo "1. 工作区状态"
# 只看已跟踪文件的改动；未跟踪的本地产物、报告和临时目录不影响提交结构校验。
if [[ -z "$(git status --porcelain --untracked-files=no)" ]]; then
  pass "工作区干净，无未提交改动（已跟踪文件）"
else
  fail "存在未提交改动，先提交或清理后再校验"
  git status --short --untracked-files=no | sed 's/^/        /'
fi

echo "2. 提交结构（按原子任务拆分，不强制单条）"
RANGE="$BASE..HEAD"
COUNT="$(git rev-list --count "$RANGE")"
if [[ "$COUNT" -eq 0 ]]; then
  fail "相对 base 没有任何提交，改动可能已丢失"
else
  pass "相对 base 有 $COUNT 条提交"
  git log --oneline "$RANGE" | sed 's/^/        /'
fi

BEFORE_MSG_CHECK="$FAILED"
MISSING_COAUTHOR=""
for sha in $(git rev-list --reverse "$RANGE"); do
  short="$(git rev-parse --short "$sha")"
  subject="$(git log -1 --pretty=%s "$sha")"
  body="$(git log -1 --pretty=%b "$sha")"

  if printf '%s' "$subject" | grep -qiE '第[一二三四五六七八九十]+轮|轮修复|再修|又修|修复评论[0-9]|fix comment [0-9]|round [0-9]|wip|tmp|temp|临时|squash!|fixup!'; then
    fail "提交 $short 标题带有过程痕迹：$subject"
  fi

  if ! printf '%s' "$subject" | grep -Eq '^(feat|fix|chore|refactor|docs|test)(\([a-z0-9._-]+\))?!?:[[:space:]]+'; then
    fail "提交 $short 标题缺少 type 前缀：${subject}（应为 '<type>(<scope>): <中文一句话说明>'）"
  fi

  # 标题必须为中文说明：去掉 type(scope): 前缀后必须包含中文字符
  # 用 python3 判断，避免 BSD grep 不支持 -P（macOS 默认）。
  TITLE_AFTER_PREFIX="$(printf '%s' "$subject" | sed -E 's/^[a-zA-Z]+(\([^)]*\))?!?:[[:space:]]*//')"
  if ! printf '%s' "$TITLE_AFTER_PREFIX" | python3 -c 'import re,sys; sys.exit(0 if re.search(r"[\u4e00-\u9fff]", sys.stdin.read()) else 1)'; then
    fail "提交 $short 标题缺少中文说明：$subject"
  fi

  TITLE_LEN="$(printf '%s' "$subject" | python3 -c 'import sys; print(len(sys.stdin.read().strip()))')"
  if [[ "$TITLE_LEN" -gt 72 ]]; then
    fail "提交 $short 标题 $TITLE_LEN 字符，超过 72 字符上限：$subject"
  fi

  # 正文必须有实质内容，并分别写清问题场景和验证方式；纯 title-only 提交判失败。
  BODY_PLAIN="$(printf '%s' "$body" | sed -E '/^[[:space:]]*$/d; /^(Co-Authored-By|Change-Id|Signed-off-by):/d')"
  if [[ "${#BODY_PLAIN}" -lt 20 ]]; then
    fail "提交 $short 正文缺失或过短（${#BODY_PLAIN} 字符）：写清问题场景、改动和验证"
  else
    if ! printf '%s' "$BODY_PLAIN" | grep -Eq '场景|背景|问题|原因|动机'; then
      fail "提交 $short 正文缺少问题场景：补充现象、触发条件或影响范围"
    fi
    if ! printf '%s' "$BODY_PLAIN" | grep -Eq '验证|测试|用例|检查|回归'; then
      fail "提交 $short 正文缺少验证信息：写清跑了什么命令或用例、证明了什么"
    fi
  fi

  if ! printf '%s' "$body" | grep -qi '^Co-Authored-By:'; then
    MISSING_COAUTHOR+="$short "
  fi
done

if [[ "$COUNT" -gt 0 && "$FAILED" -eq "$BEFORE_MSG_CHECK" ]]; then
  pass "每条提交的标题格式、问题场景和验证信息齐全"
fi

# Co-Authored-By trailer：按仓库既有约定决定是否强制。
# 仓库近期提交使用该 trailer 时视为约定，缺失即失败；否则仅提示，避免对不使用该约定的仓库误判。
if [[ -n "$MISSING_COAUTHOR" ]]; then
  if git log -20 --format=%B "$BASE" 2>/dev/null | grep -qi '^Co-Authored-By:'; then
    fail "仓库既有提交使用 Co-Authored-By trailer，以下提交缺失：$MISSING_COAUTHOR"
  else
    warn "仓库近期提交未使用 Co-Authored-By trailer，按现有约定不强制"
  fi
elif [[ "$COUNT" -gt 0 ]]; then
  pass "提交 trailer 符合仓库既有约定"
fi

echo "3. 整理前后内容一致性"
if [[ -n "$PRE_HEAD" ]]; then
  DIFF="$(git diff --stat "$PRE_HEAD" "HEAD")"
  if [[ -z "$DIFF" ]]; then
    pass "与整理前内容完全一致，未丢改动"
  else
    fail "与整理前存在差异，整理过程可能丢了改动"
    echo "$DIFF" | sed 's/^/        /'
  fi
else
  pass "未传 --pre-head，跳过整理前后比对"
fi

echo "4. 远端同步"
REMOTE_REF="$REMOTE/$BRANCH"
if git rev-parse --verify --quiet "$REMOTE_REF" >/dev/null; then
  if [[ "$(git rev-parse HEAD)" == "$(git rev-parse "$REMOTE_REF")" ]]; then
    pass "本地 HEAD 与 $REMOTE_REF 一致，已推送"
  else
    fail "本地 HEAD 与 $REMOTE_REF 不一致，需要 push 或按显式 lease 更新"
  fi
else
  warn "未找到 ${REMOTE_REF}，可能尚未推送或远端名不同（用 --remote 指定）"
fi

echo "5. 代码格式检查（按语言自动选择格式化器）"
# 支持：.go=gofmt；.py=ruff format 或 black；前端/配置=prettier；.rs=rustfmt
# 工具缺失时 WARN（环境问题不硬阻断）；工具存在且报告未格式化时 FAIL。
CHANGED_FILES="$(git diff --name-only --diff-filter=ACMRT "$BASE".."HEAD" 2>/dev/null)"
FMT_ISSUES=""
LANG_WARNED=""
while IFS= read -r f; do
  [[ -z "$f" || ! -f "$f" ]] && continue
  case "$f" in
    *.go)
      fmt_name="gofmt"
      if ! command -v gofmt >/dev/null 2>&1; then [[ "$LANG_WARNED" != *"$fmt_name"* ]] && { warn "未找到 gofmt，跳过 Go 格式检查"; LANG_WARNED+="$fmt_name "; }; continue; fi
      gofmt -l -- "$f" 2>/dev/null | grep -q . && FMT_ISSUES+="        [$fmt_name] $f"$'\n'
      ;;
    *.py)
      if command -v ruff >/dev/null 2>&1; then fmt_name="ruff"
        ! ruff format --check --quiet -- "$f" >/dev/null 2>&1 && FMT_ISSUES+="        [$fmt_name] $f"$'\n'
      elif command -v black >/dev/null 2>&1; then fmt_name="black"
        ! black --check --quiet -- "$f" >/dev/null 2>&1 && FMT_ISSUES+="        [$fmt_name] $f"$'\n'
      else [[ "$LANG_WARNED" != *"python"* ]] && { warn "未找到 ruff/black，跳过 Python 格式检查"; LANG_WARNED+="python "; }; fi
      ;;
    *.js|*.jsx|*.ts|*.tsx|*.css|*.scss|*.json|*.md|*.yml|*.yaml|*.html)
      fmt_name="prettier"
      if command -v prettier >/dev/null 2>&1; then
        ! prettier --check --loglevel error -- "$f" >/dev/null 2>&1 && FMT_ISSUES+="        [$fmt_name] $f"$'\n'
      else [[ "$LANG_WARNED" != *"$fmt_name"* ]] && { warn "未找到 prettier，跳过前端/配置文件格式检查"; LANG_WARNED+="$fmt_name "; }; fi
      ;;
    *.rs)
      fmt_name="rustfmt"
      if ! command -v rustfmt >/dev/null 2>&1; then [[ "$LANG_WARNED" != *"rustfmt"* ]] && { warn "未找到 rustfmt，跳过 Rust 格式检查"; LANG_WARNED+="rustfmt "; }; continue; fi
      ! rustfmt --edition 2021 --check -- "$f" >/dev/null 2>&1 && FMT_ISSUES+="        [$fmt_name] $f"$'\n'
      ;;
    *) continue ;;
  esac
done <<< "$CHANGED_FILES"
if [[ -z "$FMT_ISSUES" ]]; then
  pass "改动的代码文件全部通过对应格式化器检查"
else
  fail "以下文件未通过格式检查（用对应格式化器处理后重新提交）："
  printf '%s' "$FMT_ISSUES"
fi

echo
if [[ "$FAILED" -eq 0 ]]; then
  echo "本地校验全部通过。仍需通过 MR 平台确认：未解决线程为 0、review settled、最新 head checks 无 failed/pending。"
  exit 0
fi
echo "本地校验存在未通过项，修复后重新运行。"
exit 1

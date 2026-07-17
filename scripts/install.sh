#!/usr/bin/env bash
# ============================================================================
# Concord 安装脚本  (install.sh)
# ----------------------------------------------------------------------------
# 功能：
#   1. 复制 Concord 插件本体（agents / skills / commands / references / usr）
#      到全局目录 ~/.claude/（Windows 实际为 C:\Users\<用户名>\.claude）。
#   2. 尝试安装 Superpowers 依赖（git clone 到临时目录，不固定版本）：
#      已装则跳过；未装则克隆并复制 skills/。
#
# 行为约定：
#   - 依赖一律不固定版本，取各仓库最新。
#   - 若克隆因网络超时或无法联网而失败，脚本会明确报告并退出，
#     不会静默跳过。此时请按 INSTALL.md 的「依赖无法下载时怎么办」一节处理
#     （由读取 INSTALL.md 的 Agent 停下来问你：自己手动装，还是下载源码包后继续）。
#   - 本体复制始终成功；依赖缺失不影响 Concord 本体文件就位。
#   - Superpowers 不再内嵌进插件目录（不写 vendor/），克隆到临时目录后即复制 skills/。
#   - OpenSpec 已不再依赖：Concord 自管方案文档，无需安装。
#
# 用法（在插件根目录下执行）：
#   bash scripts/install.sh
# ============================================================================

set -euo pipefail

# ---- 路径解析 ----
SCRIPT_DIR="$(dirname "${BASH_SOURCE[0]}")"
CONCORD_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
CLAUDE_HOME="${HOME}/.claude"
SUPERPOWERS_REPO="https://github.com/obra/superpowers.git"
SUPERPOWERS_TMP="$(mktemp -d)"

echo "=================================================="
echo " Concord 安装程序"
echo " 插件根 : ${CONCORD_ROOT}"
echo " 目标   : ${CLAUDE_HOME}"
echo "=================================================="

# ---- 辅助：合并复制目录（只覆盖同名文件，不删除目标多余文件）----
copy_tree() {
  local src="$1"
  local dst="$2"
  local label="$3"
  if [ ! -d "$src" ]; then
    echo "  [跳过] 找不到 ${label}: ${src}"
    return
  fi
  mkdir -p "$dst"
  cp -R "$src"/. "$dst"/
  echo "  [OK] ${label} -> ${dst}"
}

# ---- 步骤 1：Concord 本体 ----
echo ""
echo "[1/2] 复制 Concord 组件..."
copy_tree "${CONCORD_ROOT}/agents"     "${CLAUDE_HOME}/agents"     "agents"
copy_tree "${CONCORD_ROOT}/skills"     "${CLAUDE_HOME}/skills"     "skills"
copy_tree "${CONCORD_ROOT}/commands"   "${CLAUDE_HOME}/commands"   "commands"
copy_tree "${CONCORD_ROOT}/references" "${CLAUDE_HOME}/references" "references"
# usr/ 仅含模板 README；用户已建的 _team.md / 项目规范不会被覆盖（cp 合并同名）
copy_tree "${CONCORD_ROOT}/usr"        "${CLAUDE_HOME}/usr"        "usr（模板，不覆盖你的规范）"

# ---- 步骤 1.5：模型映射物化（仅 codemoss 环境）----
# codemoss/CC GUI 拉起 subagent 时不透传 env，别名会回退 claude-opus-4-8 致网关 503。
# 检测到 ~/.codemoss 时，把当前 provider 的具体模型名物化进部署态 agent。
echo ""
echo "[1.5] 模型映射物化（codemoss 环境检测）..."
if [ -f "${HOME}/.codemoss/config.json" ]; then
  echo "  检测到 codemoss 环境，尝试物化模型映射..."
  if command -v python3 >/dev/null 2>&1; then
    python3 "${CONCORD_ROOT}/scripts/apply-models.py" || echo "  [提示] apply 失败，请手动跑 /concord-model apply"
  elif command -v python >/dev/null 2>&1; then
    python "${CONCORD_ROOT}/scripts/apply-models.py" || echo "  [提示] apply 失败，请手动跑 /concord-model apply"
  else
    echo "  [提示] 未找到 python，请手动跑 /concord-model apply 物化模型"
  fi
else
  echo "  非 codemoss 环境（官方 CLI），别名经 env 正常解析，跳过物化。"
fi

# ---- 步骤 2：Superpowers 依赖 ----
echo ""
echo "[2/2] 检查 Superpowers 依赖..."
SP_OK=1
SP_MARKER="${CLAUDE_HOME}/skills/writing-plans"
if [ -d "$SP_MARKER" ]; then
  echo "  Superpowers 已安装（检测到 ${SP_MARKER}），跳过。"
else
  echo "  Superpowers 未安装，尝试克隆（不固定版本，取最新）..."
  if git clone "${SUPERPOWERS_REPO}" "${SUPERPOWERS_TMP}" 2>/dev/null; then
    cp -R "${SUPERPOWERS_TMP}/skills"/. "${CLAUDE_HOME}/skills"/
    echo "  [OK] Superpowers skills -> ${CLAUDE_HOME}/skills"
  else
    SP_OK=0
    echo "  [失败] 无法克隆 Superpowers（网络超时 / 无网络 / 被拦截）。"
    echo "  -> 请按 INSTALL.md『依赖无法下载时怎么办』处理后再重跑本脚本。"
  fi
fi

# ---- 完成 ----
echo ""
echo "=================================================="
if [ "$SP_OK" -eq 0 ]; then
  echo "  部分依赖未就绪："
  echo "   - Superpowers 未安装"
  echo "  Concord 本体已就位，但完整功能需依赖。"
  echo "  处理依赖后重跑：bash scripts/install.sh"
  echo "=================================================="
  exit 1
fi
echo "  安装完成。请重启 CLion 的 CC GUI 面板（或 Claude Code）使配置生效。"
echo "  重启后输入 / 应能看到：/concord /concord-summary /concord-review /concord-decision-test /install-concord"
echo "=================================================="

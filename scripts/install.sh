#!/usr/bin/env bash
set -euo pipefail

DRY_RUN=0
if [ "${1:-}" = "--dry-run" ]; then
  DRY_RUN=1
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CONCORD_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
CODEX_HOME="${HOME}/.codex"
MODELS_DIR="${CODEX_HOME}/concord"
MODELS_FILE="${MODELS_DIR}/models.json"
CONCORD_CONFIG_FILE="${MODELS_DIR}/config.json"
CONFIG_FILE="${CODEX_HOME}/config.toml"

run_or_echo() {
  if [ "$DRY_RUN" -eq 1 ]; then
    echo "  [DRY] $*"
  else
    "$@"
  fi
}

copy_tree() {
  local src="$1"
  local dst="$2"
  local label="$3"
  local preserve="${4:-}"
  if [ ! -d "$src" ]; then
    echo "  [SKIP] Missing ${label}: ${src}"
    return
  fi
  run_or_echo mkdir -p "$dst"
  if [ "$DRY_RUN" -eq 1 ]; then
    echo "  [DRY] copy ${label} -> ${dst}"
    return
  fi
  local backup=""
  if [ -n "$preserve" ] && [ -e "$dst/$preserve" ]; then
    backup="$(mktemp)"
    cp "$dst/$preserve" "$backup"
  fi
  cp -R "$src"/. "$dst"/
  if [ -n "$backup" ]; then
    cp "$backup" "$dst/$preserve"
    rm -f "$backup"
    echo "  [KEEP] ${dst}/${preserve}"
  fi
  echo "  [OK] ${label} -> ${dst}"
}

remove_legacy_entrypoints() {
  local legacy_skills=(
    concord-review
    concord-summary
    concord-model
    concord-list
    concord-link
    concord-rollback
    concord-resolve
    concord-decision-test
    project-init
    triage
    review-standard
  )
  local name
  for name in "${legacy_skills[@]}"; do
    if [ "$DRY_RUN" -eq 1 ]; then
      echo "  [DRY] remove legacy skill ${CODEX_HOME}/skills/${name}"
    elif [ -e "${CODEX_HOME}/skills/${name}" ]; then
      rm -rf "${CODEX_HOME}/skills/${name}"
      echo "  [OK] removed legacy skill ${CODEX_HOME}/skills/${name}"
    fi
  done

  local legacy_commands=(
    concord-review.md
    concord-summary.md
    concord-model.md
    concord-list.md
    concord-link.md
    concord-rollback.md
    concord-resolve.md
    concord-decision-test.md
  )
  for name in "${legacy_commands[@]}"; do
    if [ "$DRY_RUN" -eq 1 ]; then
      echo "  [DRY] remove legacy command ${CODEX_HOME}/commands/${name}"
    elif [ -e "${CODEX_HOME}/commands/${name}" ]; then
      rm -f "${CODEX_HOME}/commands/${name}"
      echo "  [OK] removed legacy command ${CODEX_HOME}/commands/${name}"
    fi
  done
}

find_python() {
  if command -v python >/dev/null 2>&1; then
    command -v python
    return
  fi
  if command -v python3 >/dev/null 2>&1; then
    command -v python3
    return
  fi
  echo "Python is required to update Codex config.toml." >&2
  return 1
}

enable_multi_agent() {
  if [ "$DRY_RUN" -eq 1 ]; then
    echo "  [DRY] backup and enable multi_agent in ${CONFIG_FILE}"
    return
  fi
  mkdir -p "$CODEX_HOME"
  if [ -f "$CONFIG_FILE" ]; then
    local stamp
    stamp="$(date +%Y%m%d-%H%M%S)"
    cp "$CONFIG_FILE" "${CONFIG_FILE}.bak-${stamp}"
    echo "  [OK] backup -> ${CONFIG_FILE}.bak-${stamp}"
  fi
  local python_bin
  python_bin="$(find_python)"
  "$python_bin" "${CONCORD_ROOT}/scripts/codex_installer_config.py" "$CONFIG_FILE"
  echo "  [OK] multi_agent enabled in ${CONFIG_FILE}"
}

echo "=================================================="
echo " Concord Codex installer"
echo " Source : ${CONCORD_ROOT}"
echo " Target : ${CODEX_HOME}"
echo "=================================================="

echo ""
echo "[1/4] Copy Concord Codex components..."
copy_tree "${CONCORD_ROOT}/agents"     "${CODEX_HOME}/agents"     "agents"
copy_tree "${CONCORD_ROOT}/skills"     "${CODEX_HOME}/skills"     "skills"
copy_tree "${CONCORD_ROOT}/commands"   "${CODEX_HOME}/commands"   "commands"
copy_tree "${CONCORD_ROOT}/references" "${CODEX_HOME}/references" "references" "review-standards.md"
copy_tree "${CONCORD_ROOT}/usr"        "${CODEX_HOME}/usr"        "usr templates"

echo ""
echo "[2/4] Remove legacy split entrypoints..."
remove_legacy_entrypoints

echo ""
echo "[3/4] Install default Concord configuration..."
run_or_echo mkdir -p "$MODELS_DIR"
if [ "$DRY_RUN" -eq 1 ]; then
  echo "  [DRY] create ${MODELS_FILE} if missing"
  echo "  [DRY] create ${CONCORD_CONFIG_FILE} if missing"
elif [ -f "$MODELS_FILE" ]; then
  echo "  [KEEP] ${MODELS_FILE}"
else
  cp "${CONCORD_ROOT}/references/codex-model-routing.json" "$MODELS_FILE"
  echo "  [OK] model routing -> ${MODELS_FILE}"
fi
if [ "$DRY_RUN" -eq 0 ]; then
  if [ -f "$CONCORD_CONFIG_FILE" ]; then
    echo "  [KEEP] ${CONCORD_CONFIG_FILE}"
  else
    cp "${CONCORD_ROOT}/references/concord-config.json" "$CONCORD_CONFIG_FILE"
    echo "  [OK] Concord config -> ${CONCORD_CONFIG_FILE}"
  fi
fi

echo ""
echo "[4/4] Enable Codex multi-agent support..."
enable_multi_agent

echo ""
echo "=================================================="
echo "  Install complete. Restart Codex to load Concord."
echo "  After restart, Codex should show concord and install-concord entrypoints."
echo "=================================================="

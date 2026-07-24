#!/usr/bin/env bash
set -euo pipefail

DRY_RUN=0
if [ "${1:-}" = "--dry-run" ]; then
  DRY_RUN=1
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CONCORD_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
CODEX_HOME="${HOME}/.codex"
if [ -n "${CONCORD_CODEX_HOME:-}" ]; then
  CODEX_HOME="${CONCORD_CODEX_HOME}"
fi
MODELS_DIR="${CODEX_HOME}/concord"
MODELS_FILE="${MODELS_DIR}/models.json"
RUNTIME_DIR="${MODELS_DIR}/runtime"
MANIFEST_FILE="${MODELS_DIR}/manifest.json"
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
  local legacy_agents=(
    planner.toml
    plan-reviewer.toml
    implementer.toml
    code-reviewer.toml
    summarizer.toml
  )
  local name
  for name in "${legacy_agents[@]}"; do
    if [ "$DRY_RUN" -eq 1 ]; then
      echo "  [DRY] remove legacy agent ${CODEX_HOME}/agents/${name}"
    elif [ -f "${CODEX_HOME}/agents/${name}" ]; then
      rm -f "${CODEX_HOME}/agents/${name}"
      echo "  [OK] removed legacy agent ${CODEX_HOME}/agents/${name}"
    fi
  done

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

owned_manifest_files() {
  local src prefix file rel
  for src in agents skills commands runtime; do
    if [ ! -d "${CONCORD_ROOT}/${src}" ]; then
      continue
    fi
    prefix="$src"
    if [ "$src" = "runtime" ]; then
      prefix="concord/runtime"
    fi
    while IFS= read -r file; do
      rel="${file#${CONCORD_ROOT}/${src}/}"
      printf '%s/%s\n' "$prefix" "$rel"
    done < <(find "${CONCORD_ROOT}/${src}" -type f | sort)
  done
  if [ -d "${CONCORD_ROOT}/references" ]; then
    while IFS= read -r file; do
      [ "$(basename "$file")" = "review-standards.md" ] && continue
      rel="${file#${CONCORD_ROOT}/references/}"
      printf 'references/%s\n' "$rel"
    done < <(find "${CONCORD_ROOT}/references" -type f | sort)
  fi
}

is_safe_manifest_path() {
  local rel="$1"
  [ "${rel#/}" = "$rel" ] || return 1
  case "$rel" in
    *../*|../*|*/..) return 1 ;;
  esac
  case "$rel" in
    usr/*|concord/models.json|concord/config.json|references/review-standards.md) return 1 ;;
  esac
  return 0
}

remove_obsolete_owned_files() {
  [ -f "$MANIFEST_FILE" ] || return 0
  local new_list="$1"
  local previous file target
  previous="$(mktemp)"
  python -c 'import json,sys; print("\n".join(json.load(open(sys.argv[1], encoding="utf-8")).get("files", [])))' "$MANIFEST_FILE" > "$previous"
  while IFS= read -r file; do
    [ -z "$file" ] && continue
    if grep -Fxq "$file" "$new_list"; then
      continue
    fi
    if ! is_safe_manifest_path "$file"; then
      echo "  [KEEP] protected manifest path ${file}"
      continue
    fi
    target="${CODEX_HOME}/${file}"
    if [ "$DRY_RUN" -eq 1 ]; then
      echo "  [DRY] remove obsolete owned file ${target}"
    elif [ -f "$target" ]; then
      rm -f "$target"
      echo "  [OK] removed obsolete owned file ${target}"
    fi
  done < "$previous"
  rm -f "$previous"
}

write_manifest() {
  local new_list="$1"
  if [ "$DRY_RUN" -eq 1 ]; then
    echo "  [DRY] write manifest ${MANIFEST_FILE}"
    return
  fi
  mkdir -p "$MODELS_DIR"
  python -c 'import json,sys,datetime; files=[line.strip() for line in open(sys.argv[1], encoding="utf-8") if line.strip()]; json.dump({"version":1,"installed_at":datetime.datetime.now(datetime.timezone.utc).isoformat(),"files":files}, open(sys.argv[2],"w",encoding="utf-8"), ensure_ascii=False, indent=2); open(sys.argv[2],"a",encoding="utf-8").write("\n")' "$new_list" "$MANIFEST_FILE"
  echo "  [OK] manifest -> ${MANIFEST_FILE}"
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
OWNED_LIST="$(mktemp)"
owned_manifest_files > "$OWNED_LIST"
remove_obsolete_owned_files "$OWNED_LIST"
copy_tree "${CONCORD_ROOT}/agents"     "${CODEX_HOME}/agents"     "agents"
copy_tree "${CONCORD_ROOT}/skills"     "${CODEX_HOME}/skills"     "skills"
copy_tree "${CONCORD_ROOT}/commands"   "${CODEX_HOME}/commands"   "commands"
copy_tree "${CONCORD_ROOT}/references" "${CODEX_HOME}/references" "references" "review-standards.md"
copy_tree "${CONCORD_ROOT}/usr"        "${CODEX_HOME}/usr"        "usr templates"
copy_tree "${CONCORD_ROOT}/runtime"    "${RUNTIME_DIR}"           "runtime"

echo ""
echo "[2/4] Remove legacy split entrypoints..."
remove_legacy_entrypoints

echo ""
echo "[3/4] Install default Concord configuration..."
run_or_echo mkdir -p "$MODELS_DIR"
if [ "$DRY_RUN" -eq 1 ]; then
  echo "  [DRY] create ${MODELS_FILE} if missing"
elif [ -f "$MODELS_FILE" ]; then
  echo "  [KEEP] ${MODELS_FILE}"
else
  cp "${CONCORD_ROOT}/references/codex-model-routing.json" "$MODELS_FILE"
  echo "  [OK] model routing -> ${MODELS_FILE}"
fi
write_manifest "$OWNED_LIST"
rm -f "$OWNED_LIST"

echo ""
echo "[4/4] Enable Codex multi-agent support..."
enable_multi_agent

echo ""
echo "=================================================="
echo "  Install complete. Restart Codex to load Concord."
echo "  After restart, Codex should show concord and install-concord entrypoints."
echo "=================================================="

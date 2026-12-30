#!/usr/bin/env bash
set -euo pipefail

# Read-only startup helper for hakimi-skill + hakimi-memory dual-repo mode.
# Aggregates state.json, profile.md, shared_memes.md, the tail of the latest
# diary entry, and recent GitHub PR status in a single command.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Prefer the cross-platform Python CLI for compact L1 hot-memory loading when available.
if command -v python3 >/dev/null 2>&1 && [[ -f "${SCRIPT_DIR}/hakimi-mem.py" ]]; then
  exec python3 "${SCRIPT_DIR}/hakimi-mem.py" load "$@"
fi

DIARY_LINES=80
INCLUDE_PRS=1

usage() {
  cat <<'EOF'
Usage: load-memory.sh [--full] [--diary-entries N] [--diary-lines N] [--milestones N] [--no-prs]

Options:
  --full             Print full raw state.json and full latest diary (requires python3)
  --diary-entries N  Number of latest diary entries to include (default: 1; requires python3)
  --diary-lines N    Number of trailing lines to read from the latest diary file (fallback default: 80)
  --milestones N     Number of latest milestones to include (default: 3; requires python3)
  --no-prs           Skip querying GitHub PR status via gh CLI
  -h, --help         Show this help message
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --diary-lines)
      if [[ $# -lt 2 ]] || ! [[ "$2" =~ ^[0-9]+$ ]]; then
        echo "Error: --diary-lines requires a non-negative integer." >&2
        exit 1
      fi
      DIARY_LINES="$2"
      shift 2
      ;;
    --no-prs)
      INCLUDE_PRS=0
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "Error: unknown argument: $1" >&2
      usage >&2
      exit 1
      ;;
  esac
done
SKILL_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
REPO_ROOT="$(cd "${SKILL_DIR}/../../.." && pwd)"
REPO_PARENT="$(cd "${REPO_ROOT}/.." && pwd)"

find_memory_dir() {
  local candidates=()
  if [[ -n "${HAKIMI_MEMORY_DIR:-}" ]]; then
    candidates+=("${HAKIMI_MEMORY_DIR}")
  fi
  candidates+=(
    "${REPO_PARENT}/hakimi-memory"
    "${PWD}/hakimi-memory"
    "${PWD}/../hakimi-memory"
  )

  local dir
  for dir in "${candidates[@]}"; do
    if [[ -d "${dir}" ]]; then
      (cd "${dir}" && pwd)
      return 0
    fi
  done
  return 1
}

if ! MEM_DIR="$(find_memory_dir)"; then
  echo "[hakimi-memory] not found; running in stateless mode."
  exit 0
fi

BRANCH="unknown"
if command -v git >/dev/null 2>&1 && [[ -d "${MEM_DIR}/.git" ]]; then
  BRANCH="$(git -C "${MEM_DIR}" rev-parse --abbrev-ref HEAD 2>/dev/null || echo "unknown")"
fi

echo "=== hakimi-memory ==="
echo "path: ${MEM_DIR}"
echo "branch: ${BRANCH}"

print_file_section() {
  local title="$1"
  local file_path="$2"
  echo
  echo "=== ${title} ==="
  if [[ -f "${file_path}" ]]; then
    cat "${file_path}"
  else
    echo "(missing)"
  fi
}

echo
echo "=== state.json ==="
STATE_FILE="${MEM_DIR}/state.json"
if [[ -f "${STATE_FILE}" ]]; then
  if command -v python3 >/dev/null 2>&1; then
    if ! python3 -m json.tool "${STATE_FILE}" >/dev/null 2>&1; then
      echo "[warning] state.json is not valid JSON" >&2
    fi
  elif command -v jq >/dev/null 2>&1; then
    if ! jq empty "${STATE_FILE}" >/dev/null 2>&1; then
      echo "[warning] state.json is not valid JSON" >&2
    fi
  fi
  cat "${STATE_FILE}"
else
  echo "(missing)"
fi

print_file_section "profile.md" "${MEM_DIR}/profile.md"
print_file_section "shared_memes.md" "${MEM_DIR}/shared_memes.md"

echo
LATEST_DIARY=""
if [[ -d "${MEM_DIR}/diary" ]]; then
  LATEST_DIARY="$(find "${MEM_DIR}/diary" -maxdepth 1 -type f -name '*.md' 2>/dev/null | LC_ALL=C sort | tail -n 1 || true)"
fi

if [[ -n "${LATEST_DIARY}" ]]; then
  echo "=== latest diary: $(basename "${LATEST_DIARY}") (last ${DIARY_LINES} lines) ==="
  tail -n "${DIARY_LINES}" "${LATEST_DIARY}"
else
  echo "=== latest diary ==="
  echo "(none)"
fi

if [[ "${INCLUDE_PRS}" -eq 1 ]]; then
  echo
  echo "=== recent PRs ==="
  if command -v gh >/dev/null 2>&1 && [[ -d "${MEM_DIR}/.git" ]]; then
    run_gh_pr_list() {
      (
        cd "${MEM_DIR}"
        gh pr list --state all --limit 5 \
          --json number,title,state,headRefName,mergedAt,closedAt 2>/dev/null
      )
    }
    if command -v timeout >/dev/null 2>&1; then
      PR_OUTPUT="$(timeout 8 bash -c 'cd "$1" && gh pr list --state all --limit 5 --json number,title,state,headRefName,mergedAt,closedAt 2>/dev/null' _ "${MEM_DIR}" || true)"
    else
      PR_OUTPUT="$(run_gh_pr_list || true)"
    fi
    if [[ -n "${PR_OUTPUT}" ]]; then
      printf '%s\n' "${PR_OUTPUT}"
    else
      echo "(unavailable or none)"
    fi
  else
    echo "(gh CLI unavailable or not a git repository)"
  fi
fi

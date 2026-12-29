#!/usr/bin/env bash
set -euo pipefail

# Register or unregister this repository's .agents/skills directory in
# ~/.gemini/config/skills.json so the hakimi skill is available globally
# across all local Antigravity workspaces.

REPO_URL="https://github.com/1186117865zzj-byte/hakimi-skill.git"
DEFAULT_DIR="${HOME}/hakimi-skill"
CONFIG_DIR="${HOME}/.gemini/config"
CONFIG_FILE="${CONFIG_DIR}/skills.json"

MODE="install"
CUSTOM_DIR=""

usage() {
  cat <<'EOF'
Usage: install-local.sh [--uninstall] [repo_dir]

Options:
  --uninstall   Remove this repository's .agents/skills entry from ~/.gemini/config/skills.json
  -h, --help    Show this help message
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --uninstall)
      MODE="uninstall"
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    -*)
      echo "Error: unknown option: $1" >&2
      usage >&2
      exit 1
      ;;
    *)
      if [[ -n "${CUSTOM_DIR}" ]]; then
        echo "Error: unexpected extra argument: $1" >&2
        usage >&2
        exit 1
      fi
      CUSTOM_DIR="$1"
      shift
      ;;
  esac
done

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CANDIDATE_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

if [[ -n "${CUSTOM_DIR}" ]]; then
  REPO_DIR="${CUSTOM_DIR}"
elif [[ -f "${CANDIDATE_ROOT}/.agents/skills/hakimi/SKILL.md" ]]; then
  REPO_DIR="${CANDIDATE_ROOT}"
else
  REPO_DIR="${DEFAULT_DIR}"
fi

if [[ "${MODE}" == "install" ]]; then
  if [[ ! -f "${REPO_DIR}/.agents/skills/hakimi/SKILL.md" ]]; then
    if [[ -d "${REPO_DIR}/.git" ]]; then
      echo "Updating existing repository in ${REPO_DIR}..."
      git -C "${REPO_DIR}" pull --ff-only
    else
      echo "Cloning ${REPO_URL} into ${REPO_DIR}..."
      git clone "${REPO_URL}" "${REPO_DIR}"
    fi
  fi
fi

# Normalize REPO_DIR when the directory exists.
if [[ -d "${REPO_DIR}" ]]; then
  REPO_DIR="$(cd "${REPO_DIR}" && pwd)"
fi

SKILLS_PATH="${REPO_DIR}/.agents/skills"
if [[ "${SKILLS_PATH}" == "${HOME}/"* ]]; then
  ENTRY_PATH="~/${SKILLS_PATH#"${HOME}/"}"
else
  ENTRY_PATH="${SKILLS_PATH}"
fi

TMP_FILE=""
cleanup() {
  if [[ -n "${TMP_FILE}" && -f "${TMP_FILE}" ]]; then
    rm -f "${TMP_FILE}"
  fi
}
trap cleanup EXIT

if [[ "${MODE}" == "uninstall" ]]; then
  if [[ ! -s "${CONFIG_FILE}" ]]; then
    echo "No ${CONFIG_FILE} found; nothing to uninstall."
    exit 0
  fi

  if command -v python3 >/dev/null 2>&1; then
    python3 - "${CONFIG_FILE}" "${ENTRY_PATH}" "${SKILLS_PATH}" <<'PY'
import json, sys

config_file, entry_path, skills_path = sys.argv[1], sys.argv[2], sys.argv[3]
targets = {entry_path, skills_path}

with open(config_file, "r", encoding="utf-8") as f:
    data = json.load(f)

if not isinstance(data, dict):
    raise SystemExit(f"Expected JSON object in {config_file}")

entries = data.get("entries", [])
if not isinstance(entries, list):
    raise SystemExit(f"Expected 'entries' array in {config_file}")

new_entries = [
    e for e in entries
    if not (isinstance(e, dict) and e.get("path") in targets)
]

if len(new_entries) != len(entries):
    data["entries"] = new_entries
    with open(config_file, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print(f"Removed {entry_path} from {config_file}")
else:
    print(f"{entry_path} was not registered in {config_file}")
PY
  elif command -v jq >/dev/null 2>&1; then
    TMP_FILE="$(mktemp)"
    jq --arg p1 "${ENTRY_PATH}" --arg p2 "${SKILLS_PATH}" '
      .entries = ((.entries // []) | map(select((.path != $p1) and (.path != $p2))))
    ' "${CONFIG_FILE}" > "${TMP_FILE}"
    mv "${TMP_FILE}" "${CONFIG_FILE}"
    TMP_FILE=""
    echo "Removed ${ENTRY_PATH} from ${CONFIG_FILE} (if present)"
  else
    echo "Please install python3 or jq to update ${CONFIG_FILE}, or manually remove:"
    echo "  { \"path\": \"${ENTRY_PATH}\" }"
    exit 1
  fi

  echo "Done! Local Antigravity sessions will no longer load the hakimi skill globally."
  exit 0
fi

mkdir -p "${CONFIG_DIR}"

if command -v python3 >/dev/null 2>&1; then
  python3 - "${CONFIG_FILE}" "${ENTRY_PATH}" "${SKILLS_PATH}" <<'PY'
import json, os, sys

config_file, entry_path, skills_path = sys.argv[1], sys.argv[2], sys.argv[3]
targets = {entry_path, skills_path}
data = {}
if os.path.exists(config_file) and os.path.getsize(config_file) > 0:
    with open(config_file, "r", encoding="utf-8") as f:
        data = json.load(f)

if not isinstance(data, dict):
    raise SystemExit(f"Expected JSON object in {config_file}")

entries = data.setdefault("entries", [])
if not isinstance(entries, list):
    raise SystemExit(f"Expected 'entries' array in {config_file}")

existing_paths = {e.get("path") for e in entries if isinstance(e, dict)}
if not (targets & existing_paths):
    entries.append({"path": entry_path})
    with open(config_file, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print(f"Added {entry_path} to {config_file}")
else:
    print(f"{entry_path} is already registered in {config_file}")
PY
elif command -v jq >/dev/null 2>&1; then
  if [[ -s "${CONFIG_FILE}" ]]; then
    TMP_FILE="$(mktemp)"
    jq --arg p1 "${ENTRY_PATH}" --arg p2 "${SKILLS_PATH}" '
      .entries = ((.entries // []) | if any(.[]; .path == $p1 or .path == $p2) then . else . + [{"path": $p1}] end)
    ' "${CONFIG_FILE}" > "${TMP_FILE}"
    mv "${TMP_FILE}" "${CONFIG_FILE}"
    TMP_FILE=""
  else
    printf '{\n  "entries": [\n    {\n      "path": "%s"\n    }\n  ]\n}\n' "${ENTRY_PATH}" > "${CONFIG_FILE}"
  fi
  echo "Registered ${ENTRY_PATH} in ${CONFIG_FILE}"
else
  if [[ -s "${CONFIG_FILE}" ]]; then
    echo "Please install python3 or jq to merge into existing ${CONFIG_FILE}, or manually add:"
    echo "  { \"path\": \"${ENTRY_PATH}\" }"
    exit 1
  fi
  printf '{\n  "entries": [\n    {\n      "path": "%s"\n    }\n  ]\n}\n' "${ENTRY_PATH}" > "${CONFIG_FILE}"
  echo "Created ${CONFIG_FILE} with ${ENTRY_PATH}"
fi

echo "Done! Local Antigravity sessions will now automatically discover the hakimi skill."

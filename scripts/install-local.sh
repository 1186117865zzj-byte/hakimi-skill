#!/usr/bin/env bash
set -euo pipefail

# Register this repository's .agents/skills directory in ~/.gemini/config/skills.json
# so the hakimi skill is available globally across all local Antigravity workspaces.

REPO_URL="https://github.com/1186117865zzj-byte/hakimi-skill.git"
DEFAULT_DIR="${HOME}/hakimi-skill"
CONFIG_DIR="${HOME}/.gemini/config"
CONFIG_FILE="${CONFIG_DIR}/skills.json"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CANDIDATE_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

if [[ -f "${CANDIDATE_ROOT}/.agents/skills/hakimi/SKILL.md" ]]; then
  REPO_DIR="${CANDIDATE_ROOT}"
else
  REPO_DIR="${1:-${DEFAULT_DIR}}"
  if [[ -d "${REPO_DIR}/.git" ]]; then
    echo "Updating existing repository in ${REPO_DIR}..."
    git -C "${REPO_DIR}" pull --ff-only
  else
    echo "Cloning ${REPO_URL} into ${REPO_DIR}..."
    git clone "${REPO_URL}" "${REPO_DIR}"
  fi
fi

SKILLS_PATH="${REPO_DIR}/.agents/skills"
if [[ "${SKILLS_PATH}" == "${HOME}/"* ]]; then
  ENTRY_PATH="~/${SKILLS_PATH#"${HOME}/"}"
else
  ENTRY_PATH="${SKILLS_PATH}"
fi

mkdir -p "${CONFIG_DIR}"

if command -v python3 >/dev/null 2>&1; then
  python3 - "${CONFIG_FILE}" "${ENTRY_PATH}" <<'PY'
import json, os, sys

config_file, entry_path = sys.argv[1], sys.argv[2]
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
if entry_path not in existing_paths:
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
    jq --arg p "${ENTRY_PATH}" '
      .entries = ((.entries // []) | if any(.[]; .path == $p) then . else . + [{"path": $p}] end)
    ' "${CONFIG_FILE}" > "${TMP_FILE}"
    mv "${TMP_FILE}" "${CONFIG_FILE}"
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

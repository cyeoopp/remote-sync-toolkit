#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=/dev/null
source "${SCRIPT_DIR}/lib.sh"

echo "WARNING: This will mirror local -> remote with --delete."
echo "Remote: ${REMOTE_USER_HOST}:${REMOTE_DIR}"
echo "Local : ${LOCAL_DIR}"
read -r -p "Type YES to continue: " CONFIRM
if [[ "${CONFIRM}" != "YES" ]]; then
  echo "Aborted."
  exit 1
fi

ensure_remote_dir "${REMOTE_DIR}"
with_retries "Mirror" rsync_mirror_project

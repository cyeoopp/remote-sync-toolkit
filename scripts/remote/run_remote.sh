#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=/dev/null
source "${SCRIPT_DIR}/lib.sh"

if [[ $# -lt 1 ]]; then
  echo "Usage: bash run_remote.sh \"your command here\""
  exit 1
fi

mkdir -p "${LOCAL_LOG_DIR}"

RUN_ID="$(date +%Y%m%d_%H%M%S)"
REMOTE_LOG_FILE="${REMOTE_LOG_DIR}/run_${RUN_ID}.log"
REMOTE_COMMAND="$*"

echo "Running on ${REMOTE_USER_HOST}:${REMOTE_DIR}"
echo "Command: ${REMOTE_COMMAND}"
echo "Remote log: ${REMOTE_LOG_FILE}"

ensure_remote_dir "${REMOTE_LOG_DIR}"
remote_exec "cd $(quote "${REMOTE_DIR}") && ( ${REMOTE_COMMAND} ) 2>&1 | tee -a $(quote "${REMOTE_LOG_FILE}")"
with_retries "Pull logs" rsync_pull_logs

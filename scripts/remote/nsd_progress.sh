#!/usr/bin/env bash
set -euo pipefail

# Monitor NSD download progress on server via SSH.
# Usage: bash nsd_progress.sh

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=/dev/null
source "${SCRIPT_DIR}/lib.sh"

: "${NSD_OUT_DIR:?Set NSD_OUT_DIR in config.local.sh or the environment}"

remote_exec "echo \"=== NSD progress @ \$(date) ===\"; du -sh $(quote "${NSD_OUT_DIR}") 2>/dev/null || true; du -sh $(quote "${NSD_OUT_DIR}/nsddata_stimuli") 2>/dev/null || true; du -sh $(quote "${NSD_OUT_DIR}/nsddata_betas") 2>/dev/null || true; ps -ef | grep \"aws s3 sync --no-sign-request --only-show-errors s3://natural-scenes-dataset\" | grep -v grep | wc -l; echo \"Active sync processes above\""

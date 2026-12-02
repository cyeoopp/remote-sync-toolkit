#!/usr/bin/env bash

# Central configuration for scripts in this directory.
# Copy scripts/remote into another project; keep private settings in config.local.sh.
# Every value can still be overridden by exporting the same variable before run.

REMOTE_CONFIG_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REMOTE_PROJECT_ROOT="$(cd "${REMOTE_CONFIG_DIR}/../.." && pwd)"

# Load private overrides before assigning portable defaults.
if [[ -f "${REMOTE_CONFIG_DIR}/config.local.sh" ]]; then
  # shellcheck source=/dev/null
  source "${REMOTE_CONFIG_DIR}/config.local.sh"
fi

# Connection
REMOTE_USER_HOST="${REMOTE_USER_HOST:-}"
REMOTE_DIR="${REMOTE_DIR:-}"
LOCAL_DIR="${LOCAL_DIR:-${REMOTE_PROJECT_ROOT}}"

# Logs
REMOTE_LOG_DIR="${REMOTE_LOG_DIR:-${REMOTE_DIR:+${REMOTE_DIR}/logs}}"
LOCAL_LOG_DIR="${LOCAL_LOG_DIR:-${LOCAL_DIR}/logs/server}"

# Rsync
RSYNC_TIMEOUT="${RSYNC_TIMEOUT:-60}"
RSYNC_CONTIMEOUT="${RSYNC_CONTIMEOUT:-15}"
RSYNC_RETRIES="${RSYNC_RETRIES:-3}"
RSYNC_RETRY_DELAY="${RSYNC_RETRY_DELAY:-5}"
RSYNC_MAX_SIZE_MB="${RSYNC_MAX_SIZE_MB:-100}"

RSYNC_EXCLUDES=(
  "--exclude=.git/"
  "--exclude=*.local.sh"
  "--exclude=*.local.md"
  "--exclude=*.local.json"
  "--exclude=.env"
  "--exclude=.env.*"
  "--exclude=*.pem"
  "--exclude=*.key"
  "--exclude=*.p12"
  "--exclude=.DS_Store"
  "--exclude=__MACOSX/"
  "--exclude=._*"
  "--exclude=images/"
  "--exclude=cache/"
  "--exclude=logs/"
  "--exclude=ckpt/"
  "--exclude=__pycache__/"
  "--exclude=*.ckpt"
  "--exclude=*.pth"
  "--exclude=*.pt"
  "--exclude=*.bin"
  "--exclude=*.zip"
  "--exclude=*.tar"
  "--exclude=*.tar.gz"
  "--exclude=*.tgz"
  "--exclude=*.7z"
  "--exclude=*.rar"
  "--exclude=*.mp4"
  "--exclude=*.mov"
  "--exclude=*.avi"
  "--exclude=*.mkv"
  "--exclude=*.jpg"
  "--exclude=*.jpeg"
  "--exclude=*.png"
  "--exclude=*.gif"
  "--exclude=*.pdf"
)

# SSH
SSH_CONNECT_TIMEOUT="${SSH_CONNECT_TIMEOUT:-15}"

# Project-specific remote data defaults
NSD_OUT_DIR="${NSD_OUT_DIR:-}"
LAION_IMG_ROOT="${LAION_IMG_ROOT:-}"
LAION_EMBEDDING_OUT_DIR="${LAION_EMBEDDING_OUT_DIR:-}"
LAION_BOOTSTRAP_SRC="${LAION_BOOTSTRAP_SRC:-${LAION_EMBEDDING_OUT_DIR:+${LAION_EMBEDDING_OUT_DIR}/laion20k.npy}}"
LAION_BOOTSTRAP_SRC_PATHS="${LAION_BOOTSTRAP_SRC_PATHS:-}"
OPENIMAGES_BOOTSTRAP_OUT="${OPENIMAGES_BOOTSTRAP_OUT:-}"
CLIP_BATCH_SIZE="${CLIP_BATCH_SIZE:-128}"

# Python runtime used by data helper scripts
REMOTE_CONDA_BASE="${REMOTE_CONDA_BASE:-}"
REMOTE_CONDA_ENV="${REMOTE_CONDA_ENV:-base}"
REMOTE_PYTHON_BIN="${REMOTE_PYTHON_BIN:-python3}"

# Laptop proxy forwarded to the server through SSH.
# Empty server port means the same port as PROXY_LOCAL_PORT.
LOCAL_PYTHON_BIN="${LOCAL_PYTHON_BIN:-python3}"
PROXY_LOCAL_PORT="${PROXY_LOCAL_PORT:-7890}"
PROXY_REMOTE_PORT="${PROXY_REMOTE_PORT:-}"
PROXY_SSH_PORT="${PROXY_SSH_PORT:-}"
PROXY_TYPE="${PROXY_TYPE:-http}"

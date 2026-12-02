#!/usr/bin/env bash
# Copy to config.local.sh (ignored by Git). Replace example values locally.
REMOTE_USER_HOST="${REMOTE_USER_HOST:-user@server}"
REMOTE_DIR="${REMOTE_DIR:-/srv/project}"
# LOCAL_DIR="${LOCAL_DIR:-/path/to/local/project}"
PROXY_LOCAL_PORT="${PROXY_LOCAL_PORT:-7890}"
PROXY_REMOTE_PORT="${PROXY_REMOTE_PORT:-}"
PROXY_SSH_PORT="${PROXY_SSH_PORT:-}"
PROXY_TYPE="${PROXY_TYPE:-http}"
# Optional data helper configuration:
# NSD_OUT_DIR="/srv/datasets/nsd"
# LAION_IMG_ROOT="/srv/datasets/images"
# LAION_EMBEDDING_OUT_DIR="/srv/features/laion"
# OPENIMAGES_BOOTSTRAP_OUT="/srv/features/openimages"
# REMOTE_CONDA_BASE="/opt/conda"
# REMOTE_CONDA_ENV="base"

#!/usr/bin/env bash
set -euo pipefail

REMOTE_LIB_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=/dev/null
source "${REMOTE_LIB_DIR}/config.sh"

SSH_ARGS=(-o ConnectTimeout="${SSH_CONNECT_TIMEOUT}")

log() {
  echo "[$(date '+%F %T')] $*"
}

quote() {
  printf "%q" "$1"
}

require_remote_host() {
  if [[ -z "${REMOTE_USER_HOST}" ]]; then
    echo 'Set REMOTE_USER_HOST in config.local.sh or the environment.' >&2
    return 2
  fi
}

require_remote_project() {
  require_remote_host || return
  if [[ -z "${REMOTE_DIR}" ]]; then
    echo 'Set REMOTE_DIR in config.local.sh or the environment.' >&2
    return 2
  fi
}

remote_exec() {
  require_remote_host || return
  local command="$1"
  ssh "${SSH_ARGS[@]}" "${REMOTE_USER_HOST}" "bash -lc $(quote "${command}")"
}

with_retries() {
  local label="$1"
  shift
  local attempt

  for attempt in $(seq 1 "${RSYNC_RETRIES}"); do
    log "${label} attempt ${attempt}/${RSYNC_RETRIES}..."
    if "$@"; then
      log "${label} completed."
      return 0
    fi
    if [[ "${attempt}" -lt "${RSYNC_RETRIES}" ]]; then
      log "${label} failed; retrying in ${RSYNC_RETRY_DELAY}s..."
      sleep "${RSYNC_RETRY_DELAY}"
    fi
  done

  log "${label} failed after ${RSYNC_RETRIES} attempts."
  return 1
}

ensure_remote_dir() {
  require_remote_host || return
  if [[ -z "$1" ]]; then
    echo 'Set the remote directory in config.local.sh or the environment.' >&2
    return 2
  fi
  remote_exec "mkdir -p $(quote "$1")"
}

ensure_local_dir() {
  mkdir -p "$1"
}

rsync_push_project() {
  require_remote_project || return
  local -a args=(-azP --partial "--timeout=${RSYNC_TIMEOUT}" "--contimeout=${RSYNC_CONTIMEOUT}" "--max-size=${RSYNC_MAX_SIZE_MB}m")
  args+=("${RSYNC_EXCLUDES[@]}")
  rsync "${args[@]}" "${LOCAL_DIR}/" "${REMOTE_USER_HOST}:${REMOTE_DIR}/"
}

rsync_pull_project() {
  require_remote_project || return
  local -a args=(-azP --partial "--timeout=${RSYNC_TIMEOUT}" "--contimeout=${RSYNC_CONTIMEOUT}" "--max-size=${RSYNC_MAX_SIZE_MB}m")
  args+=("${RSYNC_EXCLUDES[@]}")
  rsync "${args[@]}" "${REMOTE_USER_HOST}:${REMOTE_DIR}/" "${LOCAL_DIR}/"
}

rsync_mirror_project() {
  require_remote_project || return
  local -a args=(-azP --partial "--timeout=${RSYNC_TIMEOUT}" "--contimeout=${RSYNC_CONTIMEOUT}" "--max-size=${RSYNC_MAX_SIZE_MB}m")
  args+=("${RSYNC_EXCLUDES[@]}")
  rsync "${args[@]}" --delete "${LOCAL_DIR}/" "${REMOTE_USER_HOST}:${REMOTE_DIR}/"
}

rsync_pull_logs() {
  require_remote_host || return
  if [[ -z "${REMOTE_LOG_DIR}" ]]; then
    echo 'Set REMOTE_LOG_DIR or REMOTE_DIR in config.local.sh or the environment.' >&2
    return 2
  fi
  local -a args=(-azP --partial "--timeout=${RSYNC_TIMEOUT}" "--contimeout=${RSYNC_CONTIMEOUT}")
  rsync "${args[@]}" "${REMOTE_USER_HOST}:${REMOTE_LOG_DIR}/" "${LOCAL_LOG_DIR}/"
}

#!/usr/bin/env bash
# Config-backed entry point for the standalone SSH proxy tool.
set -euo pipefail
proxy_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "${proxy_dir}/config.sh"
if [[ "${1:-}" == "--help" || "${1:-}" == "-h" ]]; then
  cat <<'HELP'
Usage: bash scripts/remote/proxy.sh [start|status|stop|env|shell|run] [SSH_HOST [LOCAL_PORT]] [options]
Defaults come from config.sh. SSH_HOST and LOCAL_PORT override the configured values.
Options are passed to ssh_proxy.py, including --remote-port, --ssh-port and --check-url.
Examples:
  bash scripts/remote/proxy.sh start user@server 17891
  bash scripts/remote/proxy.sh status user@server 17891 --check-url https://auth.openai.com/
  bash scripts/remote/proxy.sh stop user@server 17891
HELP
  exit 0
fi
action="${1:-start}"
if (( $# > 0 )); then shift; fi
case "$action" in
  start|status|stop|env|shell|run) ;;
  *) echo "Unknown action: $action. Use --help." >&2; exit 2 ;;
esac
host="$REMOTE_USER_HOST"
local_port="$PROXY_LOCAL_PORT"
if (( $# > 0 )) && [[ "$1" != --* ]]; then host="$1"; shift; fi
if (( $# > 0 )) && [[ "$1" != --* ]]; then local_port="$1"; shift; fi
if [[ -z "$host" ]]; then
  echo 'Pass SSH_HOST or set REMOTE_USER_HOST in config.local.sh.' >&2
  exit 2
fi
args=("$host" "$local_port" --action "$action" --proxy-type "$PROXY_TYPE")
if [[ -n "$PROXY_REMOTE_PORT" ]]; then args+=(--remote-port "$PROXY_REMOTE_PORT"); fi
if [[ -n "$PROXY_SSH_PORT" ]]; then args+=(--ssh-port "$PROXY_SSH_PORT"); fi
exec "$LOCAL_PYTHON_BIN" "${proxy_dir}/ssh_proxy.py" "${args[@]}" "$@"

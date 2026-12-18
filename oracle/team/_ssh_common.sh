#!/usr/bin/env bash
# Shared SSH/SCP helpers with Instabox VM wake-up retry (exit 255)

validate_vm() {
  local vm="${1:-}"
  case "$vm" in
    vm1|vm2|vm3|vm4) return 0 ;;
    *)
      echo "ERROR: Invalid VM '$vm'. Expected one of: vm1, vm2, vm3, vm4." >&2
      return 1
      ;;
  esac
}

vm_entry_skill() {
  case "${1:-}" in
    vm1) echo "pa-orchestrator" ;;
    vm2) echo "video-editor-flow" ;;
    vm3) echo "yt-manager-flow" ;;
    vm4) echo "n8n-manager-flow" ;;
    *) return 1 ;;
  esac
}

vm_role_path() {
  case "${1:-}" in
    vm1) echo "/data/workspace/personal-assistant/ROLE.md" ;;
    vm2) echo "/data/workspace/video-editor/ROLE.md" ;;
    vm3) echo "/data/workspace/youtube-manager/ROLE.md" ;;
    vm4) echo "/data/workspace/n8n-manager/ROLE.md" ;;
    *) return 1 ;;
  esac
}

ssh_retry() {
  local vm="$1"
  local cmd="$2"
  local attempt=1
  local max_attempts=4
  local rc=0

  while [ "$attempt" -le "$max_attempts" ]; do
    rc=0
    timeout 25 ssh -n -o BatchMode=yes -o ConnectTimeout=8 -o StrictHostKeyChecking=accept-new "$vm" "$cmd" || rc=$?
    if [ "$rc" -ne 255 ]; then
      return "$rc"
    fi
    if [ "$attempt" -lt "$max_attempts" ]; then
      sleep 5
    fi
    attempt=$((attempt + 1))
  done
  return "$rc"
}

ssh_retry_script() {
  local vm="$1"
  local script_body="$2"
  local attempt=1
  local max_attempts=4
  local rc=0

  while [ "$attempt" -le "$max_attempts" ]; do
    rc=0
    timeout 25 ssh -o BatchMode=yes -o ConnectTimeout=8 -o StrictHostKeyChecking=accept-new "$vm" "bash -s" <<< "$script_body" || rc=$?
    if [ "$rc" -ne 255 ]; then
      return "$rc"
    fi
    if [ "$attempt" -lt "$max_attempts" ]; then
      sleep 5
    fi
    attempt=$((attempt + 1))
  done
  return "$rc"
}

scp_retry() {
  local vm="$1"
  local remote_path="$2"
  local local_dest="$3"
  local attempt=1
  local max_attempts=4
  local rc=0

  while [ "$attempt" -le "$max_attempts" ]; do
    rc=0
    timeout 120 scp -o BatchMode=yes -o ConnectTimeout=8 -o StrictHostKeyChecking=accept-new "$vm:$remote_path" "$local_dest" < /dev/null || rc=$?
    if [ "$rc" -ne 255 ]; then
      return "$rc"
    fi
    if [ "$attempt" -lt "$max_attempts" ]; then
      sleep 5
    fi
    attempt=$((attempt + 1))
  done
  return "$rc"
}

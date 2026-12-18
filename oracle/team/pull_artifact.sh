#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/_ssh_common.sh"

VM="${1:?Usage: pull_artifact.sh <vm1|vm2|vm3|vm4> <remote_path> <local_dest>}"
REMOTE_PATH="${2:?Missing remote_path}"
LOCAL_DEST="${3:?Missing local_dest}"

validate_vm "$VM"
mkdir -p "$(dirname "$LOCAL_DEST")"
scp_retry "$VM" "$REMOTE_PATH" "$LOCAL_DEST"
if [ ! -s "$LOCAL_DEST" ]; then
  echo "ERROR: Pulled file is missing or empty: $LOCAL_DEST" >&2
  exit 1
fi
ls -lh "$LOCAL_DEST"
if [[ "$LOCAL_DEST" == *.mp4 ]]; then
  if command -v ffprobe >/dev/null 2>&1; then
    ffprobe -v error -show_entries format=duration,size -show_entries stream=codec_type,width,height -of compact "$LOCAL_DEST"
  else
    REMOTE_Q="$(printf '%q' "$REMOTE_PATH")"
    ssh_retry "$VM" "ffprobe -v error -show_entries format=duration,size -show_entries stream=codec_type,width,height -of compact $REMOTE_Q"
  fi
fi
python3 /home/opc/team/jobs_ledger.py record-event --id "$VM" --dir "to_boss" --task "Pulled $(basename "$LOCAL_DEST")" || true

#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/_ssh_common.sh"

VM="${1:?Usage: cleanup_job.sh <vm1|vm2|vm3|vm4> <job_id> [--prune-temp]}"
JOB_ID="${2:?Missing job_id}"
MODE="${3:-full}"

validate_vm "$VM"
if [[ ! "$JOB_ID" =~ ^[A-Za-z0-9._-]+$ ]]; then
  echo "ERROR: Invalid job_id '$JOB_ID'." >&2
  exit 1
fi

if [ "$MODE" = "--prune-temp" ]; then
  ssh_retry "$VM" "rm -rf '/data/workspace/jobs/$JOB_ID/frames' '/data/workspace/jobs/$JOB_ID/tts_beats' '/data/workspace/jobs/$JOB_ID/work/frames' '/data/workspace/jobs/$JOB_ID/work/tts_beats'"
  python3 /home/opc/team/jobs_ledger.py mark-cleaned --vm "$VM" --job-id "$JOB_ID" --mode prune_temp || true
  echo "PRUNED_TEMP: $VM/$JOB_ID"
else
  rm -f "/home/opc/team/active_jobs/${VM}_${JOB_ID}"
  ssh_retry "$VM" "rm -rf '/data/workspace/jobs/$JOB_ID'"
  python3 /home/opc/team/jobs_ledger.py mark-cleaned --vm "$VM" --job-id "$JOB_ID" --mode full || true
  echo "CLEANED: $VM/$JOB_ID"
fi

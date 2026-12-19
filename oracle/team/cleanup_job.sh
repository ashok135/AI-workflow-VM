#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/_ssh_common.sh"

VM="${1:?Usage: cleanup_job.sh <vm1|vm2|vm3|vm4> <job_id> [--prune-temp|--failed-media]}"
JOB_ID="${2:?Missing job_id}"
MODE="${3:---prune-temp}"

validate_vm "$VM"
if [[ ! "$JOB_ID" =~ ^[A-Za-z0-9][A-Za-z0-9._-]*$ ]]; then
  echo "ERROR: Invalid job_id '$JOB_ID'." >&2
  exit 1
fi

if [ "$MODE" = "--prune-temp" ] || [ "$MODE" = "--failed-media" ]; then
  CLEANUP_B64="$(base64 -w0 "$SCRIPT_DIR/cleanup_worker.py")"
  ssh_retry "$VM" "echo '$CLEANUP_B64' | base64 -d | python3 - '/data/workspace/jobs/$JOB_ID' '$MODE'"
  python3 /home/opc/team/jobs_ledger.py mark-cleaned --vm "$VM" --job-id "$JOB_ID" --mode "${MODE#--}" || true
  echo "CLEANED: $VM/$JOB_ID $MODE"
else
  echo 'Unsupported cleanup mode; published media requires finalize_published.py proof.' >&2
  exit 2
fi

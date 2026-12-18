#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/_ssh_common.sh"

VM="${1:?Usage: cleanup_job.sh <vm1|vm2|vm3|vm4> <job_id>}"
JOB_ID="${2:?Missing job_id}"
validate_vm "$VM"
if [[ ! "$JOB_ID" =~ ^[A-Za-z0-9._-]+$ ]]; then
  echo "ERROR: Invalid job_id '$JOB_ID'." >&2
  exit 1
fi
rm -f "/home/opc/team/active_jobs/${VM}_${JOB_ID}"
ssh_retry "$VM" "rm -rf '/data/workspace/jobs/$JOB_ID'"
echo "CLEANED: $VM/$JOB_ID"

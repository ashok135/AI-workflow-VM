#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/_ssh_common.sh"

VM="${1:?Usage: delegate_vm.sh <vm1|vm2|vm3|vm4> <job_id> <brief_file>}"
JOB_ID="${2:?Missing job_id}"
BRIEF_FILE="${3:?Missing brief_file}"

validate_vm "$VM"
if [[ ! "$JOB_ID" =~ ^[A-Za-z0-9._-]+$ ]]; then
  echo "ERROR: Invalid job_id '$JOB_ID'. Use only letters, digits, '.', '_', '-'." >&2
  exit 1
fi
if [ ! -f "$BRIEF_FILE" ]; then
  echo "ERROR: Brief file not found: $BRIEF_FILE" >&2
  exit 1
fi

ENTRY_SKILL="$(vm_entry_skill "$VM")"
JOB_DIR="/data/workspace/jobs/$JOB_ID"
BRIEF_B64="$(base64 -w0 "$BRIEF_FILE")"

read -r -d '' REMOTE_BODY << 'EOF' || true
set -euo pipefail
mkdir -p /data/workspace/jobs
if [ "$VM" = "vm2" ]; then
  (
    flock -n 9 || {
      echo "BUSY: VM2 is already running another video job. Wait for it to finish."
      exit 2
    }
  ) 9>/data/workspace/jobs/.vm2_render.lock
fi

mkdir -p "$JOB_DIR/output"
echo "$BRIEF_B64" | base64 -d > "$JOB_DIR/brief.md"
{
  printf '\n---\nROLE ENTRY SKILL:\n- First call skill_view on %s and follow its workflow.\n\n' "$ENTRY_SKILL"
  printf 'MANDATORY JOB CONTRACT (ANTI-HALLUCINATION):\n'
  printf '1. Job directory: %s\n' "$JOB_DIR"
  printf '2. Save all final output files inside: %s/output/\n' "$JOB_DIR"
  printf '3. Before finishing, verify every output file exists and is non-empty using ls -lh (and ffprobe for .mp4).\n'
  printf '4. Write %s/status.json with valid JSON:\n' "$JOB_DIR"
  printf '   {"job_id":"%s","state":"done_or_failed","deliverables":["/abs/path"],"verified":true,"notes":"short summary"}\n' "$JOB_ID"
  printf '5. NEVER claim a file or step succeeded unless you directly observed the verified output on disk.\n'
} >> "$JOB_DIR/brief.md"

{
  printf '#!/usr/bin/env bash\nset -uo pipefail\n'
  printf 'VM=%q\nJOB_ID=%q\nJOB_DIR=%q\nENTRY_SKILL=%q\n' "$VM" "$JOB_ID" "$JOB_DIR" "$ENTRY_SKILL"
  cat << 'RUNSH'
if [ "$VM" = "vm2" ]; then
  exec 9>/data/workspace/jobs/.vm2_render.lock
  flock -n 9 || {
    printf '{"job_id":"%s","state":"failed","deliverables":[],"verified":false,"notes":"BUSY: VM2 render lock already held"}\n' "$JOB_ID" > "$JOB_DIR/status.json"
    exit 2
  }
fi

/data/workspace/hermes-agent/.venv/bin/hermes chat -Q --yolo -q "First load your role entry skill ($ENTRY_SKILL) with skill_view, then read $JOB_DIR/brief.md completely and execute the job. Write verified deliverables to $JOB_DIR/output/ and write $JOB_DIR/status.json before replying."
RC=$?
if [ ! -f "$JOB_DIR/status.json" ]; then
  printf '{"job_id":"%s","state":"failed","deliverables":[],"verified":false,"notes":"hermes exited with code %s without status.json"}\n' "$JOB_ID" "$RC" > "$JOB_DIR/status.json"
fi
RUNSH
} > "$JOB_DIR/run.sh"
chmod +x "$JOB_DIR/run.sh"

nohup bash "$JOB_DIR/run.sh" > "$JOB_DIR/run.log" 2>&1 < /dev/null &
echo $! > "$JOB_DIR/run.pid"
cat "$JOB_DIR/run.pid"
EOF

REMOTE_HEADER="$(printf 'VM=%q\nJOB_ID=%q\nJOB_DIR=%q\nENTRY_SKILL=%q\nBRIEF_B64=%q\n' "$VM" "$JOB_ID" "$JOB_DIR" "$ENTRY_SKILL" "$BRIEF_B64")"
REMOTE_SCRIPT="${REMOTE_HEADER}"$'\n'"${REMOTE_BODY}"

RC=0
OUT="$(ssh_retry_script "$VM" "$REMOTE_SCRIPT")" || RC=$?
if [ -n "$OUT" ]; then
  echo "$OUT"
fi
if [ "$RC" -ne 0 ]; then
  exit "$RC"
fi

mkdir -p /home/opc/team/active_jobs
echo "$VM|$JOB_ID|$(date +%s)" > "/home/opc/team/active_jobs/${VM}_${JOB_ID}"

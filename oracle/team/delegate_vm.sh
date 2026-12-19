#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/_ssh_common.sh"

VM="${1:?Usage: delegate_vm.sh <vm1|vm2|vm3|vm4> <job_id> <brief_file>}"
JOB_ID="${2:?Missing job_id}"
BRIEF_FILE="${3:?Missing brief_file}"

validate_vm "$VM"
if [[ ! "$JOB_ID" =~ ^[A-Za-z0-9][A-Za-z0-9._-]*$ ]]; then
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
SUPERVISOR_B64="$(base64 -w0 "$SCRIPT_DIR/job_supervisor.py")"
TASK_HINT="$(head -n 3 "$BRIEF_FILE" | tr '\n' ' ' | cut -c1-100)"
DEADLINE_SEC=$([ "$VM" = "vm2" ] && echo 2700 || echo 900)

read -r -d '' REMOTE_BODY << 'EOF' || true
set -euo pipefail
mkdir -p /data/workspace/jobs
# A retry after uncertain SSH delivery must not overwrite or relaunch this ID.
if [ -d "$JOB_DIR" ]; then
  TOKEN=$(printf '%s' "$BRIEF_B64" | sha256sum | cut -d' ' -f1)
  if [ "$(cat "$JOB_DIR/dispatch.token" 2>/dev/null)" = "$TOKEN" ] && [ -s "$JOB_DIR/run.pid" ]; then
    cat "$JOB_DIR/run.pid"
    exit 0
  fi
  echo "EXISTS: $JOB_ID; inspect existing status instead of relaunching" >&2
  exit 4
fi
if [ "$VM" = "vm2" ]; then
  (
    flock -n 9 || {
      echo "BUSY: VM2 is already running another video job. Wait for it to finish."
      exit 2
    }
  ) 9>/data/workspace/jobs/.vm2_render.lock

  # Watcher performs verified, stopped-job pruning; dispatch never deletes old jobs.
  DISK_PCT=$(df -P /data | awk 'NR==2 {gsub(/%/,"",$5); print $5}')
  if [ "${DISK_PCT:-0}" -ge 90 ]; then
    echo "DISK_CRITICAL: /data usage on VM2 is ${DISK_PCT}% (>= 90%). Clean verified jobs before starting new render." >&2
    exit 3
  fi

  # Upfront AGY quota preflight on VM2 (never fall back to NVIDIA codegen)
  QUOTA_LINE="$(timeout 15 /data/home/.local/bin/agy usage 2>/dev/null || true)"
  if echo "$QUOTA_LINE" | grep -qE "(^|[^0-9])0%([^0-9]|$)"; then
    mkdir -p "$JOB_DIR"
    printf '{"job_id":"%s","state":"blocked_agy_quota","business_status":"blocked_agy_quota","deliverables":[],"verified":false,"notes":"AGY quota is 0%% at preflight"}\n' "$JOB_ID" > "$JOB_DIR/status.json"
    echo "BLOCKED: AGY quota is 0% on VM2." >&2
    exit 10
  fi
fi

mkdir "$JOB_DIR" || exit 4
mkdir "$JOB_DIR/output"
printf '%s' "$BRIEF_B64" | sha256sum | cut -d' ' -f1 > "$JOB_DIR/dispatch.token"
echo "$SUPERVISOR_B64" | base64 -d > "$JOB_DIR/job_supervisor.py"
echo "$BRIEF_B64" | base64 -d > "$JOB_DIR/brief.md"
{
  printf '\n---\nROLE ENTRY SKILL:\n- First call skill_view on %s and follow its workflow.\n\n' "$ENTRY_SKILL"
  printf 'MANDATORY JOB CONTRACT (ANTI-HALLUCINATION):\n'
  printf '1. Job directory: %s\n' "$JOB_DIR"
  printf '2. Save all final output files inside: %s/output/\n' "$JOB_DIR"
  printf '3. Before finishing, verify every output file exists and is non-empty using ls -lh (and ffprobe for .mp4).\n'
  printf '4. Write %s/status.json with valid JSON:\n' "$JOB_DIR"
  printf '   {"job_id":"%s","state":"done_or_failed_or_blocked_agy_quota","business_status":"completed_or_published_or_blocked","deliverables":["/abs/path"],"verified":true,"notes":"short summary"}\n' "$JOB_ID"
  printf '5. NEVER claim a file or step succeeded unless you directly observed the verified output on disk.\n'
  if [ "$VM" = "vm2" ]; then
    printf '6. AGY alone must author script.md, storyboard.json, and scene code using run_agy_video.sh in a fresh generation directory. Hermes only orchestrates. Never edit creative source or shared tools yourself. No NVIDIA creative fallback. Missing AGY receipt is a failed job.\n'
    printf '7. Use single-agent AGY; never request /swarm or --swarm for scene code, scripts, keyframes, or thumbnails. Render only with render_router.py after AGY exits. Do not inspect or deliver partial MP4 files. One AGY revision at most within the deadline.\n'
  fi
} >> "$JOB_DIR/brief.md"

{
  printf '#!/usr/bin/env bash\nset -uo pipefail\n'
  printf 'VM=%q\nJOB_ID=%q\nJOB_DIR=%q\nENTRY_SKILL=%q\n' "$VM" "$JOB_ID" "$JOB_DIR" "$ENTRY_SKILL"
  cat << 'RUNSH'
if [ "$VM" = "vm2" ]; then
  exec 9>/data/workspace/jobs/.vm2_render.lock
  flock -n 9 || {
    printf '{"job_id":"%s","state":"failed","business_status":"failed_busy","deliverables":[],"verified":false,"notes":"BUSY: VM2 render lock already held"}\n' "$JOB_ID" > "$JOB_DIR/status.json"
    exit 2
  }
fi

RUNTIME=840
[ "$VM" != "vm2" ] || RUNTIME=2400
export VM
python3 "$JOB_DIR/job_supervisor.py" "$JOB_DIR" "$RUNTIME" /data/workspace/hermes-agent/.venv/bin/hermes chat -Q --yolo -q "First load your role entry skill ($ENTRY_SKILL) with skill_view, then read $JOB_DIR/brief.md completely and execute the job. Write verified deliverables to $JOB_DIR/output/ and write $JOB_DIR/status.json before replying."
RC=$?
if [ ! -f "$JOB_DIR/status.json" ]; then
  printf '{"job_id":"%s","state":"failed","business_status":"failed_no_status","deliverables":[],"verified":false,"notes":"hermes exited with code %s without status.json"}\n' "$JOB_ID" "$RC" > "$JOB_DIR/status.json"
fi
RUNSH
} > "$JOB_DIR/run.sh"
chmod +x "$JOB_DIR/run.sh"

nohup bash "$JOB_DIR/run.sh" > "$JOB_DIR/run.log" 2>&1 < /dev/null &
echo $! > "$JOB_DIR/run.pid"
cat "$JOB_DIR/run.pid"
EOF

REMOTE_HEADER="$(printf 'VM=%q\nJOB_ID=%q\nJOB_DIR=%q\nENTRY_SKILL=%q\nBRIEF_B64=%q\nSUPERVISOR_B64=%q\n' "$VM" "$JOB_ID" "$JOB_DIR" "$ENTRY_SKILL" "$BRIEF_B64" "$SUPERVISOR_B64")"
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
if [ -f "/home/opc/team/active_jobs/${VM}_${JOB_ID}" ]; then
  exit 0
fi
KNOWN="$(python3 /home/opc/team/jobs_ledger.py get-job --vm "$VM" --job-id "$JOB_ID")"
if [ "$KNOWN" != '{}' ]; then
  echo "Existing job retained; no duplicate dispatch or deadline reset."
  exit 0
fi
echo "$VM|$JOB_ID|$(date +%s)" > "/home/opc/team/active_jobs/${VM}_${JOB_ID}"
python3 /home/opc/team/jobs_ledger.py record-dispatch --vm "$VM" --job-id "$JOB_ID" --deadline-sec "$DEADLINE_SEC" --task "$TASK_HINT" || true

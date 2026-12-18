#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/_ssh_common.sh"

TARGET="${1:?Usage: check_vm.sh <vm1|vm2|vm3|vm4|all> [job_id|--health]}"
ARG2="${2:-}"

check_job() {
  local vm="$1" job_id="$2"
  validate_vm "$vm"
  if [[ ! "$job_id" =~ ^[A-Za-z0-9._-]+$ ]]; then
    echo "ERROR: Invalid job_id '$job_id'." >&2
    exit 1
  fi
  local job_dir="/data/workspace/jobs/$job_id"
  read -r -d '' JOB_SCRIPT << EOF || true
JOB_DIR='$job_dir'
PID=\$(cat "\$JOB_DIR/run.pid" 2>/dev/null || true)
if [ -n "\$PID" ] && ps -p "\$PID" >/dev/null 2>&1; then
  echo "PROCESS: RUNNING (pid=\$PID)"
else
  echo "PROCESS: FINISHED (pid=\$PID)"
fi
echo '---STATUS_JSON---'
cat "\$JOB_DIR/status.json" 2>/dev/null || echo 'NO_STATUS_JSON'
echo '---OUTPUT_FILES---'
ls -lh "\$JOB_DIR/output/" 2>/dev/null || echo 'EMPTY'
echo '---LOG_TAIL---'
tail -n 20 "\$JOB_DIR/run.log" 2>/dev/null || true
EOF
  ssh_retry_script "$vm" "$JOB_SCRIPT"
}

check_health_vm() {
  local vm="$1"
  validate_vm "$vm"
  local entry_skill role_path workspace_dir
  entry_skill="$(vm_entry_skill "$vm")"
  role_path="$(vm_role_path "$vm")"
  workspace_dir="$(dirname "$role_path")"

  read -r -d '' HEALTH_SCRIPT << EOF || true
set -uo pipefail
FAIL=0
VM='$vm'
ENTRY_SKILL='$entry_skill'
ROLE_PATH='$role_path'
WORKSPACE_DIR='$workspace_dir'

echo "=== HEALTH CHECK: \$VM ==="

if [ -x /data/workspace/hermes-agent/.venv/bin/hermes ]; then
  echo "[OK] hermes binary executable"
else
  echo "[FAIL] hermes binary missing or not executable"
  FAIL=1
fi

if [ -d "\$WORKSPACE_DIR" ] && [ -s "\$ROLE_PATH" ]; then
  echo "[OK] role workspace & ROLE.md present (\$ROLE_PATH)"
else
  echo "[FAIL] missing role workspace or ROLE.md (\$ROLE_PATH)"
  FAIL=1
fi

if [ -f /data/home/.hermes/.no-bundled-skills ]; then
  echo "[OK] .no-bundled-skills present"
else
  echo "[FAIL] .no-bundled-skills missing"
  FAIL=1
fi

SKILLS_FOUND=\$(find /data/home/.hermes/skills -maxdepth 3 -name SKILL.md 2>/dev/null | sed 's|/data/home/.hermes/skills/||; s|/SKILL.md||' | sort | tr '\n' ' ')
if [ -s "/data/home/.hermes/skills/\$ENTRY_SKILL/SKILL.md" ]; then
  echo "[OK] entry skill installed (\$ENTRY_SKILL); skills: \$SKILLS_FOUND"
else
  echo "[FAIL] entry skill missing (\$ENTRY_SKILL); skills: \${SKILLS_FOUND:-none}"
  FAIL=1
fi

for legacy in /data/workspace/job-applier /data/workspace/video-worker /data/workspace/youtube-manager/reverse-video /data/workspace/worker; do
  if [ -e "\$legacy" ]; then
    echo "[FAIL] legacy path still exists: \$legacy"
    FAIL=1
  fi
done

if [ "\$VM" = "vm2" ]; then AGENTS_REM=\$(find /data/home/.agents/skills -mindepth 1 -maxdepth 1 \( ! -type l -o -xtype l \) 2>/dev/null || true); else AGENTS_REM=\$(find /data/home/.agents/skills -mindepth 1 -maxdepth 1 2>/dev/null || true); fi
if [ -n "\$AGENTS_REM" ]; then
  echo "[FAIL] legacy ~/.agents/skills entries remain: \$AGENTS_REM"
  FAIL=1
fi

CLAUDE_REM=\$(find /data/home/.claude/skills -mindepth 1 -maxdepth 1 2>/dev/null || true)
if [ -n "\$CLAUDE_REM" ]; then
  echo "[FAIL] legacy ~/.claude/skills entries remain: \$CLAUDE_REM"
  FAIL=1
fi

if [ "\$FAIL" -eq 0 ]; then
  echo "[OK] legacy paths clean"
fi

if [ "\$VM" = "vm1" ]; then
  if systemctl --user is-active beetlejuice-bot.service >/dev/null 2>&1; then
    echo "[OK] beetlejuice-bot.service active"
  else
    echo "[WARN] beetlejuice-bot.service inactive"
  fi
elif [ "\$VM" = "vm2" ]; then
  for bin in ffmpeg ffprobe node; do
    command -v "\$bin" >/dev/null 2>&1 && echo "[OK] \$bin present" || { echo "[FAIL] \$bin missing"; FAIL=1; }
  done
  DISK_PCT=\$(df -P /data | awk 'NR==2 {gsub(/%/,"",\$5); print \$5}')
  echo "[INFO] /data disk usage: \${DISK_PCT}%"
  [ "\${DISK_PCT:-0}" -ge 90 ] && { echo "[FAIL] /data disk >= 90%"; FAIL=1; }
  AGY_Q=\$(/data/home/.local/bin/agy usage 2>/dev/null | head -n 1 || echo "agy_err")
  echo "[INFO] agy: \$AGY_Q"
elif [ "\$VM" = "vm3" ]; then
  [ -s /data/workspace/youtube-manager/context/content_tracker.csv ] && echo "[OK] content_tracker.csv present" || { echo "[FAIL] content_tracker.csv missing"; FAIL=1; }
  ls /data/workspace/youtube-manager/*.json /data/workspace/youtube-manager/context/*.json 2>/dev/null | head -n 1 | grep -q . && echo "[OK] Google/YouTube credential json present" || echo "[WARN] Check YouTube/Drive credential json"
elif [ "\$VM" = "vm4" ]; then
  if curl -sf http://127.0.0.1:5678/healthz >/dev/null 2>&1; then
    echo "[OK] n8n :5678/healthz ok"
  else
    echo "[FAIL] n8n :5678/healthz unreachable"
    FAIL=1
  fi
fi

exit "\$FAIL"
EOF

  ssh_retry_script "$vm" "$HEALTH_SCRIPT"
}

if [ -n "$ARG2" ] && [ "$ARG2" != "--health" ]; then
  if [ "$TARGET" = "all" ]; then
    echo "ERROR: Job mode requires a specific VM (vm1|vm2|vm3|vm4), not 'all'." >&2
    exit 1
  fi
  check_job "$TARGET" "$ARG2"
  exit 0
fi

if [ "$TARGET" = "all" ]; then
  OVERALL=0
  for v in vm1 vm2 vm3 vm4; do
    if ! check_health_vm "$v"; then
      OVERALL=1
    fi
  done
  exit "$OVERALL"
else
  check_health_vm "$TARGET"
fi

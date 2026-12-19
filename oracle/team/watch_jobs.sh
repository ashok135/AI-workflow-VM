#!/usr/bin/env bash
set -euo pipefail
shopt -s nullglob
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/_ssh_common.sh"
exec 8>/home/opc/team/.watch_jobs.lock
flock -n 8 || exit 0

set -a
source /home/opc/.hermes/.env
set +a
CHAT_ID="${TELEGRAM_ALLOWED_USERS%%,*}"
NOW_TS="$(date +%s)"

for f in /home/opc/team/active_jobs/*; do
  [ -f "$f" ] || continue
  IFS='|' read -r VM JOB_ID STARTED < "$f"
  validate_vm "$VM" || continue
  [[ "$JOB_ID" =~ ^[A-Za-z0-9][A-Za-z0-9._-]*$ ]] || continue
  JOB_DIR="/data/workspace/jobs/$JOB_ID"

  read -r -d '' WATCH_SCRIPT << EOF || true
JOB_DIR='$JOB_DIR'
PID=\$(cat "\$JOB_DIR/run.pid" 2>/dev/null || true)
if [ -n "\$PID" ] && [ -r "/proc/\$PID/cmdline" ] && tr '\0' ' ' < "/proc/\$PID/cmdline" | grep -Fq -- "\$JOB_DIR/run.sh"; then
  STAGE='starting worker'
  if find "\$JOB_DIR/output" -maxdepth 1 -name '*.mp4' -print -quit 2>/dev/null | grep -q .; then
    STAGE='finalizing thumbnail and QC'
  elif find "\$JOB_DIR" -maxdepth 4 -name '*.partial.mp4' -print -quit 2>/dev/null | grep -q .; then
    STAGE='encoding video'
  elif find "\$JOB_DIR" -maxdepth 4 -type d -name 'frames-*' -print -quit 2>/dev/null | grep -q .; then
    STAGE='rendering frames'
  elif find "\$JOB_DIR" -maxdepth 4 -name agy_receipt.json -print -quit 2>/dev/null | grep -q .; then
    STAGE='preparing audio and render'
  elif find "\$JOB_DIR" -maxdepth 4 -name agy_video.log -print -quit 2>/dev/null | grep -q .; then
    STAGE='AGY code generation'
  fi
  echo "RUNNING:\$STAGE"
elif [ -f "\$JOB_DIR/status.json" ]; then
  printf 'STATUS:%s\n' "\$(tr -d '\n' < "\$JOB_DIR/status.json")"
else
  echo 'MISSING_STATUS'
fi
EOF

  RC=0
  RES="$(ssh_retry_script "$VM" "$WATCH_SCRIPT" 2>/dev/null)" || RC=$?

  LEDGER_JSON="$(python3 /home/opc/team/jobs_ledger.py get-job --vm "$VM" --job-id "$JOB_ID" 2>/dev/null || echo '{}')"
  DEADLINE_AT="$(python3 -c 'import json,sys; d=json.loads(sys.argv[1]); print(d.get("deadline_at", 0))' "$LEDGER_JSON")"
  UNREACH_CNT="$(python3 -c 'import json,sys; d=json.loads(sys.argv[1]); print(d.get("unreachable_count", 0))' "$LEDGER_JSON")"
  DEFAULT_MAX_SEC=$([ "$VM" = "vm2" ] && echo 2700 || echo 900)
  ELAPSED=$(( NOW_TS - ${STARTED:-$NOW_TS} ))
  PAST_DEADLINE=0
  if [ "${DEADLINE_AT:-0}" -gt 0 ] && [ "$NOW_TS" -gt "$DEADLINE_AT" ]; then
    PAST_DEADLINE=1
  elif [ "$ELAPSED" -gt "$DEFAULT_MAX_SEC" ]; then
    PAST_DEADLINE=1
  fi

  TERMINAL=0
  FINAL_STATE=""
  BIZ_STATUS=""
  VERIFIED_INT=0
  DELIV_JSON="[]"
  NOTES=""

  if [ "$RC" -ne 0 ] || [ -z "$RES" ]; then
    NEXT_UNREACH=$(( ${UNREACH_CNT:-0} + 1 ))
    if [ "$PAST_DEADLINE" -eq 1 ] || [ "$NEXT_UNREACH" -ge 20 ]; then
      # Unreachable is not proof that execution stopped. Keep tracking; never retry concurrently.
      python3 /home/opc/team/jobs_ledger.py update-status --vm "$VM" --job-id "$JOB_ID" \
        --state "ssh_unreachable" --business-status "unknown_execution" \
        --notes "Worker unreachable past deadline; do not retry until termination is confirmed" --unreachable-delta 1 || true
      python3 /home/opc/team/progress_notifier.py "$VM" "$JOB_ID" "VM unreachable; checking worker" "$ELAPSED" || true
      continue
    else
      python3 /home/opc/team/jobs_ledger.py update-status \
        --vm "$VM" --job-id "$JOB_ID" \
        --state "ssh_unreachable" --business-status "retrying_ssh" \
        --notes "Transient SSH miss #${NEXT_UNREACH}" --unreachable-delta 1 || true
      python3 /home/opc/team/progress_notifier.py "$VM" "$JOB_ID" "VM unreachable; retrying status check" "$ELAPSED" || true
      continue
    fi
  elif [[ "$RES" == RUNNING:* ]]; then
    STAGE="${RES#RUNNING:}"
    if [ "$PAST_DEADLINE" -eq 1 ]; then
      # New workers have a local process-group supervisor. Legacy workers may still be alive.
      python3 /home/opc/team/jobs_ledger.py update-status --vm "$VM" --job-id "$JOB_ID" \
        --state "running" --business-status "overdue_requires_inspection" \
        --notes "Still alive after ${ELAPSED}s; NOT terminal, do not retry or pull partial output" || true
      python3 /home/opc/team/progress_notifier.py "$VM" "$JOB_ID" "overdue, ${STAGE}" "$ELAPSED" || true
      continue
    else
      python3 /home/opc/team/jobs_ledger.py update-status \
        --vm "$VM" --job-id "$JOB_ID" \
        --state "running" --business-status "in_progress" \
        --notes "Heartbeat OK (${ELAPSED}s elapsed)" || true
      python3 /home/opc/team/progress_notifier.py "$VM" "$JOB_ID" "$STAGE" "$ELAPSED" || true
      continue
    fi
  elif [ "$RES" = "MISSING_STATUS" ]; then
    TERMINAL=1
    FINAL_STATE="failed_no_status"
    BIZ_STATUS="failed_no_status"
    NOTES="Worker process exited without writing status.json"
  elif [[ "$RES" == STATUS:* ]]; then
    RAW_JSON="${RES#STATUS:}"
    PARSED="$(python3 -c '
import json, sys
try:
    d = json.loads(sys.argv[1])
    st = str(d.get("state", "failed")).strip() or "failed"
    ver = 1 if d.get("verified") is True else 0
    deliv = json.dumps(d.get("deliverables", []))
    notes = str(d.get("notes", ""))[:400]
    biz = d.get("business_status") or ("completed_verified" if (st == "done" and ver == 1) else st)
    print(json.dumps({"state": st, "verified": ver, "deliverables": deliv, "notes": notes, "biz": biz}))
except Exception as e:
    print(json.dumps({"state": "failed", "verified": 0, "deliverables": "[]", "notes": f"Invalid status.json: {e}", "biz": "failed_invalid_json"}))
' "$RAW_JSON")"
    TERMINAL=1
    FINAL_STATE="$(python3 -c 'import json,sys; print(json.loads(sys.argv[1])["state"])' "$PARSED")"
    BIZ_STATUS="$(python3 -c 'import json,sys; print(json.loads(sys.argv[1])["biz"])' "$PARSED")"
    VERIFIED_INT="$(python3 -c 'import json,sys; print(json.loads(sys.argv[1])["verified"])' "$PARSED")"
    DELIV_JSON="$(python3 -c 'import json,sys; print(json.loads(sys.argv[1])["deliverables"])' "$PARSED")"
    NOTES="$(python3 -c 'import json,sys; print(json.loads(sys.argv[1])["notes"])' "$PARSED")"
  fi

  if [ "$TERMINAL" -eq 1 ]; then
    python3 /home/opc/team/jobs_ledger.py update-status \
      --vm "$VM" --job-id "$JOB_ID" \
      --state "$FINAL_STATE" --business-status "$BIZ_STATUS" \
      --verified "$VERIFIED_INT" --deliverables "$DELIV_JSON" --notes "$NOTES" || true

    # Auto-prune heavy intermediate frames/tts_beats on VM2 once verified done (keeps final deliverables)
    if [ "$VM" = "vm2" ] && [ "$FINAL_STATE" = "done" ] && [ "$VERIFIED_INT" -eq 1 ]; then
      /home/opc/team/cleanup_job.sh "$VM" "$JOB_ID" --prune-temp >/dev/null 2>&1 || true
    fi

    MSG="[$VM -> $JOB_ID] state=$FINAL_STATE business=$BIZ_STATUS verified=$VERIFIED_INT | $NOTES"
    NOTIFIED="$(python3 -c 'import json,sys; print(1 if json.loads(sys.argv[1]).get("tg_notified") else 0)' "$LEDGER_JSON")"
    if [ "$NOTIFIED" -eq 0 ] && [ -n "${TELEGRAM_BOT_TOKEN:-}" ] && [ -n "${CHAT_ID:-}" ]; then
      RESP="$(curl --max-time 15 -sf -X POST "https://api.telegram.org/bot${TELEGRAM_BOT_TOKEN}/sendMessage" \
        -d "chat_id=${CHAT_ID}" --data-urlencode "text=${MSG}" || true)"
      if echo "$RESP" | grep -q '"ok":true'; then
        NOTIFIED=1
      fi
    elif [ "$NOTIFIED" -eq 0 ]; then
      NOTIFIED=1
    fi

    if [ "$NOTIFIED" -eq 1 ]; then
      python3 /home/opc/team/jobs_ledger.py mark-notified --vm "$VM" --job-id "$JOB_ID" || true
      CLEAN_OK=1
      if [ "$VM" = "vm3" ] && [ "$FINAL_STATE" = "done" ] && [ "$BIZ_STATUS" = "published" ] && [ "$VERIFIED_INT" -eq 1 ]; then
        python3 /home/opc/team/finalize_published.py "$JOB_ID" || CLEAN_OK=0
      elif [[ "$FINAL_STATE" == failed* || "$FINAL_STATE" == stale_timeout || "$FINAL_STATE" == blocked_agy_* ]]; then
        if [[ "$RES" == STATUS:* ]]; then
          /home/opc/team/cleanup_job.sh "$VM" "$JOB_ID" --failed-media || CLEAN_OK=0
        fi
      fi
      if [ "$CLEAN_OK" -eq 1 ]; then
        rm -f "/home/opc/team/cleanup_alerts/${VM}_${JOB_ID}"
        rm -f "$f"
      else
        mkdir -p /home/opc/team/cleanup_alerts
        ALERT="/home/opc/team/cleanup_alerts/${VM}_${JOB_ID}"
        if [ ! -f "$ALERT" ]; then
          ALERT_MSG="[$VM -> $JOB_ID] Local media cleanup pending; status is $BIZ_STATUS. Retrying automatically; check watcher logs if it persists."
          if [ -n "${TELEGRAM_BOT_TOKEN:-}" ] && [ -n "${CHAT_ID:-}" ]; then
            ALERT_RESP="$(curl --max-time 15 -sf -X POST "https://api.telegram.org/bot${TELEGRAM_BOT_TOKEN}/sendMessage" \
              -d "chat_id=${CHAT_ID}" --data-urlencode "text=${ALERT_MSG}" || true)"
            if echo "$ALERT_RESP" | grep -q '"ok":true'; then
              touch "$ALERT"
            fi
          else
            touch "$ALERT"
          fi
        fi
      fi
    fi
  fi
done

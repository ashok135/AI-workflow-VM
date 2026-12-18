#!/usr/bin/env bash
set -euo pipefail
export PATH="/data/home/.local/bin:$PATH"

JOB_DIR="${1:-/data/workspace/video-editor}"
PROMPT_FILE="${2:-}"
shift 2 || true

USE_SWARM=0
MODEL_ARG="gemini-4-hydrogen-medium"
while [ $# -gt 0 ]; do
  case "$1" in
    --swarm) USE_SWARM=1; shift ;;
    --model) MODEL_ARG="${2:-}"; shift 2 ;;
    *) echo "Unknown arg: $1" >&2; exit 2 ;;
  esac
done

if [ -z "$PROMPT_FILE" ] || [ ! -f "$PROMPT_FILE" ]; then
  echo "Usage: $0 <job_or_work_dir> <prompt_file.md> [--swarm] [--model <slug>]" >&2
  exit 2
fi

# Fast upfront AGY quota & liveness preflight
QUOTA_OUT="$(/data/home/.local/bin/agy usage 2>&1 || true)"
if echo "$QUOTA_OUT" | grep -qiE "\b0%\b|not signed in|please sign in|expired"; then
  echo "AGY_FALLBACK_REQUIRED: QUOTA_OR_AUTH ($QUOTA_OUT)" >&2
  exit 10
fi
if ! timeout 45 /data/home/.local/bin/agy -p 'Return only JSON {"check":"ok"}. Do not use tools.' --disable-slash-commands --print-timeout 35s --json-schema '{"type":"object","properties":{"check":{"type":"string"}},"required":["check"]}' >/dev/null 2>&1; then
  echo "AGY_FALLBACK_REQUIRED: PREFLIGHT_FAILED" >&2
  exit 10
fi

cd "$JOB_DIR"
PROMPT_TEXT="$(cat "$PROMPT_FILE")"
if [ "$USE_SWARM" -eq 1 ] && [[ "$PROMPT_TEXT" != /swarm* ]]; then
  PROMPT_TEXT="/swarm Coordinate cleanly: spawn 2 workers (@scene_architect to craft rich 3D environment/props/lighting in code, @camera_verifier to review camera angles/easing/caption safe zones and run static syntax checks), then complete the deliverable files cleanly and shut down workers. Remember workers cannot call subagents; do any image generation in Coordinator only if needed.

${PROMPT_TEXT}"
fi

CMD=(
  /data/home/.local/bin/agy
  -p "$PROMPT_TEXT"
  --dangerously-skip-permissions
  --print-timeout 10m
  --add-dir /data/workspace/video-editor
  --add-dir "$JOB_DIR"
)
if [ -n "$MODEL_ARG" ]; then
  CMD+=(--model "$MODEL_ARG")
fi

RC=0
"${CMD[@]}" 2>&1 | tee "$JOB_DIR/agy_video.log" || RC=$?
if [ "$RC" -ne 0 ]; then
  if grep -qiE "quota|resource_exhausted|limit|authentication required|429" "$JOB_DIR/agy_video.log"; then
    echo "AGY_FALLBACK_REQUIRED: QUOTA_OR_AUTH" >&2
    exit 10
  fi
fi
exit "$RC"

#!/usr/bin/env bash
set -euo pipefail
export PATH="/data/home/.local/bin:$PATH"

JOB_DIR="${1:-/data/workspace/video-editor}"
PROMPT_FILE="${2:-}"
shift 2 || true

MODEL_ARG="gemini-4-hydrogen-high"
while [ $# -gt 0 ]; do
  case "$1" in
    --swarm) echo 'AGY single-agent mode: ignoring deprecated --swarm' >&2; shift ;;
    --model)
      [ "${2:-}" = "gemini-4-hydrogen-high" ] || { echo 'Video generation requires gemini-4-hydrogen-high' >&2; exit 2; }
      shift 2 ;;
    *) echo "Unknown arg: $1" >&2; exit 2 ;;
  esac
done

if [ -z "$PROMPT_FILE" ] || [ ! -f "$PROMPT_FILE" ]; then
  echo "Usage: $0 <job_or_work_dir> <prompt_file.md> [--swarm] [--model <slug>]" >&2
  exit 2
fi

# Fast upfront AGY quota & liveness preflight
QUOTA_OUT="$(timeout 30 /data/home/.local/bin/agy usage 2>&1)" || { echo 'AGY_UNAVAILABLE'; exit 11; }
if echo "$QUOTA_OUT" | grep -qiE "(^|[^0-9])0%([^0-9]|$)|not signed in|please sign in|expired"; then
  echo "AGY_FALLBACK_REQUIRED: QUOTA_OR_AUTH ($QUOTA_OUT)" >&2
  exit 10
fi
# The bounded real generation call is the liveness check; a second inference
# request can time out during model warm-up despite valid credentials/quota.

cd "$JOB_DIR"
if [ -f agy_receipt.json ]; then
  echo 'GENERATION_FROZEN: use a new generation directory for revisions' >&2
  exit 12
fi
if find . -maxdepth 1 -type f \( -name '*.html' -o -name '*.py' -o -name '*.js' -o -name 'script.md' -o -name 'storyboard.json' \) | grep -q .; then
  echo 'Use a fresh generation directory: creative input files already exist' >&2
  exit 12
fi
PROMPT_TEXT="$(cat "$PROMPT_FILE")"
if [[ "$PROMPT_TEXT" == /swarm* ]]; then
  echo 'AGY single-agent mode: removing embedded /swarm directive' >&2
  PROMPT_TEXT="${PROMPT_TEXT#*$'\n'}"
fi
PROMPT_TEXT+=$'\nMANDATORY HANDOFF: Generate script.md (final narration), storyboard.json (valid JSON), and all scene source in this directory. Do not render video, run ffmpeg, or change shared tools. Finish code generation and exit. The deterministic runner handles TTS/render/QC separately.'
PROMPT_TEXT+=$'\nUse one AGY agent only. Do not invoke /swarm or spawn workers. Complete the three creative files in one bounded pass.'
PROMPT_TEXT+=$'\n'
PROMPT_TEXT+="$(cat <<'DEEP_MINUTE'
DeepMinute creative direction for original explainers:
- Shorts: show a concrete visual puzzle in the first second. Let viewers predict what happens, demonstrate the mechanism, then replay the opening with the answer visible. Build a recurring series around one audience promise. If inviting a subscription, tie it to a specific related question after the reveal, not a generic request.
- Default Shorts caption size overrides older oversized presets: 38px at 720x1280 (57px at 1080x1920), scaled by actual canvas width. Sentence case, bold 700, 1.2 line height, 2px outline at 720 width, no heavy shadow or bounce. Prefer a single line with about 10px word spacing. Use one yellow keyword on a dark translucent backing. Measure after fonts load; split long phrases at a natural pause before wrapping to two lines. Keep the subject visible.
- Borrow pacing and visual techniques, not another channel's characters, compositions or wording. For Shorts, open on a visible surprise in the first second, not a title card or stacked questions. Example: "That yellow was there all summer." Show one green leaf wiping to yellow. Explain the hidden pigment, then contrast red pigments that some leaves make in autumn. Never imply every color was hidden.
- Write natural spoken sentences, one causal idea per beat. Name a technical term only after showing what it does. For a 40s Short aim for 80-95 words including pauses. Read for rhythm, remove filler and verify the explanation. Pay off the opening before one short, specific invitation, e.g. "Subscribe to find out why pine needles stay green." No generic outro or repeated prompts.
- Give each beat a start AND end time. Clear old labels, titles and props on transition. Keep one dominant subject filling roughly half the picture, and change framing when the idea changes. Keep character proportions, eyes, palette and lighting consistent. Use intentional poses; avoid frozen smiles, distorted mouths and floating disconnected parts.
- On 720x1280 Shorts, reserve x=50..620 for text, y=110..855 for visuals and y=870..1050 for captions. Scale proportionally. Use one short, high-contrast label at a time, never yellow on white. Measure actual rendered text bounds including outline and emphasis before placing it. Reflow or shorten labels rather than clipping.
- Group captions by spoken meaning (usually 2-4 words), never strand articles or split a name. Use actual word timestamps, clear on silence, and highlight one word by color without changing its size. Reserve explicit spaces between words. Fit at most two lines, centered within the caption region, with a dark backing. Never drop narration words to fit. Check the longest phrase and every beat transition in the scene code.
DEEP_MINUTE
)"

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
timeout --kill-after=15s 620s "${CMD[@]}" 2>&1 | tee "$JOB_DIR/agy_video.log" || RC=$?
if [ "$RC" -ne 0 ]; then
  if grep -qiE "quota|resource_exhausted|limit|authentication required|429" "$JOB_DIR/agy_video.log"; then
    echo "AGY_FALLBACK_REQUIRED: QUOTA_OR_AUTH" >&2
    exit 10
  fi
fi
if [ "$RC" -eq 0 ]; then
  python3 /data/workspace/video-editor/generation_contract.py "$JOB_DIR" "$MODEL_ARG"
fi
exit "$RC"

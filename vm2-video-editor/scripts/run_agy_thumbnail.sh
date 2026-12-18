#!/usr/bin/env bash
set -euo pipefail
export PATH="/data/home/.local/bin:$PATH"

JOB_DIR="${1:-/data/workspace/video-editor}"
PROMPT_FILE="${2:-}"
OUT_JPG="${3:-}"
shift 3 || true

USE_SWARM=0
ASPECT_ARG=""
MODEL_ARG="gemini-4-hydrogen-medium"
while [ $# -gt 0 ]; do
  case "$1" in
    --swarm) USE_SWARM=1; shift ;;
    --aspect) ASPECT_ARG="${2:-}"; shift 2 ;;
    --model) MODEL_ARG="${2:-}"; shift 2 ;;
    *) echo "Unknown arg: $1" >&2; exit 2 ;;
  esac
done

if [ -z "$PROMPT_FILE" ] || [ ! -f "$PROMPT_FILE" ] || [ -z "$OUT_JPG" ]; then
  echo "Usage: $0 <job_dir> <prompt_file.md> <out_jpg> [--swarm] [--model <slug>]" >&2
  exit 2
fi

mkdir -p "$(dirname "$OUT_JPG")" "$JOB_DIR"
RAW_BASE="$(cat "$PROMPT_FILE")"
if [ -z "$ASPECT_ARG" ]; then
  if echo "$RAW_BASE" | grep -qiE "9:16|vertical|shorts"; then
    ASPECT_ARG="9:16"
  else
    ASPECT_ARG="16:9"
  fi
fi
if [ "$ASPECT_ARG" = "9:16" ]; then
  TARGET_W=1080; TARGET_H=1920; ASPECT_LABEL="9:16 vertical (1080x1920)"
else
  TARGET_W=1280; TARGET_H=720; ASPECT_LABEL="16:9 landscape (1280x720)"
fi

if [ "$USE_SWARM" -eq 1 ]; then
  FULL_PROMPT="/swarm Create an ultra-engaging, viral MrBeast/Zack-D style ${ASPECT_LABEL} YouTube thumbnail (bold dramatic action/emotion, rich vibrant lighting, glowing highlights/arrows, 2-3 word high-contrast 3D hook text with heavy black outline, zero plain/minimalist backgrounds) for the brief below.
SWARM PLAN:
- You are the Coordinator. Only you can invoke generate_image / subagents and inspect image files; workers coordinate on the board only.
- Spawn exactly 2 focused workers:
  1) @director: propose 2 distinct CLICK-framework visual concepts (single focal subject, intense emotion/curiosity gap, matching the video style, optional <=3 word punchy hook text that complements rather than repeats the title, bottom-right safe corner clear).
  2) @critic: stress-test both concepts at 168x94px mobile feed scale, choose/sharpen the single winner, and post [done] with the final detailed ${ASPECT_LABEL} Nano Banana image prompt.
- Once @critic posts [done], kill/stop the swarm workers, then YOU (Coordinator) generate the ${ASPECT_LABEL} image directly using generate_image (or invoke_subagent image-generator), inspect it visually via view_file (do 1 quick edit pass ONLY if blurry, cluttered, or text is garbled), and save the clean image to: ${OUT_JPG}
Never write mock placeholder files.

BRIEF:
${RAW_BASE}"
else
  FULL_PROMPT="Use your built-in Nano Banana generate_image tool (or image-generator subagent) to create an ultra-engaging viral ${ASPECT_LABEL} YouTube thumbnail (dramatic close-up action/emotion, vibrant rim lighting, glowing contrast highlights, bold 2-3 word 3D hook text with heavy outline, rich detailed background, bottom-right corner clear). Never make it plain or simple. Inspect the generated image visually via view_file and save it to: ${OUT_JPG}

BRIEF:
${RAW_BASE}"
fi

STREAM_LOG="$JOB_DIR/agy_thumb_stream.jsonl"
CMD=(
  /data/home/.local/bin/agy
  -p "$FULL_PROMPT"
  --dangerously-skip-permissions
  --print-timeout 10m
  --output-format stream-json
  --add-dir /data/workspace/video-editor
  --add-dir "$JOB_DIR"
)
if [ -n "$MODEL_ARG" ]; then
  CMD+=(--model "$MODEL_ARG")
fi

cd "$JOB_DIR"
RC=0
"${CMD[@]}" > "$STREAM_LOG" 2>"$JOB_DIR/agy_thumb_stderr.log" || RC=$?

python3 - "$STREAM_LOG" "$JOB_DIR/agy_thumb_stderr.log" "$OUT_JPG" "$RC" "$TARGET_W" "$TARGET_H" <<'PY'
import json, shutil, sys
from pathlib import Path
from PIL import Image, ImageStat

stream_log = Path(sys.argv[1])
stderr_log = Path(sys.argv[2])
out_jpg = Path(sys.argv[3])
rc = int(sys.argv[4])
tw = int(sys.argv[5])
th = int(sys.argv[6])

conv_id = ""
result_obj = {}
errors = []
if stream_log.exists():
    for line in stream_log.read_text(errors="ignore").splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            ev = json.loads(line)
        except Exception:
            continue
        if ev.get("conversation_id") and not conv_id:
            conv_id = ev["conversation_id"]
        if ev.get("event") == "result":
            result_obj = ev.get("result", {})
            if result_obj.get("error"):
                errors.append(str(result_obj["error"]))

stderr_txt = stderr_log.read_text(errors="ignore") if stderr_log.exists() else ""
status = result_obj.get("status", "UNKNOWN")
resp_text = result_obj.get("response", "")
all_diag = f"{resp_text} {errors} {stderr_txt}".lower()

candidate = out_jpg if out_jpg.exists() and out_jpg.stat().st_size > 5000 else None
if candidate is None:
    search_roots = [out_jpg.parent]
    if conv_id:
        search_roots.append(Path.home() / ".gemini" / "antigravity-cli" / "brain" / conv_id)
    imgs = []
    for root in search_roots:
        if root.exists():
            for ext in ("*.png", "*.jpg", "*.jpeg", "*.webp"):
                imgs.extend(root.rglob(ext))
    imgs = [p for p in imgs if p.stat().st_size > 5000]
    if imgs:
        candidate = max(imgs, key=lambda p: p.stat().st_mtime)

if candidate is None:
    is_quota_or_auth = any(k in all_diag for k in ("quota", "resource_exhausted", "limit", "auth", "429"))
    tag = "AGY_FALLBACK_REQUIRED: QUOTA_OR_AUTH" if is_quota_or_auth else "AGY_THUMB_FAIL"
    print(f"{tag} rc={rc} status={status} errors={errors}", file=sys.stderr)
    sys.exit(10 if is_quota_or_auth else 1)

img = Image.open(candidate).convert("RGB")
scale = max(tw / img.width, th / img.height)
nw, nh = int(round(img.width * scale)), int(round(img.height * scale))
img = img.resize((nw, nh), Image.Resampling.LANCZOS)
left = (nw - tw) // 2
top = (nh - th) // 2
img = img.crop((left, top, left + tw, top + th))

tmp_out = out_jpg.with_suffix(".tmp.jpg")
for q in (92, 85, 78):
    img.save(tmp_out, format="JPEG", quality=q, optimize=True)
    if tmp_out.stat().st_size <= 2_000_000:
        break
shutil.move(str(tmp_out), str(out_jpg))

stat = ImageStat.Stat(img)
avg_std = sum(stat.stddev) / 3.0
if avg_std < 8.0 or out_jpg.stat().st_size < 10_000:
    print(f"AGY_THUMB_QC_FAIL std={avg_std:.2f} size={out_jpg.stat().st_size}", file=sys.stderr)
    sys.exit(2)

print(f"AGY_THUMB_OK conv={conv_id} src={candidate.name} out={out_jpg} size={out_jpg.stat().st_size} dim=1280x720 std={avg_std:.1f} status={status}")
PY

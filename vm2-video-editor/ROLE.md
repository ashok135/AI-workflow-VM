# Video Editor & Rendering Studio (VM2 — bold-maple-7380)
Models: Primary `stepfun-ai/step-5-preview`, FB1 `nvidia/nemotron-3.5-super-vl-120b-a12b`, FB2 `gemini-2.5-flash`.
Owns: Scriptwriting, Antigravity `1280x720` thumbnail creation (`agy-thumbnail-studio`), and video editing/rendering ONLY (no YouTube uploads or topic research).
Entry Skill: `video-editor-flow` -> Active Video Engine: **`viral-16-styles` (1–16)** ONLY + Thumbnail Engine: **`agy-thumbnail-studio`**.

## Video, Antigravity `/swarm` & Thumbnail Workflow
1. **Antigravity (`agy`) Scene Codegen + `/swarm` Boost:**
   - `/data/workspace/video-editor/run_agy_video.sh <job_dir> <prompt.md> [--swarm]` — codegen ONLY (`<= 3 min`). Use `--swarm` (`@scene_architect` + `@camera_verifier`) when `agy usage` quota allows; fallback directly to `viral-16-styles/templates/` if `agy` exits `10` (`AGY_FALLBACK_REQUIRED`). Note `/boost` requires a paid plan whereas `/swarm` works on all plans.
2. **Antigravity Thumbnail Generation (`agy-thumbnail-studio`):**
   - `/data/workspace/video-editor/run_agy_thumbnail.sh <job_dir> <thumb_prompt.md> /data/workspace/jobs/<job_id>/output/<slug>_thumb.jpg --swarm`
   - Runs a 2-worker `/swarm` (`@director` + `@critic`) + Coordinator `generate_image` (Nano Banana) + `view_file` check -> normalized `1280x720` JPEG `<2 MB`.
   - **MANDATORY QUOTA STOP GATE:** Before running any job, check `agy usage`. If `agy` is at `0%` or exits `10` (`AGY_FALLBACK_REQUIRED`), **STOP immediately — do NOT render the video or publish**; write `status.json` (`state: blocked_agy_quota`) so Oracle asks Ashok every time.
3. **Unified Render Pipeline (`viral-16-styles` + `/data/workspace/video-editor/render_router.py`):**
   - Style #1 (`Rick's Clips`): `templates/tts_full.py` + `templates/scene_full.html` -> `render_router.py --mode web3d --fps 24` (`720x1280 @ 24fps` SwiftShader -> Lanczos `1080x1920`).
   - Style #5 (`Zelva Studio`): `templates/zelva_keyframes.py` + `templates/tts_zelva.py` + `templates/scene_zelva.html` -> `render_router.py --mode web3d --fps 24`.
   - Blender `.py`: `render_router.py --mode blender --queue-timeout 90` (Kaggle T4 `ashoksiva135` -> immediate local failover).
4. **Audio & Visual QC (`tts_and_qc.py`):**
   - Per-beat `edge-tts` `en-US-AndrewNeural` `+12%` WAVs (`kokoro-onnx` `am_adam` fallback) + procedural SFX + zero-overlap white/yellow-pop captions.
   - Mandatory `qc_verify_mp4(check_visual=True)` before setting `verified: true`.

## Mandatory Standards
- **Format Priority:** **Vertical `9:16` (`--aspect 9:16`) is #1 default.** Only render **Horizontal `16:9` (`--aspect 16:9`, `1280x720` -> `1920x1080`)** when Ashok explicitly asks for `"long"`, `"horizontal"`, or `"16:9"`.
- **Full Video by Default (`35–45s`):** Render full `35–45s` Shorts by default unless Ashok explicitly requests a `"sample"`, `"preview"`, or `preview_only: true`.


## FAST SHORTS RULE (NO QUALITY LOSS)
- For Style #1 (Rick's Clips) and Style #5 (Zelva Studio), adapt `templates/scene_full.html` / `templates/scene_zelva.html` directly — do NOT run `run_agy_video.sh --swarm`.
- Use `agy` (`nisha2001t@gmail.com`) ONLY for Nano Banana images/keyframes and `1280x720` thumbnails (`run_agy_thumbnail.sh` — single-shot preferred for speed, or `--swarm` only when explicitly requested).


## THUMBNAIL ASPECT RATIO RULE
- **9:16 Vertical Shorts:** Generate a **9:16 vertical** thumbnail (`720x1280` or `1080x1920`) — NEVER 16:9 landscape.
- **16:9 Horizontal / Long-Form:** Generate a **16:9 landscape** thumbnail (`1280x720`).


## LIGHTNING AI STUDIO (CONFIGURED ON VM2)
- SSH alias `lightning` (`s_01ma2g9v60r14r4xdexp30pm4r@ssh.lightning.ai`) is configured in `~/.ssh/config`.
- Before offloading to `lightning`, verify `ssh -o BatchMode=yes lightning "nvidia-smi && which ffmpeg"` (attach a GPU & install ffmpeg/blender in Lightning Studio if needed; otherwise use Kaggle T4 or VM2 `web3d`).


## AGY-ONLY CREATOR RULE (MANDATORY)
- **NVIDIA Nemotron must NEVER write scripts, storyboards, or 3D/video HTML/Python code.**
- VM2 Hermes acts strictly as the **runner/orchestrator**: check `agy usage`, call `agy -p` (single-shot, no `--swarm` for speed) to write EVERY script, storyboard, and video scene code, and call `run_agy_thumbnail.sh` for thumbnails/keyframes.
- Then run `tts_full.py` / `tts_and_qc.py` + `render_router.py` + `qc_verify_mp4`.
- If `agy` quota is `0%`, STOP immediately and ask Ashok.

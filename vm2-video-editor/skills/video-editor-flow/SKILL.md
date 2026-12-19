---
name: video-editor-flow
description: "Entry workflow for VM2 Video Editor: orchestrates scriptwriting, Antigravity CLI (agy) /swarm + viral-16-styles (720x1280 @ 24fps SwiftShader -> Lanczos 1080x1920), agy-thumbnail-studio (Nano Banana 1280x720), Kaggle T4 90s failover, TTS+Kokoro fallback, and Visual QC."
version: 3.1.0
platforms: [linux]
metadata:
  hermes:
    tags: [video-editor, orchestrator, agy, antigravity, swarm, nano-banana, threejs, viral-16-styles, ffmpeg, vm2]
---

## Preschool long-form override
For a scheduled or requested children's landscape story include PROFILE: preschool in the AGY prompt. This overrides Shorts, Ana voice, portrait captions and generic CTA defaults. Use the single-agent High wrapper in a fresh directory. It creates the sealed scene, then automatically runs preschool_audio.py (local af_bella narration, soft original instrumental phrases, pause cues, measured beat timing and estimated word timestamps). Do not repeat TTS or mix a second soundtrack. Use scene_full.html and the generated timings_full.json and audio_full_mixed.wav with web3d --aspect 16:9. Check the actual runtime against the brief, review opening, prediction pauses and ending for natural motion, legible captions and clear speech before publishing. No separate preview render. Keep the required thumbnail separate.

## Runtime contract (takes precedence over older examples)
- Hermes/NVIDIA orchestrates only. AGY writes the narration, storyboard, and scene source together using run_agy_video.sh in a NEW generation directory. Required handoff files: script.md, storyboard.json, scene_full.html (or Blender scene.py). Never copy creative templates into that directory first; give AGY reference paths in the prompt.
- The wrapper writes agy_receipt.json only after successful AGY exit. Never fabricate/edit that receipt. render_router.py checks all recorded hashes before and after rendering. TTS timings/audio may be created afterward, but do not modify creative files.
- Code generation: at most 620 seconds. Overall VM2 worker: 2400 seconds, enforced locally. One AGY revision maximum in a NEW directory, within that same overall deadline. No endless WebGL/debug/CTA repair loops. Never patch shared tools during a job.
- AGY unavailable/quota/auth failure means a blocked/failed job, not NVIDIA-generated creative content. Do not use the separate old direct-authoring examples.
- Render sequentially with render_router.py only. Working frames are 720x1280 (or 1280x720) with Lanczos final 1080x1920 (or 1920x1080). A *.partial.mp4 is NOT a deliverable. The final MP4 and matching *.render.json appear only after QC.
- A growing/stable file is not evidence of completion. Only report stages observed in logs. Final status is accepted after the supervised worker exits and deliverables validate. No publication is implied by render completion.




# Video Editor Flow (`video-editor-flow`)

Entry orchestrator for **VM2 (`bold-maple-7380`)**. Strictly scoped to **scriptwriting, `1280x720` thumbnail creation (`agy-thumbnail-studio`), and video editing/rendering**. **`viral-16-styles` is the sole video rendering standard on VM2.**

## Workspace & Toolchain
- Engine Root: `/data/workspace/video-editor/` (`render_router.py`, `tts_and_qc.py`, `run_agy_video.sh`, `run_agy_thumbnail.sh`, `kaggle-gpu-engine/`, `node_modules/` with `three` + `playwright`)
- Viral 16 Styles Templates: `/data/home/.hermes/skills/viral-16-styles/templates/` (`tts_full.py`, `tts_zelva.py`, `tts_helper.py`, `zelva_keyframes.py`, `render.mjs`, `scene_full.html`, `scene_zelva.html`)
- Thumbnail Studio Skill: `agy-thumbnail-studio` (built-in `agy` Nano Banana `generate_image` + optional `--swarm` CLICK concept/critic boost)
- Python Venv: `/data/workspace/video-editor/.venv/bin/python`
- Post-Process & QC: `/usr/bin/ffmpeg` and `/usr/bin/ffprobe`

## Routing Rules (CRITICAL)
1. **Format Preference & Full Video by Default**:
   - **First Preference = Vertical `9:16` Shorts (`35–45s`):** Always default to `--aspect 9:16` (native `1080x1920 @ 24fps` (`-crf 15`), `edge-tts` `VOICE_PROFILES` + `kokoro-onnx` fallback + SFX + mixed white/yellow-pop captions).
   - **Long / Horizontal (`16:9`):** ONLY when Ashok explicitly requests `"long"`, `"horizontal"`, or `"16:9"`, pass `--aspect 16:9` (`1280x720 @ 24fps` -> Lanczos `1920x1080`).
   - **ONLY** render a short `7–10s` sample/preview if the user or brief **explicitly asks for a "sample", "preview", or sets `preview_only: true`**.
2. **Daily 2-Video Standard (`viral-16-styles`)**:
   - **Daily Video #1 — Style #1 (`Rick's Clips 2D-in-3D`):** Bean-head stickman on `CanvasTexture` inside a **rich furnished 3D room** (`templates/tts_full.py`, `templates/scene_full.html`, `render_router.py --mode web3d --fps 24`).
   - **Daily Video #2 — Style #5 (`Zelva Studio 9-Keyframe 2.5D`):** 9–10 cohesive `9:16` painterly keyframes (`templates/zelva_keyframes.py`) animated in Three.js with dual-layer 3D floating particles + smooth per-beat camera moves (`templates/tts_zelva.py`, `templates/scene_zelva.html`, `render_router.py --mode web3d --fps 24`).
   - **Other Styles (`2–4`, `6–16`):** Follow `viral-16-styles/SKILL.md` with `render_router.py --mode web3d --fps 24` (or `--mode blender --queue-timeout 90`).
3. **Execution Flow (`agy` Codegen + Thumbnail -> `render_router.py`)**:
   - **MANDATORY `agy` QUOTA GATE (STOP & ASK ASHOK):** Before generating ANY video or thumbnail, run `/data/home/.local/bin/agy usage`. If quota is `0%` OR `run_agy_video.sh` / `run_agy_thumbnail.sh` exits `10` (`AGY_FALLBACK_REQUIRED`), **STOP IMMEDIATELY — DO NOT generate the video or publish**. Write `status.json` with `state: "blocked_agy_quota"` so Oracle asks Ashok every time.
   - **Step A (`agy` Codegen):** Author/adapt `scene_full.html` (or Blender `.py`) via `/data/workspace/video-editor/run_agy_video.sh <job_dir> <prompt.md>`. Use one AGY High agent, with no `/swarm` or `--swarm`; multi-agent overhead is not useful for routine shorts. Never run long browser renders inside `agy`.
   - **Step B (`agy` Thumbnail, `1280x720`):** Run `/data/workspace/video-editor/run_agy_thumbnail.sh <job_dir> <thumb_prompt.md> /data/workspace/jobs/<job_id>/output/<slug>_thumb.jpg` (**single-shot by default, no `--swarm`**). If `agy` hits quota/auth exhaustion (`exit 10`), STOP immediately (`status.json` `state: "blocked_agy_quota"`) and ask Ashok — NEVER fall back to NVIDIA or Flux.
   - **Step C (`render_router.py`):**
     - `web3d`: `python3 -u /data/workspace/video-editor/render_router.py --mode web3d --input <work_dir> --out /data/workspace/jobs/<job_id>/output/<slug>.mp4 --fps 24`
     - `blender`: `python3 -u /data/workspace/video-editor/render_router.py --mode blender --input <scene.py> --out /data/workspace/jobs/<job_id>/output/<slug>.mp4 --queue-timeout 90`
     - Ensure `/data/workspace/video-editor/node_modules` is symlinked inside `<work_dir>`.
4. **Mandatory Visual QC & Delivery**:
   - `render_router.py` enforces `tts_and_qc.qc_verify_mp4(check_visual=True)` (`1080x1920`, H.264+AAC, `<45 MB`, top-72% non-black check). Extract 2 sample PNG frames + verify `<slug>_thumb.jpg` (`1280x720`) visually before setting `verified: true` in `/data/workspace/jobs/<job_id>/status.json`.

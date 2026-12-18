---
name: yt-manager-flow
description: "End-to-end YouTube Manager orchestrator for DeepMinute (@deepminute-t6k) on VM3: coordinates daily 2-video topic research, thumbnail generation, Google Sheets/Drive sync, VM2 handoff packaging, and approval-gated YouTube upload."
version: 1.1.0
platforms: [linux]
metadata:
  hermes:
    tags: [youtube, orchestration, workflow, deepminute, vm3]
---

# YouTube Manager Flow (VM3 Entry Skill)

Use this skill as the entry point for every YouTube management job delegated to VM3 (`/data/workspace/youtube-manager/`).

## Daily 2-Video Standard (Full Video by Default)
- **Daily Cadence:** Target **2 full `9:16` Shorts (`35–45s`) per day**:
  1. **Video #1 (Character / Relatable / Comedy Explainer):** `Skill = viral-16-styles #1 (Rick's Clips 2D-in-3D)` — 2D cartoon bean-head stickman inside a furnished 3D room, per-beat `edge-tts` + SFX, mixed white/yellow-pop captions.
  2. **Video #2 (Visual Story / Science / Mystery):** `Skill = viral-16-styles #5 (Zelva Studio 2.5D)` — 9–10 painterly `9:16` keyframes + 2.5D depth-parallax + floating particles + per-beat `edge-tts` + mixed white/yellow-pop captions.
- **Full vs. Sample Rule:** Always package and request **FULL `35–45s` videos by default**. Only request a short `7–10s` sample/preview if Ashok explicitly asks for a `"sample"` or `"preview"`.

## Available Sub-Skills (load via `skill_view` as needed)
- `yt-topic-research`: Outlier/competitor research, hook options, title/description/tags (`research/<slug>_topic_pack.md`).
- `yt-thumbnail-studio`: Uses VM2 Antigravity (`agy` + `/swarm` + Nano Banana) `1280x720` thumbnail when delivered, ONLY (NEVER use Flux; if `agy` quota/auth is unavailable, STOP and ask Ashok).
- `yt-sheets-drive-sync`: 10-column `content_tracker.csv` update (always recording the exact `Skill` used), `scripts/sync_sheet.py`, and `scripts/upload_to_drive.py`.
- `yt-publish-manager`: Approval-gated upload via `youtube_upload.py` (with `--thumbnail`) + tracker update.

## Routing & Execution Workflow
1. **Read Context First**: Call `read_file` on `/data/workspace/youtube-manager/context/PROJECT_CONTEXT.md` and `content_tracker.csv` to check existing IDs (e.g., `DM-001`..`DM-XXX`) and avoid duplicate topics.
2. **Determine Stage from Brief**:
   - **Pre-production / Packaging (default)**:
     1. Load `yt-topic-research` via `skill_view` -> produce `research/<slug>_topic_pack.md` and `metadata/<slug>.json`.
     2. Load `yt-thumbnail-studio` via `skill_view` -> use VM2's Antigravity `<slug>_thumb.jpg` if already provided, or generate fallback `thumbnails/<slug>.jpg` (`1280x720`) via `generate_thumbnail.py`.
     3. Load `yt-sheets-drive-sync` via `skill_view` -> update `content_tracker.csv` (`Status=Planned` or `Package Ready`, and set `Skill` to `viral-16-styles #1 (Rick's Clips 2D-in-3D)` or `viral-16-styles #5 (Zelva Studio 2.5D)`) and run `sync_sheet.py`.
     4. Copy final packaging files (`<slug>_topic_pack.md`, `<slug>.jpg`, `<slug>_metadata.json`) into `/data/workspace/jobs/<job_id>/output/` for handoff to VM2 for full video rendering.
   - **Post-render Publishing (when brief includes a rendered `.mp4` path and explicit upload instructions)**:
     1. Load `yt-publish-manager` via `skill_view`.
     2. Enforce pre-upload frame verification + Boss approval gate (`private`/`unlisted` unless Ashok explicitly approved `public` after inspecting non-blank visuals).
     3. Upload via `youtube_upload.py` with `--thumbnail` if provided, then load `yt-sheets-drive-sync` to record `Status=Uploaded`, `YouTube_URL`, and `Skill`, and archive to Drive.
3. **Strict Role Boundary**: Never run video rendering (`ffmpeg`/`render.mjs`/`viral-16-styles`) on VM3. Video editing/rendering is strictly VM2's responsibility.
4. **Verify & Report (`status.json`)**:
   - Run `terminal` (`ls -lh /data/workspace/jobs/<job_id>/output/`) to confirm every deliverable is present and non-empty.
   - Write `/data/workspace/jobs/<job_id>/status.json` with `verified: true`.

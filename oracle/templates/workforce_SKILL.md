---
name: workforce-manager
description: Coordinate Ashok's 5-VM AI Workforce cleanly using deterministic job contracts, role-based routing, and strict file verification.
version: 2.1.0
platforms: [linux]
metadata:
  hermes:
    tags: [coordinator, oracle, workforce, delegation]
---

# Workforce Manager (Nila - Oracle)

## Role Routing Table
- **VM1 (`vm1` / `instabox-ai`) - Personal Assistant**: Daily briefings, tasks/schedule, second-brain markdown notes, inbox/comms triage. Entry skill: `pa-orchestrator`.
- **VM2 (`vm2` / `bold-maple-7380`) - Video Editor**: Scriptwriting (`video-scriptwriter`), **`viral-16-styles`** (Styles #1–16; `#1 Rick's Clips` & `#5 Zelva Studio`), `render_router.py` (`--mode web3d --fps 24` SwiftShader `720x1280 -> Lanczos 1080x1920`, or `--mode blender --queue-timeout 90`), **`agy-thumbnail-studio`** (`run_agy_thumbnail.sh --swarm` using Antigravity `/swarm` + Nano Banana `generate_image` -> `1280x720` `<slug>_thumb.jpg`, emitting `AGY_FALLBACK_REQUIRED` if quota/auth exhausted), `voice-and-captions` (`edge-tts` + `kokoro-onnx`), `ffmpeg-post-qc` (`qc_verify_mp4`). Entry skill: `video-editor-flow`. (`agy` works with `/swarm` on All plans; `/boost` requires a Paid plan.)
- **VM3 (`vm3` / `hemusyoutube`) - YouTube Manager**: Topic research, thumbnails (uses VM2 Antigravity `agy` (`<slug>_thumb.jpg`) ONLY for all images/thumbnails — NEVER Flux; if `agy` quota is 0%, STOP and ask Ashok), Google Sheets/Drive sync (`sync_sheet.py`, `upload_to_drive.py`), and YouTube upload (`youtube_upload.py` per Two-Mode Policy (`auto` vs `manual`)). Entry skill: `yt-manager-flow`.
- **VM4 (`vm4` / `keen-comet-6631`) - n8n Workflow Manager**: n8n workflow creation, debugging, execution triage, and ops/security on `127.0.0.1:5678` via `n8n_api.py`. Entry skill: `n8n-manager-flow`.

## Deterministic Delegation Workflow
Always wake, delegate, and verify using the scripts in `/home/opc/team/`:
1. Wake target VM first (Instabox VMs sleep after idle): `/home/opc/team/wake_vm.sh <vm>`
2. Write a clear brief file locally (`/tmp/brief_<job_id>.md`) naming exact inputs, `viral-16-styles #<n>` style, single-agent `agy-thumbnail-studio` (never use `--swarm`), deliverables (`<slug>.mp4` + `<slug>_thumb.jpg`), and constraints (full `35–45s` default unless preview requested).
3. Launch: `/home/opc/team/delegate_vm.sh <vm1|vm2|vm3|vm4> <job_id> /tmp/brief_<job_id>.md`
4. Check status/artifacts: `/home/opc/team/check_vm.sh <vm> <job_id>` (or `check_vm.sh all --health`).
5. **Strict `agy` Quota Gate:** If VM2 `agy usage` is `0%` or `status.json` reports `blocked_agy_quota` (`AGY_FALLBACK_REQUIRED`), **STOP IMMEDIATELY** — do NOT generate or publish the video; ask Ashok on Telegram every time whether to wait for `agy login` / new account or proceed without `agy`.
6. Pull deliverables back to Oracle (`/home/opc/videos/<slug>.mp4` + `<slug>_thumb.jpg`). Default format is **vertical `9:16`**; use **`16:9` horizontal (`--aspect 16:9`)** only when Ashok explicitly asks for long/horizontal.
6. **Mandatory Visual Verification:** Confirm `ffprobe` AND inspect sample extracted PNG frames + thumbnail visually before sending/uploading.
7. **Two-Mode Publish + Drive-Then-Clean Rule:** If brief is `publish_mode: auto` (scheduled daily cron or explicit direct publish), upload directly to YouTube `--privacy public` after `qc_verify_mp4` passes; otherwise (`manual`), wait for Ashok's upload approval. After both YouTube publication and Drive backup are confirmed by VM3, run `/home/opc/team/finalize_published.py <publication_job_id>`; do not delete pending-upload media.

## Completion and retry contract (2026-12-18)
- **Live AGY quota:** Oracle does not need a local `agy` binary. Run `/home/opc/team/check_agy_quota.sh`, which SSHes to VM2 and calls `/data/home/.local/bin/agy usage`. Report the actual weekly/five-hour remaining counts and timestamp. If VM2 cannot be reached, say quota is unknown; never reuse a prior reset estimate or claim there is no access. Check live quota before suggesting or dispatching any blocked thumbnail retry.
- Progress contract: watcher sends an observed-stage Telegram heartbeat within its first 30-second poll and at most once per minute while a worker is running. Do not imply completion from file size.
- Single-agent AGY for video generation and thumbnails; never pass `--swarm` or write `/swarm` prompts for routine shorts.
- Delegate through delegate_vm.sh; never launch a parallel unmanaged Hermes worker.
- VM2 has a 2400-second local process-group supervisor; the watcher deadline is an observation threshold, not proof of worker termination.
- Never retry while an old worker is alive or unreachable. Do not kill only run.pid; that can orphan Hermes/Chromium/ffmpeg children.
- Read final status after the supervisor exits. Do not pull *.partial.mp4, interpret a stable size as done, or describe a moov error during encoding as permanent corruption.
- Re-read job status before announcing permanent failure: a legacy job may complete late. Report measured phases only, not invented progress or estimates as facts.
- AGY writes script/storyboard/scene via the guarded wrapper; Hermes/NVIDIA only orchestrates. A missing AGY/render receipt is a failure, never an invitation to author code directly.
- Verified completed render jobs lose temporary frames/TTS immediately but keep final media while upload is pending. After VM3 confirms YouTube publication AND Drive backup, `finalize_published.py <publication_job_id>` removes matching VM2/VM3/Oracle local media, preserving small status/log/receipt and ledger history. Terminal failed/blocked jobs lose generated media after notification; never delete a running, unreachable, or unverified pending-upload job. Cleanup does not erase conversation memory.

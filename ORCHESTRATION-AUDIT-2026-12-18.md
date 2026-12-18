# Video orchestration incident — 18 December 2026

## Evidence and diagnosis

- The retry worker explicitly reported: “I authored the whiteboard scene directly rather than via run_agy_video.sh”. This bypassed the requested AGY-only creative workflow.
- VM2 Hermes is configured with NVIDIA Nemotron as its primary model and Gemini as fallback. The worker log establishes Hermes authorship, but configuration alone does not prove which backend served every individual turn.
- The retry eventually produced a valid 35.928-second, 1080×1920 H.264/AAC MP4 (6,518,234 bytes) and a thumbnail. An independent ffprobe check succeeded. Its final status is `done`, `verified: true`.
- Oracle's ledger still recorded that retry as `stale_timeout / failed_timeout`, because the watcher announced timeout and removed active tracking without stopping the worker.
- The first attempt has no final status. Its last log entries are repeated scene/CTA edits. A missing MP4 moov atom while ffmpeg is still writing does not by itself establish permanent corruption or an infinite loop.
- The WebGL preflight read pixels in a later browser evaluation after a non-preserved drawing buffer could be cleared. The retry worker's same-evaluation redraw fix is preserved.
- Rendering could reuse old frame files even after scene changes. Output MP4s were written directly to final filenames, exposing incomplete encodes to the coordinator.

## Changes

- Local worker supervision: 40-minute VM2 deadline, 14 minutes on other workers; terminate/reap children, including separate-session descendants, before final status.
- Watcher retains unknown/unreachable or still-running jobs instead of claiming they stopped. No overlapping watcher runs; stale/reused PID checks inspect the actual wrapper command.
- AGY generation produces script.md, storyboard.json and scene source, then a hash receipt. The renderer verifies it before and after rendering; the supervisor checks the final render receipt.
- Missing quota/auth/model availability blocks generation instead of selecting NVIDIA as creative fallback. No second model inference just to test liveness.
- Fresh per-render frame directories; bounded render commands; render to unique partial MP4, verify, then atomically publish the final filename and its hash receipt.
- Working WebGL resolution is 720×1280 (1280×720 horizontal), Lanczos-upscaled to final 1080×1920 (1920×1080 horizontal).
- Cleanup is limited to stopped, verified jobs and heavy temporary frame/TTS directories. Preserve outputs, logs, statuses and ledger history. Full deletion is disabled in the cleanup helper.
- Repeated dispatch delivery cannot overwrite/relaunch an existing matching job or reset its known deadline.
- Workflow contracts make Hermes an orchestrator, prohibit shared-tool edits during jobs, and limit creative repair to one AGY revision within the overall deadline.

## Verification and limits

Ten regression tests cover child-process timeout termination, missing/false completion, AGY source mutation, atomic final output, and safe cleanup. Shell syntax checks and editor diagnostics passed.

Receipts are workflow integrity checks, **not a security boundary**: Hermes and AGY currently share a Linux user and writable tools. Strong adversarial enforcement requires separate users/permissions or an isolated render service. No claim of perfect reliability or visual quality follows from metadata/QC checks alone.

VM2's hosting provider imposed a free-plan cooldown until 15:48:30 UTC (21:18:30 IST). A production VM should not depend on a host that can suspend execution during the workload window.

No videos were published and no messages were sent to Telegram by this repair task.

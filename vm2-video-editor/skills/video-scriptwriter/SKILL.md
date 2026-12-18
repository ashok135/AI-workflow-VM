---
name: video-scriptwriter
description: "Crafts high-retention short-form (9:16) and long-form (16:9) video scripts and beat storyboards in /data/workspace/video-editor/scripts/ for viral-16-styles."
version: 1.1.0
platforms: [linux]
metadata:
  hermes:
    tags: [scriptwriting, storyboard, shorts, retention]
---

## Runtime contract (takes precedence over older examples)
- Hermes/NVIDIA orchestrates only. AGY writes the narration, storyboard, and scene source together using run_agy_video.sh in a NEW generation directory. Required handoff files: script.md, storyboard.json, scene_full.html (or Blender scene.py). Never copy creative templates into that directory first; give AGY reference paths in the prompt.
- The wrapper writes agy_receipt.json only after successful AGY exit. Never fabricate/edit that receipt. render_router.py checks all recorded hashes before and after rendering. TTS timings/audio may be created afterward, but do not modify creative files.
- Code generation: at most 620 seconds. Overall VM2 worker: 2400 seconds, enforced locally. One AGY revision maximum in a NEW directory, within that same overall deadline. No endless WebGL/debug/CTA repair loops. Never patch shared tools during a job.
- AGY unavailable/quota/auth failure means a blocked/failed job, not NVIDIA-generated creative content. Do not use the separate old direct-authoring examples.
- Render sequentially with render_router.py only. Working frames are 720x1280 (or 1280x720) with Lanczos final 1080x1920 (or 1920x1080). A *.partial.mp4 is NOT a deliverable. The final MP4 and matching *.render.json appear only after QC.
- A growing/stable file is not evidence of completion. Only report stages observed in logs. Final status is accepted after the supervised worker exits and deliverables validate. No publication is implied by render completion.


# Video Scriptwriter (`video-scriptwriter`)

Transforms a topic, brief, or outline into a spoken narration script and a beat-by-beat storyboard ready for `voice-and-captions` and `viral-16-styles`. (Strictly scriptwriting only—no YouTube channel analytics or upload tasks.)

## Script Principles
- **0–2s Hook**: Open immediately with tension, a counter-intuitive question, or visual contrast—zero throat-clearing.
- **WATCH Structure (Shorts)**:
  - **W**in attention in line 1 (`<= 10 words`)
  - **A**nchor stakes / curiosity gap
  - **T**ransform / reveal beat every 3–5s (visual camera/prop change per beat)
  - **C**larify for sound-off viewers (2-word punchy caption chunks)
  - **H**old to a crisp payoff / seamless loop (`35–45s` full Short default)
- **Audio Is the Clock**: Write concise, speakable sentences (`~140–160 WPM` at `+12%` TTS rate). Final beat durations snap directly to measured `ffprobe` TTS durations (`tts_full.py` / `tts_zelva.py` + `tts_and_qc.py`).

## Outputs
Write two files:
1. `/data/workspace/video-editor/scripts/<slug>_script.md` — Narration text, target style (`viral-16-styles #1–16`), hook variants, and spoken script.
2. `/data/workspace/video-editor/scripts/<slug>_storyboard.json` — Beat spec (`720x1280 @ 24fps` fast render -> `1080x1920` delivery):
   ```json
   {
     "slug": "<slug>",
     "style": "viral-16-styles #1",
     "width": 720,
     "height": 1280,
     "fps": 24,
     "beats": [
       {
         "id": "b1",
         "narration": "Spoken line for this beat.",
         "visual": "Bean-head stickman in furnished 3D room, orbital dolly shot + glowing prop.",
         "emphasis": ["KEYWORD"]
       }
     ]
   }
   ```
- If a script-only job is requested, copy `<slug>_script.md` and `<slug>_storyboard.json` to `/data/workspace/jobs/<job_id>/output/`, verify with `ls -lh`, and write `status.json`.


## AGY SUPER-SCRIPT & 2-VOICE RULE
- When `agy` (`nisha2001t@gmail.com`) has quota > 0%, run a single-shot `agy -p --model gemini-4-hydrogen-high` pass (no `--swarm`) to sharpen the 0-3s hook, curiosity gaps, and kids-friendly storytelling.
- Use **2 clear, distinct voices** from `tts_and_qc.VOICE_PROFILES`: `en-US-AndrewMultilingualNeural` (`+8%`) for crisp Shorts narration / Male speaker, and `en-US-AvaMultilingualNeural` (`+4%`) for warm Kids Long-Form / Female co-host.


## ZERO-GAP CONTINUOUS SPEECH RULE (MANDATORY)
- **NEVER pad dead silence between beats** to hit 35-45s! Every `beat.end - beat.start` MUST equal the actual measured TTS duration of that beat (continuous speech, 0s dead gaps).
- For a **35-45s Short**, write **95-115 spoken words** across **7-9 tight beats** (12-15 words per beat) so the narrator speaks continuously with zero awkward pauses.
- For a **3-4 min Kids Long-Form**, write **450-580 spoken words** across 18-24 lively beats.

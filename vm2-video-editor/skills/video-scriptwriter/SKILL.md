---
name: video-scriptwriter
description: "Crafts high-retention short-form (9:16) and long-form (16:9) video scripts and beat storyboards in /data/workspace/video-editor/scripts/ for viral-16-styles."
version: 1.1.0
platforms: [linux]
metadata:
  hermes:
    tags: [scriptwriting, storyboard, shorts, retention]
---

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
- When `agy` (`nisha2001t@gmail.com`) has quota > 0%, run a fast single-shot `agy -p` pass (no `--swarm`) to sharpen the 0-3s hook, curiosity gaps, and kids-friendly storytelling.
- Use **2 clear, distinct voices** from `tts_and_qc.VOICE_PROFILES`: `en-US-AndrewMultilingualNeural` (`+8%`) for crisp Shorts narration / Male speaker, and `en-US-AvaMultilingualNeural` (`+4%`) for warm Kids Long-Form / Female co-host.


## ZERO-GAP CONTINUOUS SPEECH RULE (MANDATORY)
- **NEVER pad dead silence between beats** to hit 35-45s! Every `beat.end - beat.start` MUST equal the actual measured TTS duration of that beat (continuous speech, 0s dead gaps).
- For a **35-45s Short**, write **95-115 spoken words** across **7-9 tight beats** (12-15 words per beat) so the narrator speaks continuously with zero awkward pauses.
- For a **3-4 min Kids Long-Form**, write **450-580 spoken words** across 18-24 lively beats.

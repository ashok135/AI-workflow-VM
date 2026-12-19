---
name: video-scriptwriter
description: "Crafts high-retention short-form (9:16) and long-form (16:9) video scripts and beat storyboards in /data/workspace/video-editor/scripts/ for viral-16-styles."
version: 1.1.0
platforms: [linux]
metadata:
  hermes:
    tags: [scriptwriting, storyboard, shorts, retention]
---

## Preschool long-form override
For a scheduled or requested children's landscape story include PROFILE: preschool in the AGY prompt. This overrides Shorts, Ana voice, portrait captions and generic CTA defaults. Use the single-agent High wrapper in a fresh directory. It creates the sealed scene, then automatically runs preschool_audio.py (local af_bella narration, soft original instrumental phrases, pause cues, measured beat timing and estimated word timestamps). Do not repeat TTS or mix a second soundtrack. Use scene_full.html and the generated timings_full.json and audio_full_mixed.wav with web3d --aspect 16:9. Check the actual runtime against the brief, review opening, prediction pauses and ending for natural motion, legible captions and clear speech before publishing. No separate preview render. Keep the required thumbnail separate.

## Short-form direction for the AGY brief
DeepMinute creative direction for original explainers:
- Shorts: show a concrete visual puzzle in the first second. Let viewers predict what happens, demonstrate the mechanism, then replay the opening with the answer visible. Build a recurring series around one audience promise. If inviting a subscription, tie it to a specific related question after the reveal, not a generic request.
- Default Shorts caption size overrides older oversized presets: 38px at 720x1280 (57px at 1080x1920), scaled by actual canvas width. Sentence case, bold 700, 1.2 line height, 2px outline at 720 width, no heavy shadow or bounce. Prefer a single line with about 10px word spacing. Use one yellow keyword on a dark translucent backing. Measure after fonts load; split long phrases at a natural pause before wrapping to two lines. Keep the subject visible.
- Borrow pacing and visual techniques, not another channel's characters, compositions or wording. For Shorts, open on a visible surprise in the first second, not a title card or stacked questions. Example: "That yellow was there all summer." Show one green leaf wiping to yellow. Explain the hidden pigment, then contrast red pigments that some leaves make in autumn. Never imply every color was hidden.
- Write natural spoken sentences, one causal idea per beat. Name a technical term only after showing what it does. For a 40s Short aim for 80-95 words including pauses. Read for rhythm, remove filler and verify the explanation. Pay off the opening before one short, specific invitation, e.g. "Subscribe to find out why pine needles stay green." No generic outro or repeated prompts.
- Give each beat a start AND end time. Clear old labels, titles and props on transition. Keep one dominant subject filling roughly half the picture, and change framing when the idea changes. Keep character proportions, eyes, palette and lighting consistent. Use intentional poses; avoid frozen smiles, distorted mouths and floating disconnected parts.
- On 720x1280 Shorts, reserve x=50..620 for text, y=110..855 for visuals and y=870..1050 for captions. Scale proportionally. Use one short, high-contrast label at a time, never yellow on white. Measure actual rendered text bounds including outline and emphasis before placing it. Reflow or shorten labels rather than clipping.
- Group captions by spoken meaning (usually 2-4 words), never strand articles or split a name. Use actual word timestamps, clear on silence, and highlight one word by color without changing its size. Reserve explicit spaces between words. Fit at most two lines, centered within the caption region, with a dark backing. Never drop narration words to fit. Check the longest phrase and every beat transition in the scene code.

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
  - **C**larify for sound-off viewers (natural 2-4 word phrases timed to speech)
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

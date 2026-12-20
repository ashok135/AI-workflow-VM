---
name: viral-16-styles
version: 3.0.0
platforms: [linux]
metadata:
  hermes:
    tags: [video-editor, 3d-shorts, style-bible, channel-clone, viral-styles, threejs, viral-16-styles, vm2]
description: "16 Viral 3D/2.5D/2D Animation Styles & Original Direction Style Bible Workflow (Rick's Clips, Vox, EngineeredWithin, PixelatePast, Zelva Studio, Zack D. Films, Fern, All Answers, Mythological Shadow-Puppet, CGP Grey, Guldies, Paint Explainer, MinutePhysics, aimkid, Three D Series, plus Original Reference Study) using Three.js WebGL SwiftShader, shot-director, still-to-film, rea-video, and watch."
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

# Viral 16 Styles & Original Direction Workflow (`viral-16-styles`)

Generates **16 viral YouTube Shorts / explainer animation styles** (or develops an original visual language from references) on **VM2** using one unified pipeline (`viral-16-styles/templates/` + `/data/workspace/video-editor/render_router.py`).

## Companion Skills
- `rea-video` — Shot-by-shot visual style reverse-engineering
- `watch` — Keyframe & transcript inspection
- `threejs-*` (`threejs-fundamentals`, `threejs-geometry`, `threejs-materials`, `threejs-lighting`, `threejs-shaders`, `threejs-animation`, `threejs-postprocessing`) — Modern Three.js WebGL 3D, cutaways & shaders
- `shot-director` & `still-to-film` — 3D camera choreography & 2.5D parallax
- `webapp-testing` — Headless-Chrome/Playwright visual QA on rendered scenes
- `agy-thumbnail-studio` — Format-matched thumbnails via single-agent `agy` + Nano Banana (`generate_image`)

---

## The 3-Step Style Bible Workflow

### Step 1: Lock the Style Bible (`style_bible.json`)
- **Preset mode:** Pick one of Styles `1–15` below and save `style_bible.json` with its locked palette, lighting, camera rules, typography, and pacing.
- **Original Reference Study mode (Style 16):** Use `watch` + `rea-video` on a reference clip to extract shot durations, color palette, camera motion, lighting contrast, and caption style into `style_bible.json`.

### Step 2: Script, Per-Beat Audio Sync & Scene Generation
- Write a tight beat-by-beat narration (`2–5s` per beat, hook in first `2s`). **Default length is FULL `35–45s`** unless Ashok explicitly requests `"sample"`, `"preview"`, or `preview_only: true`.
- **Zero-Drift Per-Beat Audio Sync (Mandatory):**
  - Synthesize **each beat as its own WAV** (`ffmpeg` 24kHz mono) via `templates/tts_helper.py` -> `/data/workspace/video-editor/tts_and_qc.py` (`edge-tts` `en-US-AndrewMultilingualNeural` `+8%` / `en-US-AvaMultilingualNeural` `+6%` / `en-US-AnaNeural` `+2%` with automatic offline `kokoro-onnx` `am_adam` `1.12x` fallback), measure exact `ffprobe` duration per beat, concatenate into one master WAV, and map word offsets relative to each beat's exact start time.
  - Mix procedural whoosh SFX on beat cuts (`-0.10s` before beat start) and pop SFX on visual reveals.
- **Build the Visual Scene:**
  - **Style #1 (Rick's Clips) — True 2D-in-3D Hybrid:** Render a crisp **2D cartoon bean-head stickman** (bold black ink outline, expressive eyes/brows, lip-synced talking mouth, connected limbs) on a high-res `CanvasTexture` billboard inside a **rich, furnished 3D room** (wood floor, rug, furniture, 3D scene props, real directional shadows at `1024x1024`) with continuous camera movement across 5–7+ angles (`templates/tts_full.py`, `templates/scene_full.html`). Never use detached cylinders on a blank grid or float clunky text boxes over the character's head.
  - **Style #5 (Zelva Studio) — 9–10 Keyframe + 2.5D Parallax:** Generate 9–10 cohesive `9:16` painterly keyframes (generated via Antigravity `agy` Nano Banana `generate_image` — NEVER Flux), render in Three.js with dual-layer 3D floating dust/ember particles, `0.35s` cross-dissolves, and smooth per-beat camera push/pan/tilt/pull moves (`templates/tts_zelva.py`, `templates/scene_zelva.html`).
  - **Other Styles (`2–4`, `6–16`) & Blender Scenes:** **MANDATORY `agy`-ONLY CODEGEN (ALL STYLES 1-16):** Every video's `scene_full.html` / `scene_zelva.html` / Blender `.py` scene code MUST be generated or adapted by `/data/home/.local/bin/agy -p` (`gemini-4-hydrogen-high`, single-shot `run_agy_video.sh` without `--swarm` for speed). NEVER write video scene code with NVIDIA Nemotron. If `agy` quota is 0%, STOP and ask Ashok., or Blender `.py` scripts routed via `render_router.py --mode blender --queue-timeout 90`.
  - **Style-Locked Thumbnail (`agy-thumbnail-studio`):** Pair the finished scene with a matching format-specific thumbnail via `run_agy_thumbnail.sh <job_dir> <thumb_brief.md> output/<slug>_thumb.jpg` (single-agent `agy` Nano Banana `generate_image`; if `AGY_FALLBACK_REQUIRED`, STOP and ask Ashok — NEVER use Flux).
- **Fast Deterministic WebGL Frame Renderer (`render_router.py` -> `templates/render.mjs`):**
  - Expose `window.setTimings(data)` and `window.renderAtTime(t)` as a pure function of timeline time (no `requestAnimationFrame` drift).
  - Step frame-by-frame in headless Chromium with **`--enable-webgl --use-gl=angle --use-angle=swiftshader --enable-unsafe-swiftshader --ignore-gpu-blocklist`** at **`1080x1920` @ `24fps`** (`deviceScaleFactor: 1`), running a mandatory **frame-0 `gl.readPixels` WebGL preflight** (aborts immediately if `<canvas>` is blank/transparent).
  - Upscale clean PNG frames with **`ffmpeg` `-vf scale=1080:1920:flags=lanczos,format=yuv420p`** (`libx264`, `crf 18`, `aac 192k`, `-movflags +faststart`).

### Step 3: Mandatory Visual QC & Mixed Captions
- **Captions:** White with one yellow emphasis on dark backing. Group by meaning, preserve spaces, never scale the active word. Measure line widths and clear each phrase before the next.
- **Visual QC Gate (`tts_and_qc.qc_verify_mp4`):** Automatically crops the top 72% visual region above subtitles across 3 timestamps (`0.15`, `0.50`, `0.85`) and blocks delivery if solid/blank (`std < 5.0` and `spread < 25`). Also inspect extracted sample PNG frames visually before marking done.

---

## The 16 Viral Styles Catalog

For scheduled Shorts use the Sheet Skill number, not the daily slot. Include a standalone STYLE: N line in the AGY prompt. The wrapper reads the selected row below. Names are references only, not instructions to reproduce protected work.


| # | Style | Visual Signature & Rules | Primary Engine / Skills | Shot direction |
| :--- | :--- | :--- | :--- | :--- |
| **1** | **Rick's Clips** | 2D cartoon bean-head stickman inside a rich 3D room, lip-sync, continuous camera movement, 3D scene props | `templates/scene_full.html` + `threejs-animation` + `shot-director` | Let an original character try something in a lived-in room. Cut to their point of view, then the changed reaction. Eyes lead the hand; keep feet grounded. |
| **2** | **Vox** | Editorial motion graphics, warm paper/off-white + bold accent (`#F5C518` / `#E63946`), clean serif+sans callouts, map/chart zooms | `threejs-fundamentals` + HTML5 Canvas + `render_router.py` | Start with one true comparison. Label units, dates and sources. Animate the change on a consistent scale, not decorative charts. |
| **3** | **EngineeredWithin** | 3D mechanical cutaways, exploded views, metallic PBR materials, blueprint callout lines & cross-sections | `threejs-materials` + `threejs-geometry` + `render_router.py` | Show the working object, open the housing on the same axis, then follow the force through contacting parts in slow motion. Reassemble and repeat at speed. |
| **4** | **PixelatePast** | Blocky/voxel 3D storytime worlds, crisp faceted shading, vibrant retro daylight palette, fast narrative cuts | `threejs-geometry` + `threejs-lighting` + `render_router.py` | Give each character a readable silhouette. Stage one decision and its consequence across a continuous voxel landscape; keep screen direction stable. |
| **5** | **Zelva Studio** | 2.5D hand-drawn layered parallax illustrations, painterly textures, 3D floating particles, smooth dolly/push-in | `templates/zelva_keyframes.py` + `templates/scene_zelva.html` + `still-to-film` | Separate foreground, subject and background. Animate a meaningful gesture and its consequence in depth. No slideshow, drifting dust or zoom as substitute for action. |
| **6** | **Zack D. Films** | 3D PBR visual explainers, realistic anatomical/mechanical props, studio 3-point lighting, dramatic close-up zooms | `threejs-lighting` + `threejs-materials` + `render_router.py` | Use a lit physical cutaway. Show the real transfer at contact, follow it inside, then return to the observable effect. No generic ball clusters for organs. |
| **7** | **Fern** | 3D noir investigative documentaries, moody low-key lighting, rain/fog atmosphere, muted slate + amber highlights | `threejs-postprocessing` + `threejs-lighting` + `render_router.py` | Build the reveal around a verified clue. Keep evidence readable in shadow, label reconstructions, distinguish inference from fact. |
| **8** | **All Answers** | Blueprint science & paradox shorts, deep cobalt/cyan grid (`#0A192F` / `#38BDF8`), glowing wireframe overlays | `threejs-shaders` + `threejs-fundamentals` + `render_router.py` | Anchor the diagram to a real object. Trace one path at a time. For refraction show rays changing direction at the interface and distinguish apparent position with a dashed extension. |
| **9** | **Mythological 2.5D Shadow-Puppet** | Layered backlit silhouettes, warm gold/crimson rim light, ornate 2.5D depth parallax | `templates/zelva_keyframes.py` + `still-to-film` + `shot-director` | Use a silhouette with negative space between limbs. Move the light to reveal a second meaning. Identify the tradition and label folklore as folklore. |
| **10** | **CGP Grey** | Minimalist stick-figure video essays, high-contrast flat/clean 2.5D icons, brisk visual metaphors synced to narration | HTML5 Canvas / `threejs-fundamentals` + `render_router.py` | Give one icon a consistent meaning. Build the explanation by moving it between two contrasting situations, not by filling a slide with text. |
| **11** | **Guldies** | Stop-motion claymation look, soft subsurface clay textures, `12fps` stepped animation feel, tactile miniature lighting | `threejs-materials` + `threejs-animation` + `render_router.py` | Show modeled fingerprints, contact dents and a small rebound. Hold poses for two frames at 24 fps; keep the camera steady during the tactile payoff. |
| **12** | **The Paint Explainer** | MS-Paint / Wojak meme aesthetic, bold crude outlines, flat saturated fills, rapid comedic smash-cuts | 2D Canvas / `still-to-film` + `render_router.py` | Build a visual joke with two contrasting drawings and a timed reaction. Make the punchline explain the point without borrowed memes or insults. |
| **13** | **MinutePhysics** | Whiteboard / chalkboard doodle explainers, hand-drawn sketch strokes appearing in sync with voiceover | 2D Canvas / SVG stroke animation + `render_router.py` | Draw the experiment stroke by stroke as it happens. Keep a fixed reference mark, change one variable, then overlay the before and after. A moving arrow must track a real quantity. |
| **14** | **aimkid** | 1930s rubber-hose retro animation, squash-and-stretch arcs, vintage grain/halftone, bouncy timing | 2D Canvas + `threejs-postprocessing` + `render_router.py` | Use a clear anticipation pose, curved action path and settling pose. Preserve volume during deformation. Let timing carry the joke, not grain. |
| **15** | **Three D Series** | 3D civil infrastructure, bridges, dams, & physics simulations, wide aerial-to-detail camera sweeps | `threejs-geometry` + `shot-director` + `render_router.py` | Establish human scale, expose the load path, then compare normal and stressed states from the same angle. Label exaggerated motion and conceptual simulations. |
| **16** | **Original Reference Study** | Study a reference without copying: run `watch` + `rea-video` to build `style_bible.json`, then render to match | `rea-video` + `watch` + `shot-director` + `render_router.py` | Extract general pacing, lighting and framing principles only. Invent a new setting, silhouettes, shot order, narration and visual metaphor. Do not reuse branding or shot sequences. |


## THUMBNAIL ASPECT RATIO RULE
- **9:16 Vertical Shorts:** Generate a **9:16 vertical** thumbnail (`720x1280` or `1080x1920`) — NEVER 16:9 landscape.
- **16:9 Horizontal / Long-Form:** Generate a **16:9 landscape** thumbnail (`1280x720`).

- Fit speech to measured timing. Never fill a runtime target with dead air or rushed narration.

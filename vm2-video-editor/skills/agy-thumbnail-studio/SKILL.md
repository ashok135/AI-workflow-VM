---
name: agy-thumbnail-studio
version: 1.1.0
platforms: [linux]
metadata:
  hermes:
    tags: [antigravity, agy, thumbnail, swarm, nano-banana, generate_image, youtube, vm2]
description: "Generates high-CTR 1280x720 YouTube thumbnails on VM2 via Antigravity (agy) built-in generate_image / image-generator (Nano Banana) + /swarm multi-agent concept/critic boost, matched to viral-16-styles."
---

# Antigravity Thumbnail Studio (`agy-thumbnail-studio`)

Uses **Antigravity CLI (`agy`)**'s built-in **Nano Banana image generation (`generate_image` tool / `image-generator` subagent)** and optional **`/swarm`** multi-agent coordination (available on **All plans**; note `/boost` is Paid plans only) to create crisp `1280x720` CLICK-framework YouTube thumbnails directly alongside `viral-16-styles` videos on **VM2**.

## Why Antigravity + `/swarm` + Nano Banana
Current operational rule: use single-agent AGY Nano Banana only. Do not request `/swarm` or `--swarm`; the wrapper ignores legacy `--swarm` flags. This supersedes the historical multi-agent example below for routine thumbnails.
1. **Multi-Agent `/swarm` Concept + Critique Boost:** Spawns a lean 2-worker `/swarm` (`@director` + `@critic`) on a shared board to compare competing CLICK hooks, stress-test `168x94px` mobile feed legibility, enforce visual curiosity gap without repeating the video title, and craft the winning composition prompt.
   - **Important Swarm Tool Rule:** Swarm workers coordinate via `post_message`/`read_board` and **do not** have `generate_image`/`invoke_subagent` directly. The **Swarm Coordinator** collects `@critic`'s `[done]` brief and executes `generate_image` (or `invoke_subagent image-generator`).
2. **Nano Banana (`generate_image` / `image-generator`):** Generates cohesive `16:9` artwork matching the exact `viral-16-styles` video look (#1 bean-head 2D-in-3D cartoon, #5 painterly Zelva illustration, etc.) + bold crisp 2–3 word hook typography, then visually inspects the output with `view_file`/`read_file` (with up to 1 edit pass if needed).
3. **Exact Output Contract (`1280x720` RGB JPEG `< 2 MB`):**
   - `run_agy_thumbnail.sh` normalizes the generated Nano Banana image to `1280x720` JPEG (`< 2 MB`) at `/data/workspace/jobs/<job_id>/output/<slug>_thumb.jpg` and enforces `PIL.ImageStat` visual variance (`std >= 8.0`).

## Usage via Wrapper (`/data/workspace/video-editor/run_agy_thumbnail.sh`)
- **With `/swarm` Boost (when `agy usage` quota allows):**
  ```bash
  /data/workspace/video-editor/run_agy_thumbnail.sh \
    /data/workspace/jobs/<job_id> \
    /data/workspace/jobs/<job_id>/agy_thumb_prompt.md \
    /data/workspace/jobs/<job_id>/output/<slug>_thumb.jpg \
    --swarm
  ```
- **Lean Single-Agent Mode (saves quota):** omit `--swarm` (Coordinator calls `generate_image` directly and self-inspects).

## Click-Framework & Visual Rules
1. **Match the Video Style:** Match the character, palette, and 3D lighting from the `viral-16-styles` video.
2. **1–2 Clear Focal Subjects:** Big expressive focal silhouette + single mysterious object/reveal. No cluttered collages.
3. **Typography (<= 3 Words Max):** Massive clean sans-serif words (`#FFFFFF` / `#FFE600`, thick black stroke `#000000`) completing the title's curiosity gap rather than repeating it.
4. **Safe Corner:** Keep bottom-right corner dark and clear for YouTube's duration badge.
5. **Automatic Fallback (`AGY_FALLBACK_REQUIRED`):** If `agy` hits `RESOURCE_EXHAUSTED` / `Individual quota reached` / `authentication required`, `run_agy_thumbnail.sh` exits `10` with `AGY_FALLBACK_REQUIRED`, STOP and ask Ashok for a fresh `agy` account/quota — NEVER fall back to Flux.


## THUMBNAIL ASPECT RATIO RULE
- **9:16 Vertical Shorts:** Generate a **9:16 vertical** thumbnail (`720x1280` or `1080x1920`) — NEVER 16:9 landscape.
- **16:9 Horizontal / Long-Form:** Generate a **16:9 landscape** thumbnail (`1280x720`).

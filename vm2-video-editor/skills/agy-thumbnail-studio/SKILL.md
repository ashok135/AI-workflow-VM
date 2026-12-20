---
name: agy-thumbnail-studio
version: 1.1.0
platforms: [linux]
metadata:
  hermes:
    tags: [antigravity, agy, thumbnail, nano-banana, generate_image, youtube, vm2]
description: "Generates high-CTR format-matched YouTube thumbnails on VM2 via Antigravity (agy) built-in generate_image / image-generator (Nano Banana), matched to viral-16-styles."
---

# Antigravity Thumbnail Studio (`agy-thumbnail-studio`)

Use the single AGY Nano Banana image generator.

## Single-agent thumbnail
Use run_agy_thumbnail.sh <job_dir> <prompt_path> <output.jpg> without extra workers. Show a moment that actually happens in this video. Use the format below, not a default landscape crop. Check at phone size and omit text if the action reads without it.

## Click-Framework & Visual Rules
1. **Match the Video Style:** Match the character, palette, and 3D lighting from the `viral-16-styles` video.
2. **1–2 Clear Focal Subjects:** Big expressive focal silhouette + single mysterious object/reveal. No cluttered collages.
3. **Typography (<= 3 Words Max):** Optional clean sans-serif words (`#FFFFFF` / `#FFE600`, thick black stroke `#000000`) completing the title's curiosity gap rather than repeating it.
4. **Safe Corner:** Keep bottom-right corner dark and clear for YouTube's duration badge.
5. **Automatic Fallback (`AGY_FALLBACK_REQUIRED`):** If `agy` hits `RESOURCE_EXHAUSTED` / `Individual quota reached` / `authentication required`, `run_agy_thumbnail.sh` exits `10` with `AGY_FALLBACK_REQUIRED`, STOP and ask Ashok for a fresh `agy` account/quota — NEVER fall back to Flux.


## THUMBNAIL ASPECT RATIO RULE
- **9:16 Vertical Shorts:** Generate a **9:16 vertical** thumbnail (`720x1280` or `1080x1920`) — NEVER 16:9 landscape.
- **16:9 Horizontal / Long-Form:** Generate a **16:9 landscape** thumbnail (`1280x720`).

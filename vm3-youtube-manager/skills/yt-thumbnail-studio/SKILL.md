---
name: yt-thumbnail-studio
description: "CLICK-framework 1280x720 YouTube thumbnail workflow on VM3: ALWAYS uses VM2 Antigravity  Nano Banana + /swarm thumbnail (<slug>_thumb.jpg). NEVER uses Flux; stops and asks Ashok if  quota is exhausted."
version: 2.0.0
platforms: [linux]
metadata:
  hermes:
    tags: [youtube, thumbnail, antigravity, swarm, nano-banana, flux, vm3]
---

# YouTube Thumbnail Studio (VM3)

Provides high-contrast `16:9` (`1280x720`) CLICK-framework thumbnails for DeepMinute (`@deepminute-t6k`).

## Priority Source Rule (Antigravity  ONLY — No Flux)
1. **Primary (`agy` + `/swarm` + Nano Banana from VM2):**
   - Check if Oracle delivered an Antigravity-generated `<slug>_thumb.jpg` (`1280x720`) in `/data/workspace/jobs/<job_id>/input/` or `/data/workspace/youtube-manager/thumbnails/<slug>.jpg` from VM2 (`agy-thumbnail-studio`). Always prefer that thumbnail because it uses Nano Banana + `/swarm` `@director`/`@critic` review and matches the video's `viral-16-styles` artwork.
2. **If `agy` Quota Is Exhausted (STOP & Ask Ashok — NEVER Use Flux):**
   - When packaging a topic pack BEFORE VM2 renders or if VM2 `agy` hit quota/auth exhaustion (`AGY_FALLBACK_REQUIRED`), generate `1280x720` via:
     ```bash
     /data/workspace/youtube-manager/.venv/bin/python /data/workspace/youtube-manager/scripts/generate_thumbnail.py \
       --prompt "<detailed cinematic 16:9 visual prompt, dramatic lighting, single clear focal subject, no text>" \
       --out "/data/workspace/youtube-manager/thumbnails/<slug>.jpg" \
       --width 1280 --height 720 --steps 4
     ```

## Design Rules (CLICK Framework)
1. **Single Focal Subject:** One unmistakable subject/emotion or visual contrast (no cluttered collages).
2. **Mobile-First Legibility (`168x94px`):** Bold silhouette, dramatic rim-light / color contrast, bottom-right safe corner clear for timestamp badge.
3. **Title-Thumbnail Synergy:** Complement the title's curiosity gap rather than repeating it (`<= 3` bold words max via Antigravity Nano Banana; keep VM3 Flux fallback prompts text-free).

## Prompt Safety Filter Guard (VM3 Flux Fallback)
- Avoid trigger words like `bedroom`, `bed`, or `Rick's Clips` in `--prompt` (`flux-3-image-klein` returns empty `CONTENT_FILTERED` artifacts). Use `cozy moonlit study room` and `stylized 2D-in-3D cartoon`.

## Verification
- Confirm valid non-empty JPEG (`ls -lh` and `file` showing `1280x720`, `<2 MB`) before attaching `--thumbnail`.


## THUMBNAIL ASPECT RATIO RULE
- **9:16 Vertical Shorts:** Use **9:16 vertical** thumbnail (`720x1280` or `1080x1920`).
- **16:9 Horizontal / Long-Form:** Use **16:9 landscape** thumbnail (`1280x720`).

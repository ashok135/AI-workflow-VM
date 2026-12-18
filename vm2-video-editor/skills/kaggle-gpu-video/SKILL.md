---
name: kaggle-gpu-video
description: Offload heavy 9:16 AI Image-to-Video (LTX-Video) and GPU Blender 3D rendering from VM2 to Kaggle NvidiaTeslaT4 GPUs via render_router.py / kaggle_gpu_runner.py (90s queue limit -> VM2 local failover).
---

# Kaggle GPU Video & 3D Renderer (`ashoksiva135`)

Use `/data/workspace/video-editor/render_router.py --mode blender --queue-timeout 90` (or `/data/workspace/video-editor/kaggle-gpu-engine/kaggle_gpu_runner.py` with `/data/workspace/video-editor/.venv/bin/python`) whenever you need GPU power for:
1. **Animating keyframes into moving 9:16 video clips (`i2v`)** using LTX-Video on Kaggle's T4 GPU.
2. **Fast GPU Blender 3D rendering (`blender`)** with automatic 90s queue timeout failover to VM2 local rendering.

## Credentials & CLI
- `KAGGLE_API_TOKEN` and `KAGGLE_USERNAME=ashoksiva135` are configured in `/data/home/.hermes/.env` and `/data/home/.kaggle/access_token`.
- Wrapper CLI: `/usr/local/bin/kaggle` (or `/data/home/.local/bin/kaggle`).

## Pre-Flight & Queue Failover Rule
Run a quick probe first when manually testing Kaggle availability:
```bash
/data/workspace/video-editor/.venv/bin/python /data/workspace/video-editor/kaggle-gpu-engine/kaggle_gpu_runner.py probe
```
If Kaggle stays queued (`>90s`, exit code `10`), `CUDA: False`, or unavailable, **fail over immediately to VM2 local** (`viral-16-styles` WebGL SwiftShader `render_router.py --mode web3d --fps 24` or local Blender fallback). Never leave a job blocked waiting in Kaggle's free GPU queue.

## Usage Examples
- **Blender via Render Router (90s Kaggle limit -> VM2 local failover + Visual QC):**
  ```bash
  python3 -u /data/workspace/video-editor/render_router.py --mode blender \
    --input /data/workspace/jobs/<job_id>/work/scene.py \
    --out /data/workspace/jobs/<job_id>/output/<slug>.mp4 \
    --queue-timeout 90
  ```
- **Direct Kaggle I2V for 9:16 keyframes:**
  ```bash
  /data/workspace/video-editor/.venv/bin/python /data/workspace/video-editor/kaggle-gpu-engine/kaggle_gpu_runner.py i2v \
    --images /data/workspace/jobs/<job_id>/assets/kf_01.jpg /data/workspace/jobs/<job_id>/assets/kf_02.jpg \
    --prompts "camera slowly pushes in, dramatic atmospheric depth" "gentle orbital tilt around illuminated room" \
    --out-dir /data/workspace/jobs/<job_id>/assets/kaggle_clips \
    --queue-timeout 90
  ```

Finish audio/captions on VM2 via `tts_and_qc.py` (`en-US-AndrewNeural` `+12%` + `kokoro-onnx` fallback + `qc_verify_mp4`), and clean temporary job files after VM3 confirms Google Drive upload.

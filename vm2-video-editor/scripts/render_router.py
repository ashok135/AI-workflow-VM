#!/usr/bin/env python3
"""
Unified VM2 Render Router for viral-16-styles:
  - `web3d`: Runs Three.js HTML render (`720x1280 @ 24fps` SwiftShader) -> Lanczos upscale `1080x1920` H.264+AAC -> mandatory visual frame QC
  - `blender`: Tries Kaggle Tesla T4 GPU (--queue-timeout 90s); fails over cleanly to VM2 local if queued/unavailable -> QC
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path
import os
import uuid

sys.path.insert(0, "/data/workspace/video-editor")
from tts_and_qc import qc_verify_mp4
from generation_contract import verify, digest


def run_bounded(command, **kwargs):
    return subprocess.run(['timeout', '--kill-after=15s', '1200s', *command], **kwargs)

KAGGLE_PY = "/data/workspace/video-editor/.venv/bin/python"
KAGGLE_RUNNER = "/data/workspace/video-editor/kaggle-gpu-engine/kaggle_gpu_runner.py"
TEMPLATE_RENDER_MJS = "/data/home/.hermes/skills/viral-16-styles/templates/render.mjs"


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--mode", choices=["web3d", "blender"], required=True)
    p.add_argument("--input", required=True, help="work_dir (for web3d) or scene.py (for blender)")
    p.add_argument("--out", required=True, help="Final verified 1080x1920 MP4 output path")
    p.add_argument("--html", default="scene_full.html")
    p.add_argument("--timings", default="timings_full.json")
    p.add_argument("--audio", default="audio_full_mixed.wav")
    p.add_argument("--fps", type=int, default=24)
    p.add_argument("--aspect", choices=["9:16", "16:9"], default="9:16")
    p.add_argument("--queue-timeout", type=int, default=90)
    p.add_argument("--kaggle-work-dir", default="/tmp/kaggle-router-out")
    args = p.parse_args()

    final_mp4 = Path(args.out).resolve()
    work_root = Path(args.input).resolve() if args.mode == 'web3d' else Path(args.input).resolve().parent
    scene = work_root / args.html if args.mode == 'web3d' else Path(args.input).resolve()
    receipt = verify(work_root, scene)
    out_mp4 = final_mp4.with_name(final_mp4.stem + '.' + uuid.uuid4().hex + '.partial.mp4')
    out_mp4.parent.mkdir(parents=True, exist_ok=True)

    def publish(qc):
        verify(work_root, scene)
        proof = {'author': 'agy', 'generation': receipt, 'sha256': digest(out_mp4), 'qc': qc}
        receipt_path = final_mp4.with_suffix('.render.json')
        temp_receipt = receipt_path.with_suffix('.json.tmp')
        temp_receipt.write_text(json.dumps(proof, default=str, indent=2))
        out_mp4.replace(final_mp4)
        temp_receipt.replace(receipt_path)

    if args.mode == "blender":
        cmd = [
            KAGGLE_PY, KAGGLE_RUNNER, "blender",
            "--scene", args.input,
            "--out-dir", args.kaggle_work_dir,
            "--queue-timeout", str(args.queue_timeout),
        ]
        res = run_bounded(cmd, check=False)
        if res.returncode == 0 and (Path(args.kaggle_work_dir) / "render.mp4").exists():
            subprocess.run(["cp", str(Path(args.kaggle_work_dir) / "render.mp4"), str(out_mp4)], check=True)
            qc = qc_verify_mp4(out_mp4, check_visual=True)
            publish(qc)
            print(f"ROUTER_OK (kaggle): {out_mp4} {qc}")
            return
        print(f"Kaggle returned rc={res.returncode} (queued/unavailable) -> local Blender fallback")
        run_bounded(["blender", "--background", "--python", args.input, "--", "168", "80", str(out_mp4)], check=True)
        qc = qc_verify_mp4(out_mp4, check_visual=True)
        publish(qc)
        print(f"ROUTER_OK (local-blender): {out_mp4} {qc}")
        return

    # web3d (viral-16-styles Three.js HTML @ 720x1280 24fps -> Lanczos 1080x1920)
    work_dir = Path(args.input).resolve()
    # Never reuse frames from earlier code revisions.
    frames_dir = work_dir / ('frames-' + uuid.uuid4().hex)
    audio_file = work_dir / args.audio
    rw, rh = ("1280", "720") if args.aspect == "16:9" else ("720", "1280")
    ow, oh = (1920, 1080) if args.aspect == "16:9" else (1080, 1920)
    env_vars = {"RENDER_WIDTH": rw, "RENDER_HEIGHT": rh, "RENDER_FPS": str(args.fps)}
    import os
    env = {**os.environ, **env_vars}
    run_bounded(
        ["node", TEMPLATE_RENDER_MJS, args.html, frames_dir.name, args.timings],
        cwd=str(work_dir),
        env=env,
        check=True,
    )
    run_bounded(
        [
            "ffmpeg", "-y", "-v", "error",
            "-framerate", str(args.fps),
            "-i", str(frames_dir / "frame_%04d.png"),
            "-i", str(audio_file),
            "-vf", f"scale={ow}:{oh}:flags=lanczos,format=yuv420p",
            "-c:v", "libx264", "-preset", "medium", "-crf", "15",
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
            "-shortest", "-movflags", "+faststart",
            str(out_mp4),
        ],
        check=True,
    )
    qc = qc_verify_mp4(out_mp4, check_visual=True, expected_size=(ow, oh))
    publish(qc)
    print(f"ROUTER_OK (web3d-{args.aspect}-lanczos): {final_mp4} {qc}")


if __name__ == "__main__":
    main()

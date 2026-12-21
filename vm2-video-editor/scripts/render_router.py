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


def motion_report(path):
    """Sample the action area only. A cut is not sustained motion."""
    raw = subprocess.check_output([
        'ffmpeg', '-v', 'error', '-threads', '2', '-i', str(path), '-an',
        '-vf', 'fps=4,scale=90:160,crop=90:100:0:6,format=gray',
        '-f', 'rawvideo', '-'], timeout=120)
    size = 9000
    if len(raw) < 2 * size or len(raw) % size:
        raise ValueError('Cannot measure scene motion')
    motion = []
    for i in range(size, len(raw), size):
        motion.append(sum(abs(a-b) > 14 for a,b in
                          zip(raw[i-size:i], raw[i:i+size])) / size)
    quiet = []
    for i in range(len(motion)-7):
        if max(motion[i:i+8]) < .005:
            if quiet and quiet[-1][1] >= i/4:
                quiet[-1][1] = i/4 + 2
            else:
                quiet.append([i/4, i/4 + 2])
    return {'low_motion_seconds': quiet,
            'active_fraction': round(sum(m >= .005 for m in motion)/len(motion), 3)}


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
    from webgl_transport import heavy, lightning, pipeline
    from time import monotonic
    started = monotonic()
    audio_file = work_dir / args.audio
    timings = work_dir / args.timings
    duration = float(json.loads(timings.read_text())['duration'])
    ow, oh = (1920, 1080) if args.aspect == "16:9" else (1080, 1920)

    def check_output():
        qc = qc_verify_mp4(out_mp4, check_visual=True, expected_size=(ow, oh))
        if abs(qc['duration'] - duration) > 0.5:
            raise RuntimeError('Incomplete video timeline')
        return qc

    try:
        backend = 'vm2'
        if os.getenv('LIGHTNING_RENDER', 'auto') != 'off' and heavy(
                args.aspect, duration, scene.read_text()):
            try:
                if lightning(work_dir, TEMPLATE_RENDER_MJS, scene, timings, audio_file,
                             out_mp4, args.fps, ow, oh):
                    qc = check_output()
                    backend = 'lightning'
            except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
                print('Lightning failed, falling back to VM2:', exc, flush=True)
        if backend == 'vm2':
            out_mp4.unlink(missing_ok=True)
            command = pipeline(TEMPLATE_RENDER_MJS, args.html, args.timings,
                               audio_file, out_mp4, args.fps, ow, oh)
            env = dict(os.environ, RENDER_WIDTH=str(ow * 2 // 3), RENDER_HEIGHT=str(oh * 2 // 3),
                       RENDER_FPS=str(args.fps), RENDER_REQUIRE_GPU='0')
            print('Rendering on VM2 (streaming)', flush=True)
            run_bounded(['bash', '-o', 'pipefail', '-c', command],
                        cwd=str(work_dir), env=env, check=True)
            qc = check_output()
        if oh > ow:
            motion = motion_report(out_mp4)
            qc['motion'] = motion
            print('SCENE_MOTION', motion, flush=True)
            if any(b-a >= 4 for a,b in motion['low_motion_seconds']) or (
                    duration >= 10 and motion['active_fraction'] < .2):
                raise RuntimeError(f'QC_FAIL: static action area; revise subject animation: {motion}')
        qc.update(backend=backend, render_seconds=round(monotonic() - started, 2))
        publish(qc)
        print(f"ROUTER_OK (web3d-{backend}): {final_mp4} {qc}")
    finally:
        out_mp4.unlink(missing_ok=True)


if __name__ == "__main__":
    main()

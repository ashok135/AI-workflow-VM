#!/usr/bin/env python3
"""
Kaggle GPU Runner for VM2 Video Editor (`ashoksiva135`, NvidiaTeslaT4).
Supports:
  1. `blender`: Pushes a Blender 4.x .py scene to Kaggle GPU, renders frames/MP4 with CUDA Cycles/EEVEE, downloads output.
  2. `i2v`: Uploads local 9:16 keyframe PNG/JPG images as a Kaggle kernel, animates them into 5s moving clips using LTX-Video on T4 GPU, downloads clips.
  3. `probe`: Tests whether the Kaggle account currently gets CUDA GPU + Internet.
"""
import argparse
import base64
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ENV_FILE = Path("/data/home/.hermes/.env")
KAGGLE_BIN = "/data/home/.local/bin/kaggle"
DEFAULT_USER = "ashoksiva135"


def load_env():
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text().splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
    os.environ.setdefault("KAGGLE_USERNAME", DEFAULT_USER)


def run_kaggle(args: list[str], cwd: Path | None = None, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(
        [KAGGLE_BIN, *args],
        cwd=str(cwd) if cwd else None,
        text=True,
        capture_output=True,
        check=check,
    )


def push_and_wait(work_dir: Path, slug: str, out_dir: Path, timeout_sec: int = 900, queue_timeout_sec: int = 90):
    full_id = f"{os.environ.get('KAGGLE_USERNAME', DEFAULT_USER)}/{slug}"
    push = run_kaggle(["kernels", "push", "-p", ".", "--accelerator", "NvidiaTeslaT4"], cwd=work_dir, check=False)
    print(push.stdout.strip())
    if push.returncode != 0:
        print(push.stderr.strip(), file=sys.stderr)
        sys.exit(push.returncode)

    start_ts = time.time()
    deadline = start_ts + timeout_sec
    last_status = ""
    saw_running = False
    while time.time() < deadline:
        st = run_kaggle(["kernels", "status", full_id], check=False)
        line = (st.stdout or st.stderr).strip()
        if line != last_status:
            print(f"[status] {line}", flush=True)
            last_status = line
        low = line.lower()
        if "running" in low:
            saw_running = True
        if "complete" in low:
            break
        if "error" in low or "cancel" in low:
            out_dir.mkdir(parents=True, exist_ok=True)
            run_kaggle(["kernels", "output", full_id, "-p", str(out_dir)], check=False)
            raise RuntimeError(f"Kaggle kernel failed: {line}. Check logs in {out_dir}")
        if not saw_running and "queued" in low and (time.time() - start_ts) >= queue_timeout_sec:
            print(f"KAGGLE_QUEUED_TIMEOUT: still queued after {queue_timeout_sec}s -> fail over to VM2 local", flush=True)
            sys.exit(10)
        time.sleep(10)
    else:
        raise TimeoutError(f"Kaggle kernel timed out after {timeout_sec}s: {last_status}")

    out_dir.mkdir(parents=True, exist_ok=True)
    dl = run_kaggle(["kernels", "output", full_id, "-p", str(out_dir)], check=False)
    print(dl.stdout.strip())
    if dl.returncode != 0:
        print(dl.stderr.strip(), file=sys.stderr)


def build_notebook(cells_code: list[str], out_dir: Path, slug: str, title: str):
    out_dir.mkdir(parents=True, exist_ok=True)
    nb = {
        "cells": [
            {
                "cell_type": "code",
                "execution_count": None,
                "metadata": {},
                "outputs": [],
                "source": [code],
            }
            for code in cells_code
        ],
        "metadata": {
            "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
            "kaggle": {"accelerator": "nvidiaTeslaT4", "isGpuEnabled": True, "isInternetEnabled": True},
        },
        "nbformat": 4,
        "nbformat_minor": 4,
    }
    (out_dir / "main.ipynb").write_text(json.dumps(nb))
    user = os.environ.get("KAGGLE_USERNAME", DEFAULT_USER)
    meta = {
        "id": f"{user}/{slug}",
        "title": title,
        "code_file": "main.ipynb",
        "language": "python",
        "kernel_type": "notebook",
        "is_private": True,
        "enable_gpu": True,
        "enable_internet": True,
        "machine_shape": "NvidiaTeslaT4",
        "docker_image_pinning_type": "latest",
        "dataset_sources": [],
        "competition_sources": [],
        "kernel_sources": [],
        "model_sources": [],
    }
    (out_dir / "kernel-metadata.json").write_text(json.dumps(meta, indent=2))


def cmd_probe(args):
    work = Path("/tmp/kaggle-gpu-probe-job")
    out = Path("/tmp/kaggle-gpu-probe-out")
    code = """import subprocess, torch, urllib.request
print("TORCH:", torch.__version__, "CUDA:", torch.cuda.is_available(), "DEVICES:", torch.cuda.device_count())
for i in range(torch.cuda.device_count()):
    print(f"GPU_{i}:", torch.cuda.get_device_name(i))
print("NVIDIA_SMI:", subprocess.getoutput("nvidia-smi -L 2>&1"))
try:
    print("INTERNET_STATUS:", urllib.request.urlopen("https://pypi.org", timeout=5).status)
except Exception as e:
    print("INTERNET_ERROR:", e)
"""
    build_notebook([code], work, "vm2-gpu-probe", "vm2-gpu-probe")
    push_and_wait(work, "vm2-gpu-probe", out, timeout_sec=300)
    for log_f in out.glob("*.log"):
        print(log_f.read_text())


def cmd_i2v(args):
    images = sorted(Path(p) for p in args.images)
    if not images:
        raise ValueError("Pass at least one keyframe image with --images")
    prompts = args.prompts or ["smooth cinematic 3D animation, natural motion, studio lighting"] * len(images)
    if len(prompts) < len(images):
        prompts = prompts + [prompts[-1]] * (len(images) - len(prompts))

    payload = []
    for img, pr in zip(images, prompts):
        raw = img.read_bytes()
        payload.append({"name": img.stem, "b64": base64.b64encode(raw).decode("ascii"), "prompt": pr})

    payload_json = json.dumps(payload)
    work = Path(args.work_dir)
    out = Path(args.out_dir)
    cell = f"""import base64, json, os, subprocess, sys, torch
assert torch.cuda.is_available(), (
    "CUDA GPU is NOT active on Kaggle! Enable phone verification at kaggle.com/settings so NvidiaTeslaT4 + Internet are unlocked."
)
print("Using GPU:", torch.cuda.get_device_name(0))
subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", "-U", "diffusers", "accelerate", "imageio-ffmpeg", "sentencepiece"])

from diffusers import LTXImageToVideoPipeline
from diffusers.utils import export_to_video
from PIL import Image
import io

items = json.loads({payload_json!r})
pipe = LTXImageToVideoPipeline.from_pretrained("Lightricks/LTX-Video", torch_dtype=torch.float16)
pipe.enable_model_cpu_offload()
pipe.enable_vae_tiling()

os.makedirs("/kaggle/working/clips", exist_ok=True)
for idx, item in enumerate(items):
    img = Image.open(io.BytesIO(base64.b64decode(item["b64"]))).convert("RGB").resize((480, 832))
    video = pipe(
        image=img,
        prompt=item["prompt"],
        negative_prompt="worst quality, blurry, jittery, distorted",
        width=480,
        height=832,
        num_frames={args.num_frames},
        num_inference_steps={args.steps},
        guidance_scale=3.0,
    ).frames[0]
    out_mp4 = f"/kaggle/working/clips/clip_{{idx+1:02d}}_{{item['name']}}.mp4"
    export_to_video(video, out_mp4, fps=24)
    print("WROTE:", out_mp4)
"""
    build_notebook([cell], work, args.slug, args.slug)
    push_and_wait(work, args.slug, out, timeout_sec=1800, queue_timeout_sec=args.queue_timeout)


def cmd_blender(args):
    scene_src = Path(args.scene).read_text()
    scene_b64 = base64.b64encode(scene_src.encode("utf-8")).decode("ascii")
    work = Path(args.work_dir)
    out = Path(args.out_dir)
    cell = f"""import base64, os, subprocess, torch
assert torch.cuda.is_available(), (
    "CUDA GPU is NOT active on Kaggle! Enable phone verification at kaggle.com/settings so NvidiaTeslaT4 + Internet are unlocked."
)
print("Using GPU:", torch.cuda.get_device_name(0))
subprocess.check_call("apt-get update -qq && apt-get install -y -qq blender ffmpeg xvfb", shell=True)
with open("/kaggle/working/scene.py", "w") as f:
    f.write(base64.b64decode({scene_b64!r}).decode("utf-8"))
cmd = [
    "xvfb-run", "-a", "blender", "--background", "--python", "/kaggle/working/scene.py",
    "--", "{args.total_frames}", "{args.cut_frame}", "/kaggle/working/render.mp4"
]
subprocess.check_call(cmd)
print("BLENDER_DONE:", os.path.getsize("/kaggle/working/render.mp4"))
"""
    build_notebook([cell], work, args.slug, args.slug)
    push_and_wait(work, args.slug, out, timeout_sec=1800, queue_timeout_sec=args.queue_timeout)


def main():
    load_env()
    p = argparse.ArgumentParser(description="Run VM2 video jobs on Kaggle GPU")
    sub = p.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser("probe", help="Check Kaggle GPU + Internet readiness")
    sp.set_defaults(func=cmd_probe)

    si = sub.add_parser("i2v", help="Animate FLUX keyframe images via LTX-Video on Kaggle T4 GPU")
    si.add_argument("--images", nargs="+", required=True)
    si.add_argument("--prompts", nargs="*", default=[])
    si.add_argument("--num-frames", type=int, default=65)
    si.add_argument("--steps", type=int, default=25)
    si.add_argument("--slug", default="vm2-kaggle-i2v")
    si.add_argument("--work-dir", default="/tmp/kaggle-i2v-job")
    si.add_argument("--out-dir", required=True)
    si.add_argument("--queue-timeout", type=int, default=90)
    si.set_defaults(func=cmd_i2v)

    sb = sub.add_parser("blender", help="Render a Blender bpy scene script on Kaggle GPU")
    sb.add_argument("--scene", required=True)
    sb.add_argument("--total-frames", type=int, default=168)
    sb.add_argument("--cut-frame", type=int, default=80)
    sb.add_argument("--slug", default="vm2-kaggle-blender")
    sb.add_argument("--work-dir", default="/tmp/kaggle-blender-job")
    sb.add_argument("--out-dir", required=True)
    sb.add_argument("--queue-timeout", type=int, default=90)
    sb.set_defaults(func=cmd_blender)

    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""
Lightweight 9:16 painterly keyframe generator for viral-16-styles Style #5 (Zelva Studio).
Uses NVIDIA NIM black-forest-labs/flux-3-image-klein with automatic CONTENT_FILTERED sanitization.
"""
import argparse
import base64
import json
import os
import re
import time
import urllib.request
from pathlib import Path

ENDPOINT = "https://ai.api.nvidia.com/v1/genai/black-forest-labs/flux-3-image-klein"

_SANITIZE_MAP = [
    (r"\bRick'?s Clips\b", "stylized 2D-in-3D editorial illustration"),
    (r"\bbedroom\b", "cozy moonlit study room"),
    (r"\bbed\b", "padded armchair"),
    (r"\bundress(?:ed|ing)?\b", "casual sweater"),
    (r"\bnaked\b", "clothed figure"),
    (r"\bnude\b", "silhouetted figure"),
    (r"\bblood(?:y)?\b", "crimson ribbon"),
    (r"\bkill(?:ed|ing)?\b", "defeat"),
    (r"\bdead body\b", "fallen shadow"),
    (r"\bweapon\b", "artifact"),
]


def load_nvidia_key() -> str:
    """Resolve NVIDIA_API_KEY from environment or ~/.hermes/.env."""
    if os.environ.get("NVIDIA_API_KEY"):
        return os.environ["NVIDIA_API_KEY"]
    env_file = Path.home() / ".hermes" / ".env"
    if env_file.exists():
        for line in env_file.read_text().splitlines():
            if line.startswith("NVIDIA_API_KEY="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    raise RuntimeError("NVIDIA_API_KEY missing in env and ~/.hermes/.env")


def sanitize_prompt(prompt: str, aggressive: bool = False) -> str:
    """Replace safety-filter trigger words while keeping scene composition intact."""
    clean = prompt
    for pat, rep in _SANITIZE_MAP:
        clean = re.sub(pat, rep, clean, flags=re.IGNORECASE)
    if aggressive:
        clean = f"Family-friendly painterly storybook editorial scene, vertical 9:16 framing, atmospheric lighting, no text: {clean}"
    return clean


def generate_keyframe(prompt: str, out_path: Path, width: int = 768, height: int = 1344, steps: int = 4) -> Path:
    """Generate a single non-empty keyframe image with automatic CONTENT_FILTERED retry."""
    key = load_nvidia_key()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    last_err = None
    for attempt in range(3):
        p_text = sanitize_prompt(prompt, aggressive=(attempt >= 1))
        payload = {"prompt": p_text, "width": width, "height": height, "steps": steps}
        req = urllib.request.Request(
            ENDPOINT,
            data=json.dumps(payload).encode(),
            headers={
                "Authorization": f"Bearer {key}",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
        )
        try:
            resp = json.loads(urllib.request.urlopen(req, timeout=60).read())
            art = (resp.get("artifacts") or [{}])[0]
            b64 = art.get("base64") or ""
            if b64 and art.get("finishReason") != "CONTENT_FILTERED":
                raw = base64.b64decode(b64)
                if len(raw) > 5000:
                    out_path.write_bytes(raw)
                    print(f"KF_OK: {out_path.name} ({len(raw)} bytes)", flush=True)
                    return out_path
            last_err = f"finishReason={art.get('finishReason')} bytes={len(b64)}"
        except Exception as exc:
            last_err = str(exc)
        time.sleep(2)
    raise RuntimeError(f"Keyframe generation failed for {out_path.name}: {last_err}")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--prompts-json", required=True, help="JSON list of {id, prompt} objects or plain prompt strings")
    p.add_argument("--out-dir", required=True)
    p.add_argument("--width", type=int, default=768)
    p.add_argument("--height", type=int, default=1344)
    args = p.parse_args()

    items = json.loads(Path(args.prompts_json).read_text())
    out_dir = Path(args.out_dir)
    for idx, item in enumerate(items, 1):
        prompt = item["prompt"] if isinstance(item, dict) else str(item)
        name = f"{item['id']}.jpg" if isinstance(item, dict) and item.get("id") else f"kf_{idx:02d}.jpg"
        generate_keyframe(prompt, out_dir / name, width=args.width, height=args.height)


if __name__ == "__main__":
    main()

"""Bounded WebGL render transport. Never power-cycle a user's running Studio."""
import os
import shlex
import subprocess
import tarfile
import tempfile
from pathlib import Path

SSH = ['ssh', '-T', '-oBatchMode=yes', '-oConnectTimeout=6', '-oServerAliveInterval=10',
       '-oServerAliveCountMax=2', 'lightning']
SHARED = Path('/data/workspace/video-editor')
STUDIO = ['--teamspace', 'general', '--name', 'boring-margulis-720']
PROBE = """set -e
nvidia-smi --query-gpu=name --format=csv,noheader | grep . >&2 || exit 1
command -v node >/dev/null
command -v ffmpeg >/dev/null
"""


def heavy(aspect, seconds, html):
    return aspect == '16:9' or seconds >= 60 or any(
        token in html.lower() for token in ('webglrenderer', 'webgl2', 'three.module', 'three.js'))


def pipeline(renderer, html, timings, audio, output, fps, width, height):
    node = ['node', str(renderer), str(html), '-', str(timings)]
    codec = ['ffmpeg', '-nostdin', '-y', '-v', 'error', '-f', 'image2pipe',
             '-framerate', str(fps), '-c:v', 'png', '-i', 'pipe:0', '-i', str(audio),
             '-vf', f'scale={width}:{height}:flags=lanczos,format=yuv420p',
             '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '15',
             '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-shortest',
             '-movflags', '+faststart', str(output)]
    return shlex.join(node) + ' | ' + shlex.join(codec)


def bundle(dest, root, renderer, files):
    # Never copy logs, receipts, SSH keys or the entire VM workspace.
    with tarfile.open(fileobj=dest, mode='w') as archive:
        for file in files:
            if file.is_symlink() or not file.is_file():
                raise ValueError('non-portable job input')
            archive.add(file, str(file.resolve().relative_to(root)), recursive=False)
        archive.add(renderer, '.renderer.mjs')
        for name in ('playwright', 'playwright-core', 'three'):
            archive.add(SHARED / 'node_modules' / name, 'node_modules/' + name)
    dest.seek(0)


def lightning(root, renderer, scene, timings, audio, out, fps, width, height):
    # Only explicitly configured deployments may start a metered Studio.
    owned = False
    cli = [str(Path.home() / '.local/bin/lightning'), 'studio']
    try:
        probe = subprocess.run(SSH + [PROBE], capture_output=True, timeout=12)
        if probe.returncode:
            if not (os.getenv('LIGHTNING_AUTOSTART') == '1' and
                    b'Studio "boring-margulis-720" is not running' in probe.stderr):
                print('Lightning unavailable:', probe.stderr.decode(errors='replace')[:240], flush=True)
                return False
            subprocess.run(cli + ['start', *STUDIO, '--max-runtime', '1500'], check=True, timeout=120)
            owned = True
            subprocess.run(SSH + [PROBE], check=True, timeout=15)
        extensions = {'.js', '.mjs', '.css', '.png', '.jpg', '.jpeg', '.webp', '.glb', '.gltf', '.bin', '.svg'}
        files = [scene, timings, audio]
        for directory in (root, root / 'assets', root / 'keyframes'):
            if directory.is_symlink():
                continue
            paths = directory.iterdir() if directory == root else directory.rglob('*')
            files.extend(p for p in paths if p.suffix.lower() in extensions and p.is_file())
        if sum(f.stat().st_size for f in files) > 512 * 1024**2:
            return False
        command = pipeline('.renderer.mjs', scene.resolve().relative_to(root),
                           timings.resolve().relative_to(root), audio.resolve().relative_to(root),
                           '.result.mp4', fps, width, height)
        script = f"""set -euo pipefail
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
cd "$work"
tar -xf -
export RENDER_REQUIRE_GPU=1 RENDER_WIDTH={width//3*2} RENDER_HEIGHT={height//3*2} RENDER_FPS={fps}
timeout -k 10 1100 bash -o pipefail -c {shlex.quote(command)} >&2
cat .result.mp4"""
        with tempfile.TemporaryFile() as src, out.open('wb') as dst:
            bundle(src, root, renderer, files)
            subprocess.run(SSH + ['bash -c ' + shlex.quote(script)], stdin=src, stdout=dst,
                           check=True, timeout=1180)
        return True
    finally:
        if owned:
            try:
                subprocess.run(cli + ['stop', *STUDIO], check=True, timeout=45)
            except (OSError, subprocess.SubprocessError) as exc:
                print('WARNING: verify Studio shutdown:', exc, flush=True)

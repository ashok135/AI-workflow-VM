import io
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'vm2-video-editor/scripts'))
import webgl_transport as transport


class Routes(unittest.TestCase):
    def test_selection(self):
        self.assertFalse(transport.heavy('9:16', 35, 'canvas'))
        self.assertTrue(transport.heavy('9:16', 35, 'new THREE.WebGLRenderer()'))
        self.assertTrue(transport.heavy('16:9', 180, 'scene'))

    def test_studio_lifecycle(self):
        with tempfile.TemporaryDirectory() as d, patch.object(transport, 'SHARED', Path(d)):
            root = Path(d)
            for name in ('playwright', 'playwright-core', 'three'):
                (root / 'node_modules' / name).mkdir(parents=True)
            for name in ('scene.html', 'times.json', 'audio.wav', 'private.log', 'render.mjs'):
                (root / name).write_text('test')
            def render():
                return transport.lightning(root, root/'render.mjs', root/'scene.html',
                    root/'times.json', root/'audio.wav', root/'out.mp4', 24, 1920, 1080)

            stopped = subprocess.CompletedProcess([], 255, stderr=b'Studio "boring-margulis-720" is not running')
            ok = subprocess.CompletedProcess([], 0)
            with patch.dict('os.environ', LIGHTNING_AUTOSTART='0'), patch.object(
                    subprocess, 'run', return_value=stopped) as run:
                self.assertFalse(render())
                self.assertEqual(run.call_count, 1)

            def simulate(cmd, **kwargs):
                if 'stdin' in kwargs:
                    with tarfile.open(fileobj=io.BytesIO(kwargs['stdin'].read())) as archive:
                        self.assertIn('scene.html', archive.getnames())
                        self.assertNotIn('private.log', archive.getnames())
                    self.assertIn('RENDER_REQUIRE_GPU=1', cmd[-1])
                    kwargs['stdout'].write(b'result')
                return ok

            with patch.object(subprocess, 'run', side_effect=simulate) as run:
                self.assertTrue(render())
                self.assertEqual(run.call_count, 2)
                self.assertEqual((root/'out.mp4').read_bytes(), b'result')

            with patch.dict('os.environ', LIGHTNING_AUTOSTART='1'), patch.object(
                    subprocess, 'run', side_effect=[stopped, ok, ok, subprocess.TimeoutExpired('ssh', 1), ok]) as run:
                with self.assertRaises(subprocess.TimeoutExpired):
                    render()
                self.assertIn('stop', run.call_args.args[0])


if __name__ == '__main__':
    unittest.main()

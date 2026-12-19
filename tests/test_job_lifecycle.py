import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import types

ROOT = Path(__file__).resolve().parents[1]


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


contract = module('contract', ROOT / 'vm2-video-editor/scripts/generation_contract.py')
cleaner = module('cleaner', ROOT / 'oracle/team/cleanup_worker.py')


class CleanupTests(unittest.TestCase):
    proof = {'verified': True, 'youtube_url': 'https://youtu.be/SFFWQ7dmZbk',
             'drive_url': 'https://drive.google.com/file/d/18FJW0TRJKNdqhpnmkBg-T8sGUXezy8ij/view'}

    def test_only_temporaries_removed_and_history_preserved(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); job = root/'example'; job.mkdir()
            (job/'frames-a').mkdir(); (job/'frames-a/frame.png').write_text('frame')
            (job/'output').mkdir(); out=job/'output/final.mp4'; out.write_text('fixture')
            status=job/'status.json'
            status.write_text(json.dumps({'state':'done','verified':True,'deliverables':[str(out)]}))
            cleaner.cleanup(job, '--prune-temp', root)
            self.assertTrue(out.exists()); self.assertTrue(status.exists())
            self.assertFalse((job/'frames-a').exists())

    def test_parent_path_and_running_process_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            with self.assertRaises(ValueError):
                cleaner.cleanup(root, '--prune-temp', root)
            job=root/'example'; job.mkdir()
            (job/'status.json').write_text(json.dumps({'state':'done','verified':True}))
            (job/'run.pid').write_text(str(os.getpid()))
            with self.assertRaisesRegex(ValueError, 'process still exists'):
                cleaner.cleanup(job, '--prune-temp', root)

    def test_pending_video_requires_publication_proof(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); job = root/'video'; job.mkdir()
            (job/'output').mkdir(); video = job/'output/video.mp4'; video.write_bytes(b'video')
            (job/'status.json').write_text(json.dumps({'state':'done','verified':True,'deliverables':[str(video)]}))
            with self.assertRaisesRegex(ValueError, 'proof required'):
                cleaner.cleanup(job, '--after-upload', root)
            self.assertTrue(video.exists())
            with self.assertRaisesRegex(ValueError, 'Only terminal'):
                cleaner.cleanup(job, '--failed-media', root)
            self.assertTrue(video.exists())

    def test_published_media_removed_but_audit_preserved(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)/'jobs'; root.mkdir(); job = root/'video'; job.mkdir()
            work_root = Path(tmp)/'work'; work_root.mkdir()
            work = work_root/'video-gen'; work.mkdir()
            (work/'frames-a').mkdir(); (work/'frames-a/frame.png').write_bytes(b'frame')
            (work/'script.md').write_text('retain code')
            shared = Path(tmp)/'shared'; shared.mkdir(); (shared/'library.txt').write_text('shared')
            if os.name != 'nt':
                (work/'node_modules').symlink_to(shared, target_is_directory=True)
            (job/'output').mkdir(); video = job/'output/video.mp4'; video.write_bytes(b'video')
            (job/'frames-a').mkdir(); (job/'frames-a/frame.png').write_bytes(b'frame')
            status = job/'status.json'; status.write_text(json.dumps({'state':'done','verified':True,'deliverables':[str(video)]}))
            (job/'run.log').write_text('done')
            cleaner.cleanup(job, '--after-upload', root, self.proof, work_root)
            self.assertFalse(video.exists()); self.assertFalse((job/'frames-a').exists())
            self.assertFalse((work/'frames-a').exists()); self.assertTrue((work/'script.md').exists())
            self.assertTrue((shared/'library.txt').exists())
            self.assertTrue(status.exists()); self.assertTrue((job/'run.log').exists())
            self.assertEqual(json.loads((job/'cleanup.json').read_text())['mode'], '--after-upload')

    def test_completed_render_prunes_external_frames_but_keeps_video(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)/'jobs'; root.mkdir(); job = root/'video'; job.mkdir()
            work_root = Path(tmp)/'work'; work_root.mkdir()
            work = work_root/'video-gen'; work.mkdir()
            (work/'frames-a').mkdir(); (work/'frames-a/frame.png').write_bytes(b'frame')
            (job/'output').mkdir(); video = job/'output/video.mp4'; video.write_bytes(b'video')
            (job/'status.json').write_text(json.dumps({'state':'done','verified':True,'deliverables':[str(video)]}))
            cleaner.cleanup(job, '--prune-temp', root, work_root=work_root)
            self.assertFalse((work/'frames-a').exists()); self.assertTrue(video.exists())

    def test_failed_media_removed_without_deleting_status(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); job = root/'failed'; job.mkdir()
            (job/'output').mkdir(); (job/'output/incomplete.partial.mp4').write_bytes(b'partial')
            (job/'status.json').write_text(json.dumps({'state':'failed','verified':False}))
            cleaner.cleanup(job, '--failed-media', root)
            self.assertFalse((job/'output/incomplete.partial.mp4').exists())
            self.assertTrue((job/'status.json').exists())

    def test_symlink_job_and_live_process_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); job = root/'live'; job.mkdir()
            (job/'status.json').write_text(json.dumps({'state':'failed','verified':False}))
            (job/'run.pid').write_text(str(os.getpid()))
            with self.assertRaisesRegex(ValueError, 'process still exists'):
                cleaner.cleanup(job, '--failed-media', root)
            if hasattr(os, 'symlink'):
                link = root/'link'
                try:
                    link.symlink_to(job, target_is_directory=True)
                except OSError:
                    return
                with self.assertRaisesRegex(ValueError, 'Symlink job'):
                    cleaner.cleanup(link, '--failed-media', root)


class GenerationTests(unittest.TestCase):
    def test_missing_generation_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                contract.seal(tmp, 'test-fixture-not-real-agy')

    def test_scene_and_narration_tampering_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'script.md').write_text('Fixture narration')
            (root / 'storyboard.json').write_text('[]')
            scene = root / 'scene_full.html'
            scene.write_text('<canvas></canvas>')
            contract.seal(root, 'test-fixture-not-real-agy')
            contract.verify(root, scene)
            (root / 'script.md').write_text('Changed after handoff')
            with self.assertRaisesRegex(ValueError, 'changed after'):
                contract.verify(root, scene)


class AtomicRenderTests(unittest.TestCase):
    def test_failed_qc_never_publishes_partial_video(self):
        self.check_publish(fail=True)

    def test_success_publishes_video_and_matching_proof(self):
        self.check_publish(fail=False)

    def check_publish(self, fail):
        qc = types.ModuleType('tts_and_qc')
        qc.qc_verify_mp4 = lambda *a, **kw: {'passed': True}
        with patch.dict(sys.modules, {'tts_and_qc': qc, 'generation_contract': contract}):
            router = module('router', ROOT / 'vm2-video-editor/scripts/render_router.py')
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/'script.md').write_text('fixture')
            (root/'storyboard.json').write_text('[]')
            (root/'scene_full.html').write_text('fixture')
            contract.seal(root, 'test-only')
            out = root/'output/final.mp4'
            out.parent.mkdir()
            out.write_bytes(b'previous verified video')
            def run(command, **kwargs):
                if command[0] == 'ffmpeg':
                    Path(command[-1]).write_bytes(b'new fixture media')
            def verify(*args, **kwargs):
                if fail:
                    raise ValueError('Fixture QC failure')
                return {'passed':True}
            argv = ['router','--mode','web3d','--input',str(root),'--out',str(out)]
            with patch.object(sys,'argv',argv), patch.object(router,'run_bounded',run), patch.object(router,'qc_verify_mp4',verify):
                if fail:
                    with self.assertRaises(ValueError):
                        router.main()
                    self.assertEqual(out.read_bytes(), b'previous verified video')
                    self.assertFalse(out.with_suffix('.render.json').exists())
                else:
                    router.main()
                    proof = json.loads(out.with_suffix('.render.json').read_text())
                    self.assertEqual(proof['sha256'], contract.digest(out))


@unittest.skipIf(os.name == 'nt', 'POSIX process group lifecycle')
class SupervisorTests(unittest.TestCase):
    def run_worker(self, code, seconds=5):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        command = [sys.executable, str(ROOT / 'oracle/team/job_supervisor.py'), str(root), str(seconds),
                   sys.executable, '-c', code, str(root)]
        result = subprocess.run(command, capture_output=True, text=True, timeout=15)
        status = json.loads((root / 'status.json').read_text())
        return root, result, status

    def test_timeout_stops_child_and_rejects_success(self):
        root, result, status = self.run_worker('''
import subprocess,sys,time,json
from pathlib import Path
p=Path(sys.argv[1])
child=subprocess.Popen([sys.executable,'-c','import time;time.sleep(60)'],start_new_session=True)
(p/'child.pid').write_text(str(child.pid))
(p/'status.json').write_text(json.dumps({'state':'done','verified':True,'deliverables':[]}))
time.sleep(60)
''', seconds=1)
        self.assertEqual(status['business_status'], 'failed_timeout')
        self.assertNotEqual(result.returncode, 0)
        child = int((root / 'child.pid').read_text())
        stat = Path(f'/proc/{child}/stat')
        self.assertTrue(not stat.exists() or stat.read_text().split()[2] == 'Z')

    def test_missing_status_is_failure(self):
        _, _, status = self.run_worker('pass')
        self.assertEqual(status['business_status'], 'failed_no_status')

    def test_false_success_with_missing_output_rejected(self):
        _, _, status = self.run_worker('''
import json,sys
from pathlib import Path
p=Path(sys.argv[1]); (p/'status.json').write_text(json.dumps({'state':'done','verified':True,'deliverables':[str(p/'output/missing.mp4')]}))
''')
        self.assertEqual(status['business_status'], 'failed_verification')

    def test_valid_non_video_deliverable_accepted(self):
        _, result, status = self.run_worker('''
import json,sys
from pathlib import Path
p=Path(sys.argv[1]); (p/'output').mkdir(); out=p/'output/report.txt'; out.write_text('verified fixture')
(p/'status.json').write_text(json.dumps({'state':'done','verified':True,'deliverables':[str(out)]}))
''')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(status['state'], 'done')

    def test_vm3_output_status_and_publication_urls_accepted(self):
        with patch.dict(os.environ, {'VM': 'vm3'}):
            _, result, status = self.run_worker('''
import json,sys
from pathlib import Path
p=Path(sys.argv[1]); (p/'output').mkdir(); (p/'output/upload_receipt.json').write_text('{"uploaded":true}')
(p/'output/status.json').write_text(json.dumps({'state':'done','business_status':'published','verified':True,
    'deliverables':['https://youtu.be/SFFWQ7dmZbk','https://drive.google.com/file/d/18FJW0TRJKNdqhpnmkBg-T8sGUXezy8ij/view',
                    'https://docs.google.com/spreadsheets/d/1pYP3fGv0-7L4WE1off19nHDq5tWQ5Z4NvhI-upA997I/edit']}))
''')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(status['business_status'], 'published')

    def test_vm3_fake_publication_url_rejected(self):
        with patch.dict(os.environ, {'VM': 'vm3'}):
            _, _, status = self.run_worker('''
import json,sys
from pathlib import Path
p=Path(sys.argv[1]); (p/'output').mkdir(); (p/'output/upload_receipt.json').write_text('{"uploaded":true}')
(p/'output/status.json').write_text(json.dumps({'state':'done','business_status':'published','verified':True,
    'deliverables':['https://youtu.be.evil.example/watch/1234567890','https://drive.google.com/file/d/18FJW0TRJKNdqhpnmkBg-T8sGUXezy8ij/view',
                    'https://docs.google.com/spreadsheets/d/1pYP3fGv0-7L4WE1off19nHDq5tWQ5Z4NvhI-upA997I/edit']}))
''')
        self.assertEqual(status['business_status'], 'failed_verification')


if __name__ == '__main__':
    unittest.main()

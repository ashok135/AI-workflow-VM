import json
import os
from pathlib import Path
import sys
import tempfile
import time
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'oracle/team'))
from media_retention import scan, receipts, digest, DAY
from deliver_telegram_video import confirm


class Retention(unittest.TestCase):
    def test_protection_and_expiry(self):
        with tempfile.TemporaryDirectory() as d:
            team = Path(d)
            root = team/'jobs'
            job = root/'example'
            job.mkdir(parents=True)
            status = job/'status.json'
            status.write_text(json.dumps(dict(state='done', verified=True)))
            movie = job/'clip.mp4'
            movie.write_bytes(b'original')
            other = job/'other.mp4'
            other.write_bytes(b'new')
            link = job/'frames'
            link.symlink_to(team, target_is_directory=True)
            old = time.time()-DAY-30
            for p in (status,movie,other):
                os.utime(p,(old,old))
            def run(active=(), apply=True):
                scan(root, dict(active=active, apply=apply, proof=receipts(team)))
            run()
            self.assertTrue(movie.exists())
            response = dict(ok=True,result=dict(message_id=12,chat=dict(id=933397101)))
            with self.assertRaises(KeyError):
                confirm(response,job.name,digest(movie))
            response['result']['video'] = dict(file_id='fake')
            proof = confirm(response,job.name,digest(movie))
            receipt = team/'telegram_receipts/clip.json'
            receipt.parent.mkdir()
            receipt.write_text(json.dumps(proof))
            run()
            self.assertTrue(movie.exists())
            proof['sent_at'] = old
            receipt.write_text(json.dumps(proof))
            run(active=['example'])
            run(apply=False)
            self.assertTrue(movie.exists())
            run()
            self.assertFalse(movie.exists())
            self.assertTrue(other.exists())
            self.assertTrue(link.is_symlink())
            status.write_text(json.dumps(dict(state='failed',verified=False)))
            (job/'run.pid').write_text(str(os.getpid()))
            run()
            self.assertTrue(other.exists())
            (job/'run.pid').unlink()
            run()
            self.assertFalse(other.exists())


if __name__ == '__main__':
    unittest.main()

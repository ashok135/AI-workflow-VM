import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

path = Path(__file__).resolve().parents[1] / 'oracle/team/progress_notifier.py'
spec = importlib.util.spec_from_file_location('progress_notifier', path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class Response:
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return b'{"ok":true,"result":{"message_id":77}}'


class ProgressTests(unittest.TestCase):
    def test_first_update_then_minute_throttle(self):
        with tempfile.TemporaryDirectory() as temp:
            with patch.dict(module.os.environ, {'TELEGRAM_BOT_TOKEN': 'test-token', 'TELEGRAM_ALLOWED_USERS': '123'}), \
                    patch.object(module, 'urlopen', return_value=Response()) as post, \
                    patch.object(module.time, 'time', return_value=1000):
                self.assertTrue(module.notify('vm2', 'test-job', 'AGY code generation', 30, Path(temp)))
                self.assertFalse(module.notify('vm2', 'test-job', 'rendering frames', 50, Path(temp)))
                self.assertEqual(post.call_count, 1)
                self.assertEqual(json.loads((Path(temp) / 'vm2_test-job.json').read_text())['stage'], 'AGY code generation')
            with patch.dict(module.os.environ, {'TELEGRAM_BOT_TOKEN': 'test-token', 'TELEGRAM_ALLOWED_USERS': '123'}), \
                    patch.object(module, 'urlopen', return_value=Response()) as post, \
                    patch.object(module.time, 'time', return_value=1060):
                self.assertTrue(module.notify('vm2', 'test-job', 'rendering frames', 90, Path(temp)))
                self.assertEqual(post.call_count, 1)
                request = post.call_args.args[0]
                self.assertTrue(request.full_url.endswith('/editMessageText'))
                self.assertIn(b'message_id=77', request.data)
                self.assertTrue(module.notify('vm2', 'test-job', 'done', 91, Path(temp), final='Verified'))
                self.assertTrue(post.call_args.args[0].full_url.endswith('/editMessageText'))

    def test_missing_credentials_never_sends(self):
        with tempfile.TemporaryDirectory() as temp:
            with patch.dict(module.os.environ, {'TELEGRAM_BOT_TOKEN': '', 'TELEGRAM_ALLOWED_USERS': ''}), \
                    patch.object(module, 'urlopen') as post:
                self.assertFalse(module.notify('vm2', 'test-job', 'starting', 10, Path(temp)))
                post.assert_not_called()


if __name__ == '__main__':
    unittest.main()

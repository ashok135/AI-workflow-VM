"""Send an explicitly requested Telegram-only render, recording confirmed delivery."""
import json
import os
from pathlib import Path
import re
import sys
import time
from media_retention import digest


def confirm(result, job, sha):
    msg = result['result']
    video = msg['video']
    if not (result['ok'] is True and str(msg['chat']['id']) == '933397101'
            and msg['message_id'] > 0 and video['file_id']):
        raise ValueError('No verified owner video delivery')
    return dict(verified=True, telegram_only=True, source_job=job, source_sha256=sha,
                message_id=msg['message_id'], chat_id=msg['chat']['id'],
                sent_at=time.time(), file_id=video['file_id'])


def main(job, path):
    import requests
    file = Path(path)
    if (not re.fullmatch('[A-Za-z0-9][A-Za-z0-9_.-]*', job) or file.is_symlink()
            or file.resolve().parent != Path.home()/'videos' or not file.stem.startswith(job)
            or file.suffix != '.mp4' or not file.is_file()):
        raise ValueError('Expected ~/videos/JOB_ID*.mp4')
    sha = digest(file)
    folder = Path(__file__).resolve().parent/'telegram_receipts'
    folder.mkdir(mode=0o700, exist_ok=True)
    receipt = folder/(job+'-'+sha+'.json')
    if receipt.exists():
        print('Delivery already recorded')
        return
    token = os.environ['TELEGRAM_BOT_TOKEN']
    pending = receipt.with_suffix('.pending')
    pending.touch(exist_ok=False)
    try:
        with file.open('rb') as f:
            response = requests.post('https://api.telegram.org/bot'+token+'/sendVideo',
                data={'chat_id':'933397101','supports_streaming':'true'},
                files={'video':(file.name,f,'video/mp4')}, timeout=(10,150))
        proof = confirm(response.json(), job, sha)
        if digest(file) != sha:
            raise ValueError('Video changed')
    except Exception:
        raise SystemExit('Delivery uncertain: check Telegram before retrying') from None
    pending.write_text(json.dumps(proof))
    pending.replace(receipt)
    print('Confirmed Telegram video message', proof['message_id'])


if __name__ == '__main__':
    main(*sys.argv[1:])

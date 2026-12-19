#!/usr/bin/env python3
"""Rate-limited Telegram heartbeat for a running, directly observed worker."""
import json
import os
from pathlib import Path
import sys
import time
from typing import Optional
from urllib.parse import urlencode
from urllib.request import Request, urlopen


def notify(vm: str, job_id: str, stage: str, elapsed: int, state_dir: Optional[Path] = None) -> bool:
    if vm not in {'vm1', 'vm2', 'vm3', 'vm4'} or not job_id or not all(
        c.isalnum() or c in '._-' for c in job_id
    ):
        raise ValueError('Invalid job identity')
    token = os.environ.get('TELEGRAM_BOT_TOKEN', '')
    chat_id = os.environ.get('TELEGRAM_ALLOWED_USERS', '').split(',')[0]
    if not token or not chat_id:
        return False
    state_dir = state_dir or Path('/home/opc/team/progress_state')
    state_dir.mkdir(exist_ok=True)
    state_file = state_dir / f'{vm}_{job_id}.json'
    try:
        previous = json.loads(state_file.read_text())
    except (OSError, ValueError):
        previous = {}
    now = int(time.time())
    if now - int(previous.get('sent_at', 0)) < 60:
        return False
    suffix = 'Worker state not yet confirmed.' if stage.startswith('VM unreachable') else 'Worker is still running.'
    message = f'⏳ [{vm} → {job_id}] {stage}; {elapsed // 60}m {elapsed % 60}s elapsed. {suffix}'
    body = urlencode({'chat_id': chat_id, 'text': message}).encode()
    request = Request(f'https://api.telegram.org/bot{token}/sendMessage', data=body)
    try:
        with urlopen(request, timeout=12) as response:
            result = json.load(response)
    except Exception as exc:
        print(f'Progress notification failed: {type(exc).__name__}', file=sys.stderr)
        return False
    if result.get('ok') is not True:
        return False
    temp = state_file.with_suffix('.tmp')
    temp.write_text(json.dumps({'sent_at': now, 'stage': stage}))
    temp.replace(state_file)
    return True


if __name__ == '__main__':
    notify(sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]))

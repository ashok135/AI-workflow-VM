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


def notify(vm: str, job_id: str, stage: str, elapsed: int, state_dir: Optional[Path] = None, final: str = '') -> bool:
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
    if not final and now - int(previous.get('sent_at', 0)) < 60:
        return False
    steps = ['starting worker', 'AGY code generation', 'preparing audio and render',
             'rendering frames', 'encoding video', 'finalizing thumbnail and QC']
    current = stage.replace('overdue, ', '')
    success = final and stage in ('done', 'completed')
    index = 7 if success else (steps.index(current) + 1 if current in steps and vm == 'vm2' else 0)
    bar = '▰' * index + '▱' * (7 - index)
    label = f'{bar}  Stage {index}/7' if index else '▰▱▱  In progress'
    if final:
        label = '✅ ' + bar if success else '⚠️ ' + stage.replace('_', ' ')
    elif stage.startswith('VM unreachable'):
        label = '⚠️ Checking connection'
    message = (f'{vm.upper()} · {job_id.replace("_", " ")}\n{label} · {elapsed//60}m {elapsed%60:02d}s'
               f'\n{final or stage}')
    mid = previous.get('message_id') if previous.get('chat_id') == chat_id else None
    for attempt in range(2):
        payload = {'chat_id': chat_id, 'text': message}
        if mid:
            payload['message_id'] = mid
        method = 'editMessageText' if mid else 'sendMessage'
        request = Request(f'https://api.telegram.org/bot{token}/{method}', data=urlencode(payload).encode())
        try:
            with urlopen(request, timeout=12) as response:
                result = json.load(response)
            if not result.get('ok'):
                return False
            mid = result['result']['message_id']
            break
        except Exception as exc:
            if mid and getattr(exc, 'code', None) == 400:
                reason = exc.read().decode(errors='ignore').lower()
                if 'message is not modified' in reason:
                    return True
                if 'message to edit not found' in reason or "message can't be edited" in reason:
                    mid = None
                    continue
            print(f'Progress notification failed: {type(exc).__name__}', file=sys.stderr)
            return False
    temp = state_file.with_suffix('.tmp')
    temp.write_text(json.dumps(dict(sent_at=now, stage=stage, chat_id=chat_id, message_id=mid)))
    temp.replace(state_file)
    return True


if __name__ == '__main__':
    final = sys.argv[5] if len(sys.argv) > 5 else ''
    ok = notify(sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), final=final)
    sys.exit(1 if final and not ok else 0)

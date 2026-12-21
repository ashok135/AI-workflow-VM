"""Daily, dry-run by default. The same file runs on workers via SSH stdin."""
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
import time

DAY = 86400
FAILED = {'failed', 'failed_no_status', 'blocked_agy_auth', 'blocked_agy_quota',
          'blocked_agy_unavailable', 'stale_timeout'}
MEDIA = {'.mp4', '.mov', '.mkv', '.webm', '.wav', '.mp3', '.m4a', '.png', '.jpg', '.jpeg', '.webp'}


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for part in iter(lambda: f.read(1048576), b''):
            h.update(part)
    return h.hexdigest()


def stopped(job):
    for name in ('run.pid', 'worker.pid'):
        p = job / name
        if p.is_symlink():
            return False
        if p.exists():
            pid = int(p.read_text())
            if pid <= 0:
                return False
            try:
                os.kill(pid, 0)
                return False
            except ProcessLookupError:
                pass
    return True


def scan(root, config):
    now = time.time()
    total = count = 0
    if root.is_symlink() or not root.is_dir():
        raise ValueError('Invalid jobs directory')
    for job in root.iterdir():
        if (job.is_symlink() or not job.is_dir() or job.name in config['active']
                or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*', job.name)):
            continue
        try:
            status = job / 'status.json'
            if status.is_symlink() or not status.is_file() or not stopped(job):
                continue
            raw = status.read_bytes()
            data = json.loads(raw)
            if not isinstance(data, dict) or data.get('job_id', job.name) != job.name:
                continue
            failed = data.get('state') in FAILED and data.get('verified') is False
            done = data.get('state') in ('done','completed') and data.get('verified') is True
            if not (failed or done):
                continue
            for base, dirs, files in os.walk(job, followlinks=False):
                dirs[:] = [d for d in dirs if d not in ('node_modules','.venv','.git','models','weights')
                           and not (Path(base)/d).is_symlink()]
                for name in files:
                    p = Path(base)/name
                    if p.is_symlink() or not p.is_file() or p.suffix.lower() not in MEDIA:
                        continue
                    st = p.stat()
                    why = None
                    if failed:
                        why = 'terminal-failure'
                    elif now - max(st.st_mtime, status.stat().st_mtime) >= DAY:
                        if (any(d in ('frames','tts_beats','qc_frames','qc_preview') or d.startswith('frames-')
                                for d in p.relative_to(job).parts[:-1]) or name.endswith('.partial.mp4')):
                            if str(p) not in data.get('deliverables', []):
                                why = 'expired-temp'
                        elif p.suffix.lower() == '.mp4':
                            why = config['proof'].get(job.name, {}).get(digest(p))
                    if not why:
                        continue
                    current = p.lstat()
                    if (status.read_bytes() != raw or not stopped(job) or
                            (st.st_ino, st.st_ctime_ns) != (current.st_ino, current.st_ctime_ns)):
                        continue
                    if config['apply']:
                        p.unlink()
                    if count < 10:
                        print(why, p)
                    total += st.st_size
                    count += 1
        except (OSError, ValueError, TypeError, OverflowError) as exc:
            print('Skipped', job.name, type(exc).__name__)
    print('Removed' if config['apply'] else 'Would remove', count, 'files;', total, 'bytes')


def receipts(team):
    result = {}
    for folder in ('telegram_receipts', 'publication_receipts'):
        for p in (team/folder).glob('*.json'):
            try:
                r = json.loads(p.read_text())
                r = r.get('publication') or r
                job, sha = r['source_job'], r['source_sha256']
                if not re.fullmatch('[a-f0-9]{64}', sha) or r.get('verified') is not True:
                    continue
                if folder == 'telegram_receipts':
                    if not (r.get('telegram_only') is True and r['message_id'] > 0
                            and str(r['chat_id']) == '933397101' and r['file_id']
                            and 0 < r['sent_at'] <= time.time()-DAY):
                        continue
                    reason = 'telegram-delivered'
                else:
                    if not (r['youtube_url'].startswith(('https://youtu.be/', 'https://www.youtube.com/'))
                            and r['drive_url'].startswith('https://drive.google.com/')):
                        continue
                    reason = 'published'
                result.setdefault(job, {})[sha] = reason
            except (KeyError, ValueError, AttributeError, TypeError):
                continue
    return result


def main():
    if sys.argv[1:2] == ['worker']:
        scan(Path('/data/workspace/jobs'), json.loads(sys.argv[2]))
        return
    team = Path(__file__).resolve().parent
    apply = sys.argv[1:] == ['--apply']
    proofs = receipts(team)
    db = sqlite3.connect('file:' + str(team/'jobs.db') + '?mode=ro', uri=True)
    active = {row[0] for row in db.execute('SELECT job_id FROM jobs WHERE state NOT IN ("done","completed","failed","failed_no_status","stale_timeout","blocked_agy_quota","blocked_agy_auth","blocked_agy_unavailable")')}
    active.update(p.name[4:] for p in (team/'active_jobs').iterdir())
    if active:
        print('Protected:', sorted(active))
    errors = []
    import shlex
    for vm in ('vm2','vm3'):
        proof = proofs if vm == 'vm2' else {'pub-'+j: {s:v for s,v in items.items() if v=='published'}
                                             for j,items in proofs.items()}
        config = json.dumps(dict(apply=apply, active=sorted(active), proof=proof))
        print(vm, flush=True)
        try:
            subprocess.run(['ssh','-oBatchMode=yes','-oConnectTimeout=10',vm,
                            'python3 - worker '+shlex.quote(config)],
                           input=Path(__file__).read_bytes(), check=True, timeout=120)
        except (subprocess.SubprocessError, OSError):
            errors.append(vm)
    for job, entries in proofs.items():
        if job in active:
            continue
        for p in (Path.home()/'videos').glob('*.mp4'):
            if (not p.is_symlink() and p.is_file() and p.stem.startswith(job)
                    and time.time()-p.stat().st_mtime >= DAY and digest(p) in entries):
                print('Removing' if apply else 'Would remove', p)
                if apply:
                    p.unlink()
    if errors:
        raise SystemExit('Unavailable: '+','.join(errors))


if __name__ == '__main__':
    main()

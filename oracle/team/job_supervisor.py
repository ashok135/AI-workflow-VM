#!/usr/bin/env python3
"""Bound worker lifetime and reap its process group before publishing final status."""
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import hashlib
from urllib.parse import urlparse


def stop_group(pid):
    # AGY, GNU timeout, or terminal tools can create separate sessions. Include
    # descendants of this supervisor, including adopted orphans (Linux subreaper).
    descendants = set()
    parents = {os.getpid()}
    entries = {}
    for entry in Path('/proc').glob('[0-9]*/status'):
        try:
            fields = dict(line.split(':', 1) for line in entry.read_text().splitlines() if ':' in line)
            entries[int(entry.parent.name)] = int(fields['PPid'].strip())
        except (OSError, ValueError, KeyError):
            continue
    while parents:
        found = {child for child, parent in entries.items() if parent in parents} - descendants
        descendants.update(found)
        parents = found
    for child in descendants:
        try:
            os.kill(child, signal.SIGTERM)
        except ProcessLookupError:
            pass
    try:
        os.killpg(pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    import time
    time.sleep(2)
    try:
        os.killpg(pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    for child in descendants:
        try:
            os.kill(child, signal.SIGKILL)
        except ProcessLookupError:
            pass


def supervise(root, seconds, command):
    root = Path(root).resolve()
    import ctypes
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(36, 1, 0, 0, 0) != 0:  # PR_SET_CHILD_SUBREAPER
        raise OSError(ctypes.get_errno(), 'Unable to enable orphan reaping')
    proc = subprocess.Popen(command, start_new_session=True)
    def cancelled(signum, frame):
        raise subprocess.TimeoutExpired(command, seconds)
    signal.signal(signal.SIGTERM, cancelled)
    signal.signal(signal.SIGINT, cancelled)
    # The shell wrapper may be cancelled by its PID. Do not leave this worker behind.
    parent = os.getppid()
    libc.prctl(1, signal.SIGTERM, 0, 0, 0)  # PR_SET_PDEATHSIG
    (root / 'worker.pid').write_text(str(proc.pid))
    timed_out = False
    try:
        if os.getppid() != parent or parent == 1:
            raise subprocess.TimeoutExpired(command, seconds)
        rc = proc.wait(timeout=seconds)
    except subprocess.TimeoutExpired:
        timed_out = True
        rc = -signal.SIGTERM
    finally:
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        signal.signal(signal.SIGINT, signal.SIG_IGN)
        stop_group(proc.pid)
        proc.wait()
        while True:
            try:
                adopted, _ = os.waitpid(-1, os.WNOHANG)
                if adopted == 0:
                    break
            except ChildProcessError:
                break
    status = root / 'status.json'
    worker_status = status if status.is_file() else root / 'output/status.json'
    try:
        result = json.loads(worker_status.read_text())
    except (OSError, ValueError):
        result = {}
    reason = None
    if timed_out:
        reason = 'failed_timeout'
    elif rc != 0:
        reason = 'failed_worker_exit'
    elif not result:
        reason = 'failed_no_status'
    elif result.get('state') in ('done', 'completed'):
        paths = result.get('deliverables', [])
        try:
            if result.get('verified') is not True or not paths:
                raise ValueError('Missing verified deliverables')
            url_hosts = set()
            for item in paths:
                if not isinstance(item, str):
                    raise ValueError('Deliverable must be a path or URL string')
                if item.startswith('https://') and os.environ.get('VM') == 'vm3' and result.get('business_status') == 'published':
                    parsed = urlparse(item)
                    host = parsed.hostname or ''
                    if parsed.username or parsed.password or parsed.port or host not in {
                        'youtu.be', 'youtube.com', 'www.youtube.com',
                        'drive.google.com', 'docs.google.com',
                    } or len(parsed.path.strip('/')) < 8:
                        raise ValueError('Invalid publication URL')
                    url_hosts.add(host)
                    continue
                p = Path(item).resolve()
                if not p.is_relative_to(root / 'output') or not p.is_file() or p.stat().st_size == 0:
                    raise ValueError('Invalid output: ' + str(p))
                if p.suffix == '.mp4':
                    if os.environ.get('VM') == 'vm2':
                        proof = json.loads(p.with_suffix('.render.json').read_text())
                        if proof.get('author') != 'agy' or proof.get('sha256') != hashlib.sha256(p.read_bytes()).hexdigest():
                            raise ValueError('Missing or stale AGY render proof')
                    subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', str(p)],
                                   check=True, timeout=30, stdout=subprocess.DEVNULL)
            if url_hosts:
                if not (url_hosts & {'youtu.be', 'youtube.com', 'www.youtube.com'}):
                    raise ValueError('Published job has no YouTube URL')
                if 'drive.google.com' not in url_hosts or 'docs.google.com' not in url_hosts:
                    raise ValueError('Published job has no Drive/Sheet URL')
                output = root / 'output'
                if not output.is_dir() or not any(p.is_file() and p.stat().st_size > 0 and p.name != 'status.json' for p in output.iterdir()):
                    raise ValueError('Published job has no local output evidence')
        except (ValueError, OSError, subprocess.SubprocessError):
            reason = 'failed_verification'
    elif result.get('state') not in ('failed', 'blocked_agy_quota', 'blocked_agy_auth', 'blocked_agy_unavailable'):
        reason = 'failed_invalid_status'
    if reason:
        if worker_status.exists():
            (root / 'worker_status.json').write_bytes(worker_status.read_bytes())
        result = dict(job_id=root.name, state='failed', business_status=reason,
                      verified=False, deliverables=[], notes=f'{reason}; worker rc={rc}; process group stopped')
    tmp = root / 'status.supervisor.tmp'
    tmp.write_text(json.dumps(result, indent=2))
    tmp.replace(status)
    return 1 if reason else 0


if __name__ == '__main__':
    sys.exit(supervise(sys.argv[1], int(sys.argv[2]), sys.argv[3:]))

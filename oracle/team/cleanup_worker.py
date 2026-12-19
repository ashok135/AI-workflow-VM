"""Delete job-scoped media only after a stopped terminal failure or proven publication."""
import json
import os
from pathlib import Path
import shutil
import sys
from urllib.parse import urlparse

MEDIA_SUFFIXES = {'.mp4', '.mov', '.mkv', '.webm', '.wav', '.mp3', '.m4a', '.png', '.jpg', '.jpeg', '.webp'}


def _stopped(job):
    for name in ('run.pid', 'worker.pid'):
        try:
            pid = int((job / name).read_text())
            os.kill(pid, 0)
        except (FileNotFoundError, ProcessLookupError):
            continue
        raise ValueError('Recorded process still exists; refusing cleanup')


def _publication(proof):
    if not isinstance(proof, dict) or not proof.get('verified'):
        raise ValueError('Verified publication proof required')
    for key, hosts in (('youtube_url', {'youtu.be', 'youtube.com', 'www.youtube.com'}),
                       ('drive_url', {'drive.google.com'})):
        url = urlparse(proof.get(key, ''))
        if url.scheme != 'https' or url.hostname not in hosts or url.username or url.password or url.port or len(url.path.strip('/')) < 8:
            raise ValueError('Invalid publication URL')


def cleanup(job, mode, jobs_root='/data/workspace/jobs', proof=None, work_root=None):
    root = Path(jobs_root).resolve()
    original = Path(job)
    if original.is_symlink():
        raise ValueError('Symlink job is unsafe')
    job = original.resolve()
    if job.parent != root or job == root or not job.is_dir():
        raise ValueError('Job must be a direct child of jobs root')
    status_file = job / 'status.json'
    status = json.loads(status_file.read_text()) if status_file.is_file() else None
    _stopped(job)
    if mode == '--prune-temp':
        if not status or status.get('state') not in ('done', 'completed') or status.get('verified') is not True:
            raise ValueError('Cleanup requires verified completion')
        deliverables = [Path(p).resolve() for p in status.get('deliverables', []) if not str(p).startswith('https://')]
        if not deliverables or any(not p.is_file() or not p.stat().st_size for p in deliverables):
            raise ValueError('Deliverables must exist before pruning')
    elif mode == '--failed-media':
        if not status or status.get('state') not in ('failed', 'failed_no_status', 'stale_timeout', 'blocked_agy_quota', 'blocked_agy_auth', 'blocked_agy_unavailable') or status.get('verified') is True:
            raise ValueError('Only terminal unverified failures may be pruned')
    elif mode == '--after-upload':
        _publication(proof)
        if status and (status.get('state') not in ('done', 'completed') or status.get('verified') is not True):
            raise ValueError('Cannot prune a failed or unfinished source as published')
    else:
        raise ValueError('Unknown cleanup mode')

    roots = [job]
    if work_root is None and str(jobs_root) == '/data/workspace/jobs':
        work_root = '/data/workspace/video-editor/work'
    if work_root:
        work_base = Path(work_root).resolve()
        for name in (job.name, job.name + '-gen'):
            work = work_base / name
            if work.is_symlink():
                raise ValueError('Symlink work directory is unsafe')
            if work.is_dir():
                if work.resolve().parent != work_base:
                    raise ValueError('Work directory escaped root')
                roots.append(work)
    removed = []
    for scan_root in roots:
        for current, dirs, files in os.walk(scan_root, topdown=True, followlinks=False):
            parent = Path(current)
            for name in list(dirs):
                path = parent / name
                if path.is_symlink():
                    dirs.remove(name)  # Never follow or remove shared dependency links.
                    continue
                if name in ('frames', 'tts_beats') or name.startswith('frames-'):
                    if mode == '--prune-temp' and any(d == path or d.is_relative_to(path) for d in deliverables):
                        raise ValueError('Intermediate overlaps deliverable')
                    dirs.remove(name)
                    removed.append(path)
            if mode != '--prune-temp':
                for name in files:
                    path = parent / name
                    if path.suffix.lower() in MEDIA_SUFFIXES:
                        if path.is_symlink():
                            raise ValueError('Symlink media in job')
                        removed.append(path)
    for path in sorted(removed, key=lambda p: len(p.parts), reverse=True):
        if path.is_dir():
            shutil.rmtree(path)
        else:
            path.unlink(missing_ok=True)
    if mode != '--prune-temp':
        (job / 'cleanup.json').write_text(json.dumps({'mode': mode, 'removed': [str(p.relative_to(job)) if p.is_relative_to(job) else str(p) for p in removed],
                                                       'publication': proof if mode == '--after-upload' else None}, indent=2))
    return removed


if __name__ == '__main__':
    cleanup(sys.argv[1], sys.argv[2], proof=json.loads(sys.argv[3]) if len(sys.argv) > 3 else None)

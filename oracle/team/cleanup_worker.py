"""Prune only stopped, verified jobs; preserve deliverables and audit history."""
import json
import os
from pathlib import Path
import shutil
import sys


def cleanup(job, mode, jobs_root='/data/workspace/jobs'):
    root = Path(jobs_root).resolve()
    job = Path(job).resolve()
    if job.parent != root or job == root:
        raise ValueError('Job must be a direct child of jobs root')
    status = json.loads((job / 'status.json').read_text())
    if status.get('state') not in ('done', 'completed') or status.get('verified') is not True:
        raise ValueError('Cleanup requires verified completion')
    for name in ('run.pid', 'worker.pid'):
        try:
            pid = int((job / name).read_text())
            os.kill(pid, 0)
        except (FileNotFoundError, ProcessLookupError):
            continue
        raise ValueError('Recorded process still exists; refusing cleanup')
    if mode != '--prune-temp':
        raise ValueError('Full deletion disabled: archive/delivery retention must be explicit')
    deliverables = [Path(p).resolve() for p in status.get('deliverables', [])]
    if not deliverables or any(not p.is_file() or not p.stat().st_size for p in deliverables):
        raise ValueError('Deliverables must exist before pruning')
    candidates = []
    for p in job.rglob('*'):
        if p.is_dir() and (p.name in ('frames', 'tts_beats') or p.name.startswith('frames-')):
            resolved = p.resolve()
            if p.is_symlink() or not resolved.is_relative_to(job):
                raise ValueError('Unsafe intermediate path')
            if any(d == resolved or d.is_relative_to(resolved) for d in deliverables):
                raise ValueError('Intermediate overlaps deliverable')
            candidates.append(p)
    for p in sorted(candidates, key=lambda p: len(p.parts), reverse=True):
        shutil.rmtree(p)


if __name__ == '__main__':
    cleanup(sys.argv[1], sys.argv[2])

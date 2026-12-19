#!/usr/bin/env python3
"""Verify VM3 publication and erase only the corresponding local video copies."""
import base64
import hashlib
import json
from pathlib import Path
import re
import shlex
import subprocess
import sys

from cleanup_worker import _publication

TEAM = Path('/home/opc/team')
VIDEOS = Path('/home/opc/videos')
JOBS = Path('/data/workspace/jobs')
SAFE_ID = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._-]*$')


def remote(vm, command):
    result = subprocess.run(['ssh', '-n', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=8', vm, command],
                            capture_output=True, text=True, timeout=35)
    if result.returncode:
        raise RuntimeError(f'{vm} command failed ({result.returncode}): {result.stderr[-1000:]}')
    return result.stdout


def remote_file(vm, path, required=True):
    data = remote(vm, 'cat ' + shlex.quote(str(path)) + (' 2>/dev/null' if not required else ''))
    return data


def remote_sha(vm, path):
    output = remote(vm, 'if test -f ' + shlex.quote(str(path)) + '; then sha256sum ' + shlex.quote(str(path)) + '; fi')
    return output.split()[0] if output.strip() else None


def parse_source(brief):
    match = re.search(r'^SOURCE_FILE:\s*(/data/workspace/jobs/[^\s]+\.mp4)\s*$', brief, re.M)
    if not match:
        raise ValueError('Publish brief has no source MP4')
    source = Path(match.group(1))
    source_id = source.stem
    if not SAFE_ID.fullmatch(source_id) or source.parent != JOBS / ('pub-' + source_id) / 'output':
        raise ValueError('Publish source does not match expected VM3 staging job')
    return source_id, source


def verify(pub_id):
    if not SAFE_ID.fullmatch(pub_id):
        raise ValueError('Invalid publication job ID')
    pub_dir = JOBS / pub_id
    status = json.loads(remote_file('vm3', pub_dir / 'status.json'))
    if status.get('job_id') != pub_id or status.get('state') not in ('done', 'completed') or status.get('business_status') != 'published' or status.get('verified') is not True:
        raise ValueError('VM3 publication not verified')
    source_id, source = parse_source(remote_file('vm3', pub_dir / 'brief.md'))
    if pub_id != 'pub-' + source_id and not re.fullmatch(r'pub-' + re.escape(source_id) + r'-\d+', pub_id):
        raise ValueError('Publication job ID does not match source')
    links = status.get('deliverables', [])
    youtube = next((x for x in links if isinstance(x, str) and ('youtu.be/' in x or 'youtube.com/' in x)), '')
    drive = next((x for x in links if isinstance(x, str) and 'drive.google.com/' in x), '')
    proof = {'verified': True, 'publication_job': pub_id, 'source_job': source_id,
             'youtube_url': youtube, 'drive_url': drive}
    _publication(proof)
    receipt_path = pub_dir / 'output' / 'upload_receipt.json'
    receipt_raw = remote('vm3', 'if test -f ' + shlex.quote(str(receipt_path)) + '; then cat ' + shlex.quote(str(receipt_path)) + '; fi')
    if receipt_raw:
        receipt = json.loads(receipt_raw)
        if receipt.get('youtube_url') != youtube or receipt.get('drive_file_url') != drive:
            raise ValueError('Publication receipt and final status disagree')
    vm2_status = json.loads(remote_file('vm2', JOBS / source_id / 'status.json'))
    if vm2_status.get('state') not in ('done', 'completed') or vm2_status.get('verified') is not True:
        raise ValueError('VM2 source not verified')
    video = JOBS / source_id / 'output' / (source_id + '.mp4')
    if str(video) not in vm2_status.get('deliverables', []):
        raise ValueError('VM2 source deliverable does not match')
    source_hash = remote_sha('vm2', video)
    if source_hash is None:
        # Idempotent reruns after VM2 cleanup rely on retained local receipt.
        prior = TEAM / 'publication_receipts' / (pub_id + '.json')
        if not prior.is_file():
            raise ValueError('VM2 video missing before first cleanup')
        previous = json.loads(prior.read_text())
        if previous.get('source_job') != source_id or previous.get('youtube_url') != youtube or previous.get('drive_url') != drive:
            raise ValueError('Publication changed since source cleanup')
        source_hash = previous['source_sha256']
    staging_hash = remote_sha('vm3', source)
    if staging_hash and staging_hash != source_hash:
        raise ValueError('VM3 staging video differs from VM2')
    oracle_video = VIDEOS / (source_id + '.mp4')
    if oracle_video.is_file() and hashlib.sha256(oracle_video.read_bytes()).hexdigest() != source_hash:
        raise ValueError('Oracle video copy differs from published source; keeping it')
    proof['source_sha256'] = source_hash
    return proof


def prune_remote(vm, job_id, proof):
    script = base64.b64encode((TEAM / 'cleanup_worker.py').read_bytes()).decode()
    job = JOBS / job_id
    command = ("echo " + shlex.quote(script) + " | base64 -d | python3 - " +
               shlex.quote(str(job)) + " --after-upload " + shlex.quote(json.dumps(proof)))
    remote(vm, command)
    subprocess.run(['python3', str(TEAM / 'jobs_ledger.py'), 'mark-cleaned', '--vm', vm,
                    '--job-id', job_id, '--mode', 'after_upload'], check=True)


def finalize(pub_id):
    proof = verify(pub_id)
    receipts = TEAM / 'publication_receipts'
    receipts.mkdir(exist_ok=True)
    receipt = receipts / (pub_id + '.json')
    temporary = receipt.with_suffix('.tmp')
    temporary.write_text(json.dumps(proof, indent=2))
    temporary.replace(receipt)
    source_id = proof['source_job']
    for vm, job_id in (('vm2', source_id), ('vm3', 'pub-' + source_id), ('vm3', pub_id)):
        prune_remote(vm, job_id, proof)
    for filename in (source_id + '.mp4', source_id + '_thumb.jpg'):
        path = VIDEOS / filename
        if path.is_file():
            path.unlink()
    print('PUBLISHED_AND_LOCAL_MEDIA_REMOVED: ' + pub_id)


if __name__ == '__main__':
    if len(sys.argv) == 3 and sys.argv[2] == '--verify-only':
        print(json.dumps(verify(sys.argv[1]), indent=2))
    elif len(sys.argv) == 2:
        finalize(sys.argv[1])
    else:
        raise SystemExit('Usage: finalize_published.py <publication_job_id> [--verify-only]')

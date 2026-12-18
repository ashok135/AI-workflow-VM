"""AGY handoff receipts; tamper detection, not a security boundary against same-UID agents."""
import hashlib
import json
from pathlib import Path


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def seal(root, model):
    root = Path(root).resolve()
    required = [root / 'script.md', root / 'storyboard.json']
    sources = [p for p in root.rglob('*') if p.is_file()
               and p.suffix in {'.html', '.js', '.mjs', '.py'}
               and not any(x in p.parts for x in ('node_modules', '.venv'))]
    if not sources or any(not p.is_file() or not p.stat().st_size for p in required):
        raise ValueError('AGY must produce script.md, storyboard.json and scene source before rendering')
    json.loads(required[1].read_text())
    files = {}
    for p in required + sources:
        if not p.resolve().is_relative_to(root):
            raise ValueError('Creative sources must stay inside generation directory')
        files[str(p.relative_to(root))] = digest(p)
    receipt = {'author': 'agy', 'model_requested': model, 'files': files}
    (root / 'agy_receipt.json').write_text(json.dumps(receipt, indent=2))


def verify(root, scene):
    root = Path(root).resolve()
    receipt = json.loads((root / 'agy_receipt.json').read_text())
    files = receipt['files']
    scene = Path(scene).resolve().relative_to(root).as_posix()
    if receipt.get('author') != 'agy' or scene not in files:
        raise ValueError('Scene has no AGY generation receipt')
    for name in ('script.md', 'storyboard.json'):
        if name not in files:
            raise ValueError('Script/storyboard missing from AGY receipt')
    for name, expected in files.items():
        p = (root / name).resolve()
        if not p.is_relative_to(root) or digest(p) != expected:
            raise ValueError('Creative source changed after AGY handoff: ' + name)
    return receipt


if __name__ == '__main__':
    import sys
    seal(sys.argv[1], sys.argv[2])

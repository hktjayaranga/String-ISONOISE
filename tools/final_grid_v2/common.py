"""Small execution-only primitives. No scientific imports."""
import hashlib
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FINAL_OUTPUT = ROOT / 'results/expanded-fixed-v9/v11/final-selection-95-v1-20261106'

class IntegrityError(RuntimeError):
    pass

class SafetyError(RuntimeError):
    pass

class PendingApproval(IntegrityError):
    pass

def require(value, message):
    if not value:
        raise IntegrityError(message)

def read(path):
    return json.loads(Path(path).read_text())

def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=True,
                                    separators=(',', ':'), allow_nan=False).encode()).hexdigest()

def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()

def utc():
    return datetime.now(timezone.utc).isoformat()

def identity(pid=None):
    pid = os.getpid() if pid is None else pid
    s = (Path('/proc') / str(pid) / 'stat').read_text().rsplit(')', 1)[1].split()
    return dict(pid=pid, start_ticks=s[19], boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip())

def check_identity(record):
    return identity(record['pid']) == record

def artifact_list(folder):
    return [dict(path=str(p.resolve()), bytes=p.stat().st_size, sha256=sha(p))
            for p in sorted(Path(folder).rglob('*')) if p.is_file()]

def check_artifacts(items, root=None):
    for item in items:
        path = Path(item['path'])
        if root is not None:
            require(path.resolve().is_relative_to(Path(root).resolve()), 'Artifact escaped unit namespace')
        require(path.is_file() and sha(path) == item['sha256'], 'Artifact changed: ' + str(path))

class Deadline:
    def __init__(self, seconds):
        self.end = time.monotonic() + seconds
    def reserve(self, seconds=0):
        if time.monotonic() + seconds >= self.end:
            raise SafetyError('Administrative deadline reserve exhausted')

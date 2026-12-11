"""Exclusive durable receipts; failed partial publications are retained."""
import fcntl
import json
import os
import tempfile
import time
import uuid
from contextlib import contextmanager
from pathlib import Path
from .common import digest, read, require, utc

def create(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix='.partial-', dir=path.parent)
    published = False
    try:
        with os.fdopen(fd, 'w') as stream:
            json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
            stream.write('\n')
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temporary, path)
        directory = os.open(path.parent, os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
        published = True
    finally:
        # Only a successfully published temporary hard-link is removed.
        # Failed partial evidence is retained, including an unsuccessful duplicate write.
        if published:
            os.unlink(temporary)

@contextmanager
def study_lock(path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('a') as stream:
        fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            yield
        finally:
            fcntl.flock(stream, fcntl.LOCK_UN)

class Store:
    def __init__(self, root, campaign_hash):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=False)
        self.campaign_hash = campaign_hash
        self.sequence = 0
        self.previous = None
        self.started = time.monotonic()
        # Operational publication reserve, never a scientific result.
        self.global_bytes = 1024 * 1024
        self.reserve = self.root / '.publication-reserve'
        with self.reserve.open('xb') as f:
            os.posix_fallocate(f.fileno(), 0, 1024 * 1024)
            os.fsync(f.fileno())
    def put(self, name, value):
        path = (self.root / name).resolve()
        require(path.is_relative_to(self.root.resolve()), 'Receipt path escaped epoch')
        create(path, value)
        if not str(name).startswith('units/'):
            self.global_bytes += path.stat().st_size
    def event(self, kind, **payload):
        number = self.sequence + 1
        row = dict(sequence=number, previous=self.previous, event_id=str(uuid.uuid4()),
                   utc=utc(), elapsed_seconds=time.monotonic()-self.started,
                   campaign_sha256=self.campaign_hash, kind=kind, payload=payload)
        # Receipt first, projection second. A projection failure cannot erase the receipt.
        self.put(f'events/{number:08d}.json', row)
        encoded = (json.dumps(row, allow_nan=False) + '\n').encode()
        fd = os.open(self.root/'journal.jsonl', os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
        try:
            written = os.write(fd, encoded)
            if written != len(encoded):
                raise OSError('Short journal write; preserve tail and stop')
            os.fsync(fd)
            self.global_bytes += written
        finally:
            os.close(fd)
        self.sequence = number
        self.previous = digest(row)
    def terminal(self, value):
        # Release only the documented operational reserve, never historical evidence.
        if self.reserve.exists():
            self.reserve.unlink()
            self.global_bytes -= 1024 * 1024
        self.put('campaign_terminal.json', value)

def audit_journal(root):
    root = Path(root)
    rows = [read(f) for f in sorted((root/'events').glob('*.json'))]
    previous = None
    for i, row in enumerate(rows, 1):
        require(row['sequence'] == i and row['previous'] == previous, 'Broken receipt chain')
        previous = digest(row)
    journal = root/'journal.jsonl'
    projected = [json.loads(line) for line in journal.read_text().splitlines()] if journal.exists() else []
    require(projected == rows, 'Journal projection missing, reordered or torn; preserve and reconcile additively')
    return dict(status='PASS', event_count=len(rows), last_digest=previous)

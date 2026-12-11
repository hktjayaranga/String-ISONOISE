"""Locked append-only campaign outcomes; a START is never automatically retried."""
from __future__ import annotations
import fcntl
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from .common import digest, require, CampaignFatal


def replay(path):
    previous = '0' * 64
    rows = []
    if not Path(path).exists():
        return rows
    for index, line in enumerate(Path(path).read_text().splitlines()):
        row = json.loads(line)
        recorded = row.pop('row_sha256')
        require(row['sequence'] == index and row['previous_sha256'] == previous and digest(row) == recorded,
                'Campaign ledger hash chain changed or was truncated')
        previous = recorded
        rows.append(dict(row, row_sha256=recorded))
    return rows


class Ledger:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        require(not self.path.is_symlink(), 'Linked campaign ledger')
        self.fd = os.open(self.path, os.O_RDWR | os.O_CREAT | os.O_APPEND | os.O_NOFOLLOW, 0o600)
        try:
            fcntl.flock(self.fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.rows = replay(self.path)
        except BaseException:
            os.close(self.fd)
            raise

    def append(self, event, **data):
        row = dict(data, event=event, sequence=len(self.rows),
                   observed_at_utc=datetime.now(timezone.utc).isoformat(),
                   previous_sha256=self.rows[-1]['row_sha256'] if self.rows else '0' * 64)
        row['row_sha256'] = digest(row)
        raw = (json.dumps(row, sort_keys=True, separators=(',', ':')) + '\n').encode()
        written = os.write(self.fd, raw)
        require(written == len(raw), 'Incomplete durable ledger write')
        os.fsync(self.fd)
        self.rows.append(row)
        return row

    def started(self):
        return {row['job_id'] for row in self.rows if row['event'] == 'START'}

    def terminals(self):
        values = [row for row in self.rows if row['event'] == 'TERMINAL']
        require(len(values) == len({row['job_id'] for row in values}), 'Duplicate terminal result')
        return {row['job_id']: row for row in values}

    def close(self):
        fcntl.flock(self.fd, fcntl.LOCK_UN)
        os.close(self.fd)


def audit_ledger(manifest,root,*,rehash=True):
    """Reject unknown/duplicate/out-of-order jobs and independently bind every terminal."""
    from .common import load,sha,inventory
    root=Path(root);rows=replay(root/'outcomes.jsonl')
    jobs={j['job_id']:j for group in manifest['plan'].values() if isinstance(group,list) for j in group if isinstance(j,dict)}
    started={};terminal={}
    for row in rows:
        if 'job_id' not in row:continue
        key=row['job_id'];require(key in jobs,'Unknown campaign job')
        if row['event']=='START':
            require(key not in started and row['job']==jobs[key],'Duplicate or modified START');started[key]=row
        elif row['event']=='TERMINAL':
            require(key in started and key not in terminal,'Missing START / duplicate terminal');terminal[key]=row
            path=root/'runs'/key
            if row['status']=='INTERRUPTED_UNVERIFIED':
                require(not row.get('metrics'),'Interrupted job contains measured metrics');continue
            require(sha(path/'terminal.json')==row['terminal_sha256'] and sha(path/'file_inventory.json')==row['inventory_sha256'], 'Terminal binding changed')
            saved=load(path/'terminal.json')
            require(saved['job']==jobs[key] and saved['status']==row['status'] and saved.get('metrics')==row.get('metrics'), 'Ledger/terminal mismatch')
            require(saved['status']=='VERIFIED' or saved.get('metrics') is None,'Incomplete result contains measured metrics')
            if rehash:require(load(path/'file_inventory.json')==inventory(path),'Raw attempt evidence changed')
    return {'started':started,'terminal':terminal,'checkpoint_sha256':sha(root/'outcomes.jsonl') if (root/'outcomes.jsonl').exists() else None}

"""One on-demand saved-receipt snapshot, no polling or process signals."""
import json
import sys
from pathlib import Path
from .common import read

def status(c):
    root = Path(c['epoch_root'])
    counts = {}
    for uid in read(c['remaining_manifest'])['unit_ids']:
        admin = root/'units'/uid
        d = admin/'disposition.json'
        state = read(d)['status'] if d.exists() else 'ATTEMPTED_UNVERIFIED' if (admin/'intent.json').exists() or (Path(c['consumed_root'])/(uid+'.json')).exists() or (Path(c['output'])/uid).exists() else 'UNATTEMPTED'
        counts[state] = counts.get(state, 0)+1
    return dict(counts=counts, terminal=read(root/'campaign_terminal.json') if (root/'campaign_terminal.json').exists() else None,
                note='Saved receipts only; no terminal is not proof of process termination. Reconcile for verified hashes.')

if __name__ == '__main__':
    print(json.dumps(status(read(sys.argv[1])), indent=2))

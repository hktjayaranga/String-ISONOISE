"""Saved-evidence-only reconciliation; never executes a scientific worker."""
import argparse
from pathlib import Path
from .common import read, sha, require, check_artifacts
from .evidence_store import audit_journal, create

def audit_epoch(c, require_terminal=True):
    root = Path(c['epoch_root'])
    if not root.exists():
        return dict(status='NOT_STARTED', counts={}, units=[])
    if c.get('execution_version'):
        claim = read(root/'claim.json')
        require(sha(claim['campaign_path'])==claim['campaign_sha256'] and read(claim['campaign_path'])==c, 'Campaign binding changed')
        check_artifacts(read(c['historical_fingerprints'])['files'])
        check_artifacts(read(c['implementation']))
    journal = audit_journal(root)
    ids = read(c['remaining_manifest'])['unit_ids']
    planned = set(ids)
    unexpected = [p.name for p in (root/'units').iterdir() if p.is_dir() and p.name not in planned] if (root/'units').exists() else []
    require(not unexpected, 'Unplanned unit evidence in epoch')
    units = []
    for uid in ids:
        folder = Path(c['output'])/uid
        admin = root/'units'/uid
        intent = admin/'intent.json'
        consumed = Path(c['consumed_root'])/(uid+'.json')
        state = 'UNATTEMPTED'
        disposition = admin/'disposition.json'
        if intent.exists() or consumed.exists() or folder.exists():
            state = 'UNRESOLVED' if folder.exists() else 'CLAIMED_NOT_DISPATCHED'
        if disposition.exists():
            d = read(disposition)
            completion = read(folder/'completion.json')
            check_artifacts(completion['artifacts'], root=folder)
            require(d['unit_id'] == uid and sha(folder/'completion.json') == d['completion_sha256']
                    and sha(admin/'audit.json') == d['audit_sha256'], 'Disposition changed')
            a = read(admin/'audit.json')
            require(completion.get('unit_id') == uid and a.get('unit_id') == uid and a.get('completion_sha256')==d['completion_sha256'], 'Completion/audit identity mismatch')
            p = read(admin/'audit_process.json')
            require(p['status'] == 'COMPLETED' and p['returncode'] == 0 and p['cleanup_confirmed'], 'Verifier process mismatch')
            expected = 'VERIFIED_SUCCESS' if a['status']=='PASS' else 'VERIFIED_ELIGIBLE_FAILURE' if a['status']=='PASS_CONTINUE' else None
            require(expected is not None and d['status'] == expected, 'Unverified disposition')
            require((completion['status']=='COMPLETED') == (expected=='VERIFIED_SUCCESS'), 'Failure relabelled as success')
            state = expected
        elif (folder/'completion.json').exists():
            completion = read(folder/'completion.json')
            check_artifacts(completion['artifacts'], root=folder)
            state = 'COMPLETED_UNVERIFIED' if completion['status']=='COMPLETED' else 'TERMINAL_'+completion['status']
        units.append(dict(unit_id=uid, status=state))
    terminal = read(root/'campaign_terminal.json') if (root/'campaign_terminal.json').exists() else None
    if require_terminal:
        require(terminal is not None, 'Missing terminal: interruption remains unresolved')
    counts = {s: sum(u['status']==s for u in units) for s in sorted({u['status'] for u in units})}
    history = read(c['history_inventory'])
    current = {u['unit_id']: u['status'] for u in units}
    joined = [dict(unit_id=u['unit_id'], status=current.get(u['unit_id'], u['status']),
                   epoch='CURRENT' if u['unit_id'] in current else 'HISTORICAL',
                   historical_status=u['status']) for u in history.get('units', [])]
    grid_counts = {k: sum(u['status']==k for u in joined) for k in sorted({u['status'] for u in joined})}
    return dict(status='PASS', journal=journal, terminal=terminal, counts=counts, units=units,
                original_grid_units=joined, original_grid_counts=grid_counts, original_grid_count=len(joined),
                historical_counts=history['counts'])

def forensic_epoch(c):
    """Preserve an honest inventory even when terminal/journal verification is impossible."""
    try:
        result = audit_epoch(c)
        return result
    except Exception as exc:
        issues = [type(exc).__name__+': '+str(exc)]
    rows = []
    try:
        ids = read(c['remaining_manifest'])['unit_ids']
        history = read(c['history_inventory'])
    except Exception as exc:
        return dict(status='FORENSIC_UNREADABLE_SCOPE', issues=issues+[str(exc)], units=[], metrics=None)
    root = Path(c['epoch_root'])
    for uid in ids:
        folder = Path(c['output'])/uid
        admin = root/'units'/uid
        claim = Path(c['consumed_root'])/(uid+'.json')
        state = 'UNATTEMPTED'
        unit_issues = []
        if folder.exists() or (admin/'intent.json').exists() or claim.exists():
            state = 'UNRESOLVED' if folder.exists() else 'CLAIMED_NOT_DISPATCHED'
        comp = folder/'completion.json'
        if comp.exists():
            try:
                completion = read(comp)
                check_artifacts(completion['artifacts'], root=folder)
                state = 'COMPLETED_UNVERIFIED' if completion['status']=='COMPLETED' else 'TERMINAL_'+completion['status']
            except Exception as exc:
                state = 'INTEGRITY_FAILURE'
                unit_issues.append(type(exc).__name__+': '+str(exc))
        rows.append(dict(unit_id=uid, status=state, issues=unit_issues, metrics=None))
    current = {u['unit_id']:u['status'] for u in rows}
    joined = [dict(unit_id=u['unit_id'], status=current.get(u['unit_id'],u['status']),
                   epoch='CURRENT' if u['unit_id'] in current else 'HISTORICAL') for u in history.get('units',[])]
    return dict(status='FORENSIC_INCOMPLETE', issues=issues, terminal_absence_is_not_exit_proof=True,
                units=rows, counts={k:sum(u['status']==k for u in rows) for k in sorted({u['status'] for u in rows})},
                original_grid_units=joined, original_grid_count=len(joined), metrics=None)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('campaign')
    ap.add_argument('receipt')
    ap.add_argument('--forensic', action='store_true', help='Preserve incomplete inventory without certifying PASS')
    a = ap.parse_args()
    if a.forensic:
        try:
            result = forensic_epoch(read(a.campaign))
        except Exception as exc:
            result = dict(status='FORENSIC_UNREADABLE_CAMPAIGN', issues=[type(exc).__name__+': '+str(exc)], metrics=None)
    else:
        result = audit_epoch(read(a.campaign))
    create(a.receipt, result)
    raise SystemExit(0 if result['status']=='PASS' else 1)

if __name__ == '__main__':
    main()

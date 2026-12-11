"""Independent saved-evidence subprocess. Never fits or executes subjects."""
import argparse
from pathlib import Path
from .common import read, sha, check_artifacts, require
from .evidence_store import create

def success(folder):
    from tools.expanded_v10.verification import audit_completed
    folder = Path(folder)
    c = read(folder/'completion.json')
    require(c['status'] == 'COMPLETED' and c['metrics_available'] is True, 'Not a completed unit')
    require(c['execution']['cleanup_confirmed'] is True, 'Cleanup unresolved')
    check_artifacts(c['artifacts'], root=folder)
    request = read(folder/'request.json')
    require(request['unit_id'] == c['unit_id'], 'Request/completion ID mismatch')
    row = read(folder/'result.json')
    require(row['unit_id']==request['unit_id'] and row['seed']==request['seed'] and row['requested_rate']==request['rate'], 'Result/request coordinates disagree')
    require(row['algorithm_sha256']==request['algorithm_sha256'] and row['environment_sha256']==request['environment_sha256'], 'Result implementation/runtime disagree')
    if request.get('scope') == 'APPROVED_FINAL':
        from .authorization import authorize_unit
        authorize_unit(request['campaign'], c['unit_id'], request)
        subject = request['subject']
        require(row['family']==subject['benchmark_family'] and row['subject_id']==subject['subject_identifier'] and row['source_sha256']==subject['buggy_sha256'] and row['reference_sha256']==subject['golden_sha256'] and row['suite_sha256']==subject['original_suite_sha256'], 'Result source identity changed')
        from string_isonoise.grammar2fix.evidence_loader import load_evidence
        from string_isonoise.io import evidence_rows
        raw = read(row['raw_evidence']['path'])
        require(raw['clean_training']==evidence_rows(load_evidence(Path(request['evidence'])).T) and raw['validation']==request['validation'], 'Saved raw truth differs from frozen dataset')
    gate = audit_completed(folder)
    require(gate['status'] == 'PASS', 'Independent arithmetic rejected')
    return dict(status='PASS', unit_id=c['unit_id'], completion_sha256=sha(folder/'completion.json'), gate=gate)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('kind', choices=['success', 'failure'])
    ap.add_argument('folder')
    ap.add_argument('receipt')
    ap.add_argument('--policy')
    a = ap.parse_args()
    if a.kind == 'success':
        result = success(a.folder)
    else:
        from .failure_audit import audit
        result = audit(a.folder, read(a.policy))
        result['completion_sha256'] = sha(Path(a.folder)/'completion.json')
    create(a.receipt, result)
    raise SystemExit(0 if result['status'] in {'PASS', 'PASS_CONTINUE'} else 1)

if __name__ == '__main__':
    main()

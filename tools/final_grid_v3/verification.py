"""Independent saved-evidence verification with an explicit JSON boundary."""
import argparse
from pathlib import Path

from tools.final_grid_v2.common import read, sha, check_artifacts, require
from tools.final_grid_v2.evidence_store import create


def serialized_evidence_rows(training):
    """The exact JSON document that the worker writes for clean evidence.

    ``evidence_rows`` deliberately exposes domain tuples and Label enum values.
    JSON turns these into lists and strings.  Verification must compare two
    representations at the same persistence boundary, without normalising the
    saved document or discarding order/duplicates.
    """
    from string_isonoise.io import evidence_rows, json_value
    return json_value(evidence_rows(training))


def _frozen_truth(request):
    from string_isonoise.grammar2fix.evidence_loader import load_evidence
    return serialized_evidence_rows(load_evidence(Path(request['evidence'])).T)


def _check_raw_truth(raw, request):
    expected = _frozen_truth(request)
    saved = raw.get('clean_training')
    require(isinstance(saved, list), 'Saved clean training is not a JSON array')
    require(saved == expected, 'Saved raw truth differs from frozen serialized dataset')
    # Equality above is intentionally list/order/duplicate/value sensitive.
    require(raw.get('validation') == request['validation'], 'Saved validation differs from frozen dataset')


def success(folder, *, scratch=False):
    from tools.expanded_v10.verification import audit_completed
    folder = Path(folder).resolve()
    if scratch:
        require(folder.is_relative_to(Path('/tmp')), 'Scratch audit is restricted to /tmp')
    c = read(folder/'completion.json')
    require(c['status'] == 'COMPLETED' and c['metrics_available'] is True, 'Not a completed unit')
    require(c['execution']['cleanup_confirmed'] is True, 'Cleanup unresolved')
    require(not c['execution'].get('scratch_legacy_completion_envelope') or scratch,
            'Legacy scratch envelope forbidden in production')
    check_artifacts(c['artifacts'], root=folder)
    request = read(folder/'request.json')
    require(request['unit_id'] == c['unit_id'], 'Request/completion ID mismatch')
    row = read(folder/'result.json')
    require(row['unit_id']==request['unit_id'] and row['seed']==request['seed'] and row['requested_rate']==request['rate'], 'Result/request coordinates disagree')
    require(row['algorithm_sha256']==request['algorithm_sha256'] and row['environment_sha256']==request['environment_sha256'], 'Result implementation/runtime disagree')
    if request.get('scope') == 'APPROVED_FINAL':
        if not scratch:
            from tools.final_grid_v3.authorization import authorize_unit
            authorize_unit(request['campaign'], c['unit_id'], request)
        subject = request['subject']
        require(row['family']==subject['benchmark_family'] and row['subject_id']==subject['subject_identifier'] and row['source_sha256']==subject['buggy_sha256'] and row['reference_sha256']==subject['golden_sha256'] and row['suite_sha256']==subject['original_suite_sha256'], 'Result source identity changed')
        raw = read(row['raw_evidence']['path'])
        _check_raw_truth(raw, request)
    gate = audit_completed(folder)
    require(gate['status'] == 'PASS', 'Independent arithmetic rejected')
    return dict(status='PASS', unit_id=c['unit_id'], completion_sha256=sha(folder/'completion.json'), gate=gate,
                verifier_version='serialized-evidence-boundary-v3', scratch=scratch)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('kind', choices=['success', 'failure'])
    ap.add_argument('folder')
    ap.add_argument('receipt')
    ap.add_argument('--policy')
    ap.add_argument('--scratch', action='store_true')
    a = ap.parse_args()
    require(not a.scratch or a.kind == 'success', 'Scratch mode only audits completed saved evidence')
    if a.kind == 'success':
        result = success(a.folder, scratch=a.scratch)
    else:
        from tools.final_grid_v2.failure_audit import audit
        result = audit(a.folder, read(a.policy))
        result['completion_sha256'] = sha(Path(a.folder)/'completion.json')
    create(a.receipt, result)
    raise SystemExit(0 if result['status'] in {'PASS', 'PASS_CONTINUE'} else 1)


if __name__ == '__main__':
    main()

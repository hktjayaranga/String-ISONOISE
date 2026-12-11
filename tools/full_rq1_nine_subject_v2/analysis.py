"""Single independent verifier/analyser for any genuinely admitted original subset."""
from pathlib import Path
from tools.full_rq1_campaign_v3.common import load, bound, require, sha
from tools.full_rq1_campaign_v3.ledger import audit_ledger
from tools.full_rq1_nine_subject_v1.analysis import analyse
from .admission import verify_replay_manifest
from .verify_run import verify


def reconcile(manifest_path):
    m = load(manifest_path); verify_replay_manifest(m)
    root = Path(m['output_root']); accounting = audit_ledger(m, root)
    counts, bindings = {}, {}
    for s in m['subjects']:
        data = load(bound(s['validation']))['validation']; sid = s['canonical_identity']
        counts[sid] = {label: sum(r['label'] == label for r in data) for label in ('PASS', 'FAIL')}
        bindings[sid] = s['validation']['sha256']
    terminals = {}; stranded = []
    for j in m['plan']['learning']:
        key = j['job_id']
        if key not in accounting['started']: continue
        if key not in accounting['terminal']:
            stranded.append(key)
            terminals[key] = {'job': j, 'status': 'INTERRUPTED_UNVERIFIED', 'metrics': None,
                              'analysis_only_classification': 'START_WITHOUT_TERMINAL'}
            continue
        record = load(root / 'runs' / key / 'terminal.json')
        if record['status'] == 'VERIFIED':
            independent = verify(manifest_path, key)
            require(independent['metrics'] == record['metrics'] and
                    independent['noise'] == record['noise'] and independent['queries'] == record['queries'],
                    'Independent scientific reconstruction differs')
        terminals[key] = record
    result = analyse(m['plan']['learning'], terminals, counts, bindings)
    result.update(stranded_job_ids=stranded, checkpoint_sha256=accounting['checkpoint_sha256'],
                  manifest_sha256=sha(manifest_path), status='QUALIFIED_SUBSET_RAW_EVIDENCE_RECONCILED',
                  raw_verification_failures_are_fatal=True)
    return result

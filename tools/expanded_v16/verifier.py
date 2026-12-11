"""Preservation-aware verifier; old producers keep their original approvals."""
from contextlib import contextmanager
from collections import defaultdict
from .common import *
from . import VERSION
from .authorization import require_generation, prior_require_generation


@contextmanager
def adapted_legacy_verifier():
    """Single-process validation adapter only; no algorithm/module file edits."""
    from tools.expanded_v13 import authorization as old_auth,verifier as old
    previous=(old_auth.require_generation,old.inventory,old.safe_disposable)
    def dispatch(path):
        return prior_require_generation(path) if Path(path).resolve()==PRIOR_AUTH.resolve() else require_generation(path)
    old_auth.require_generation,old.inventory,old.safe_disposable=dispatch,inventory,safe_disposable
    try:yield old
    finally:old_auth.require_generation,old.inventory,old.safe_disposable=previous


def check_raw_audit(package):
    """Reconstruct all original-training, clean-T and held-out labels from raw data."""
    from tools.expanded_v7.packaging import source_input
    root=package['root'];e=package['evidence']
    initial={source_input(r):r['label'].capitalize() for r in package['request']['split']['training']}
    validation={tuple(r['input']):r['label'] for r in package['validation']}
    expected=set(initial)|set(validation)|set(e.T)
    checks=rows(root/'verification/all_input_checks.jsonl')
    if len(checks)!=len(expected) or {tuple(r['input']) for r in checks}!=expected:
        raise ValueError('Incomplete or duplicate independent input checks')
    observed=defaultdict(list)
    for r in rows(root/'verification/raw_independent_executions.jsonl'):
        if r['status']!='RETURNED' or r['input_identity_sha256']!=digest(r['input']) or r['value_sha256']!=digest(r['value']):
            raise ValueError('Unlabelled or inconsistent independent raw execution')
        observed[tuple(r['input']),r['role']].append(r['value'])
    repeats=package['request']['resources']['independent_repeats']
    if set(observed)!={(x,role) for x in expected for role in ('buggy','golden')}:
        raise ValueError('Missing or extra independent program outcomes')
    for r in checks:
        x=tuple(r['input']);pairs=r['independent_executions']
        if len(pairs)!=repeats or any(v!=pairs[0] for v in pairs):raise ValueError('Unstable or incomplete independent labels')
        for role in ('buggy','golden'):
            if observed[x,role]!=[v[role] for v in pairs]:raise ValueError('Independent summary/raw disagreement')
        label='Pass' if pairs[0]['buggy']==pairs[0]['golden'] else 'Fail'
        if r['input_sha256']!=digest(list(x)) or r['status']!='MATCH' or r['observed_label']!=label or r['recorded_label']!=label:
            raise ValueError('Independent label reconstruction failed')
        if x in initial and initial[x]!=label:raise ValueError('Original training label disagreement')
        if x in validation and validation[x]!=label:raise ValueError('Held-out label disagreement')
        if x in e.T and e.T[x].value!=label:raise ValueError('Clean training label disagreement')
    return len(expected)


def inspect(directory,*,allow_incomplete_publication=False,expected_scope=CANDIDATE,authorization=None):
    root=Path(directory).resolve();request=strict_read(root/'subject_request.json')
    if (root/'generation_failure.json').exists():raise ValueError('Failed/incomplete package cannot be resumed or certified')
    producer=request.get('generator_version')
    if producer not in ('14.0.0',VERSION):raise ValueError('Unsupported producer version')
    if expected_scope==CANDIDATE:
        subjects,splits=inventory();indexed={key(s):s for s in subjects};identity=key(request['subject'])
        if identity not in indexed or request['subject']!=indexed[identity] or request['split']!=splits[identity]:
            raise ValueError('Deferred subject or changed retained subject/split')
        if producer=='14.0.0':
            plan=expected_plan()
            reuse=next((r for r in plan['reuse'] if Path(r['package']).resolve()==root),None)
            if reuse is None or reuse['subject']!=list(identity) or sha(root/'package_manifest.json')!=reuse['manifest_sha256']:
                raise ValueError('Not one of the seven exact preserved producer packages')
            if allow_incomplete_publication:raise ValueError('Old producer packages may only be read as complete')
            if authorization is not None:require_generation(authorization)
    from tools.expanded_v13.dependencies import implementation_snapshot as prior_snapshot,snapshot
    from .authorization import implementation_snapshot
    expected_implementation=prior_snapshot() if producer=='14.0.0' else implementation_snapshot()
    if request['implementation']!=expected_implementation or request['runtime_dependencies']!=snapshot():
        raise ValueError('Producer implementation or runtime provenance mismatch')
    with adapted_legacy_verifier() as old:
        package=old.inspect(root,allow_incomplete_publication=allow_incomplete_publication,expected_scope=expected_scope)
    if not allow_incomplete_publication:
        if strict_read(root/'package_manifest.json')['generator_version']!=producer:
            raise ValueError('Producer metadata mismatch')
        check_raw_audit(package)
        if producer==VERSION:
            status=strict_read(root/'verification/noise_replay_status.json')
            progress=rows(root/'verification/noise_replay_progress.jsonl')
            from tools.expanded_v13.noise_contract import verify_noise
            expected=verify_noise(package['evidence'],subject=request['subject']['subject_identifier'])
            if status.get('status')!='PASS' or status.get('verified')!=90 or status.get('remaining')!=0 or len(progress)!=90:
                raise ValueError('Incomplete noise-progress certification')
            for actual,want in zip(progress,expected['units']):
                if actual.get('status')!='VERIFIED' or any(actual.get(k)!=v for k,v in want.items() if k!='dose_alias_in_repetition'):
                    raise ValueError('Noise progress differs from deterministic replay')
    return package


def reused_entries(plan):
    from tools.expanded_v13.generate import dataset_entry
    entries=[]
    for row in plan['reuse']:
        package=inspect(row['package'])
        entry=dataset_entry(package['root'])
        entry['producer_provenance']=dict(version='14.0.0',origin='PRESERVED_RUN_001',
            original_approval_sha256=sha(PRIOR_AUTH),manifest_sha256=row['manifest_sha256'])
        entries.append(entry)
    return entries


def dataset_entry(root):
    from tools.expanded_v13.generate import dataset_entry as old
    value=old(root);r=strict_read(Path(root)/'subject_request.json')
    value['producer_provenance']=dict(version=r['generator_version'],origin='FRESH_195_CONTINUATION',
        original_approval_sha256=r['authorization_sha256'],manifest_sha256=sha(Path(root)/'package_manifest.json'))
    return value

"""Mixed-producer read-only verification and strict fresh candidate validation."""
from contextlib import contextmanager
from .common import *
from .authorization import require_generation,implementation_snapshot
from tools.expanded_v13.dependencies import snapshot
from tools.expanded_v16.verifier import check_raw_audit


@contextmanager
def legacy_validation():
    from tools.expanded_v13 import authorization as auth,verifier
    previous_values=(auth.require_generation,verifier.inventory,verifier.safe_disposable)
    auth.require_generation=require_generation;verifier.inventory=inventory;verifier.safe_disposable=safe_disposable
    try:yield verifier
    finally:auth.require_generation,verifier.inventory,verifier.safe_disposable=previous_values


def inspect(directory,*,allow_incomplete_publication=False,expected_scope=CANDIDATE,authorization=None):
    root=Path(directory).resolve();r=strict_read(root/'subject_request.json')
    if (root/'generation_failure.json').exists():raise ValueError('Failed/incomplete package cannot be certified or retried')
    if r['generator_version'] in ('14.0.0','15.0.0'):
        if allow_incomplete_publication or expected_scope!=CANDIDATE:raise ValueError('Preserved packages are complete read-only candidates only')
        plan=expected_plan();reuse=next((p for p in plan['reuse'] if Path(p['package']).resolve()==root),None)
        if reuse is None or sha(root/'package_manifest.json')!=reuse['manifest_sha256']:raise ValueError('Not one of nine immutable reused packages')
        from tools.expanded_v16.verifier import inspect as old
        package=old(root)
    elif r['generator_version']==VERSION:
        if r['implementation']!=implementation_snapshot() or r['runtime_dependencies']!=snapshot():raise ValueError('Fresh producer implementation/dependencies changed')
        with legacy_validation() as old:package=old.inspect(root,allow_incomplete_publication=allow_incomplete_publication,expected_scope=expected_scope)
    else:raise ValueError('Unsupported producer')
    if expected_scope==CANDIDATE:
        subjects,splits=inventory();mapping={key(s):s for s in subjects};identity=key(r['subject'])
        if r['subject']!=mapping.get(identity) or r['split']!=splits.get(identity):raise ValueError('Unapproved/deferred subject or different split')
        if authorization:require_generation(authorization)
    domains=strict_read(OUT/SCIENCE_FILES['domains'])['subjects'];policy=domains.get(r['subject']['subject_identifier'])
    if policy:
        from tools.expanded_v7.packaging import source_input
        values=[source_input(v) for v in r['split']['training']+r['split']['validation']]
        values += [tuple(v['input']) for v in rows(root/'evidence/program_executions.jsonl')]
        if any(not source_domain(x,policy) for x in values):raise ValueError('Successful package contains source-unsafe input')
    if not allow_incomplete_publication:
        check_raw_audit(package)
        if strict_read(root/'package_manifest.json')['generator_version']!=r['generator_version']:raise ValueError('Manifest producer mismatch')
        if r['generator_version']==VERSION:
            from tools.expanded_v13.noise_contract import verify_noise
            noise=verify_noise(package['evidence'],subject=r['subject']['subject_identifier'])
            status=strict_read(root/'verification/noise_replay_status.json');progress=rows(root/'verification/noise_replay_progress.jsonl')
            if status.get('status')!='PASS' or status.get('verified')!=90 or status.get('remaining')!=0 or len(progress)!=90:raise ValueError('Incomplete noise verification')
            for got,want in zip(progress,noise['units']):
                if got.get('status')!='VERIFIED' or any(got.get(k)!=v for k,v in want.items() if k!='dose_alias_in_repetition'):raise ValueError('Noise replay mismatch')
    return package


def dataset_entry(root):
    from tools.expanded_v13.generate import dataset_entry as original
    root=Path(root)
    entry=original(root);r=strict_read(Path(root)/'subject_request.json')
    entry['producer_provenance']=dict(version=r['generator_version'],
        origin='FRESH_V18_CONTINUATION' if r['generator_version']==VERSION else 'PRESERVED_VERIFIED_CANDIDATE',
        original_approval_sha256=r['authorization_sha256'],manifest_sha256=sha(Path(root)/'package_manifest.json'))
    return entry


def reused_entries(plan):
    entries=[]
    for item in plan['reuse']:
        inspect(item['package']);entry=dataset_entry(item['package'])
        if [entry['family'],entry['subject_id']]!=item['subject']:raise ValueError('Reused identity mismatch')
        entries.append(entry)
    return entries

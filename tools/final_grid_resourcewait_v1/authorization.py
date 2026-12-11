"""V3 execution gate: V2 static controls plus the reconciled V3 consent model."""
from pathlib import Path
from tools.final_grid_v2.common import read, sha, require, PendingApproval, identity
from .domain import VERSION, VERIFIER, disposable, scope, inherited_static, scientific_authorize
from .consent import validate_consent

def inspect(c):
    from .resource_wait import POLICY
    require(read(c['resource_wait_policy'])==POLICY,'Resource waiting terms changed')
    require(c.get('routing_version') == VERSION and c.get('verifier_module') == VERIFIER, 'Wrong explicit V3 routes')
    required = {str(p.resolve()) for p in Path(__file__).parent.glob('*.py')}
    require(required <= {r['path'] for r in read(c['implementation'])}, 'Missing route implementation bindings')
    if not disposable(c):
        from tools.final_grid_v2.authorization import inspect as production_inspect
        return production_inspect(c)
    inherited_static(c)
    for r in read(c['implementation']): require(sha(r['path']) == r['sha256'], 'Changed implementation')
    m=read(c['remaining_manifest']); ids=m['unit_ids']; grid=read(c['unit_manifest'])['units']
    require(len(ids)==len(set(ids))==m['unit_count']==len(m['units']), 'Wrong disposable count')
    require(m['units']==grid and ids==[r['unit_id'] for r in grid], 'Wrong disposable ordering')
    h=read(c['history_inventory'])
    require(ids==[r['unit_id'] for r in h['units'] if r['status']=='UNATTEMPTED'], 'Historical identity in scope')
    stages=read(c['stage_manifest'])['stages']
    require([uid for s in stages for uid in s['unit_ids']]==ids and all(s['unit_count']==len(s['unit_ids']) for s in stages), 'Wrong stages')
    return m

def preflight_absence(c):
    if not disposable(c):
        from tools.final_grid_v2.authorization import preflight_absence as production_absence
        return production_absence(c)
    require(not Path(c['epoch_root']).exists(), 'Consumed epoch: no automatic resume')
    require(all(not (Path(c['output'])/uid).exists() and not (Path(c['consumed_root'])/(uid+'.json')).exists() for uid in read(c['remaining_manifest'])['unit_ids']), 'Consumed unit: no retry')

def validate_projection(c):
    require('consent_campaign' in c, 'No runtime execution binding: consent alone is not execution authority')
    base = read(c['consent_campaign'])
    runtime = {'approval', 'host_qualification', 'consent_campaign'}
    require({k:v for k,v in c.items() if k not in runtime} == {k:v for k,v in base.items() if k not in runtime}, 'Runtime binding changed approved study')
    validate_consent(base)
    return base

def authorize_campaign(c):
    base = validate_projection(c); inspect(c)
    record = read(c['approval']); binding = record.get('runtime_binding', {})
    require(binding.get('model') == 'scientific-consent-runtime-binding-v3', 'Wrong runtime authorization model')
    require(binding.get('consent_sha256') == sha(base['researcher_consent']), 'Consent runtime mismatch')
    require(binding.get('boot_id') == identity()['boot_id'], 'Runtime binding from another boot')
    require(binding.get('qualification_sha256') == sha(c['host_qualification']), 'Runtime qualification changed')
    record = scientific_authorize(c)
    for name in ('remaining_manifest','stage_manifest','execution_controls','failure_policy','analysis_contract','history_inventory','host_qualification','historical_fingerprints','acceptance_receipt','resource_wait_policy','deadline_lineage'):
        item = record.get('bindings', {}).get(name, {})
        require(item.get('approval_status') == 'APPROVED' and item.get('path') == c[name] and item.get('sha256') == sha(c[name]), 'Pending/mismatched ' + name)
    require(record.get('execution_amendments_authorized', False), 'Exact prospective execution amendments have not been approved')
    require(read(c['failure_policy'])['default'] == 'STOP_STUDY', 'Unsafe default failure policy')
    acceptance = read(c['acceptance_receipt'])
    require(acceptance['status'] == 'PASS' and acceptance['implementation_sha256'] == sha(c['implementation']), 'Independent acceptance pending/stale')
    from .qualification import validate
    validate(c)
    return record

def authorize_unit(c, unit_id, settings):
    authorize_campaign(c)
    require(unit_id in read(c['remaining_manifest'])['unit_ids'], 'Unit outside finite approved scope')
    require(settings['scope'] == scope(c) and settings['unit_id'] == unit_id, 'Wrong request scope/ID')
    require(not any(key.startswith('_fixture') for key in settings), 'Fixture command forbidden in final scope')
    require(settings['campaign'] == c and Path(settings['output']).resolve() == Path(c['output']).resolve()/unit_id, 'Unbound request/output')
    require(settings['algorithm_sha256'] == c['algorithm_sha256'] and settings['environment_sha256'] == c['environment_sha256'], 'Request fingerprint mismatch')
    from tools.expanded_v9.controller import verify_final_settings
    verify_final_settings(settings)

def execution_gate(c):
    authorize_campaign(c); preflight_absence(c)
    from .runtime_binding import live_checks
    live_checks(c)

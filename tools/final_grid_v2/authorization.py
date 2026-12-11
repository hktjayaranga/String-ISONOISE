"""Finite-scope guard layered on the unchanged official authorizer."""
from pathlib import Path
from .common import ROOT, FINAL_OUTPUT, read, sha, require, PendingApproval, check_artifacts

EXTRA = ('remaining_manifest', 'stage_manifest', 'execution_controls', 'failure_policy',
         'analysis_contract', 'history_inventory', 'host_qualification', 'historical_fingerprints', 'acceptance_receipt')

def inspect(c):
    from tools.final_95.authorization import static_check
    static_check(c)
    require(Path(c['output']).resolve() == FINAL_OUTPUT, 'Wrong scientific namespace')
    grid = read(c['unit_manifest'])['units']
    manifest = read(c['remaining_manifest'])
    ids = manifest['unit_ids']
    require(ids and len(ids) == len(set(ids)), 'Empty or duplicate finite scope')
    selected = set(ids)
    require([u['unit_id'] for u in grid if u['unit_id'] in selected] == ids, 'Not original grid order/subset')
    require(len(manifest['units']) == len(ids) == manifest['unit_count'], 'Manifest count mismatch')
    indexed = {u['unit_id']: u for u in grid}
    for row, uid in zip(manifest['units'], ids):
        require(row['unit_id'] == uid and all(row.get(k) == v for k, v in indexed[uid].items()), 'Coordinates changed')
    history = read(c['history_inventory'])
    require([u['unit_id'] for u in history['units']] == [u['unit_id'] for u in grid], 'Wrong history inventory')
    require(ids == [u['unit_id'] for u in history['units'] if u['status'] == 'UNATTEMPTED'], 'Scope not exact unattempted inventory')
    stage = read(c['stage_manifest'])
    require([uid for s in stage['stages'] for uid in s['unit_ids']] == ids, 'Stage ordering/scope changed')
    require(all(s['unit_count'] == len(s['unit_ids']) for s in stage['stages']), 'Stage count mismatch')
    require(c['execution_version'] == 'final-grid-execution-2.0.0', 'Wrong execution version')
    controls = read(c['execution_controls'])
    require(controls['max_concurrent_units'] == 1 and controls['whole_unit_seconds'] == 900
            and controls['verifier_seconds'] == 120 and controls['memory_management'] == 'GC_ONLY'
            and controls['automatic_retry'] is False, 'Frozen scientific controls changed')
    required_code = {str(p.resolve()) for p in (ROOT/'tools/final_grid_v2').glob('*.py')}
    require(required_code <= {str(Path(r['path']).resolve()) for r in read(c['implementation'])}, 'Missing execution implementation bindings')
    require(Path(c['consumed_root']).resolve() == ROOT/'results/expanded-fixed-v9/v11/final-grid-consumed-v1', 'Wrong consumed registry')
    epoch = Path(c['epoch_root']).resolve()
    require(epoch.is_relative_to(ROOT/'results/expanded-fixed-v9/v11') and not epoch.is_relative_to(FINAL_OUTPUT), 'Unsafe epoch namespace')
    require(Path(c['study_lock']).resolve() == ROOT/'results/expanded-fixed-v9/v11/final-grid-study.lock', 'Wrong study lock')
    return manifest

def authorize_campaign(c):
    from .runtime_binding import validate_projection
    from .consent import validate_consent
    from .common import identity
    base=validate_projection(c)
    inspect(c)
    record=read(c['approval'])
    binding=record.get('runtime_binding',{})
    require(binding.get('model')=='scientific-consent-runtime-binding-v2', 'Wrong runtime authorization model')
    require(binding.get('consent_sha256')==sha(base['researcher_consent']), 'Consent runtime mismatch')
    require(binding.get('boot_id')==identity()['boot_id'], 'Runtime binding from another boot')
    require(binding.get('qualification_sha256')==sha(c['host_qualification']), 'Runtime qualification changed')
    validate_consent(base)
    from tools.final_95.authorization import authorize
    record = authorize(c)
    for name in EXTRA:
        b = record.get('bindings', {}).get(name, {})
        require(b.get('approval_status') == 'APPROVED' and b.get('path') == c[name]
                and b.get('sha256') == sha(c[name]), 'Pending/mismatched '+name)
    policy = read(c['failure_policy'])
    controls = read(c['execution_controls'])
    if not record.get('execution_amendments_authorized', False):
        raise PendingApproval('Exact prospective execution amendments have not been approved')
    require(policy['default'] == 'STOP_STUDY', 'Unsafe default failure policy')
    acceptance = read(c['acceptance_receipt'])
    require(acceptance['status']=='PASS' and acceptance['implementation_sha256']==sha(c['implementation']), 'Independent acceptance pending/stale')
    from .resources import validate_qualification
    validate_qualification(c, controls)
    return record

def authorize_unit(c, unit_id, settings):
    authorize_campaign(c)
    ids = read(c['remaining_manifest'])['unit_ids']
    require(unit_id in ids, 'Unit outside finite approved scope')
    require(settings['scope'] == 'APPROVED_FINAL' and settings['unit_id'] == unit_id, 'Wrong request scope/ID')
    require(not any(k.startswith('_fixture') for k in settings), 'Fixture command forbidden in final scope')
    require(settings['campaign'] == c and Path(settings['output']).resolve() == FINAL_OUTPUT/unit_id, 'Unbound request/output')
    require(settings['algorithm_sha256'] == c['algorithm_sha256'] and settings['environment_sha256'] == c['environment_sha256'], 'Request fingerprint mismatch')
    from tools.expanded_v9.controller import verify_final_settings
    verify_final_settings(settings)

def preflight_absence(c):
    require(not Path(c['epoch_root']).exists(), 'Consumed epoch: no automatic resume')
    manifest = read(c['remaining_manifest'])
    require(all(not (FINAL_OUTPUT/uid).exists() and not (Path(c['consumed_root'])/(uid+'.json')).exists() for uid in manifest['unit_ids']), 'Consumed unit: no retry')
    history = read(c['history_inventory'])
    for row in history['units']:
        if row['status'] == 'UNATTEMPTED':
            continue
        path = Path(row['output'])
        require(path.is_dir(), 'Historical evidence missing')
    # Full before/after preservation binding, not only a status assertion.
    check_artifacts(read(c['historical_fingerprints'])['files'])


def execution_gate(c):
    """Complete startup gate; consent alone never reaches a worker."""
    record=authorize_campaign(c)
    preflight_absence(c)
    from .runtime_binding import live_checks
    live_checks(c)
    return record

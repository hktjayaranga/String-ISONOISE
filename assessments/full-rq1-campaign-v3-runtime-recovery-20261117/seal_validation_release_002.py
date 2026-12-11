"""Static-only release after independently verified recalibration and personal review.

Never compiles, prepares a host, executes a subject, or grants authorization.
Existing campaign source and historical releases remain unchanged.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from tools.full_rq1_campaign_v3.common import *
from tools.full_rq1_campaign_v3.builder import preparation_manifest, authorization_template
from tools.full_rq1_campaign_v3.preparation import source_gate, preview
from tools.full_rq1_campaign_v3.eligibility import executable_eligibility
from tools.full_rq1_campaign_v3.manifest import rank_gate
from tools.full_rq1_campaign_v3.calibration import verify_compilers, values
from tools.full_rq1_campaign_v3.validation import reconstruct_plan

CONFIRMATION = ('I approve the exact calibrated resource values and bound calibration receipt '
                'for this single prospective VALIDATION preparation batch only; '
                'this decision does not authorize collection or Grammar2Fix learning.')


def seal():
    recovery = load(HERE/'RECOVERY_BINDINGS_PENDING.json')
    old = load(bound(recovery['old_validation_manifest']))
    bound(recovery['old_validation_authorization'])  # History only, never new authority.
    require(old['implementation_sha256'] == implementation(), 'Framework changed')
    release = Path(recovery['reserved_validation_release'])
    require(not release.exists() and not release.is_symlink(), 'Create-only release exists')
    policy_path = HERE/'VALIDATION_RESOURCE_REBIND_PENDING.json'
    policy = load(policy_path)
    require(policy.get('status') == 'APPROVED_RESOURCES_FOR_VALIDATION_BATCH_ONLY' and
            policy.get('c_sanitizer_resource_contract') == 'APPROVED_CALIBRATED' and
            policy.get('limits_are_not_approved_for_this_campaign') is False and
            policy.get('researcher_name') and policy.get('review_date') and
            policy.get('confirmation') == CONFIRMATION,
            'New runtime calibration receipt and separate resource-binding acceptance are pending')
    prior_policy = load(bound(old['resource_policy']))
    metadata = {'status', 'c_sanitizer_resource_contract', 'limits_are_not_approved_for_this_campaign',
                'researcher_name', 'review_date', 'confirmation', 'c_calibration_receipt'}
    require({k:v for k,v in policy.items() if k not in metadata} ==
            {k:v for k,v in prior_policy.items() if k not in metadata},
            'Resource values or scientific settings changed')
    receipt_ref = policy.get('c_calibration_receipt')
    require(isinstance(receipt_ref, dict) and
            receipt_ref.get('path') == recovery['new_calibration_receipt_required'],
            'Only the new create-only calibration receipt may certify this runtime')
    receipt = load(bound(receipt_ref))
    require(receipt['manifest'] == recovery['calibration_manifest'],
            'Receipt is not for the reviewed new-runtime calibration')
    calibration = load(bound(recovery['calibration_manifest']))
    require(calibration['phase'] == 'CALIBRATION' and not calibration['subjects'] and
            all(sha(path) == expected for path,expected in calibration['dependencies'].items()),
            'Runtime/build inputs changed since new calibration was prepared')
    verify_compilers(old['rank_context_subjects'], policy)
    for subject in old['rank_context_subjects']:
        source_gate(subject)
        executable_eligibility(subject)
    rank_gate(old['rank_context_subjects'])
    old_expected = load(ROOT/'assessments/full-rq1-campaign-v3-qualification-validation-20261111/CANDIDATE_QUALIFICATION_STATUS.json')
    lookup = {s['canonical_identity']:s for s in old_expected['conditional_targets']}
    for subject in old['subjects']:
        plan = preview(subject)
        require(plan == load(bound(lookup[subject['canonical_identity']]['preview'])) ==
                reconstruct_plan(subject), 'Frozen validation plan changed')
    from tools.full_rq1_ivp_pilot_v3 import dataset as ivp
    ivp.require_acceptance()
    ivp.verify_dataset()
    output = Path(recovery['reserved_validation_output'])
    require(not output.exists() and not output.is_symlink() and
            not Path(str(output)+'-readiness').exists() and
            not Path(str(output)+'-readiness').is_symlink(), 'Create-only attempt/readiness exists')
    policy_ref = {'path':str(policy_path), 'sha256':sha(policy_path)}
    manifest = preparation_manifest('VALIDATION', old['subjects'], policy_ref, str(output),
                                    rank_context_subjects=old['rank_context_subjects'])
    build = load(bound(recovery['additional_C_build_inputs']))['files']
    manifest['dependencies'].update(build)
    require(manifest['dependencies'] == calibration['dependencies'],
            'Validation runtime/build input bindings differ from successful calibration')
    require(manifest['plan'] == old['plan'] and len(manifest['plan']['preparation']) == 11 and
            not manifest['plan']['learning'], 'Original finite validation scope changed')
    release.mkdir(exist_ok=False)
    new_json(release/'spec.json', {'phase':'VALIDATION', 'subjects':old['subjects'],
        'rank_context_subjects':old['rank_context_subjects'], 'resource_policy':policy_ref,
        'output_root':str(output), 'additional_dependency_inventory':recovery['additional_C_build_inputs']})
    mp = release/'manifest_PENDING.json'
    new_json(mp, manifest)
    auth = authorization_template(manifest, mp)
    auth['session_id'] = 'session-validation-002'
    new_json(release/'authorization_PENDING.json', auth)
    new_json(release/'STATIC_QUALIFICATION_RECEIPT.json', {
        'status':'NEW_RUNTIME_RECALIBRATED_RELEASE_EXECUTION_STILL_PENDING',
        'manifest_sha256':sha(mp), 'resource_policy_sha256':sha(policy_path),
        'calibration_receipt':receipt_ref, 'implementation_list_sha256':digest(implementation()),
        'resource_values_sha256':digest(values(policy)), 'collection_jobs':11,
        'original_job_ids_preserved':True, 'reused_IVP_dataset_sha256':ivp.DATASET_SHA,
        'execution_authorized':False, 'final_cohort_frozen':False})
    return {'result':'RELEASE_002_PREPARED_EXECUTION_AUTHORIZATION_PENDING',
            'manifest_sha256':sha(mp), 'required_confirmation':auth['required_confirmation']}


if __name__ == '__main__':
    try:
        print(json.dumps(seal(), sort_keys=True))
    except Exception as exc:
        print(json.dumps({'result':'BLOCKED_NO_EXECUTION', 'reason':str(exc)}))
        raise SystemExit(2)

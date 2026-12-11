"""Static-only resealing of personally reviewed bindings; never approves or runs a batch."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from tools.full_rq1_campaign_v3.common import *
from tools.full_rq1_campaign_v3.builder import preparation_manifest, authorization_template
from tools.full_rq1_campaign_v3.preparation import source_gate
from tools.full_rq1_campaign_v3.manifest import rank_gate
from tools.full_rq1_campaign_v3.calibration import verify_compilers, values
from tools.full_rq1_campaign_v3.eligibility import executable_eligibility
from tools.full_rq1_campaign_v3.validation import reconstruct_plan
from tools.full_rq1_campaign_v3.preparation import preview

RESOURCE_CONFIRMATION = ('I approve the exact calibrated resource values and bound calibration receipt '
                        'for this single prospective VALIDATION preparation batch only; '
                        'this decision does not authorize collection or Grammar2Fix learning.')


def seal():
    release = HERE/'release-001'
    require(not release.exists() and not release.is_symlink(), 'Create-only release already exists')
    recorded = load(HERE/'IMPLEMENTATION_SHA256.json')
    require(recorded['implementation'] == implementation(), 'Framework changed after review')
    policy_path = HERE/'RESOURCE_POLICY_PENDING.json'; p = load(policy_path)
    require(p.get('status') == 'APPROVED_RESOURCES_FOR_VALIDATION_BATCH_ONLY' and
            p.get('c_sanitizer_resource_contract') == 'APPROVED_CALIBRATED' and
            p.get('limits_are_not_approved_for_this_campaign') is False and
            p.get('researcher_name') and p.get('review_date') and
            p.get('confirmation') == RESOURCE_CONFIRMATION,
            'Separate production-resource review is still pending')
    source = load(HERE/'COHORT_QUALIFICATION_TARGETS_NOT_FROZEN.json')
    subjects = source['subjects']
    expected = load(HERE/'CANDIDATE_QUALIFICATION_STATUS.json')['conditional_targets']
    require([s['canonical_identity'] for s in subjects] == [s['canonical_identity'] for s in expected],
            'Do not substitute or reorder candidates while resealing')
    def ref(name):
        path = HERE/name
        return {'path': str(path), 'sha256': sha(path)}
    for s in subjects:
        s['domain_approval'] = ref('SOURCE_CONTRACTS_PENDING.json')
        s['query_policy_approval'] = ref('NATIVE_QUERY_POLICY_DECISION_PENDING.json')
        s['executable_compatibility_approval'] = ref('EXECUTABLE_COMPATIBILITY_DECISIONS_PENDING.json')
        for d in s['rank_frontier_decisions']: d['approval'] = ref('RANK_FRONTIER_DECISIONS_PENDING.json')
        source_gate(s)
        executable_eligibility(s)
    rank_gate(subjects)
    verify_compilers(subjects, p)
    from tools.full_rq1_ivp_pilot_v3 import dataset as ivp
    ivp.require_acceptance(); ivp.verify_dataset()
    selected = [s for s in subjects if s['canonical_identity'] != 'QuixBugs/is_valid_parenthesization']
    require(len(selected) == 11, 'Unexpected collection scope')
    for s in selected:
        current = preview(s)
        row = next(r for r in expected if r['canonical_identity'] == s['canonical_identity'])
        require(current == load(bound(row['preview'])) == reconstruct_plan(s),
                'Do not change prospective inputs or retention while approving')
    original = load(HERE/'VALIDATION_BATCH_SPEC_PENDING.json')
    spec = dict(original, subjects=selected, rank_context_subjects=subjects,
                resource_policy=ref('RESOURCE_POLICY_PENDING.json'))
    m = preparation_manifest('VALIDATION', selected, spec['resource_policy'], spec['output_root'],
                             rank_context_subjects=subjects)
    release.mkdir(exist_ok=False)
    new_json(release/'spec.json', spec)
    mp = release/'manifest_PENDING.json'; new_json(mp, m)
    new_json(release/'authorization_PENDING.json', authorization_template(m, mp))
    new_json(release/'STATIC_QUALIFICATION_RECEIPT.json', {
        'status': 'REVIEWED_BINDINGS_RESEALED_EXECUTION_STILL_PENDING',
        'manifest_sha256': sha(mp), 'resource_policy_sha256': sha(policy_path),
        'implementation_list_sha256': digest(implementation()),
        'resource_values_sha256': digest(values(p)), 'collection_jobs': 11,
        'reused_IVP_dataset_sha256': ivp.DATASET_SHA, 'final_cohort_frozen': False,
        'real_execution_performed': False})
    return {'result': 'RESEALED_EXECUTION_AUTHORIZATION_PENDING', 'manifest_sha256': sha(mp),
            'required_confirmation': load(release/'authorization_PENDING.json')['required_confirmation']}


if __name__ == '__main__':
    try:
        print(json.dumps(seal(), sort_keys=True))
    except Exception as exc:
        print(json.dumps({'result': 'BLOCKED_NO_EXECUTION', 'reason': str(exc)})); raise SystemExit(2)

"""Strict approved ten-subject admission; reuses unchanged V3 qualification and execution.

The copied assembly/admission checks retain V3 checks with exact 10/2-2-3-3
counts. Historical V3 modules are never patched or monkeypatched here.
"""
import re
from pathlib import Path
from tools.full_rq1_campaign_v3.common import *
from tools.full_rq1_campaign_v3.manifest import schedule,subject_preflight,rank_gate,validate_policy,phase_authority

SCHEMA='complete-rq1-campaign-v3-ten-v1'
FAMILY_COUNTS=dict(zip(FAMILIES,(2,2,3,3)))
CORE_SHA='4960faa2394d0fe61d01974b557d843a6d569ac1d51ecbed3b128286b4fc7ee1'
PROTOCOL_SHA='7ae47e5172fd3fd68a5da2cab0682009b0359a0cb4697cb23383e8b05cc8c2b5'
ROSTER_SHA='076469a561e366fbebe78be9569333d56968e76cf33f4acd591edc713fc9f185'
ASSESSMENT=ROOT/'assessments/full-rq1-ten-subject-amendment-preparation-v1-20261117'
APPROVAL=ASSESSMENT/'PROTOCOL_AMENDMENT_APPROVAL_PENDING.json'
ENGINEERING=ROOT/'assessments/full-rq1-ten-subject-integration-v1-20261117/BOUNDED_ENGINEERING_AUTHORIZATION.json'
PACKAGE=Path(__file__).resolve().parent


def reference(path):return {'path':str(path),'sha256':sha(path)}


def extension():
    return {str(p.relative_to(ROOT)):sha(p) for p in sorted(PACKAGE.glob('*.py'))}


def profile():
    require(digest(implementation())==CORE_SHA,'Historical V3 kernel changed')
    a=load(APPROVAL);e=load(ENGINEERING)
    require(a.get('status')=='APPROVED_TEN_SUBJECT_RQ1_PROTOCOL_ONLY' and a.get('researcher_name') and
            re.fullmatch(r'\d{4}-\d{2}-\d{2}',a.get('review_date','')) and a.get('confirmation') and
            a.get('execution_authorized') is False,'Ten-subject scientific approval missing')
    require(a['protocol']['sha256']==PROTOCOL_SHA and a['qualification_roster']['sha256']==ROSTER_SHA,
            'Scientific amendment/roster changed')
    bound(a['protocol']);bound(a['qualification_roster'])
    require(e.get('status')=='AUTHORIZED_BOUNDED_ADMISSION_REPORTING_AND_SYNTHETIC_VERIFICATION' and
            e.get('researcher_name') and e.get('confirmation') and e.get('source_program_execution_authorized') is False and
            e.get('learning_authorized') is False and e.get('protocol_approval')==reference(APPROVAL),
            'Bounded engineering authority changed')
    return {'protocol_approval':reference(APPROVAL),'protocol':a['protocol'],
            'qualification_roster':a['qualification_roster'],'engineering_authority':reference(ENGINEERING),
            'family_counts':FAMILY_COUNTS,'subject_count':10,'seeds':list(SEEDS),'arms':[list(r) for r in ARMS]}


def check_roster(subjects, approved):
    require(len(subjects)==10 and len({s['canonical_identity'] for s in subjects})==10,'Exact ten identities required')
    frozen=load(bound(approved['qualification_roster']))['subjects']
    require({s['canonical_identity'] for s in subjects}=={s['canonical_identity'] for s in frozen},'Subject substitution')
    require({f:sum(s['benchmark_family']==f for s in subjects) for f in FAMILIES}==FAMILY_COUNTS,'Family counts changed')
    # Personal acceptance metadata may advance after acceptance; scientific data may not.
    ignored={'validation_acceptance','dataset_acceptance_status','roster_status','rank_frontier_decisions'}
    for s in subjects:
        original=next(r for r in frozen if r['canonical_identity']==s['canonical_identity'])
        require(all(s.get(k)==v for k,v in original.items() if k not in ignored),'Approved source/data contract changed')
        require(s['validation_acceptance']['path']==original['validation_acceptance']['path'],'Acceptance record substituted')


def verify_extension(m):
    require(m.get('cohort_profile')==profile() and m.get('admission_extension_sha256')==extension(),
            'Ten-subject admission/profile fingerprint changed')
    require(all(m['dependencies'].get(str(ROOT/k))==v for k,v in extension().items()),'Admission source dependencies missing')
    check_roster(m['subjects'],m['cohort_profile'])


def resource_confirmation(m,phase):
    require(phase in {'PREFLIGHT','PILOT','FULL'},'Invalid resource phase')
    return f"I approve the exact resource policy {m['resource_policy']['sha256']} for {phase} only."


def create(subjects,output_root,policy_ref,dependencies,upstream_root,*,allow_existing_output=False):
    approved=profile();check_roster(subjects,approved)
    require(all(dependencies.get(str(ROOT/k))==v for k,v in extension().items()),'Admission dependencies missing')
    m=_create(subjects,output_root,policy_ref,dependencies,upstream_root,allow_existing_output=allow_existing_output)
    m['cohort_profile']=approved;m['admission_extension_sha256']=extension()
    return m

def _create(subjects, output_root, policy_ref, dependencies, upstream_root, *, allow_existing_output=False):
    require(sha(RANKED) == RANKED_SHA and sha(UNIVERSE) == UNIVERSE_SHA, 'Canonical frame changed')
    ranked = load(RANKED)['ranked_candidates']
    counts = {f: sum(s['benchmark_family'] == f for s in subjects) for f in FAMILIES}
    require(counts == FAMILY_COUNTS and len(subjects) == 10, 'Qualification roster must be exact approved 2/2/3/3 profile')
    require(len({s['canonical_identity'] for s in subjects}) == 10, 'Duplicate cohort identity')
    for s in subjects:
        canonical = next((r for r in ranked[s['benchmark_family']] if r['canonical_identity'] == s['canonical_identity']), None)
        require(canonical is not None, 'Subject outside canonical frame')
        canonical=dict(canonical,benchmark_family=s['benchmark_family'])
        # Also enforce at manifest construction, even if the preflight implementation evolves.
        from tools.full_rq1_campaign_v3.eligibility import executable_eligibility
        executable_eligibility(s)
        subject_preflight(s, canonical)
    rank_gate(subjects)
    root = Path(output_root)
    require(root.is_absolute() and root.parent == ROOT / 'data' and root.name.startswith('full-rq1-campaign-') and
            not root.is_symlink() and root.resolve()==root and (allow_existing_output or not root.exists()),
            'Create-only campaign output scope invalid')
    bound(policy_ref)
    for path, digest_sha in dependencies.items():
        require(sha(path) == digest_sha, 'Pinned dependency changed')
    from tools.full_rq1_campaign_v3.dependencies import pinned_dependencies,UPSTREAM
    require(Path(upstream_root)==UPSTREAM and
            all(dependencies.get(path)==value for path,value in pinned_dependencies().items()),
            'Complete pinned learner/runtime dependency list required')
    plan = schedule(subjects)
    from tools.full_rq1_campaign_v3.executor import SOURCE_KEYS
    from tools.full_rq1_stage_c3_v1.contract import input_identity
    worker_contracts={}
    for s in subjects:
        data=load(s['validation']['path']);training=load(s['training']['path'])
        worker_contracts[s['canonical_identity']]={
            'source':{k:v for k,v in s.items() if k in SOURCE_KEYS},'training_sha256':s['training']['sha256'],
            'validation_input_sha256':sorted(input_identity(r['input']) for r in data['validation']),
            'training_input_sha256':[input_identity(r[0]) for r in training['cases']],
            'allowed_characters':s['allowed_characters'],'resource_policy':policy_ref,
            'dependencies':dependencies,
            'host_binding_placeholder':True,
            'upstream_sha256':{str(Path(path).relative_to(upstream_root)):v for path,v in dependencies.items() if Path(path).is_relative_to(upstream_root)}}
    service_unit = 'string-isonoise-rq1-campaign-v3.service'
    cg = '/system.slice/' + service_unit
    base = '/sys/fs/cgroup' + cg
    result={'schema': SCHEMA, 'status': 'PENDING_CAMPAIGN_RESEARCHER_AUTHORIZATION',
            'candidate_frame_sha256': UNIVERSE_SHA, 'ranked_metadata_sha256': RANKED_SHA,
            'subjects': subjects, 'family_counts': counts, 'plan': plan,
            'planned_learning_runs': len(plan['learning']), 'planned_comparisons': len(subjects)*len(SEEDS)*(len(ARMS)-1),
            'output_root': str(root), 'resource_policy': policy_ref, 'dependencies': dependencies,
            'upstream_root': str(upstream_root), 'implementation_sha256': implementation(),
            'worker_contracts':worker_contracts,
            'python_path': str(ROOT / '.venv/bin/python'),
            'host_readiness_root': str(ROOT / 'data' / (root.name + '-readiness')),
            'host_binding': {'service_unit': service_unit, 'control_group': cg,
                             'service_cgroup': base, 'controller_cgroup': base + '/controller',
                             'fixture_cgroup': base + '/fixture', 'service_uid': os.getuid(),
                             'leaf_cgroups': {n:base + '/fixture/' + n for n in ('worker','call','evaluation')}},
            'failure_policy': 'CONTINUE_ISOLATED_RUN_FAILURE_STOP_SHARED_BINDING_CONTAINMENT_OR_VERIFICATION_FAILURE',
            'no_automatic_retry': True, 'whole_campaign_authorized': False}
    for c in worker_contracts.values():
        c.pop('host_binding_placeholder');c['host_binding']=result['host_binding']
    return result


def authorize(manifest_path, auth_path, phase, resume=False):
    m = load(manifest_path); a = load(auth_path)
    require(m.get('schema') == SCHEMA and m.get('planned_learning_runs') == 1200 and
            m.get('candidate_frame_sha256') == UNIVERSE_SHA and sha(UNIVERSE) == UNIVERSE_SHA and
            m.get('ranked_metadata_sha256') == RANKED_SHA and sha(RANKED) == RANKED_SHA,
            'Final canonical cohort manifest is not executable')
    require(m['implementation_sha256'] == implementation(), 'Campaign implementation changed')
    require(len(m['subjects']) == 10 and len({s['canonical_identity'] for s in m['subjects']}) == 10 and
            {f:sum(s['benchmark_family'] == f for s in m['subjects']) for f in FAMILIES} == FAMILY_COUNTS,
            'Final cohort family/identity accounting changed')
    regenerated = create(m['subjects'],m['output_root'],m['resource_policy'],m['dependencies'],m['upstream_root'],allow_existing_output=True)
    for key in ('plan','family_counts','host_binding','python_path','planned_comparisons','planned_learning_runs','worker_contracts','output_root','host_readiness_root'):
        require(m[key] == regenerated[key], 'Regenerated campaign binding changed: ' + key)
    for path, fingerprint in m['dependencies'].items():
        require(sha(path) == fingerprint, 'Shared dependency changed')
    policy = load(bound(m['resource_policy']))
    validate_policy(policy)
    if any(s['benchmark_family'] != 'QuixBugs' for s in m['subjects']):
        require(policy.get('c_sanitizer_resource_contract')=='APPROVED_CALIBRATED' and policy.get('c_diagnostic_dispatch')=='CONTROLLER_PRIVATE_VALIDATED_RPC_V2',
                'Campaign-wide C sanitizer/address-space decision missing; no source attempts permitted')
        require(type(policy.get('c_diagnostic_address_space_bytes')) is int and
                policy['c_diagnostic_address_space_bytes']>=policy['per_process_address_space_bytes'],
                'Separate C diagnostic virtual address-space limit is not approved')
        from tools.full_rq1_campaign_v3.calibration import verify_compilers
        verify_compilers(m['subjects'],policy)
    require(policy['concurrency'] == 1 and policy['aggregate_fixture_memory_bytes'] <= 2147483648,
            'Laptop concurrency/memory contract changed')
    verify_extension(m)
    require(a.get('cohort_profile_sha256') == digest(m['cohort_profile']), 'Phase approval lacks exact amended profile')
    phase_authority(m,a,sha(manifest_path),phase,policy)
    require(a.get('resource_confirmation') == resource_confirmation(m,phase), 'Separate phase resource approval pending')
    if phase in {'PILOT','FULL'}:
        from tools.full_rq1_campaign_v3.ledger import replay
        terminals={r['job_id']:r for r in replay(Path(m['output_root'])/'outcomes.jsonl') if r['event']=='TERMINAL'}
        require(all(terminals.get(j['job_id'],{}).get('status')=='VERIFIED_PREFLIGHT' for j in m['plan']['preflight']),
                'All 10 source preflights must independently verify before any learning phase')
        from tools.full_rq1_campaign_v3.verification import verify_campaign
        verify_campaign(m,m['output_root'],policy)
        if phase=='FULL':
            from tools.full_rq1_campaign_v3.pilot_gate import require_pilot_go
            require_pilot_go(m,a,terminals,sha(manifest_path))
    return m, a, policy


def verify_manifest(m):
    """Read-only reconstruction, including schedule and worker contracts, without phase authority."""
    verify_extension(m)
    regenerated=create(m['subjects'],m['output_root'],m['resource_policy'],m['dependencies'],
                       m['upstream_root'],allow_existing_output=True)
    require(m==regenerated,'Amended manifest does not independently reconstruct')
    return True

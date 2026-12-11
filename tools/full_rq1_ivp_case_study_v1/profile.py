"""Exact IVP256 dataset/cohort/phase gates; no subject/source or learning execution."""
from pathlib import Path
import re
from tools.full_rq1_campaign_v3.common import *
from tools.full_rq1_campaign_v3.manifest import phase_authority, validate_policy, schedule, job_id

A = ROOT / 'assessments/full-rq1-ivp-256-admission-pilot-v1-20261118'
PACKAGE = Path(__file__).resolve().parent
MANIFEST = A / 'PILOT_MANIFEST_PENDING.json'
AUTH = A / 'PILOT_AUTHORIZATION_PENDING.json'
CORE_SHA = '4960faa2394d0fe61d01974b557d843a6d569ac1d51ecbed3b128286b4fc7ee1'
SUBJECT = 'QuixBugs/is_valid_parenthesization'


def extension():
    return {str(p): sha(p) for p in sorted(PACKAGE.glob('*.py'))}


def qualification():
    q = load(A / 'COHORT_QUALIFICATION_MANIFEST.json')
    require(q['canonical_identity'] == SUBJECT and q['planned_learning_runs'] == 120 and
            q['seeds'] == list(SEEDS) and q['arms'] == [list(r) for r in ARMS], 'Wrong one-subject design')
    from tools.full_rq1_ivp_validation_bridge_v3.gate import inspect, accepted_certificate
    from tools.full_rq1_ivp_validation_bridge_v3.verify import verify_collection
    cm, cp = inspect('COLLECTION'); cert, contract, review, _ = accepted_certificate(cm)
    result = verify_collection()
    require(result['status'] == 'INDEPENDENT_COLLECTION_RECONCILED' and result['attempted_pairs'] == 256 and
            result['unlabelled_pairs'] == 0 and not result['unattempted'] and
            result['reconstruction']['label_counts'] == {'PASS': 232, 'FAIL': 24}, 'Dataset evidence incomplete/changed')
    data = load(bound(q['dataset']))
    require(sha(q['dataset']['path']) == digest(data) and data['validation'] == result['rows'] and
            data['canonical_identity'] == SUBJECT and len(data['validation']) == 256 and
            data['label_semantics'] == 'STRICT_BOOLEAN_SOURCE_REFERENCE_AGREEMENT' and
            data['evidence_inventory']['sha256'] == result['inventory_sha256'], 'Canonical dataset mismatch')
    for key in ('collection_manifest', 'collection_verification', 'evidence_inventory',
                'support_certificate', 'source_contract', 'recipe', 'exclusions'):
        bound(data[key])
    for key in ('source_contract','certificate','certificate_review','execution_binding','training',
                'historical_source_preflight_truth','historical_source_preflight_inventory',
                'historical_source_preflight_manifest','scientific_amendment'):
        bound(q[key])
    require(q['source_contract'] == cm['source_contract'] and q['certificate'] == cm['certificate'] and
            q['subject']['domain'] == contract['domain'] and q['subject']['source_guards'] == contract['source_guards'],
            'Source learning domain must not be replaced by held-out population')
    train = load(q['training']['path']); original = load(q['historical_source_preflight_truth']['path'])
    pref = Path(q['historical_source_preflight_root'])
    require(load(pref / 'file_inventory.json') == inventory(pref) and original == q['preflight_truth'],
            'Historical source-preflight evidence changed')
    from tools.full_rq1_campaign_v3.verification import raw_pairs
    truth, count = raw_pairs(pref / 'source', q['subject'])
    require(count == 6 and [r['input'] for r in original['truth']] == [r[0] for r in train['cases']] and
            [r['outcome'] for r in original['truth']] == ['DEFINED_PASS','DEFINED_PASS','DEFINED_FAIL'] and
            all(truth[input_identity(r['input'])] == r['outcome'] for r in original['truth']) and
            original['protected_by_seed'] == {str(seed): ['(('] for seed in SEEDS},
            'Original training truth/protected seeds changed')
    from tools.full_rq1_campaign_v3.host import verify_snapshot
    old = load(q['historical_source_preflight_manifest']['path']); p = load(bound(old['resource_policy']))
    snapshots = load(pref / 'host_receipt.json')
    for snap in (snapshots['before'], snapshots['after']): verify_snapshot(snap, old['host_binding'], p)
    from tools.full_rq1_stage_c3_v1.contract import FrozenSplit
    split = FrozenSplit(data['validation'], [tuple(r[0]) for r in train['cases']], ('((',))
    require(q['subject']['validation'] == q['dataset'] and q['subject']['training'] == q['training'] and
            all(len(r['input'][0]) >= 195 for r in data['validation']) and
            all(b[0]['max_length'] == 194 for b in cert['language']), 'Admission/split/certificate changed')
    return q, data, train, split


from tools.full_rq1_stage_c3_v1.contract import input_identity


def bindings():
    m = load(MANIFEST); q, data, train, split = qualification()
    require(m['schema'] == 'NATIVE_IVP256_CASE_STUDY_V1' and m['subjects'] == [q['subject']] and
            m['qualification'] == {'path':str(A/'COHORT_QUALIFICATION_MANIFEST.json'),
                                  'sha256':sha(A/'COHORT_QUALIFICATION_MANIFEST.json')} and
            m['implementation_sha256'] == implementation() and digest(implementation()) == CORE_SHA and
            m['profile_sha256'] == extension(), 'Unchanged kernel or admission fingerprint mismatch')
    support_execution=load(bound(q['execution_binding']))
    support_dependencies=load(bound(support_execution['dependency_inventory']))
    require(all(m['dependencies'].get(f)==h for f,h in support_dependencies.items()),
            'Complete certified native-runtime inventory not pinned for learner')
    for f,h in m['dependencies'].items(): require(sha(f) == h, 'Pinned runtime/implementation changed: '+f)
    require(all(m['dependencies'].get(f) == h for f,h in extension().items()), 'Profile sources not pinned')
    expected = schedule(m['subjects']); pref = expected['preflight'][0]
    imported = dict(pref, phase='QUALIFICATION_IMPORT_ONLY')
    require(m['plan'] == dict(expected,preflight=[imported],pilot_job_ids=[pref['job_id']]+expected['pilot_job_ids']) and
            len(expected['pilot_job_ids']) == 4 and len(expected['learning']) == 120 and
            all(j['seed']==101 for j in expected['learning'] if j['job_id'] in expected['pilot_job_ids']),
            'Exact four-arm pilot/120-member grid changed')
    require(m['planned_learning_runs'] == 120 and m['planned_comparisons'] == 90 and m['session_wall_seconds'] == 18000,
            'Finite study/session design changed')
    root=Path(m['output_root']);unit='string-isonoise-rq1-ivp256-pilot-001.service';cg='/system.slice/'+unit;base='/sys/fs/cgroup'+cg
    require(root==ROOT/'data/full-rq1-campaign-ivp256-case-study-v1-001' and root.resolve()==root and
            not root.is_symlink() and m['host_readiness_root']==str(ROOT/'data/full-rq1-campaign-ivp256-case-study-v1-001-readiness') and
            m['host_binding']==dict(service_unit=unit,control_group=cg,service_cgroup=base,
              controller_cgroup=base+'/controller',fixture_cgroup=base+'/fixture',service_uid=1000,
              leaf_cgroups={k:base+'/fixture/'+k for k in ('worker','call','evaluation')}), 'Private service/root changed')
    policy=load(bound(m['resource_policy']));validate_policy(policy)
    require(policy['learning_wall_seconds_per_run']==900 and policy['evaluation_wall_seconds_per_run']==120 and
            policy['verification_wall_seconds_per_run']==120 and policy['source_call_wall_seconds']==2 and
            policy['run_wall_seconds']==3600 and policy['service_seconds_per_job']==4500 and
            policy['aggregate_fixture_memory_bytes']==2147483648 and policy['aggregate_fixture_swap_bytes']==0 and
            policy['aggregate_fixture_max_pids']==32 and policy['concurrency']==1, 'Proposed learning limits changed')
    c=m['worker_contracts'][SUBJECT]
    from tools.full_rq1_campaign_v3.executor import SOURCE_KEYS
    upstream={str(Path(p).relative_to(m['upstream_root'])):h for p,h in m['dependencies'].items() if Path(p).is_relative_to(m['upstream_root'])}
    require(c==dict(source={k:v for k,v in q['subject'].items() if k in SOURCE_KEYS},
        training_sha256=q['training']['sha256'],validation_input_sha256=sorted(split.validation_ids),
        training_input_sha256=list(split.training_order),allowed_characters=q['subject']['allowed_characters'],
        resource_policy=m['resource_policy'],dependencies=m['dependencies'],upstream_sha256=upstream,host_binding=m['host_binding']),
        'Identity-only learner contract changed')
    require(q['dataset']['path'] not in c['dependencies'] and data['collection_verification']['path'] not in c['dependencies'] and
            not any(k in c for k in ('validation','validation_labels','validation_path')), 'Held-out labels/path enter worker contract')
    return m,policy


def personal(path,status,required_key,reference_key,expected_ref):
    a=load(path)
    if reference_key=='dataset':
        expected_confirmation=(f"I accept only the exact IVP 256-input length-separated validation dataset with canonical SHA-256 {expected_ref['sha256']}, containing 232 source-agreement PASS and 24 FAIL observations, bound to collection evidence inventory 3ba709c6717c3ececbc80c5c72198b1794f3510bd49b7683ce7d299b9d5ec99f; this does not authorize learning or historical result reuse.")
    else:
        expected_confirmation=(f"I approve and freeze only the one-subject native Grammar2Fix IVP cohort bound to qualification manifest {expected_ref['sha256']}, using the exact accepted 256-input length-separated validation dataset, original three-case training suite and protected seeds, 30 base seeds and four arms; this admits the existing verified source-preflight truth only and does not authorize learning or historical learning-result reuse.")
    require(a['required_confirmation']==expected_confirmation,'Acceptance wording not source/data bound')
    require(a['status']==status and a[reference_key]==expected_ref and a['execution_authorized'] is False and
            a.get('researcher_name') and re.fullmatch(r'\d{4}-\d{2}-\d{2}',a.get('review_date','')) and
            a.get('confirmation')==a[required_key], 'Separate exact dataset/cohort personal acceptance pending')
    return a


def authorize(manifest_path=MANIFEST,auth_path=AUTH,phase='PILOT',resume=False):
    require(Path(manifest_path)==MANIFEST and Path(auth_path)==AUTH and phase=='PILOT' and not resume,
            'Only this fresh finite corrective pilot exists; no FULL/resume/retry')
    m,p=bindings();q=load(bound(m['qualification']))
    personal(A/'DATASET_ACCEPTANCE_PENDING.json','APPROVED_IVP256_DATASET_ACCEPTANCE',
             'required_confirmation','dataset',q['dataset'])
    personal(A/'COHORT_ADMISSION_PENDING.json','APPROVED_ONE_SUBJECT_IVP256_COHORT_ONLY',
             'required_confirmation','qualification',m['qualification'])
    a=load(auth_path);phase_authority(m,a,sha(manifest_path),phase,p)
    require(a.get('resource_confirmation')==f"I approve the exact resource policy {m['resource_policy']['sha256']} for PILOT only." and
            a.get('host_setup_authorized') is True and a.get('session_id')=='session-ivp256-corrective-pilot-001' and
            a['session_job_limit']==5 and a['session_wall_seconds']==18000 and a.get('no_automatic_retry') is True,
            'Separate pilot resources, finite session or private host approval missing')
    require(not Path(m['output_root']).exists(), 'Fresh create-only pilot already started; no retry')
    return m,a,p


def verify_extension(m):
    actual,_=bindings();require(actual=={k:v for k,v in m.items() if not k.startswith('_')},'Frozen manifest changed')

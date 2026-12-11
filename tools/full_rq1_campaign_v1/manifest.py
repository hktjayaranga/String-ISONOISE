"""Data-driven schedules and exact phase authorization; no implied cohort or limits approval."""
from __future__ import annotations
import re
import os
from pathlib import Path
from .common import *
from .compatibility import query_support
from string_isonoise.randomness import derive_seed


def job_id(subject, seed, arm):
    return 'rq1-' + digest([subject, seed, arm])[:24]


def schedule(subjects):
    preflight, full = [], []
    for subject in sorted(subjects, key=lambda s: (FAMILIES.index(s['benchmark_family']), s['rank_in_family'])):
        sid = subject['canonical_identity']
        preflight.append({'job_id': job_id(sid, 0, 'PREFLIGHT'), 'phase': 'PREFLIGHT',
                          'subject': sid, 'family': subject['benchmark_family'], 'seed': 0,
                          'arm': 'PREFLIGHT', 'rate': 0.0, 'noise_seed': None})
        for seed in SEEDS:
            for arm, rate in ARMS:
                full.append({'job_id': job_id(sid, seed, arm), 'phase': 'LEARNING', 'subject': sid,
                             'family': subject['benchmark_family'], 'seed': seed, 'arm': arm, 'rate': rate,
                             'noise_seed': derive_seed(seed, 'rq1-online', sid, rate) if rate else None})
    representatives = {family: min((s for s in subjects if s['benchmark_family'] == family),
                                   key=lambda s: s['rank_in_family'])['canonical_identity']
                       for family in FAMILIES if any(s['benchmark_family'] == family for s in subjects)}
    pilot = [j['job_id'] for j in full if j['seed'] == 101 and
             representatives.get(j['family']) == j['subject']]
    return {'preflight': preflight, 'learning': full, 'pilot_job_ids': pilot}


def subject_preflight(subject, canonical):
    """Only objectively checked contracts enter executable schedules; no learning outcomes used."""
    require(subject['canonical_identity'] == canonical['canonical_identity'] and
            subject['benchmark_family'] in FAMILIES and
            subject['rank_in_family'] == canonical['rank_in_family'], 'Subject/rank mismatch')
    for key in ('buggy_program_path', 'golden_program_path', 'buggy_sha256', 'golden_sha256',
                'original_test_suite_path', 'original_test_suite_sha256'):
        require(subject[key] == canonical[key], 'Canonical source/suite identity changed')
    for role in ('buggy', 'golden'):
        require(sha(subject[role + '_program_path']) == subject[role + '_sha256'], 'Source changed')
    from .compatibility import suite_sha256
    require(suite_sha256(subject) == subject['original_test_suite_sha256'], 'Original suite changed')
    for key in ('training', 'validation', 'validation_acceptance', 'domain_approval', 'envelope_config'):
        bound(subject[key])
    training = load(subject['training']['path'])
    data = load(subject['validation']['path'])
    approval = load(subject['validation_acceptance']['path'])
    domain_approval = load(subject['domain_approval']['path'])
    require(subject.get('configuration_identity') == digest([subject['buggy_sha256'],subject['golden_sha256'],subject['original_test_suite_sha256']]),
            'Configuration identity is not source/reference/suite bound')
    require(approval.get('status') in {'APPROVED_VALIDATION_DATASET_ACCEPTANCE', 'ACCEPTED_VALIDATION'} and
            approval.get('dataset_sha256') == subject['validation']['sha256'] and
            approval.get('researcher_name') and approval.get('review_date') and approval.get('confirmation'),
            'Validation acceptance missing')
    require(domain_approval.get('status') == 'APPROVED_RQ1_SOURCE_CONTRACT' and
            domain_approval.get('canonical_identity') == subject['canonical_identity'] and
            domain_approval.get('domain') == subject['domain'] and
            domain_approval.get('output_contract') == subject['output_contract'] and
            domain_approval.get('source_sha256') == {'buggy': subject['buggy_sha256'], 'golden': subject['golden_sha256']} and
            domain_approval.get('training_sha256') == subject['training']['sha256'] and
            domain_approval.get('envelope_config_sha256') == subject['envelope_config']['sha256'] and
            domain_approval.get('researcher_name') and domain_approval.get('confirmation'),
            'Exact source-domain/output approval missing')
    if subject['benchmark_family']=='QuixBugs':
        require(subject['python_function'] == subject['subject_identifier'] and subject['python_return_type'] in {'bool','int','str'} and
                sha(subject['python_execution']['interpreter_path']) == subject['python_execution']['interpreter_sha256'],
                'Python execution contract not pinned')
    else:
        require(sha(subject['c_execution']['compiler_path'])==subject['c_execution']['compiler_sha256'], 'C compiler changed')
    support = query_support(subject['domain'])
    require(support['status'] == 'ALPHABET_COVERS_PINNED_FUZZERS',
            'Known native generated-query alphabet/domain conflict requires prior scientific decision')
    from tools.full_rq1_stage_c3_v1.contract import FrozenSplit
    from tools.full_rq1_collision_v2.envelope import derive_exclusions
    values = [tuple(row[0]) for row in training['cases']]
    from .training import original_cases
    expected=[tuple(row[0]) for row in original_cases(canonical)]
    require(values==expected and training.get('original_suite_sha256')==canonical['original_test_suite_sha256'],
            'Frozen training-only case order/identities differ from canonical suite snapshot')
    require(set(subject['allowed_characters']) >= set().union(*(set(c['alphabet']) for c in subject['domain']['components'])),
            'Oracle serialization cannot represent the approved domain')
    require(values and len(training['cases']) <= subject['maximum_prescan_inputs'], 'Training pre-scan bound exceeded')
    protected = values[0]  # Identity-only split construction; actual f is selected from verified pre-scan truth per seed.
    split = FrozenSplit(data['validation'], values, protected)
    config = load(subject['envelope_config']['path'])
    require(config['canonical_subject'] == subject['canonical_identity'] and config['domain'] == subject['domain'] and
            config['output_contract'] == subject['output_contract'] and
            config['source_sha256'] == {'buggy': subject['buggy_sha256'], 'golden': subject['golden_sha256']} and
            config['training_inputs'] == [list(v) for v in values], 'Envelope/training/source binding mismatch')
    require({tuple(v) for v in config['original_suite_inputs']}==set(expected) and
            config['planned_prescan_inputs']==[list(v) for v in values] and
            {tuple(v) for v in config['protected_seed_candidates']}==set(values), 'Incomplete original/pre-scan/possible-seed exclusion union')
    require(not derive_exclusions(config, [row['input'] for row in data['validation']])['excluded'],
            'Validation intersects original/training/protected/query envelope')
    require(data.get('output_contract') == subject['output_contract'] and
            data.get('source_sha256') == config['source_sha256'], 'Validation label/source contract mismatch')
    # A verifier receipt cannot certify eligibility by assertion: bind its executable verifier and exact raw inventory.
    from .verification import verify_validation
    verify_validation(subject, data)
    return split


def create(subjects, output_root, policy_ref, dependencies, upstream_root):
    require(sha(RANKED) == RANKED_SHA and sha(UNIVERSE) == UNIVERSE_SHA, 'Canonical frame changed')
    ranked = load(RANKED)['ranked_candidates']
    counts = {f: sum(s['benchmark_family'] == f for s in subjects) for f in FAMILIES}
    require(all(count == 3 for count in counts.values()) and len(subjects) == 12, 'Final cohort must be 3/3/3/3 independently eligible subjects')
    require(len({s['canonical_identity'] for s in subjects}) == 12, 'Duplicate cohort identity')
    for s in subjects:
        canonical = next((r for r in ranked[s['benchmark_family']] if r['canonical_identity'] == s['canonical_identity']), None)
        require(canonical is not None, 'Subject outside canonical frame')
        canonical=dict(canonical,benchmark_family=s['benchmark_family'])
        subject_preflight(s, canonical)
        predecessors = [r for r in ranked[s['benchmark_family']] if r['rank_in_family'] < s['rank_in_family'] and
                        r['canonical_identity'] not in {x['canonical_identity'] for x in subjects}]
        decisions = s.get('rank_frontier_decisions', [])
        require({d['canonical_identity'] for d in decisions} == {r['canonical_identity'] for r in predecessors}, 'Higher-ranked unresolved subject cannot be bypassed')
        for decision in decisions:
            evidence = load(bound(decision['approval']))
            require(evidence.get('canonical_identity') == decision['canonical_identity'] and
                    evidence.get('status') == 'APPROVED_PROSPECTIVE_INELIGIBILITY' and evidence.get('confirmation'),
                    'Unapproved rank-frontier exclusion')
    root = Path(output_root)
    require(root.is_absolute() and root.parent == ROOT / 'data' and root.name.startswith('full-rq1-campaign-') and not root.exists(), 'Create-only campaign output scope invalid')
    bound(policy_ref)
    for path, digest_sha in dependencies.items():
        require(sha(path) == digest_sha, 'Pinned dependency changed')
    from .dependencies import pinned_dependencies,UPSTREAM
    require(Path(upstream_root)==UPSTREAM and
            all(dependencies.get(path)==value for path,value in pinned_dependencies().items()),
            'Complete pinned learner/runtime dependency list required')
    plan = schedule(subjects)
    from .executor import SOURCE_KEYS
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
            'upstream_sha256':{str(Path(path).relative_to(upstream_root)):v for path,v in dependencies.items() if Path(path).is_relative_to(upstream_root)}}
    service_unit = 'string-isonoise-rq1-campaign-v1.service'
    cg = '/system.slice/' + service_unit
    base = '/sys/fs/cgroup' + cg
    return {'schema': 'complete-rq1-campaign-v1', 'status': 'PENDING_CAMPAIGN_RESEARCHER_AUTHORIZATION',
            'candidate_frame_sha256': UNIVERSE_SHA, 'ranked_metadata_sha256': RANKED_SHA,
            'subjects': subjects, 'family_counts': counts, 'plan': plan,
            'planned_learning_runs': len(plan['learning']), 'planned_comparisons': 1080,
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


def authorize(manifest_path, auth_path, phase, resume=False):
    m = load(manifest_path); a = load(auth_path)
    require(m.get('schema') == 'complete-rq1-campaign-v1' and m.get('planned_learning_runs') == 1440 and
            m.get('candidate_frame_sha256') == UNIVERSE_SHA and sha(UNIVERSE) == UNIVERSE_SHA and
            m.get('ranked_metadata_sha256') == RANKED_SHA and sha(RANKED) == RANKED_SHA,
            'Final canonical cohort manifest is not executable')
    require(m['implementation_sha256'] == implementation(), 'Campaign implementation changed')
    require(len(m['subjects']) == 12 and len({s['canonical_identity'] for s in m['subjects']}) == 12 and
            {f:sum(s['benchmark_family'] == f for s in m['subjects']) for f in FAMILIES} == {f:3 for f in FAMILIES},
            'Final cohort family/identity accounting changed')
    regenerated = create(m['subjects'], m['output_root'], m['resource_policy'], m['dependencies'], m['upstream_root']) if not Path(m['output_root']).exists() else None
    if regenerated is None:
        # Revalidate every subject and rank decision on resume without requiring an absent output root.
        # A name is chosen deterministically; no directory is created by create().
        check_root = ROOT/'data'/('full-rq1-campaign-binding-check-' + sha(manifest_path)[:24])
        regenerated = create(m['subjects'], str(check_root), m['resource_policy'], m['dependencies'], m['upstream_root'])
    for key in ('plan','family_counts','host_binding','python_path','planned_comparisons','planned_learning_runs','worker_contracts'):
        require(m[key] == regenerated[key], 'Regenerated campaign binding changed: ' + key)
    for path, fingerprint in m['dependencies'].items():
        require(sha(path) == fingerprint, 'Shared dependency changed')
    policy = load(bound(m['resource_policy']))
    validate_policy(policy)
    if any(s['benchmark_family'] != 'QuixBugs' for s in m['subjects']):
        require(policy.get('c_sanitizer_resource_contract')=='APPROVED_CALIBRATED',
                'Campaign-wide C sanitizer/address-space decision missing; no source attempts permitted')
        require(type(policy.get('c_diagnostic_address_space_bytes')) is int and
                policy['c_diagnostic_address_space_bytes']>=policy['per_process_address_space_bytes'],
                'Separate C diagnostic virtual address-space limit is not approved')
        calibration=load(bound(policy['c_calibration_receipt']))
        require(calibration.get('status')=='VERIFIED_DISPOSABLE_C_DIAGNOSTIC_CONTAINMENT' and
                calibration.get('resource_values_sha256')==digest({k:v for k,v in policy.items() if k not in {'c_calibration_receipt','c_sanitizer_resource_contract'}}),
                'C diagnostic resource calibration not verified')
    require(policy['concurrency'] == 1 and policy['aggregate_fixture_memory_bytes'] <= 2147483648,
            'Laptop concurrency/memory contract changed')
    require(a.get('status') == 'APPROVED_CAMPAIGN_PHASE' and a.get('manifest_sha256') == sha(manifest_path) and
            a.get('implementation_list_sha256') == digest(m['implementation_sha256']) and
            a.get('resource_policy_sha256') == m['resource_policy']['sha256'] and
            a.get('output_root')==m['output_root'] and
            a.get('worker_contracts_sha256')=={s:digest(c) for s,c in m['worker_contracts'].items()} and
            a.get('phase') == phase and a.get('researcher_name') and
            re.fullmatch(r'\d{4}-\d{2}-\d{2}', a.get('review_date', '')) and
            a.get('confirmation') == f"I authorize only the exact {phase} jobs and resource policy bound to campaign manifest {sha(manifest_path)}; no automatic retry or scientific changes.",
            'Separate campaign phase authorization absent')
    allowed = ([j['job_id'] for j in m['plan']['preflight']] if phase == 'PREFLIGHT' else
               m['plan']['pilot_job_ids'] if phase == 'PILOT' else [j['job_id'] for j in m['plan']['learning']] if phase == 'FULL' else [])
    require(allowed and a.get('permitted_job_ids') == allowed and
            a.get('session_job_limit', 0) > 0 and a.get('session_job_limit', 0) <= len(allowed) and
            re.fullmatch(r'session-[a-z0-9-]+', a.get('session_id', '')),
            'Phase scope/session bound changed')
    require(type(a.get('session_wall_seconds')) in (int,float) and
            policy['run_wall_seconds'] <= a['session_wall_seconds'] <= policy['service_seconds_per_job'] * a['session_job_limit'],
            'Finite session deadline missing/too large')
    require(m['python_path'] in m['dependencies'] and m['dependencies'][m['python_path']] == sha(m['python_path']),
            'Python executable not pinned')
    if phase in {'PILOT','FULL'}:
        from .ledger import replay
        terminals={r['job_id']:r for r in replay(Path(m['output_root'])/'outcomes.jsonl') if r['event']=='TERMINAL'}
        require(all(terminals.get(j['job_id'],{}).get('status')=='VERIFIED_PREFLIGHT' for j in m['plan']['preflight']),
                'All 12 source preflights must independently verify before any learning phase')
        from .verification import verify_campaign
        verify_campaign(m,m['output_root'],policy)
    return m, a, policy


def validate_policy(policy):
    """No defaults for real execution; all values must be bound to researcher approval."""
    keys = ('learning_wall_seconds_per_run','evaluation_wall_seconds_per_run','verification_wall_seconds_per_run','run_wall_seconds',
            'source_call_wall_seconds','compiler_wall_seconds','cleanup_grace_seconds',
            'per_process_address_space_bytes','aggregate_fixture_memory_bytes','aggregate_fixture_max_pids',
            'output_cap_bytes','file_cap_bytes','worker_cpu_soft_seconds','worker_cpu_hard_seconds',
            'evaluation_cpu_soft_seconds','evaluation_cpu_hard_seconds','source_call_cpu_soft_seconds',
            'verification_cpu_soft_seconds','verification_cpu_hard_seconds',
            'source_call_cpu_hard_seconds','compiler_cpu_soft_seconds','compiler_cpu_hard_seconds',
            'minimum_free_disk_bytes','maximum_run_evidence_bytes','service_seconds_per_job','readiness_max_age_seconds')
    require(all(type(policy.get(k)) in (int,float) and policy[k] > 0 for k in keys), 'Finite resource field missing')
    require(policy.get('concurrency') == 1 and policy.get('aggregate_fixture_swap_bytes') == 0 and
            type(policy.get('shared_failure_subject_threshold')) is int and policy['shared_failure_subject_threshold']>=2 and
            policy['aggregate_fixture_memory_bytes'] <= 2147483648 and
            policy['run_wall_seconds'] >= policy['learning_wall_seconds_per_run'] + policy['evaluation_wall_seconds_per_run'] + policy['verification_wall_seconds_per_run'] and
            policy['service_seconds_per_job'] >= policy['run_wall_seconds'], 'Resource isolation/deadline inconsistency')
    for stem in ('worker','evaluation','verification','source_call','compiler'):
        require(policy[stem+'_cpu_soft_seconds'] <= policy[stem+'_cpu_hard_seconds'], 'CPU limit ordering invalid')

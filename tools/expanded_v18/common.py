"""Exact V18 prospective scope, derived from preserved approved inputs."""
from pathlib import Path
from tools.expanded_v13.common import ROOT, LOCAL_REVIEW, CANONICAL, CANDIDATE, DISPOSABLE, read, sha, digest, create, append, strict_read, rows, files, key
from tools.expanded_v16 import common as previous

OUT=ROOT/'assessments/cohort-decision-continuation-v18-20261105'
REVIEW=OUT/'RESEARCHER_APPROVAL_PENDING.json'
PRIOR_AUTH=previous.REVIEW
PRIOR_ROOT=previous.PRIOR_ROOT
SECOND_ROOT=previous.OUTPUT
OUTPUT=ROOT/'data/expanded-production-candidates-v11/v16-1-83-candidate-continuation-003'
VERSION='16.1.0'
TOTAL=83
CONFIGURATIONS=78
REUSED=9
FRESH=74
PENDING='PENDING_RESEARCHER_APPROVAL'
CONFIRMATION='I approve the V18 83-subject amendment and candidate continuation only.'
COHORT=OUT/'exact_cohort_PROPOSED.json'
SPLIT=OUT/'exact_split_PROPOSED.json'
SCIENCE_FILES=dict(cohort=COHORT.name,split=SPLIT.name,analysis_policy='analysis_policy_PROPOSED.json',
    unit_manifest='unit_manifest_NOT_AUTHORIZED.json',noise_plan='noise_plan_PROPOSED.json',
    domains='source_domain_policy_PROPOSED.json',deferrals='deferrals_PROPOSED.json',
    adjudication='24_subject_adjudication.json',initialization='initialization_identity_checks.json',
    blank_queries='blank_query_identity_checks.json',risk_review='remaining_risk_review.json',amendment='SCIENTIFIC_AMENDMENT_PENDING.md',
    preservation='prior_state_snapshot.json',continuation='continuation_plan_PENDING.json')


def derive_science():
    import copy
    original,splits=previous.inventory()
    adjudicated=strict_read(OUT/'24_subject_adjudication.json')['subjects']
    initialization=strict_read(OUT/'initialization_identity_checks.json')['subjects']
    blank=strict_read(OUT/'blank_query_identity_checks.json')['subjects']
    if len(blank)!=71 or any(r['status']!='DETECTED_UNINITIALIZED_VALUE_USE' for r in blank):raise ValueError('Missing blank-query diagnostics')
    if len(adjudicated)!=24 or len(initialization)!=29 or any(r['status']!='DETECTED_UNINITIALIZED_VALUE_USE' for r in initialization):
        raise ValueError('Missing individually verified adjudication evidence')
    deferred={('Codeflaws','124-C-bug-5745829-5746012')}
    deferred|={tuple(r['subject']) for r in adjudicated if r['recommendation']=='DEFER'}
    deferred|={tuple(r['subject']) for r in initialization}
    deferred|={tuple(r['subject']) for r in blank}
    amended={tuple(r['subject']) for r in adjudicated if r['recommendation']=='RETAIN_WITH_D2_SPLIT_AND_FAIL_CLOSED_DOMAIN_APPROVAL'}
    if len(deferred)!=112 or len(amended)!=13:raise ValueError('Different deferral/retention adjudication')
    subjects=[s for s in original if key(s) not in deferred]
    if len(subjects)!=TOTAL:raise ValueError('Different population')
    domains={s[1]:dict(min_bytes=1,max_bytes=99,min_ascii=33,max_ascii=126,
        invalid_action='ABORT_UNLABELLED_NO_SKIP_NO_RETRY',echo_option_rejection='UNCHANGED') for s in sorted(amended)}
    import re
    observed_review={tuple(r['subject']):r for r in strict_read(ROOT/'assessments/source-domain-closure-v17-20261105/final_remaining_185_domain_inventory.json')['subjects']}
    preserved_bounds={'113-A-bug-683826-683913':('gets',200000),'113-A-bug-691902-691903':('gets',100001),
        '118-A-bug-18109879-18109907':('gets',110),'118-A-bug-18174609-18174835':('scanf',105),
        '118-A-bug-18174643-18174835':('scanf',105),'118-A-bug-18174652-18174835':('scanf',105),
        '118-A-bug-18174751-18174835':('scanf',105),'118-A-bug-18294639-18294683':('scanf',101)}
    for subject in subjects:
        sid=subject['subject_identifier']
        if sid in domains or subject['benchmark_family']=='QuixBugs':continue
        texts=[]
        for role in ('buggy','golden'):
            text=Path(subject[role+'_program_path']).read_text(errors='replace')
            text=re.sub(r'/\*.*?\*/','',text,flags=re.S);text=re.sub(r'//[^\n]*','',text)
            texts.append(text)
        rules=set()
        for finding in observed_review.get(key(subject),{}).get('findings',[]):
            if finding['kind']=='UNBOUNDED_STRING_READ':
                rules.add(('scanf' if finding['statement'].startswith('scanf') else 'gets',finding['capacity_bytes']))
        if sid in preserved_bounds:rules.add(preserved_bounds[sid])
        if rules:
            domains[sid]=dict(mode='KNOWN_STRING_READ_BOUNDS',reads=[dict(function=fn,capacity_bytes=cap) for fn,cap in sorted(rules)],
                invalid_action='ABORT_UNLABELLED_NO_SKIP_NO_RETRY',echo_option_rejection='UNCHANGED')
    selected=[]
    for s in subjects:
        split=copy.deepcopy(splits[key(s)])
        if key(s) in amended:
            from tools.expanded_v7.packaging import source_input
            split['validation']=[r for r in split['validation'] if source_domain(source_input(r),domains[s['subject_identifier']])]
        selected.append(split)
    return subjects,selected,deferred,domains


def source_domain(value,policy):
    if policy.get('mode')=='KNOWN_STRING_READ_BOUNDS':
        if not isinstance(value,(list,tuple)) or len(value)!=1 or type(value[0]) is not str:return False
        for rule in policy['reads']:
            tokens=value[0].split() if rule['function']=='scanf' else [value[0].split('\n',1)[0]]
            if not tokens or any(len(t.encode('utf-8'))>=rule['capacity_bytes'] for t in tokens):return False
        return True
    return (isinstance(value,(list,tuple)) and len(value)==1 and type(value[0]) is str
        and policy['min_bytes']<=len(value[0].encode('utf-8'))<=policy['max_bytes']
        and all(policy['min_ascii']<=ord(c)<=policy['max_ascii'] for c in value[0]))


def inventory():
    subjects=strict_read(COHORT)['subjects'];splits={key(r):r for r in strict_read(SPLIT)['subjects']}
    if len(subjects)!=TOTAL or len({key(s) for s in subjects})!=TOTAL or set(splits)!={key(s) for s in subjects}:
        raise ValueError('Wrong exact V18 population/split')
    return subjects,splits


def safe_disposable(path):
    p=Path(path).resolve()
    if not p.is_relative_to(Path('/tmp')) and not p.is_relative_to(OUT/'disposable'):raise ValueError('Unsafe disposable namespace')
    return p


def safe_audit(path):
    p=Path(path).resolve()
    if not p.is_relative_to(OUT/'independent_candidate_audits'):raise ValueError('Wrong independent audit namespace')
    return p


def expected_plan():
    subjects,_,deferred,_=derive_science()
    prior=strict_read(previous.OUT/'production_continuation_run_001/partial_production_verification_report.json')
    completed={tuple(r['subject']):r for r in prior['packages']}
    if len(completed)!=REUSED or set(completed)&deferred:raise ValueError('Preserved population changed')
    return dict(schema_version=18,status='PROPOSED_PENDING_RESEARCHER_APPROVAL',scope=CANDIDATE,
        subject_count=TOTAL,output=str(OUTPUT),reuse=[dict(subject=list(key(s)),package=completed[key(s)]['package'],
            manifest_sha256=completed[key(s)]['manifest_sha256']) for s in subjects if key(s) in completed],
        remaining=[list(key(s)) for s in subjects if key(s) not in completed],prior_approval=dict(path=str(PRIOR_AUTH),sha256=sha(PRIOR_AUTH)),
        old_failed_attempt_access='READ_ONLY_NEVER_RETRY',max_concurrent_subjects=1,clean_generation_seed=17,
        automatic_retry=False,resume='Explicit completed-package reuse only; failed or incomplete campaigns never rerun',
        dataset_manifest='dataset_candidates_83_NOT_APPROVED.json',final_execution_authorized=False)


def decisions():
    return [dict(id='D1',choice='Retain 83 archive-derived identities and 78 configurations: retain 13 buffer-only cases with prospective split amendments; defer 124C, 11 unsafe-query cases, 29 protected-input and 71 whitespace-query uninitialized-value cases. Preserve five prior deferrals; plan 7,470 conditional units.'),
        dict(id='D2',choice='Preserve retained training inputs, protected seeds and labels. Remove 53 unsafe validation identities only for 13 named subjects; enforce their 1..99-byte ASCII 33..126 domain and recorded buffer/conversion preconditions for other bounded C string readers by aborting unlabelled, never skipping or modifying queries. Preserve other splits and disclose 43 residual potential risks and contest-domain extrapolation.'),
        dict(id='D6',choice='Reuse nine immutable producer-14.0.0/15.0.0 packages; generate only 74 remaining subjects with generator 16.1.0 in the exact new namespace and unchanged generation resources. Preserve both failed attempts and stop without retry/overwrite. Retain N=30/D=22, 90 noise assignments, corrected metrics, equal actual trusted queries and configuration-aware analysis.')]

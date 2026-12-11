from pathlib import Path
from tools.expanded_v13.common import (
    ROOT, LOCAL_REVIEW, CANONICAL, CANDIDATE, DISPOSABLE,
    read, sha, digest, create, append, strict_read, rows, files, key,
)

OUT = ROOT/'assessments/cohort-195-continuation-v16-20261105'
PRIOR_AUTH = LOCAL_REVIEW/'RESEARCHER_APPROVAL.json'
PRIOR_RUN = LOCAL_REVIEW/'production_generation_run_001'
PRIOR_ROOT = ROOT/'data/expanded-production-candidates-v11/v14-0-196-candidate-generation-001'
OUTPUT = ROOT/'data/expanded-production-candidates-v11/v15-0-195-candidate-continuation-002'
DEFERRED = ('Codeflaws','118-A-bug-18282023-18282195')
COHORT = OUT/'exact_cohort_195_PENDING.json'
SPLIT = OUT/'exact_split_195_PENDING.json'
REVIEW = OUT/'RESEARCHER_APPROVAL_195_PENDING.json'
PENDING = 'PENDING_RESEARCHER_APPROVAL'
CONFIRMATION = 'I approve the 195-subject amendment and candidate continuation only.'


def inventory():
    subjects = strict_read(COHORT)['subjects']
    splits = {key(r):r for r in strict_read(SPLIT)['subjects']}
    if len(subjects)!=195 or len(splits)!=195 or len({key(s) for s in subjects})!=195:
        raise ValueError('Exactly 195 unique retained subjects required')
    if {key(s) for s in subjects}!=set(splits) or DEFERRED in splits:
        raise ValueError('Wrong amended population')
    return subjects,splits


def safe_disposable(path):
    p=Path(path).resolve()
    if not p.is_relative_to(Path('/tmp')) and not p.is_relative_to(OUT/'disposable'):
        raise ValueError('Disposable continuation output outside designated namespace')
    return p


def safe_audit(path):
    p=Path(path).resolve()
    if not p.is_relative_to(OUT/'independent_candidate_audits'):
        raise ValueError('Candidate audit requires its separately designated namespace')
    return p


def _identity(row):
    return (row.get('benchmark_family',row.get('family')),
            row.get('subject_identifier',row.get('subject_id')))


def expected_science():
    """Derive the sole allowed delta from original immutable scientific proposals."""
    import copy
    original=read(CANONICAL)['bindings']
    result={}
    for name,field in (('cohort','subjects'),('split','subjects'),
                       ('input_fingerprints','subjects'),('source_fingerprints','subjects'),
                       ('unit_manifest','units')):
        value=copy.deepcopy(read(original[name]['path']))
        value[field]=[r for r in value[field] if _identity(r)!=DEFERRED]
        if name=='cohort':
            value['subject_count']=195
            value['subject_exclusions_pending_researcher_approval'].append(DEFERRED[1])
            value['population_rule']='Original approved 196 identities minus only the named source-undefined 118A identity; no model-performance selection'
        if name=='source_fingerprints':value.update(subject_count=195,configurations=127)
        if name=='unit_manifest':value['population']=195
        result[name]=value
    analysis=copy.deepcopy(read(original['analysis_policy']['path']))
    analysis.update(population=195,configurations=127)
    result['analysis_policy']=analysis
    result['noise_plan']=dict(subject_count=195,planned_assignments=17550,
        requested_rates=[.05,.1,.2],base_seeds=[101*i for i in range(1,31)],
        assignments_per_subject=90,reused_subjects=7,fresh_subjects=188,
        scope='PLANNED_NOISE_REPLAY_NOT_FINAL_EXPERIMENT_EXECUTION',
        frozen_parameters=original['parameters'],
        count_rule='max(1, round(requested_rate * mutable_count)); existing Python rounding',
        protection='Initial f and every input serializing to fmin excluded',
        infeasible='UNLABELLED_INCOMPLETE_STOP_NO_RETRY',
        report='Requested rate, actual flips, mutable/all-training fractions, aliases and repeated selections')
    return result


SCIENCE_FILES=dict(cohort='exact_cohort_195_PENDING.json',split='exact_split_195_PENDING.json',
    input_fingerprints='active_input_fingerprints_195_PENDING.json',
    source_fingerprints='source_fingerprints_195_PENDING.json',
    unit_manifest='unit_manifest_17550_NOT_AUTHORIZED.json',
    analysis_policy='analysis_policy_195_PENDING.json',noise_plan='noise_plan_195_PENDING.json')


def decisions():
    return [dict(id='D1',choice='Defer only Codeflaws:118-A-bug-18282023-18282195; retain 195 archive identities, the four earlier deferrals, 127 original configurations and 17,550 conditional units.'),
        dict(id='D2',choice='Remove only the deferred subject from the active split/input bindings; retain every other subject input, protected seed, label and split unchanged. No new input domain, filtering, truncation or relabelling.'),
        dict(id='D6',choice='Reuse the seven verified immutable run-001 packages with their original producer approvals; generate only the 188 unattempted identities in the new namespace. Retain exact resources, noise, equal-query, metric and statistical policies with 195/127 denominators. Stop on failure; no retry or overwrite of incomplete attempts.')]


def expected_deferrals():
    binding=read(CANONICAL)['bindings']['cohort'];old=read(binding['path'])
    target=next(s for s in old['subjects'] if key(s)==DEFERRED)
    failure=PRIOR_ROOT/'subjects/007-ddb1c185053344071243/generation_failure.json'
    return dict(status=PENDING,original_four_preserved=old['subject_exclusions_pending_researcher_approval'],
        original_cohort=binding,new_deferral=dict(subject=target,
            reason='Both C implementations have char[100] and undefined execution at the original 100-character boundary; a Latin-only restriction conflicts with 15 of 42 frozen Grammar2Fix generation queries.',
            not_based_on_model_performance=True,failed_attempt=dict(path=str(failure),sha256=sha(failure)),
            scientific_scope='Prospective deferral only; original labels, source code, failed data and historical cohort records remain unchanged.'))


def expected_plan():
    prior=read(PRIOR_RUN/'production_evidence_verification_report.json')
    old_subjects=read(read(CANONICAL)['bindings']['cohort']['path'])['subjects']
    retained=[s for s in old_subjects if key(s)!=DEFERRED]
    completed={tuple(r['subject']):r for r in prior['verified_packages']}
    reused=[dict(subject=list(key(s)),package=completed[key(s)]['package'],
        manifest_sha256=completed[key(s)]['package_manifest_sha256'],producer_version='14.0.0')
        for s in retained if key(s) in completed]
    remaining=[list(key(s)) for s in retained if key(s) not in completed]
    if len(reused)!=7 or len(remaining)!=188:raise ValueError('Unexpected prior population accounting')
    return dict(schema_version=15,status='PROPOSED_PENDING_RESEARCHER_APPROVAL',
        scope=CANDIDATE,output=str(OUTPUT),subject_count=195,reuse=reused,remaining=remaining,
        prior_approval=dict(path=str(PRIOR_AUTH),sha256=sha(PRIOR_AUTH)),
        prior_output=str(PRIOR_ROOT),deferred_subject=list(DEFERRED),
        old_failed_attempt_access='READ_ONLY_NEVER_RETRY',max_concurrent_subjects=1,
        clean_generation_seed=17,automatic_retry=False,
        resume='Explicit only; revalidate complete packages; any incomplete or failed claim stops without reexecution',
        dataset_manifest='dataset_candidates_195_NOT_APPROVED.json',
        final_execution_authorized=False)

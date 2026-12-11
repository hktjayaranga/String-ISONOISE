"""Publish a proposed, unapproved V11 cohort from recorded disposable evidence.

No benchmark or final unit is executed by this module. All outputs are create-only.
The prospective population rule uses completion under one finite resource policy;
it never reads model scores to select subjects.
"""
from collections import Counter
import csv
import json
from .common import *

LABEL_CODE='123-A-bug-1869815-1869826'
LABEL_CHECKSUM=('checksum/a0e3fdae706d528dcf146cbad986ba9fd834440a7b500e32f04fad073e955a46e481c713ee118432f3fd5dfa1a63fc1caefd648a56a389e40e6362dfd51625b0/005')
MEMORY_IDS=['393-A-bug-13915086-13915488','393-A-bug-14052177-14052206','41-C-bug-10643130-10643148']
SUBJECT_FIELDS=('benchmark_family','subject_identifier','language','buggy_program_path',
 'golden_program_path','original_test_suite_path','buggy_sha256','golden_sha256',
 'original_suite_sha256','original_paper_membership','protected_failing_input')


def put(name,value):
    create(OUT/name,value)
    return OUT/name


def write_text(name,value):
    path=OUT/name
    with path.open('x',encoding='utf-8') as file:file.write(value.rstrip()+'\n')
    return path


def family_counts(rows):return dict(sorted(Counter(s['benchmark_family'] for s in rows).items()))


def configurations(rows):
    return len({configuration(s) for s in rows})


def result_status(directory):
    p=Path(directory)/'result.json'
    return read(p) if p.exists() else None


def main():
    baseline=read(V10/'updated_technical_compatibility_matrix_200.json')
    original=read(COHORT);splits=read(SPLIT)
    gc=read(OUT/'three_memory_execution_results.json')['subjects']
    counted=read(OUT/'exact_count_target_execution_results.json')['subjects']
    dispatch=read(OUT/'final_dispatch_integration_results.json')
    assert len(baseline['subjects'])==len(original['subjects'])==len(splits['subjects'])==200
    assert [s['subject_id'] for s in gc]==MEMORY_IDS
    assert [s['subject_id'] for s in counted]==MEMORY_IDS
    assert dispatch['status']=='PASS'
    assert read(OUT/'three_target_feature_tree_prediction_equivalence.json')['status']=='PASS'
    if any(x['status'] not in ('COMPLETED','TIMEOUT','PROCESS_FAILED','FAILED') for x in gc+counted):
        raise ValueError('Incomplete target execution evidence')
    for x in gc+counted:
        for name in ('worker.log','failure_traceback.log'):
            p=Path(x['output'])/name
            if p.exists() and 'MemoryError' in p.read_text(errors='replace'):
                raise ValueError('A memory failure remains in a V11 control')
    # Use one uniform implementation, choosing the one that completed more cases.
    # A tie favours the smaller GC-only change. No efficacy metric is considered.
    selected='EXACT_DOCUMENT_COUNT_REPLAY_GC' if sum(x['status']=='COMPLETED' for x in counted)>sum(x['status']=='COMPLETED' for x in gc) else 'GC_ONLY'
    comparisons=[]
    for a,b in zip(gc,counted):
        if a['status']==b['status']=='COMPLETED':
            first=Path(a['output']);second=Path(b['output'])
            comparisons.append(dict(subject_id=a['subject_id'],
              raw_exactly_equal=read(first/'raw_evidence_bundle.json')==read(second/'raw_evidence_bundle.json'),
              trace_exactly_equal=read(first/'trace.json')==read(second/'trace.json'),
              first_output=str(first),second_output=str(second)))
    put('completed_affected_subject_equivalence.json',dict(comparisons=comparisons,
        status='PASS' if comparisons and all(x['raw_exactly_equal'] and x['trace_exactly_equal'] for x in comparisons) else 'NOT_VERIFIED',
        note='Only complete matched attempts can support whole-unit comparison; timeout partial states are not equal completed results.'))
    if selected=='EXACT_DOCUMENT_COUNT_REPLAY_GC' and comparisons and any(not x['raw_exactly_equal'] or not x['trace_exactly_equal'] for x in comparisons):
        raise ValueError('Count-replay whole-unit equivalence failed; no optimizer selection permitted')
    active=counted if selected=='EXACT_DOCUMENT_COUNT_REPLAY_GC' else gc
    target={x['subject_id']:x for x in active}
    completed={sid for sid,x in target.items() if x['status']=='COMPLETED'}
    excluded={LABEL_CODE,LABEL_CHECKSUM}|(set(MEMORY_IDS)-completed)
    original_keys={(s['benchmark_family'],s['subject_identifier']) for s in original['subjects']}
    assert len(original_keys)==200 and {s['subject_id'] for s in baseline['subjects']}=={s['subject_identifier'] for s in original['subjects']}
    retained=[s for s in original['subjects'] if s['subject_identifier'] not in excluded]
    assert len(retained)==195+len(completed)
    old_aliases=[s['subject_identifier'] for s in original['subjects'] if len({r['realized_flips'] for r in s['requested_realized_noise_rates']})<3]
    put('historical_noise_alias_reconciliation.json',dict(original_200_preflight_alias_count=len(old_aliases),
        retained_proposal_preflight_alias_count=len(set(old_aliases)-excluded),
        excluded_preflight_aliases=sorted(set(old_aliases)&excluded),
        production_aliases='NOT_YET_OBSERVED_VERIFY_EVERY_FRESH_EVIDENCE_SEED'))
    cohort=dict(status='PROPOSED_PENDING_RESEARCHER_APPROVAL',provenance='ARCHIVE_DERIVED',
        original_200_manifest=str(COHORT),original_200_sha256=sha(COHORT),
        population_rule='195 V10 completed plus V11 targets completed under one selected 900-second resource mode; no model-performance selection',
        resource_mode=selected,subject_count=len(retained),
        subject_exclusions_pending_researcher_approval=sorted(excluded),
        subjects=[{k:s[k] for k in SUBJECT_FIELDS} for s in retained])
    cohort_path=put(f'exact_cohort_manifest_{len(retained)}_PROPOSED.json',cohort)
    groups={}
    for s in retained:
        groups.setdefault(configuration(s),[]).append(dict(family=s['benchmark_family'],subject_id=s['subject_identifier']))
    put('configuration_membership_PROPOSED.json',dict(subject_identities=len(retained),
        distinct_configurations=len(groups),additional_duplicate_identities=len(retained)-len(groups),
        groups=groups,policy='Subject-level primary summaries, family stratification, configuration-aware sensitivity; repeated seeds are not independent programs.'))
    split_rows=[s for s in splits['subjects'] if s['subject_identifier'] not in excluded]
    split=dict(status='DRAFT_NOT_APPROVED',basis=str(SPLIT),basis_sha256=sha(SPLIT),
        note='Prospective identities only. Disposable clean_evidence_* fields in inherited rows are not production claims.',subjects=split_rows)
    split_path=put(f'exact_split_plan_{len(retained)}_PROPOSED.json',split)
    from tools.expanded_v7.packaging import verify_split
    split_map={(s['benchmark_family'],s['subject_identifier']):s for s in split_rows}
    split_checks=[]
    for s in retained:
        check=verify_split(s,split_map[s['benchmark_family'],s['subject_identifier']])
        split_checks.append(dict(family=s['benchmark_family'],subject_id=s['subject_identifier'],
            status=check['status'],training=len(check['training']),validation=len(check['validation']),
            protected_seed=list(check['protected_seed'])))
    put('prospective_split_identity_verification.json',dict(status='PASS',subjects=split_checks,
        validation_never_used_for_cohort_performance_selection=True))
    from tools.expanded_v9.controller import enumerate_units
    units=enumerate_units(cohort)
    assert len(units)==len(retained)*3*30
    units_path=put('unit_manifest_PROPOSED_NOT_AUTHORIZED.json',dict(status='PROPOSED_NOT_AUTHORIZED',
        scope='ARCHIVE_DERIVED_FIXED_EVIDENCE',population=len(retained),conditions=['NC','RND','SISON','FULL'],units=units))
    put('retained_original_200_manifest_reference.json',dict(path=str(COHORT),sha256=sha(COHORT),
        subject_count=200,provenance='ARCHIVE_DERIVED',status='UNCHANGED_PROPOSAL_NOT_APPROVED'))
    old_policy=read(ROOT/'assessments/pre-execution-compatibility-v9-20261104/runtime_policy_PROPOSED.json')
    old_policy['memory_management']=dict(mode=selected,collection_interval_fits=100,max_entries=4096,max_features=250000)
    old_policy['status']='PROPOSED_PENDING_RESEARCHER_APPROVAL'
    # Keep the machine-readable runtime fields exact; status lives in the name/approval record.
    old_policy.pop('status')
    runtime_path=put('resource_policy_PROPOSED.json',old_policy)
    existing=read(V10/'implementation_manifest.json')
    paths={str(Path(item['path']).resolve()) for item in existing}
    for p in sorted((ROOT/'tools/expanded_v11').glob('*.py')):
        paths.add(str(p.resolve()))
    for p in sorted((ROOT/'tests/unit').glob('test_expanded_v11*.py')):
        paths.add(str(p.resolve()))
    implementation_path=put('implementation_manifest_PROPOSED.json',
        [dict(path=p,sha256=sha(p)) for p in sorted(paths)])
    alternative=[s for s in original['subjects'] if s['subject_identifier'] not in {LABEL_CODE,LABEL_CHECKSUM}]
    put('source_only_198_ALTERNATIVE_NOT_CLEARED.json',dict(status='NOT_CLEARED_RESOURCE_TIMEOUTS',
        subjects=len(alternative),family_counts=family_counts(alternative),
        distinct_configurations=configurations(alternative),conditional_units=len(alternative)*90,
        remaining_resource_cases=[x for x in MEMORY_IDS if x not in completed]))
    put('three_subject_memory_remediation_results.json',dict(gc_only=gc,exact_count_replay=counted,
        selected_uniform_mode=selected,selected_completion_ids=sorted(completed),
        memory_errors_after_reclamation=0,
        subject_decisions=[dict(subject_id=x['subject_id'],status='PASS' if x['status']=='COMPLETED' else 'BLOCKED',
             reason='Complete four-condition bounded control' if x['status']=='COMPLETED' else 'Active CPU work exceeded unchanged whole-unit limit; resource/cohort decision required',
             evidence=x['output']) for x in active],
        remaining_deadlines=[x for x in MEMORY_IDS if x not in completed],
        equivalence_artifact=str(OUT/'three_target_feature_tree_prediction_equivalence.json'),
        production_900_second_policy_approved=False))
    make_matrix(baseline,original,active,selected,excluded)
    make_approval(cohort_path,split_path,units_path,runtime_path,implementation_path,retained,excluded)
    make_reports(cohort_path,split_path,units_path,runtime_path,implementation_path,retained,excluded,gc,counted,selected)
    put('package_summary_before_independent_audit.json',dict(original_proposed=200,
        proposed=len(retained),selected_mode=selected,family_counts=family_counts(retained),
        distinct_configurations=configurations(retained),conditional_units=len(units),
        exclusions=sorted(excluded),completed_memory_cases=sorted(completed),
        three_memory_errors_avoided_under_test_bounds=True,
        approvals_open=7,production_data_approved=False,final_execution_authorized=False,
        new_reserved_final_units_executed=0))
    print('PROPOSED',len(retained),'UNIFORM_MODE',selected,'EXCLUSIONS',sorted(excluded))


def make_matrix(baseline,original,active,selected,excluded):
    target={x['subject_id']:x for x in active}
    old={x['subject_id']:x for x in baseline['subjects']}
    rows=[]
    for subject in original['subjects']:
        sid=subject['subject_identifier'];prior=old[sid]
        status='TECHNICALLY_COMPATIBLE' if prior['technical_status']=='TECHNICALLY_COMPATIBLE' else prior['technical_status']
        cause=prior['reason'];path=prior['evidence']
        if sid in target:
            attempt=target[sid]
            status='TECHNICALLY_COMPATIBLE' if attempt['status']=='COMPLETED' else 'RESOURCE_DEADLINE_BLOCKER'
            cause=f"V11 {selected} disposable whole-unit {attempt['status']} under unchanged 900-second limit"
            path=attempt['output']
        if sid in (LABEL_CODE,LABEL_CHECKSUM):
            status='LABEL_INTEGRITY_POLICY_BLOCKER';cause='Source-level undefined input reached by original/prospective clean generation';path=str(OUT/'two_label_case_results.json')
        rows.append(dict(family=subject['benchmark_family'],subject_id=sid,
          buggy_sha256=subject['buggy_sha256'],golden_sha256=subject['golden_sha256'],
          original_suite_sha256=subject['original_suite_sha256'],configuration=configuration(subject),
          technical_status=status,governance_status='PENDING_RESEARCHER_APPROVAL',
          proposed_cohort_status='PROPOSED_INCLUDE' if sid not in excluded else 'PROPOSED_EXCLUDE_PENDING_APPROVAL',
          reason=cause,evidence=path))
    assert len(rows)==len({(x['family'],x['subject_id']) for x in rows})==200
    put('updated_compatibility_inventory_200.json',dict(subjects=rows,
        counts=dict(Counter(x['technical_status'] for x in rows)),
        governance='ALL_D1_D7_PENDING',source_manifest=str(COHORT)))
    file=OUT/'updated_compatibility_inventory_200.csv'
    with file.open('x',newline='',encoding='utf-8') as handle:
        writer=csv.DictWriter(handle,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)


def make_approval(cohort_path,split_path,units_path,runtime_path,implementation_path,retained,excluded):
    count=len(retained)
    protocol=f"""# V11 fixed-evidence scientific protocol — APPROVAL DRAFT

**Status:** pending D1–D7, exact dataset and batch approval. No final unit is authorized.

## Population and question scope

Propose {count} archive-derived Grammar2Fix identities from the original 200; the
exact original paper's 329 membership remains unresolved. Family composition is
{family_counts(retained)}. There are {configurations(retained)} distinct buggy/
reference/original-suite SHA-256 configurations. The exact original 200 and every
proposed exclusion remain visible in the V11 inventory. The population rule is
safe completion under a uniform 900-second whole-unit deadline, not learner scores.
The selected resource mode is `{read(runtime_path)['memory_management']['mode']}`.
It needs explicit D1/D6 approval; two source-undefined cases require D2 decision.

## Design, evidence and execution

The conditional fixed-evidence grid is {count} × 3 requested rates × 30 seeds
= {count*90:,} paired units. Rates are 5%, 10%, 20%; seeds are 101 × repetition
for repetitions 1–30. Every complete unit evaluates NC, RND, SISON and FULL on
one corruption manifest. N=30 is frozen mutation trials, not a 30-example
training minimum; D=22 is the frozen disagreement-count threshold (suspicious
only when score > 22 out of 30 trials), not an edit-distance bound. The existing Decision Tree,
features, query logic and label mutation are unchanged. Only resource reclamation
and the exact document-count replay, if selected, are prospective infrastructure.

Fresh clean train-only evidence must be generated after the approved cohort,
source hashes, seed, split, runtime and implementation hashes are bound. Existing
V4/V9/V10/V11 disposable evidence is never promoted. Training and validation
identities are disjoint; the trusted initial failing seed is protected. Ground
truth comes from the independently audited golden reference; timeout, crash and
undefined input are unlabelled failures. The C direct oracle remains 2 seconds
plus 2 seconds grace; Levenshtein direct oracle remains 2 seconds. The whole
unit limit is 900 seconds, address space 1536 MiB per process, one concurrent
unit and no automatic retry. These are still prospective policies.

RND uses the actual number of SISON trusted relabelling calls, not its intended
budget. Cache hits do not count twice. FULL is a clean-label reference condition,
not a cost-free human intervention. Record requested rate, mutable population,
actual flip count, realized fraction and direction per unit. Noise aliasing is
reported explicitly on every seed.

## Measures and analysis

Detection precision = TP/(TP+FP) when predicted-positive support exists;
recall = TP/(TP+FN) when truth-positive support exists; F1 = 2TP/(2TP+FP+FN)
when truth-positive support exists. With positive truth and no positive
predictions, precision is null, recall=0 and F1=0. No positive truth makes
recall and study F1 null. Zero actual queries makes query yield null. Failed,
timed-out, undefined-input and incomplete units have status and raw partial
evidence, never a fabricated measured score. Detection is only reported for
conditions that perform detection. Recovery Fail-F1 uses independently labelled
held-out validation, and small augmented fixed validation sets estimate those
sets, not the original unmodified test distribution.

Summarize per subject across seeds, stratify by family, pair condition differences
within a unit, report requested and realized dose, and report configuration-aware
sensitivity so duplicate program configurations are not treated as independent
program diversity. Any confidence intervals or tests must use subject/configuration
sampling assumptions and multiplicity choices approved prospectively. Report
completion and undefinedness separately. No result-driven cohort replacement.

The separate full interactive Grammar2Fix RQ1 study is outside this campaign.
This fixed-evidence grid measures noisy-label detection, relabelling efficiency,
and detection-oracle recovery; it does not establish complete grammar/DFA recovery.
The old 44-subject campaign remains blocked; its seven completed units stay
historical and separate.

## Approval gate

An external researcher attestation must approve D1–D7, the exact cohort and
split hashes, implementation, resources, environment, fresh production dataset,
unit manifest, campaign destination and a finite first batch. The V11 controller
requires those bindings and creates output atomically. This draft approves none.
"""
    protocol_path=write_text('revised_fixed_evidence_protocol_APPROVAL_DRAFT.md',protocol)
    approval_path=OUT/'researcher_approval_record_PENDING.json'
    plan_path=OUT/'production_preparation_plan_PENDING.json'
    plan=dict(plan_path=str(plan_path),approval=str(approval_path),cohort=str(cohort_path),
        split=str(split_path),protocol=str(protocol_path),
        parameters=str(ROOT/'assessments/expanded-experiment-preparation-v7-20261104/protocol_parameters_PROPOSED.json'),
        runtime_policy=str(runtime_path),implementation=str(implementation_path),
        output=str(ROOT/'data/expanded-production-candidates-v11/PENDING-NOT-AUTHORIZED'))
    put('production_preparation_plan_PENDING.json',plan)
    record=read(V10/'researcher_approval_record_PENDING.json')
    record['scope']='EXPANDED_ARCHIVE_FIXED_EVIDENCE_V11'
    record['status']='PENDING_RESEARCHER_APPROVAL'
    record['signature']=None;record['researcher_identity']=None;record['approval_timestamp']=None
    record['final_execution_authorized']=False
    record['final_execution_authorization']=None
    for decision in record['decisions']:
        decision['researcher_approval_status']='PENDING_RESEARCHER_APPROVAL'
        decision['chosen_option']=None;decision['human_authorization_evidence']=None
        if decision['id']=='D1':
            decision['scientific_question']=f'Approve the exact {count}-identity archive-derived alternative and named prospective deferrals, while preserving the original 200-identity proposal and original-paper uncertainty.'
            decision['recommended_option']=f'Prospectively approve {count} archive-derived identities after four-condition completion under one uniform bounded resource policy; retain all 200 in audit inventory.'
            decision['risks']='Resource-based deferral can affect population representativeness; the original 329 membership remains unresolved. Configuration duplicates require sensitivity analysis.'
            decision['reasoning']='Retain the broadest population with source-defined evidence and a complete bounded four-condition control under a single tested resource policy; no detector score is consulted.'
        if decision['id']=='D2':
            decision['scientific_question']='Approve the exact retained disjoint split and trusted seeds, and explicitly decide deferral or a newly verified scientific generation policy for the two source-undefined candidates.'
            decision['available_options']=['Approve the exact retained split and explicit source-case deferrals, then regenerate fresh train-only evidence','Retain the disputed subjects only after a newly approved source-defined generation policy and successful bounded validation']
            decision['recommended_option']='Approve the exact disjoint retained split; explicitly decide prospective deferral or a new scientifically valid source-defined generation policy for Codeflaws 123-A and Checksum /005.'
            decision['risks']='Safe original seeds alone do not stop unrestricted clean generation from reaching undefined program inputs.'
            decision['reasoning']='Independent source inspection, sanitizers and guarded clean-generation controls establish a source-defined-input blocker in the two disputed identities.'
        if decision['id']=='D6':
            decision['recommended_option']='Approve corrected metrics, actual equal query accounting, configuration-aware analysis, the selected uniform 900-second resource mode and explicit incomplete-unit handling for this fixed-evidence campaign.'
            decision['risks']='No 30-seed production run is complete; the largest two resource cases still timed out in bounded disposable controls. Full Grammar2Fix RQ1 has separate scope.'
            decision['additional_pending_choices']=['Exact finite resource policy and proposed resource-based deferrals','Fresh production data and finite first batch','Dependence-aware paired analysis and incomplete-unit handling']
        if decision['id']=='D5':
            decision['scientific_question']='Preserve frozen noise generation and distinguish requested rate from actual realized corruption on every fresh evidence set and seed; V4 aliases are historical preflight information.'
            decision['recommended_option']='Retain all approved identities regardless of preflight dose aliasing, report realized-dose primary analysis and requested-rate sensitivity, and verify aliases on every actual seed.'
            decision['available_options']=['Preserve frozen noise semantics and report requested/realized dose with per-seed alias verification','Approve a separately justified prospective noise-policy amendment']
        extras=[cohort_path,split_path,runtime_path,OUT/'two_label_case_results.json',
                OUT/'three_subject_memory_remediation_results.json']
        decision['v11_supporting_artifacts']=[dict(path=str(p),sha256=sha(p)) for p in extras]
    record.pop('v10_additional_decision_blockers',None)
    record['v11_specific_blockers']=dict(proposed_subjects=count,excluded_pending_approval=sorted(excluded),
        production_data_generated=False,resource_policy_approved=False,
        complete_grammar_rq1_outside_current_campaign=True)
    for key,path in [('cohort',cohort_path),('split',split_path),('unit_manifest',units_path),
                     ('runtime_policy',runtime_path),('implementation',implementation_path),
                     ('protocol',protocol_path),('preparation_plan',plan_path)]:
        record['bindings'][key]=dict(approval_status='PENDING_RESEARCHER_APPROVAL',path=str(path),sha256=sha(path))
    for key in ('campaign','batch','production_dataset'):
        record['bindings'][key]=dict(approval_status='NOT_GENERATED_PENDING_RESEARCHER_APPROVAL',path=None,sha256=None)
    label_path=put('label_policy_PROPOSED.json',dict(status='PENDING_RESEARCHER_APPROVAL',
        excluded_undefined_source_subjects=[LABEL_CODE,LABEL_CHECKSUM],
        unknown_execution_outcomes='UNLABELLED_NOT_SEMANTIC_FAIL',
        program_sources_modified=False,ordinary_output_comparison='EXISTING_UTF8_UNIVERSAL_NEWLINE_EXACT',
        source_domain_implementation_not_approved_for_training_generation=True))
    record['bindings']['label_policy']=dict(approval_status='PENDING_RESEARCHER_APPROVAL',path=str(label_path),sha256=sha(label_path))
    put('researcher_approval_record_PENDING.json',record)
    if len(record['decisions'])!=7 or any(x['researcher_approval_status']!='PENDING_RESEARCHER_APPROVAL' for x in record['decisions']):
        raise ValueError('Decision record is not fully pending')


def make_reports(cohort_path,split_path,units_path,runtime_path,implementation_path,retained,excluded,gc,counted,selected):
    count=len(retained)
    lines=['# Three-subject memory investigation and remediation',
      '', 'All measurements below are disposable engineering controls, not final results.', '',
      '| Subject | GC-only status / seconds | Exact-count replay status / seconds |',
      '|---|---|---|']
    for a,b in zip(gc,counted):
        lines.append(f"| Codeflaws:{a['subject_id']} | {a['status']} / {a.get('seconds',a.get('elapsed_seconds')):.3f} | {b['status']} / {b['elapsed_seconds']:.3f} |")
    lines.extend(['', '## Cause and engineering scope', '',
      'The recorded V10 stack failed while SciPy copied sparse CSR/CSC indices during Decision Tree fitting. The requested failed allocations were small (23,980, 4,260 and 2,364 int32 entries). The clean feature matrices are 1054×832, 358×558 and 217×346, with 23,974, 4,255 and 2,360 nonzeros respectively. Temporary training matrices vary; these clean shapes must not be substituted for the exact failed fit.', '',
      'The vectorizer vocabulary default factory holds a bound __len__ method, creating unreachable cycles. The cycle diagnostic found 100 defaultdict and 100 method-wrapper objects after 100 fits while model/vectorizer/classifier weak references were dead. The frozen algorithm repeatedly rebuilds models. Collection every 100 fits reclaims those cycles without changing matrices, the classifier, predictions, random draws or trusted queries. No full feature matrix is made dense by this fix.', '',
      'The independent exact-count replay keeps only per-input token counts. Every fit still constructs a fresh vocabulary, exact sparse matrix and Decision Tree. A 270-fit comparison on the three actual failing training sets verified vocabulary, sparse array bytes, tree attributes and predictions. Cross-family whole-unit raw evidence and query traces also match. The upstream scikit-learn method/module SHA-256 is pinned and a mismatch fails closed.', '',
      'There was no MemoryError in the completed 900-second controls. Peak/steady-state samples and exact per-child wait4 resource receipts are retained in three_subject_memory_remediation_results.json and the case directories. GC-only peak observed resident memory stayed around 125–133 MiB. The two 393-A cases continued active fits until the finite 900-second deadline. This is a CPU/work-volume blocker; collecting memory or raising address space alone does not establish completion.', '',
      f'The prospective uniform mode selected from completion evidence is `{selected}`. Frozen N=30, D=22, feature set, classifier hyperparameters and selected learner were unchanged. Resource adapters require explicit D6 approval. No memory cap was increased. RLIMIT_AS is per process, not an aggregate cgroup cap; one unit is allowed at a time. The wait4 supervisor kills the entire child process group after completion or timeout.', '',
      'The first count-replay 41-C attempt continued after its session handle disappeared and completed in 838.487 seconds. An incorrect inference of host interruption led to an unnecessary separately named disposable recheck (747.453 seconds), which may have overlapped the original. Both records are preserved. Count-replay runtime comparisons are not used to claim speed improvement or to select a policy; the primary resource recommendation is based on the sequential GC controls. This is an assessment deviation, not an approved retry or concurrency policy.'])
    write_text('three_subject_memory_investigation_and_remediation.md','\n'.join(lines))
    write_text('codeflaws_123A_label_integrity_decision.md',f'''# Codeflaws 123-A label-integrity decision

Exact subject: `Codeflaws:{LABEL_CODE}`. Source/reference hashes and numbered source text are in five_case_source_and_actual_failure_verification.json; every input and repeated output is in label_cases/0/input_probes.jsonl.

Both sources index character counts using input minus 'a'; non-lowercase characters can index outside the array. The buggy source additionally subtracts `len-num+1` where the golden uses `len-num-1`. The buggy YES branch can exhaust the valid character counts and access b[26] even for lowercase input. The old protected input `xxxyxxx` triggers that path; a stable ordinary output is not evidence of defined semantics. UBSan diagnosed the out-of-bounds access.

Original inputs `abc` (FAIL) and `abcd` (PASS) have independently reproduced ordinary comparisons and diagnostic checks. A prospective source-safe split was frozen before execution: two training inputs and twenty validation inputs (15 PASS, 5 FAIL), removing eight unsafe old split rows. These are only a candidate amendment. The original expected files for abc/abcd omit the final LF while the golden prints one; this fixture formatting difference is recorded without changing the production exact text comparison rule.

Critically, a new bounded train-only Grammar2Fix clean-generation control, using seed 17 and the safer original seed, requested `0pTzXSLnjabc` during handling_special_cases. The new guard rejected it before either program ran, with no semantic label. Merely changing the original seed/split or filtering to lowercase does not establish a complete valid production path.

Recommend prospective deferral from this fixed-evidence cohort unless the researcher approves and independently validates a source-defined query-domain/unknown-answer generation policy. Such a policy can alter generated evidence and needs scientific review. No original label, program or historical result was changed. Label restoration remains unresolved; any exclusion is pending D1/D2 approval.
''')
    write_text('checksum_005_label_integrity_decision.md',f'''# Checksum /005 label-integrity decision

Exact subject: `{LABEL_CHECKSUM}`. Source hashes and complete execution/provenance records are linked by two_label_case_results.json.

The buggy C source declares an uninitialized char array, calls unchecked scanf("%s", value), and then strlen(value). Empty or whitespace-only input does not assign the array; strlen reads uninitialized memory. A first token longer than 999 bytes can overflow it. Internal spaces remain a genuine functional distinction and must not be removed simply to obtain labels.

The original trusted failure `?? water the plants !!` is source-safe. The original prospective split has six training inputs (4 FAIL, 2 PASS) and four validation inputs (2 of each); all ten selected inputs and original expected outputs were independently reproduced. The problematic disposable generated input is a single space. V9 ordinary executions were unstable, including non-UTF-8 output, so its old observed PASS is not a scientifically reliable ground-truth label.

The V11 MemorySanitizer diagnostic reports use-of-uninitialized-value at checksum.c:15:21 for strlen on the whitespace input. Normal buggy input and both golden controls exited normally. Sanitizer binaries are diagnostic evidence only, not the production oracle. A new guarded train-only generation control still requested a single space during delta_debugging. It was rejected before execution and remained unlabelled; no complete source-safe training package was produced.

Recommend prospective deferral unless an explicit source-defined generation and labelling policy is approved and successfully validated. The safe original seed alone is insufficient. No unstable output was relabelled as a semantic failure; no original program or historical evidence changed. The exact cohort amendment requires D1/D2 approval.
''')
    write_text('resource_and_execution_policy_proposal.md',f'''# Resource and execution policy proposal

Recommend `{selected}` uniformly for the proposed {count} identities, retaining whole-unit 900 seconds, 1536 MiB per-process address space, one concurrent unit, existing oracle deadlines, fixed N=30/D=22 and no automatic final retries. Exact fields are in resource_policy_PROPOSED.json. Whole-unit timeout includes the four conditions, trusted calls, metrics and publication. Compilation/clean-evidence generation precede the fixed-evidence unit and require separate approved finite bounds.

The bounded tests resolved the observed memory growth in all three cases. Two 393-A units still exceeded the whole-unit deadline. Options requiring researcher choice are: explicitly defer these two identities under the unchanged resource rule; approve a larger uniform finite time policy followed by controlled revalidation; or approve a prospective evidence/work-budget design amendment. None is silently enacted. Poor detector performance is not a criterion.

The original 200 remains auditable. The source-only 198 alternative is not resource-cleared. The recommended manifest contains {count} completed identities, {configurations(retained)} configurations, family counts {family_counts(retained)}, and {count*90:,} conditional units. Proposed exclusions are explicit in updated_compatibility_inventory_200.json. Any cap change requires a new bound policy; no automatically increased limit is authorized.

The final dispatcher reuses the create-only store, validates exact subject/source/split/dataset/parameter/environment bindings, requires an externally attested approved batch, stops at terminal failures, and never retries unfinished claims. There is no approved production dataset, campaign destination or batch. Disposable success does not authorize execution.
''')
    approval=read(OUT/'researcher_approval_record_PENDING.json')
    table=['# D1–D7 researcher approval record', '', '**Every decision is PENDING_RESEARCHER_APPROVAL.** No signature or timestamp has been invented.', '', '| Decision | Recommended choice |', '|---|---|']
    table.extend(f"| {d['id']} | {d['recommended_option']} |" for d in approval['decisions'])
    table.extend(['', f'D1/D2 require explicit acceptance or rejection of the exact {count}-identity proposal and its {len(excluded)} named prospective deferrals. D6 additionally requires the exact uniform resource mode, finite deadlines, missingness reporting and equal actual-query semantics. D3/D4 concern the verified parenthesization data and two-second Levenshtein oracle. D5 preserves requested and realized dose. D7 leaves the old 44-subject continuation blocked and its seven completed units historical.', '', 'The machine record binds the exact cohort, split, runtime, protocol, implementation and unit-manifest hashes. Fresh production evidence, campaign and first batch remain uncreated and require later explicit bindings. The separate full Grammar2Fix RQ1 campaign is outside this approval request.'])
    write_text('researcher_D1_D7_approval_record.md','\n'.join(table))
    write_text('production_evidence_generation_requirements.md',f'''# Production evidence generation requirements

Approve the exact cohort ({cohort_path.name}), split ({split_path.name}), source identities, trusted failures, label policy, runtime policy, implementation and D1–D7 before source preparation. The two source-undefined candidates are deliberately rejected by the new preparation checker if included. Current approval status is pending.

`tools.expanded_v11.preparation` checks approval and hashes before creating any output. Its `prepare-sources` operation creates fresh train-only source mirrors and independently checks every copied input; it does not generate or approve a dataset. Production candidates use a new data/expanded-production-candidates-v11 namespace. Disposable V4/V9/V10/V11 clean evidence must not be copied or promoted. Its positive source-copy fixture is explicitly synthetic.

After input approval, prepare the sources, then run a separately bound finite production evidence builder using the actual C `string_isonoise.grammar2fix.baseline.export_evidence` and Python `tools.expanded_v7.clean_export.export_python` paths. Fresh export must use a `v11-production-candidate-` run ID, fixed clean seed, approved finite generation deadline and direct oracle timeout. A complete approved all-subject production generation command is not claimed in this assessment: that dispatcher must be bound to the approved cohort and resources, then checked before invocation.

Independently verify all generated labels against the golden reference, protected seed, exact source hashes, input serialization, no validation/mutation overlap, evidence provenance and mutable counts. Record requested and realized corruption for every seed, noise aliasing, metric support and unlabelled outcomes. Do not select subjects using clean-model F1. Only then approve a production dataset fingerprint, final campaign and finite first batch. A source-preparation receipt is not an approved production dataset.
''')
    write_text('next_researcher_action.md',f'''# Exact next researcher action

Review researcher_D1_D7_approval_record.md and the machine-readable pending record. Decide whether to approve the exact {count}-identity prospective cohort and named deferrals, or retain 198/200 with explicitly funded resource/source-domain amendments and new bounded validation. All seven choices remain pending. No existing approval from the old 44-subject study applies.

The current safe check is:

```bash
PYTHONPATH=src:. PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m tools.expanded_v11.preparation check assessments/final-five-blocker-resolution-v11-20261104/production_preparation_plan_PENDING.json
```

It must exit 2 while D1–D7 are pending and create no production output. After external approval and exact binding, the next preparation command is the same module with `prepare-sources` and the approved plan. That copies new source mirrors only. Fresh clean-evidence generation and dataset approval come next, before the separately approved final batch.

The eventual pre-execution gate is `python -m tools.expanded_v11.execution_controller check /ABSOLUTE/APPROVED/campaign.json`. The first real batch would require `run` plus an exactly approved `--batch` path; no real campaign or batch is created or authorized here. A placeholder path is not an executable instruction.
''')
    write_text('first_authorized_batch_requirements.md',f'''# First real batch prerequisites

This assessment creates no real final batch. After D1–D7 and input-policy approval, generate fresh train-only evidence for the approved identities, independently audit every source/label/split/noise record, and bind an approved dataset fingerprint. Record the actual environment and selected uniform resource mode. Check the exact unit manifest contains {count*90:,} distinct prospective IDs if the {count}-subject alternative is approved.

The researcher must then approve a finite, exact batch list and campaign/output fingerprint. Run the V11 controller `check` first. Its `run` requires `--batch`, stops at the first unsuccessful unit, and performs no automatic retry. An interrupted claim remains incomplete; `--resume` verifies durable outputs and never reruns an unfinished unit. Continuing beyond a terminal failure requires a separately approved batch rather than silently skipping it.

Audit the first completed batch from saved raw predictions, correction manifests, trusted-call STARTED/RETURNED events, metric denominators, per-condition artifacts and source/evidence identities. Publish no comparative figures until genuine approved units exist. All current real-execution steps remain blocked by pending approval and absent production data.
''')


if __name__=='__main__':main()

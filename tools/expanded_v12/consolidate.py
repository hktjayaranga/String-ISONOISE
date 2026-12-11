"""One pending D1-D7 record with exact current scientific-input bindings."""
from .common import *


def bound(path):return dict(path=str(path),sha256=sha(path),approval_status='PENDING_RESEARCHER_APPROVAL')


def main():
    cohort_path=V11/'exact_cohort_manifest_196_PROPOSED.json'
    split_path=V11/'exact_split_plan_196_PROPOSED.json'
    subjects=read(cohort_path)['subjects'];split=read(split_path)['subjects']
    assert len(subjects)==len(split)==196
    source_rows=[{k:s[k] for k in ('benchmark_family','subject_identifier','buggy_program_path','golden_program_path',
        'original_test_suite_path','buggy_sha256','golden_sha256','original_suite_sha256')} for s in subjects]
    source_path=OUT/'source_reference_suite_fingerprints_196.json'
    create(source_path,dict(provenance='ARCHIVE_DERIVED',subject_count=196,
        configurations=len({configuration(s) for s in subjects}),subjects=source_rows))
    from tools.expanded_v7.packaging import verify_split,source_input
    from string_isonoise.grammar2fix.serialization import Serialization
    mapping={(s['benchmark_family'],s['subject_identifier']):s for s in split}
    input_rows=[]
    for s in subjects:
        part=mapping[s['benchmark_family'],s['subject_identifier']]
        check=verify_split(s,part);codec=Serialization(len(check['protected_seed']))
        rows=[]
        for role in ('training','validation'):
            for row in part[role]:
                x=source_input(row)
                rows.append(dict(role=role,input=list(x),identity_sha256=digest(list(x)),
                    serialized_input=codec.serialize(x),label=row['label'],
                    source_row_sha256=digest(row),source_row=row))
        input_rows.append(dict(family=s['benchmark_family'],subject_id=s['subject_identifier'],
            protected_seed=list(check['protected_seed']),input_observations=rows))
    inputs_path=OUT/'exact_input_seed_and_label_fingerprints_196.json'
    create(inputs_path,dict(status='PROPOSED_PENDING_APPROVAL',identity_scheme='V7 source_input tuple; SHA-256 canonical JSON array using V9 digest',
        subjects=input_rows,disposable_learning_evidence_is_not_production=True))
    analysis_path=OUT/'analysis_policy_PROPOSED.json'
    create(analysis_path,dict(status='PENDING_D6_APPROVAL',population=196,configurations=128,
      scope='FIXED_EVIDENCE_DETECTION_RELABEL_EFFICIENCY_AND_DETECTION_ORACLE_RECOVERY',
      full_grammar2fix_rq1='OUTSIDE_CAMPAIGN_NOT_A_PREREQUISITE',
      detection_prediction='UNION_OF_SUSPICIOUS_IDENTITIES_ACROSS_SISON_ITERATIONS',
      detection_truth='ACTUALLY_FLIPPED_MUTABLE_IDENTITIES',
      direction='STRATIFY_ALL_ELIGIBLE_PREDICTIONS_AND_TRUE_FLIPS_BY_CLEAN_LABEL',
      primary_paired_endpoint='SISON_MINUS_RND_NOISY_QUERY_SELECTION_PRECISION_AT_EQUAL_ACTUAL_DISTINCT_COMPLETED_TRUSTED_CALLS',
      query_yield='QUERIED_ACTUALLY_FLIPPED_IDENTITIES_DIVIDED_BY_ACTUAL_TRUSTED_QUERIES',
      zero_actual_queries='COUNT_0_YIELD_NULL',defined_zero_f1='POSITIVE_TRUTH_AND_TP_0',
      undefined_precision='NO_PREDICTED_POSITIVES',undefined_recall_and_study_f1='NO_POSITIVE_TRUTH',
      unavailable_execution='NULL_METRICS_AND_EXPLICIT_STATUS_REASON_PARTIAL_COSTS_RETAINED',
      full_condition='OFFLINE_ALL_CLEAN_REFERENCE_NOT_COST_FREE_HUMAN_INTERVENTION',
      primary_dose_aggregation=['Collapse aliased requested settings within subject/seed/exact realized dose',
        'Mean defined values across seeds within exact dose','Mean distinct dose means within subject',
        'Mean identities within family','Equal-family mean'],
      nominal_sensitivity='Mean defined seed values within subject/requested rate',
      configuration_sensitivity='Mean subject values within exact configuration within family, then equal-family mean',
      repeated_measurements='SEEDS_AND_REPEATED_PREDICTIONS_ARE_NOT_INDEPENDENT_PROGRAMS',
      uncertainty=dict(method='POINTWISE_CONFIGURATION_CLUSTER_BOOTSTRAP_WITHIN_FAMILY',
        resamples=10000,seed=20261104,percentiles=[.025,.975],
        primary_estimator='FAMILY_BALANCED_IDENTITY_MEAN',
        conditional_on='FIXED_CURATED_VALIDATION_SETS_AND_OBSERVED_SEED_SCHEDULE'),
      multiplicity='NO_P_VALUES_OR_UNADJUSTED_CONFIRMATORY_SIGNIFICANCE_CLAIMS; SECONDARY_INTERVALS_POINTWISE_DESCRIPTIVE',
      missingness='Report defined/undefined/failed/unexecuted denominators per metric; no zero imputation or automatic retry',
      runtime_policy='STOP_ON_FIRST_NONCOMPLETED_UNIT; NO_AUTOMATIC_RETRY; NEW_APPROVED_BATCH_REQUIRED_TO_CONTINUE_AFTER_TERMINAL_FAILURE',
      validation_estimand='PERFORMANCE_ON_FIXED_INDEPENDENTLY_LABELLED_AUGMENTED_HELDOUT_SETS_NOT_ORIGINAL_TEST_DISTRIBUTION',
      genuine_figures='REFUSE_UNEXECUTED_CAMPAIGN_OR_CONTRADICTORY_REQUIRED_RAW_EVIDENCE',
      implementation=[dict(path=str(ROOT/n),sha256=sha(ROOT/n)) for n in
        ['tools/expanded_v7/analysis.py','tools/expanded_v9/analysis.py','tools/expanded_v10/analysis.py','tools/expanded_v11/regenerate.py']]))
    protocol_path=OUT/'scientific_protocol_CONSOLIDATED_APPROVAL_DRAFT.md'
    with protocol_path.open('x') as f:
        f.write((V11/'revised_fixed_evidence_protocol_APPROVAL_DRAFT.md').read_text())
        f.write('\n## Consolidated approval bindings\n\nThe exact current source, input, analysis and resource policies below are part of this prospective draft. All approvals remain pending.\n\n')
        for name,path in [('source bundle',source_path),('input/seed/label bundle',inputs_path),('analysis policy',analysis_path),('resource policy',V11/'resource_policy_PROPOSED.json')]:
            f.write(f'- {name}: `{path}`; SHA-256 `{sha(path)}`.\n')
        f.write('\nOnly GC_ONLY is recommended. The optional exact-count replay is not selected. The four deferrals require D1/D2/D6 approval. The disposable concurrency deviation is retained as an assessment limitation and does not authorize production overlap.\n')
    approval_path=OUT/'researcher_approval_record_CONSOLIDATED_PENDING.json'
    plan_path=OUT/'production_preparation_plan_CONSOLIDATED_PENDING.json'
    old_plan=read(V11/'production_preparation_plan_PENDING.json')
    plan={**old_plan,'plan_path':str(plan_path),'approval':str(approval_path),
        'protocol':str(protocol_path),'output':str(ROOT/'data/expanded-production-candidates-v11/PENDING-196-NOT-AUTHORIZED')}
    create(plan_path,plan)
    record=read(V11/'researcher_approval_record_PENDING.json')
    for name,path in [('cohort',cohort_path),('split',split_path),('protocol',protocol_path),
        ('preparation_plan',plan_path),('source_fingerprints',source_path),('input_fingerprints',inputs_path),('analysis_policy',analysis_path)]:
        record['bindings'][name]=bound(path)
    record['status']='PENDING_RESEARCHER_APPROVAL';record['signature']=None;record['approval_timestamp']=None
    record['researcher_identity']=None;record['final_execution_authorized']=False
    deferrals=read(OUT/'exact_identity_source_split_and_unit_checks.json')['deferrals']
    record['proposed_population']=dict(identities=196,configurations=128,conditional_units=17640,
        family_counts={'Codeflaws':78,'IntroClass Syllables':80,'IntroClass Checksum':34,'QuixBugs':4},
        deferrals=deferrals,provenance='ARCHIVE_DERIVED_NOT_EXACT_PAPER_329')
    for d in record['decisions']:
        d['researcher_approval_status']='PENDING_RESEARCHER_APPROVAL';d['chosen_option']=None;d['human_authorization_evidence']=None
        if d['id']=='D1':d['recommended_option']='Approve the exact 196 archive-derived identities and four named prospective deferrals, with 128 configurations and dependence-aware analysis.'
        if d['id']=='D2':d['recommended_option']='Approve exact retained training/validation inputs, independently labelled held-out cases and protected seeds; defer both source-undefined cases; generate fresh train-only candidate evidence after input approval.'
        if d['id']=='D4':d['verified_evidence']='Existing V7 bounded Python oracle, V11 implementation hashes, original slow-case logs and actual completed V10 Levenshtein smoke support a proposed two-second direct policy. Timeout remains unlabelled; approval is still pending.'
        if d['id']=='D6':d['recommended_option']='Approve corrected zero/null metrics, actual equal-query comparisons, GC_ONLY under the exact 900-second/1536-MiB policy, the bound analysis policy and stop/no-retry incomplete-unit rules; keep full Grammar2Fix RQ1 outside this campaign.'
        d['consolidated_verified_bindings']={k:record['bindings'][k] for k in ('cohort','split','parameters','runtime_policy','source_fingerprints','input_fingerprints','analysis_policy','protocol')}
    record['approval_stages']=['Explicit scientific input/execution/analysis policy approval',
        'Fresh candidate evidence generation and independent verification for all 196',
        'Exact production dataset approval and protocol freezing','Passing independent readiness gate',
        'External exact first-batch and campaign authorization before reserved execution']
    create(approval_path,record)
    with (OUT/'D1_D7_CONSOLIDATED_RESEARCHER_APPROVAL.md').open('x') as f:
        f.write('# Consolidated D1–D7 approval request\n\nAll seven decisions are **PENDING_RESEARCHER_APPROVAL**. This human-readable view corresponds to the single canonical JSON record:\n\n')
        f.write(f'`{approval_path}`\n\nSHA-256: `{sha(approval_path)}`\n\n')
        for d in record['decisions']:f.write(f"## {d['id']}\n\n{d['recommended_option']}\n\nApproval status: PENDING.\n\n")
        f.write('## Exact prospective deferrals\n\n')
        for row in deferrals:f.write(f"- `{row['family']}:{row['subject_id']}`\n")
        f.write('\n## Fingerprints requiring approval\n\n| Binding | Path | SHA-256 |\n|---|---|---|\n')
        for name,b in record['bindings'].items():
            if b.get('path'):f.write(f"| {name} | `{b['path']}` | `{b['sha256']}` |\n")
        f.write('\nNo production dataset, frozen protocol, final campaign or first batch is approved. A source-preparation receipt is not production evidence. All final execution stays blocked.\n')
    create(OUT/'consolidation_result.json',dict(canonical_record=str(approval_path),sha256=sha(approval_path),
        decisions_pending=7,production_evidence_generated=False,final_execution_authorized=False))
    print('CONSOLIDATED_PENDING',sha(approval_path))


if __name__=='__main__':main()

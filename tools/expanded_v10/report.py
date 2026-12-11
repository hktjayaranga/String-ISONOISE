"""Independent V10 reconciliation and create-only audit publication. No experiments."""
from collections import Counter
import copy
import csv
import json
from pathlib import Path
import xml.etree.ElementTree as ET

from .common import *


def main():
    from .verification import audit_completed
    from tools.expanded_v9.controller import enumerate_units,verify_source
    from tools.expanded_v7.packaging import verify_split
    from tools.expanded_v9.common import configuration
    cohort=read(COHORT);subjects=cohort['subjects']
    source={(s['benchmark_family'],s['subject_identifier']):s for s in subjects}
    assert len(source)==len(subjects)==200
    family=Counter(s['benchmark_family'] for s in subjects)
    configurations={configuration(s) for s in subjects};assert len(configurations)==132
    splits={(s['benchmark_family'],s['subject_identifier']):s for s in read(SPLIT)['subjects']}
    for key,s in source.items():verify_source(s);verify_split(s,splits[key])
    units=enumerate_units(cohort)
    assert units==read(V9/'proposed_unit_manifest_18000.json')['units'] and len(units)==18000
    retained=read(OUT/'retained_191_independent_reconstruction.json')['subjects']
    extended=read(OUT/'retained_191_extended_raw_audit.json');assert len(extended['subjects'])==191
    deadlines=read(OUT/'seven_deadline_execution_report.json')['subjects'];assert len(deadlines)==7
    control=read(OUT/'diagnostic_recheck_execution_report.json')
    controls=[control]+read(OUT/'remaining_memory_controls_execution_report.json')['subjects']
    overrides={r['subject_id']:r for r in controls}
    deadlines=[overrides.get(r['subject_id'],r) for r in deadlines]
    create(OUT/'seven_deadline_final_dispositions.json',dict(subjects=deadlines,
        diagnostic_control_originals_preserved=[str(OUT/'deadline_cases'/f'{i:02d}') for i in (2,3,4)],retries_of_scientific_units=0))
    labels=read(OUT/'two_label_integrity_resolution_records.json')['subjects'];assert len(labels)==2
    checked=[]
    for row in deadlines:
        if row['status']=='COMPLETED':checked.append(audit_completed(row['output']))
        else:
            from tools.expanded_v9.schema import validate
            value=validate(read(Path(row['output'])/'failed_result.json'))
            assert value['metrics'] is None
    rows=[]
    for r in read(V9/'compatibility_matrix_200_FINAL.json')['subjects']:
        key=r['family'],r['subject_id'];s=source[key]
        d=next((x for x in deadlines if (x['family'],x['subject_id'])==key),None)
        l=next((x for x in labels if (x['family'],x['subject_id'])==key),None)
        if l:
            status='BLOCKED_BY_SCIENTIFIC_POLICY';reason=l['technical_cause'];evidence=str(OUT/'two_label_integrity_resolution_records.json')
            if r['subject_id']=='123-A-bug-1869815-1869826':
                reason+=' Additional source/sanitizer-confirmed buggy b[26] branch on original protected xxxyxxx requires a strict seed/split amendment or an explicitly approved operational fixed-binary interpretation.'
        elif d:
            status='TECHNICALLY_COMPATIBLE' if d['status']=='COMPLETED' else 'TECHNICAL_FAILURE'
            reason='900-second disposable four-condition check '+d['status'];evidence=d['output']
            failure=Path(d['output'])/'execution_failure.json'
            if failure.exists():reason+=': '+read(failure)['error_type']+' '+read(failure)['reason']
        else:
            assert any((x['family'],x['subject_id'])==key for x in retained)
            status='TECHNICALLY_COMPATIBLE';reason='Retained disposable outcome independently reconstructed; no expensive rerun';evidence=r['evidence']
        rows.append(dict(family=key[0],subject_id=key[1],technical_status=status,
            compatibility_result={'TECHNICALLY_COMPATIBLE':'PASS','TECHNICAL_FAILURE':'FAIL','BLOCKED_BY_SCIENTIFIC_POLICY':'BLOCKED_PENDING_APPROVAL'}[status],
            governance_status='PENDING_RESEARCHER_APPROVAL',reason=reason,evidence=evidence,
            buggy_source=s['buggy_program_path'],buggy_sha256=s['buggy_sha256'],golden_source=s['golden_program_path'],
            golden_sha256=s['golden_sha256'],original_suite_sha256=s['original_suite_sha256'],configuration=configuration(s),
            scope='BOUNDED_DISPOSABLE_EVIDENCE_NOT_ALL_FINAL_SEEDS_OR_APPROVED_PRODUCTION'))
    counts=dict(Counter(r['technical_status'] for r in rows));assert sum(counts.values())==200
    create(OUT/'updated_technical_compatibility_matrix_200.json',dict(subjects=rows,counts=counts,family_counts=dict(family),distinct_configurations=132))
    with (OUT/'updated_technical_compatibility_matrix_200.csv').open('x') as stream:
        w=csv.DictWriter(stream,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    create(OUT/'proposed_inventory_and_unit_verification.json',dict(status='PASS',subject_identities=200,family_counts=dict(family),
        distinct_configurations=132,proposed_units=18000,unit_manifest_sha256=sha(V9/'proposed_unit_manifest_18000.json'),
        source_reference_suite_hashes_verified=200,original_split_integrity_checks=200,cohort_sha256=sha(COHORT),split_sha256=sha(SPLIT)))
    # Verify retained synthetic files rather than rerendering unchanged plotting code.
    chartdir=V9/'synthetic_figures_verified';chartmanifest=read(chartdir/'analysis_manifest.json')
    for f in chartmanifest['files']:assert sha(chartdir/f['name'])==f['sha256']
    assert chartmanifest['warning'].startswith('SYNTHETIC_TEST_DATA')
    first=read(V9/'subject_smokes/001/conditions/raw_evidence_bundle.json')
    reproduced=read(OUT/'deadline_cases/00/raw_evidence_bundle.json');reproduced.pop('context')
    assert first==reproduced
    create(OUT/'result_schema_analysis_pipeline_verification.json',dict(status='PASS',schema_version=9,
        retained_raw_audits=191,new_completed_raw_audits=len(checked),new_checks=checked,
        completed_call_event_reconciliation=True,correction_count_reconstruction=True,direction_counts_reconstruction=True,
        undefined_metrics_and_failure_records='V7/V9 edge-case regressions rerun; no fabricated zeros',
        profiling_equivalence_control='113-A raw T, noise, queries, predictions and conditions exactly reproduced; only context metadata added',
        graph_pipeline='UNCHANGED_V9_IMPLEMENTATION_AND_SYNTHETIC_EXPORT_HASHES_VERIFIED',
        synthetic_artifact_hashes_verified=len(chartmanifest['files']),new_figures_generated=0,genuine_final_data_check='NOT_TESTED'))
    # This is a deterministic proposed authorization boundary, not a scientific result.
    chosen=[]
    for f in ['Codeflaws','IntroClass Syllables','IntroClass Checksum','QuixBugs']:
        s=next(s for s in subjects if s['benchmark_family']==f)
        chosen.append(next(u for u in units if u['family']==f and u['subject_id']==s['subject_identifier'] and u['rate']==.05 and u['seed']==101))
    create(OUT/'first_batch_PROPOSED_NOT_AUTHORIZED.json',dict(status='PENDING_RESEARCHER_APPROVAL',
        rule='First manifest identity per family, rate .05, seed 101; no outcome selection',
        unit_ids=[u['unit_id'] for u in chosen],units=chosen))
    approval=copy.deepcopy(read(V9/'researcher_approval_record_PENDING.json'))
    approval['schema_version']=10;approval['signature']=None;approval['approval_timestamp']=None
    approval['final_execution_authorized']=False;approval['researcher_identity']=None
    for decision in approval['decisions']:
        assert decision['researcher_approval_status']=='PENDING_RESEARCHER_APPROVAL'
        decision['chosen_option']=None;decision['human_authorization_evidence']=None
        if decision['id'] in ('D2','D6'):
            decision.setdefault('additional_pending_v10_choices',[]).append('Two exact source-defined input-domain decisions; generation rejection/termination semantics and fresh independently verified evidence are required')
            decision['supporting_artifacts'] += [dict(path=str(OUT/name),sha256=sha(OUT/name)) for name in ['two_label_integrity_resolution_records.json','trusted_input_domain_policy_PROPOSED.json']]
        if decision['id']=='D2':
            decision['recommended_option']='Retain verified separation for unaffected subjects; explicitly approve the conservative Code123 source-safety seed/split amendment (or a separately audited operational interpretation), then generate fresh train-only evidence.'
            decision['required_data_changes']='Strict source-safety rejects Code123 protected xxxyxxx and seven old validation cases; abc is an already verified original safe failing training seed. No replacement/removal applied. Checksum original split is within its proposed subset. Fresh production evidence remains required.'
            decision['verified_evidence']='Exact V4 split identities/hashes and separation verified. V10 additionally sanitizer-confirmed a buggy b[26] path on lowercase Code123 protected seed, tested original abc/abcd controls, and recorded 20 safe candidate validation identities (15 PASS/5 FAIL) under the stricter unapproved predicate.'
            decision['supporting_artifacts'] += [dict(path=str(OUT/name),sha256=sha(OUT/name)) for name in ['code123_lowercase_branch_sanitizer_diagnostics.json','code123_protected_seed_execution_and_policy_alternatives.json','candidate_domain_full_training_audit_TWO_STRICT_SOURCE_REVISION.json']]
            decision['required_implementation']='Train-only mirror and leakage checks exist. Choose strict source-safety versus an explicit concrete-binary interpretation; the isolated C generation boundary and any newly chosen seed/split require implementation and independent verification before fresh production generation.'
        if decision['id']=='D6':
            decision['verified_evidence']='V7 corrected metrics and V10 raw reconstruction, completed trusted-call labels/costs, correction counts and paired condition artifacts independently checked. Frozen legacy metric files remain unchanged. See exact V10 deadline/resource outcomes and regression XML.'
            decision['required_implementation']='New V10 controller and reporting gates tested on disposable evidence. Approved production execution is NOT_TESTED. The clean-generation domain bridge and any chosen resource amendment remain outstanding.'
            decision['risks']='Disposable seed/rate success is not a guarantee for every final unit. Actual resource failures and missing production evidence prevent full readiness; no clean-model performance threshold selects subjects.'
            decision['supporting_artifacts'].append(dict(path=str(OUT/'seven_deadline_final_dispositions.json'),sha256=sha(OUT/'seven_deadline_final_dispositions.json')))
    for name,path in [('protocol',OUT/'expanded_fixed_evidence_protocol_APPROVAL_DRAFT.md'),
        ('label_policy',OUT/'label_policy_APPROVAL_DRAFT.json'),('batch',OUT/'first_batch_PROPOSED_NOT_AUTHORIZED.json')]:
        approval['bindings'][name]=dict(path=str(path),sha256=sha(path),approval_status='PENDING_RESEARCHER_APPROVAL')
    approval['bindings']['implementation']=dict(path=None,sha256=None,approval_status='PENDING_FINAL_V10_CODE_REVIEW_AND_FINGERPRINT')
    approval['v10_additional_decision_blockers']=['Two undefined-input domain/generation policies',
        'Any 900-second failures: prespecify incomplete-unit treatment or approve a separate prospective runtime/engineering amendment; no limit changed here']
    create(OUT/'researcher_approval_record_PENDING.json',approval)
    create(OUT/'production_preparation_plan_PENDING.json',dict(scope='PREPARATION_PLAN_ONLY',approval=str(OUT/'researcher_approval_record_PENDING.json'),
        cohort=str(COHORT),split=str(SPLIT),protocol=str(OUT/'expanded_fixed_evidence_protocol_APPROVAL_DRAFT.md'),
        parameters=approval['bindings']['parameters']['path'],runtime_policy=approval['bindings']['runtime_policy']['path'],
        implementation=str(OUT/'implementation_manifest.json'),production_evidence_generated=False))
    failures=[r for r in rows if r['technical_status']=='TECHNICAL_FAILURE']
    gate=dict(status='FAIL' if failures else 'BLOCKED_PENDING_APPROVAL',
        governance_status='BLOCKED_PENDING_APPROVAL',technical_status='FAIL' if failures else 'BLOCKED_BY_SCIENTIFIC_POLICY',
        counts=counts,technical_failures=failures,
        scientific_policy_blockers=[r for r in rows if r['technical_status']=='BLOCKED_BY_SCIENTIFIC_POLICY'],
        researcher_decisions_open=7,production_evidence_approved=False,final_protocol_approved=False,
        final_execution_ready=False,new_reserved_final_units_executed=0,
        positive_approved_production_execution='NOT_TESTED',
        blockers=['All D1-D7 pending; no external human authorization',
            'Two source-defined domain/generation choices and implementation verification remain open',
            'Fresh production evidence, independent label/split/noise audits and approved dataset fingerprints absent',
            'Exact V10 implementation, protocol, environment, campaign output and first-batch approvals absent']+
            ([f'{len(failures)} disposable case(s) did not complete within proposed execution policy'] if failures else []))
    create(OUT/'final_readiness_gate_report.json',gate)
    # Human-readable nine-case overview, preserving exact identities and links to raw diagnostics.
    lines=['# Nine V9 failures: V10 disposition','',
        'All nine identities remain in the proposed 200. Technical and governance states are separate. No final unit was run. The 191 retained engineering successes were reconstructed from raw data, actual calls and label probes; this is not certification of all 90 future seed/rate cells.',
        '', '| Family | Exact subject | V10 disposition | Evidence |','|---|---|---|---|']
    for r in rows:
        if any((c['family'],c['subject_id'])==(r['family'],r['subject_id']) for c in cases()):
            lines.append(f"| {r['family']} | `{r['subject_id']}` | {r['technical_status']} | {r['evidence']} |")
    lines+=['','## Runtime interpretation','',
        'The V9 60-second condition deadline was per complete four-condition worker, after compilation and clean generation. V10 reused the exact retained fresh evidence, protected seed, validation, seed 7601, rate .10, N=30 and D=22. It ran one disposable unit at a time with a 900-second supervisor. No runtime limit was increased beyond the proposed policy. No final-condition performance was used for subject selection.',
        '', 'Profile phases are SISON, RND and evaluation-learner builds. Compilation and clean generation were not repeated; their separate elapsed times were not recorded by V9, so no invented timing is supplied. Reported remaining time includes setup, evaluation predictions and serialization, not a separately measured reporting phase.',
        '', '| Subject | Status | Supervisor seconds | Worker CPU user/system | Peak worker RSS KiB | Fit calls |','|---|---|---:|---|---:|---:|']
    for r in deadlines:
        p=r.get('profile') or {}
        lines.append(f"| `{r['subject_id']}` | {r['status']} | {r['runtime_seconds']:.3f} | {p.get('user_cpu_seconds','N/A')} / {p.get('system_cpu_seconds','N/A')} | {p.get('peak_rss_kib','N/A')} | {p.get('counts',{}).get('decision_tree_fits','N/A')} |")
    lines+=['','Detailed wall/CPU/child-CPU/RSS and phase records are in `seven_deadline_execution_report.json`, per-case `profile_summary.json` where a finally block completed, `fit_progress.jsonl`, `sampled_stacks.log`, trusted-call logs and failure records. A supervisor-killed worker may lack a final getrusage summary; no CPU or RSS value is fabricated for it. The separate external monitor may not see workers in another exec PID namespace, so empty samples are not evidence of zero use or absence of descendants.',
        '', 'Frozen disagreement fits a fresh learner for each of N mutation trials per mutable input; correcting a label can restart a full pass. The large 393-A-13915086 evidence set has 1,054 inputs. Active repeated fits are costly finite work, not proof of deadlock. No fit caching, N/D reduction or early stopping was introduced. Any incomplete 900-second case remains an execution limitation; no missing metric is labelled zero.',
        '', 'For remaining resource failures, options are: retain exact policy and record missing outcomes without replacement/retry; separately approve greater resources/time and reverify a prospective amendment; or approve a scientifically equivalent performance engineering revision after independent equivalence checks. Do not silently enlarge limits, reduce the population or screen on learner accuracy.',
        '', 'For the two label cases, consult `label_integrity_investigation.md`: observed output equality on undefined inputs is not trustworthy semantics. No original expected label exists for those generated learning observations. All original control input/output paths, hashes and diagnostic executions are retained.']
    (OUT/'nine_subject_failure_investigation.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps(dict(counts=counts,deadline_completed=len(checked),proposed_units=18000)))


if __name__=='__main__':main()

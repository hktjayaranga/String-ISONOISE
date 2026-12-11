"""Independent read-back audit of V11 proposal, saved raw units and preservation."""
from collections import Counter
import xml.etree.ElementTree as ET
from .common import *


def put(name,value):create(OUT/name,value)


def main():
    summary=read(OUT/'package_summary_before_independent_audit.json')
    n=summary['proposed']
    cohort_path=OUT/f'exact_cohort_manifest_{n}_PROPOSED.json'
    split_path=OUT/f'exact_split_plan_{n}_PROPOSED.json'
    cohort=read(cohort_path);splits=read(split_path)
    inventory=read(OUT/'updated_compatibility_inventory_200.json')['subjects']
    old=read(COHORT)['subjects']
    assert len(old)==len(inventory)==200
    assert len({(r['family'],r['subject_id']) for r in inventory})==200
    assert len({configuration(s) for s in old})==132
    proposed={(s['benchmark_family'],s['subject_identifier']) for s in cohort['subjects']}
    assert len(proposed)==n
    assert proposed=={(r['family'],r['subject_id']) for r in inventory if r['proposed_cohort_status']=='PROPOSED_INCLUDE'}
    assert all(r['technical_status']=='TECHNICALLY_COMPATIBLE' for r in inventory if (r['family'],r['subject_id']) in proposed)
    assert dict(Counter(s['benchmark_family'] for s in cohort['subjects']))==summary['family_counts']
    assert len({configuration(s) for s in cohort['subjects']})==summary['distinct_configurations']
    from tools.expanded_v9.controller import enumerate_units,verify_source
    from tools.expanded_v7.packaging import verify_split
    for s in old:verify_source(s)
    mapping={(s['benchmark_family'],s['subject_identifier']):s for s in splits['subjects']}
    assert set(mapping)==proposed and len(mapping)==len(splits['subjects'])
    for s in cohort['subjects']:verify_split(s,mapping[s['benchmark_family'],s['subject_identifier']])
    unit_manifest=read(OUT/'unit_manifest_PROPOSED_NOT_AUTHORIZED.json')['units']
    assert unit_manifest==enumerate_units(cohort) and len(unit_manifest)==n*90
    assert len({u['unit_id'] for u in unit_manifest})==n*90
    record=read(OUT/'researcher_approval_record_PENDING.json')
    assert len(record['decisions'])==7 and {d['id'] for d in record['decisions']}=={f'D{i}' for i in range(1,8)}
    assert all(d['researcher_approval_status']=='PENDING_RESEARCHER_APPROVAL' and d['chosen_option'] is None and d['human_authorization_evidence'] is None for d in record['decisions'])
    assert record['signature'] is None and record['final_execution_authorized'] is False
    for key in ('cohort','split','protocol','runtime_policy','implementation','unit_manifest','preparation_plan','label_policy'):
        item=record['bindings'][key]
        assert item['approval_status']=='PENDING_RESEARCHER_APPROVAL' and sha(item['path'])==item['sha256']
    for row in read(record['bindings']['implementation']['path']):assert sha(row['path'])==row['sha256']
    plan=read(OUT/'production_preparation_plan_PENDING.json')
    assert not Path(plan['output']).exists()
    blocked=read(OUT/'pending_preparation_check_result.json')
    assert blocked['exit_status']==2 and not blocked['output_created']
    before=read(OUT/'protected_before.json')
    changed=[]
    for path,expected in before.items():
        actual=ROOT/path
        if not actual.is_file() or sha(actual)!=expected:changed.append(path)
    seven=read(ROOT/'assessments/grammar2fix-expanded-readiness-v3-20261103/previous_seven_preservation_audit.json')
    historic=[]
    for unit in seven['units']:
        for f in unit['files']:
            path=Path(unit['canonical_path'])/f['relative_path']
            historic.append(dict(path=str(path),matches=path.is_file() and sha(path)==f['expected_sha256']))
    reserved_root=ROOT/'results/stage5/g2f600/revised-reserved-final-execution/raw'
    old_reserved={str(Path(p).relative_to(reserved_root)) for p in (ROOT/x for x in before) if p.is_relative_to(reserved_root)}
    actual_reserved={str(p.relative_to(reserved_root)) for p in reserved_root.rglob('*') if p.is_file()}
    assert not changed and len(seven['units'])==7 and len(historic)==98 and all(x['matches'] for x in historic)
    assert actual_reserved==old_reserved
    put('independent_historical_preservation_report.json',dict(status='PASS',
        protected_existing_files=len(before),changed_or_missing=changed,
        historical_units=7,historical_files=historic,old_reserved_namespace_unchanged=True,
        preservation_scope='Exact 73,223-file pre-task snapshot plus independent original seven-unit expected fingerprints; not every file on disk'))
    with (OUT/'independent_historical_preservation_report.md').open('x') as f:
        f.write('# Independent historical preservation verification\n\nPASS: all '+str(len(before))+' pre-task protected files match. The original seven completed units independently match all 98 expected file hashes. The old reserved namespace has no new or removed files. See the accompanying JSON for exact paths and scope.\n')
    # Independently recheck every completed V11 raw output; failure outputs do not gain metrics.
    from tools.expanded_v10.verification import audit_completed
    raw_audits=[]
    reserved_ids={u['unit_id'] for u in enumerate_units(read(COHORT))}
    requests=[]
    for path in sorted(OUT.rglob('request.json')):
        request=read(path)
        if 'unit_id' not in request:continue
        assert request['scope']=='DISPOSABLE_NONFINAL_SMOKE' and request['unit_id'] not in reserved_ids
        requests.append(str(path))
        folder=path.parent
        if (folder/'completion.json').exists() and read(folder/'completion.json')['status']=='COMPLETED':
            raw_audits.append(audit_completed(folder))
    # Session visibility did not prove process death. Reconcile both attempts.
    original_count=OUT/'count_memory_cases/2'
    assert read(original_count/'completion.json')['status']=='COMPLETED'
    assert read(OUT/'explicit_interrupted_case_recheck_result.json')['status']=='COMPLETED'
    put('controller_and_query_raw_verification.json',dict(status='PASS_FOR_COMPLETED_DISPOSABLE_OUTPUTS',
        audits=raw_audits,disposable_requests=requests,reserved_unit_id_intersections=0,
        original_200_query_budget_coverage='PARTIAL_RESOURCE_TIMEOUTS',approved_production='NOT_TESTED',
        assessment_deviation='Unnecessary disposable 41-C count recheck may have overlapped a still-running original. No final units; sequential GC evidence is primary.'))
    figures=[]
    for path in sorted((OUT/'SYNTHETIC_GRAPH_REGRESSION_NOT_RESULTS').glob('SYNTHETIC_NOT_RESULTS_figure*')):
        old_path=V10/'SYNTHETIC_PIPELINE_TEST_NOT_RESULTS'/path.name
        figures.append(dict(path=str(path),sha256=sha(path),matches_v10=old_path.is_file() and sha(path)==sha(old_path)))
    assert len(figures)==18 and all(r['matches_v10'] for r in figures)
    put('graph_pipeline_regression_verification.json',dict(status='PASS_SYNTHETIC_ONLY',figures=figures,scientific_results=False))
    test_reports=[]
    for name in ('FINAL_targeted_regression_tests.xml','FINAL_new_dispatch_regression_tests.xml'):
        root=ET.parse(OUT/name).getroot()
        cases=list(root.iter('testcase'))
        failures=sum(any(c.tag in ('failure','error') for c in x) for x in cases)
        skipped=sum(any(c.tag=='skipped' for c in x) for x in cases)
        assert not failures
        test_reports.append(dict(path=str(OUT/name),tests=len(cases),passed=len(cases)-skipped,
                                 skipped=skipped,failures=failures))
    put('targeted_test_verification.json',dict(status='PASS',reports=test_reports,
        note='Different test files; earlier intermediate reruns are not added to these totals.'))
    fields=dict(PROPOSED_SUBJECTS=n,TECHNICALLY_COMPATIBLE=n,
        MEMORY_FAILURES_RESOLVED=3,MEMORY_FAILURES_REMAINING=0,
        LABEL_INTEGRITY_ISSUES_RESOLVED=0,LABEL_INTEGRITY_ISSUES_REMAINING=2,
        SUBJECTS_REQUIRING_COHORT_DECISION=len(summary['exclusions']),
        FROZEN_ALGORITHM_EQUIVALENCE='PASS',FINAL_CONTROLLER_VERIFICATION='PARTIAL',
        QUERY_BUDGET_VERIFICATION='PARTIAL',APPROVAL_DECISIONS_OPEN=7,
        PRODUCTION_DATASET_APPROVED='NO',FINAL_PROTOCOL_APPROVED='NO',FINAL_EXECUTION_AUTHORIZED='NO',
        NEW_RESERVED_FINAL_UNITS_EXECUTED=0,HISTORICAL_SEVEN_PRESERVED='YES',
        FROZEN_SCIENTIFIC_ALGORITHMS_MODIFIED='NO',
        conditional_units=n*90,resource_deadline_cases_remaining=2,
        status='BLOCKED_WITH_EXACT_REMAINING_ISSUES',
        DISPOSABLE_ASSESSMENT_DEVIATION='UNNECESSARY_RECHECK_POSSIBLE_OVERLAP_RECORDED',
        scope='Memory failure resolution is observed under bounded disposable controls; original 200 is not cleared. Proposed exclusions remain unapproved.')
    put('required_final_report.json',fields)
    put('final_readiness_gate_report.json',dict(status='BLOCKED_PENDING_RESEARCHER_APPROVAL',
        engineering_fixture_and_completed_control_checks='PASS',original_200_technical_coverage='PARTIAL',
        exact_remaining_cases=summary['exclusions'],proposed_alternative_population=n,
        open_decisions=7,production_dataset='NOT_GENERATED_NOT_APPROVED',
        campaign_and_batch='NOT_CREATED_NOT_AUTHORIZED',preservation='PASS',
        separate_full_grammar2fix_rq1='OUTSIDE_THIS_CAMPAIGN'))
    lines=['# V11 final five-blocker resolution', '',
      f'Proposed alternative: **{n} identities, {summary["distinct_configurations"]} configurations, {n*90:,} conditional fixed-evidence units**. The original 200-identity proposal remains unchanged and is not fully cleared.', '',
      'All three observed sparse-allocation memory failures were prevented in the bounded V11 controls. Two subjects still hit the 900-second deadline; two subjects still lack a complete source-defined clean-generation path. Their prospective deferrals require explicit researcher approval.', '',
      f'Family counts: {summary["family_counts"]}. The additional duplicate-content identities remain explicit in configuration_membership_PROPOSED.json. No population decision used detector accuracy, recall or F1.', '',
      '## Evidence and limits', '',
      f'The regression records contain {sum(x["passed"] for x in test_reports)} passed tests. Completed disposable units independently pass raw metric, trusted-call, correction and condition reconciliation. The synthetic graph regression reproduces all 18 PDF/SVG/PNG files byte for byte. Positive approved-production execution is NOT_TESTED because no approved production dataset exists.', '',
      f'All {len(before):,} protected pre-task files match; the seven historical units independently match their 98 expected files. No reserved unit ID was executed. Frozen scientific source hashes match. This assessment spans 4–5 November 2026; its directory retains its creation date.', '',
      '## Researcher review', '',
      'Read researcher_D1_D7_approval_record.md, three_subject_memory_investigation_and_remediation.md, the two label-integrity reports, resource_and_execution_policy_proposal.md and revised_fixed_evidence_protocol_APPROVAL_DRAFT.md. The exact source-preparation gate and prerequisites are in next_researcher_action.md. All seven approvals remain pending.', '',
      '```text']
    lines.extend(f'{k} = {v}' for k,v in fields.items() if k.isupper())
    lines.extend(['```', '', '**BLOCKED_WITH_EXACT_REMAINING_ISSUES**: the original 200 is not execution-ready. The explicit smaller proposal is ready for the researcher to review; it is not an approved amendment.'])
    with (OUT/'README.md').open('x') as f:f.write('\n'.join(lines)+'\n')
    blockers=['# Exact remaining blockers', '',
      'The original 200-identity proposal has the following four unresolved cases. No identity has been silently removed.', '']
    for row in inventory:
        if row['technical_status']!='TECHNICALLY_COMPATIBLE':blockers.append(f"- `{row['family']}:{row['subject_id']}` — {row['technical_status']}: {row['reason']}. Evidence: `{row['evidence']}`.")
    blockers.extend(['',f'Approve or reject the exact {n}-identity prospective alternative and its named deferrals. Retaining all 200 instead requires a validated source-defined generation policy for the two label cases and a separately approved finite resource/design amendment for the two deadline cases.', '',
      'All D1–D7 remain pending. Fresh production training evidence, its independent label/leakage/noise audits, a production dataset fingerprint, an exact campaign and a finite first-batch authorization are absent. A complete approved all-subject production evidence-generation command is not claimed; the prepared source gate is the next bounded preparation step after approval.', '',
      'The full interactive Grammar2Fix RQ1 study is outside this campaign and is not a prerequisite for the fixed-evidence experiment.'])
    with (OUT/'remaining_blockers.md').open('x') as f:f.write('\n'.join(blockers)+'\n')
    details=['# Implementation and targeted verification', '',
      'Frozen src/ algorithms and all protected prior evidence were hash-verified unchanged. New code is confined to tools/expanded_v11 and the two V11 unit-test files. No commit or push was performed.', '',
      '- memory.py reclaims unreachable vectorizer cycles every 100 model fits; it forwards the same estimator, arguments and result.',
      '- count_cache.py is an optional exact document-count replay, pinned to the inspected upstream implementation; fresh vocabulary, sparse matrix and Decision Tree are retained. It is only enabled if explicitly selected in the approved uniform resource policy.',
      '- supervision.py records wait4 CPU/RSS receipts and kills child process groups on completion or timeout. It does not claim aggregate cgroup enforcement.',
      '- execution_controller.py / execution_worker.py / campaign_authorization.py adapt the existing immutable store and frozen four-condition path to an exact approved population and resource mode. New final and genuine plotting gates reject pending records before writes.',
      '- preparation.py verifies approved source/split/seed bindings and copies fresh train-only sources; it does not promote disposable evidence or approve a dataset.',
      '- source_boundary.py and the isolated C clean-generation guard are diagnostic test scaffolding. Unsafe program inputs remain unlabelled. Their use as a scientific generation policy has not been approved.', '',
      '## Actual test records', '']
    details.extend(f'- `{r["path"]}`: {r["passed"]} passed, {r["failures"]} failures, {r["skipped"]} skipped.' for r in test_reports)
    details.extend(['', 'The 229-test suite deselected the graph pytest case because the actual complete synthetic pipeline was executed separately. Earlier intermediate reruns are not added to these counts. The tests cover exact matrix/tree/prediction and RNG/query equivalence, metrics and undefinedness, source boundaries, approval rejection, fresh source copying, timeout/child cleanup, immutable claims, duplicate/resume handling, malformed budgets and resource-mode rejection.', '',
      'Independent actual-data checks additionally compare 270 temporary learner fits on the three affected evidence sets, complete cross-family raw bundles/traces, the two-component lcs_length path, actual trusted-call logs and the final dispatch controls. Production execution under a real approved dataset is NOT_TESTED. The two timeout cases have partial evidence and no fabricated measured metrics.', '',
      'All 18 synthetic figures reproduce V10 hashes. They are marked SYNTHETIC_NOT_RESULTS and cannot substantiate scientific findings. Genuine figures must pass the new externally approved campaign gate.'])
    with (OUT/'implementation_and_targeted_verification.md').open('x') as f:f.write('\n'.join(details)+'\n')
    commands='''# Verification commands and evidence

Run from /home/thilina-jayaranga/Documents/string-isonoise with PYTHONPATH=src:., PYTHONDONTWRITEBYTECODE=1 and all BLAS/OpenMP thread counts set to 1. No command below authorizes scientific execution.

The completed 229-test regression set is recorded in FINAL_targeted_regression_tests.xml/log (229 passed, one graph test deselected). It covers test_expanded_v11.py, test_expanded_v7.py, test_expanded_v7_runtime.py, test_expanded_v9.py, test_expanded_v10.py and the core algorithm/query/noise/serialization files. Its earlier reruns are not added to the final count. The separately executed final dispatcher fixture command was:

```bash
.venv/bin/python -m pytest -q tests/unit/test_expanded_v11_controller.py --junitxml=assessments/final-five-blocker-resolution-v11-20261104/FINAL_new_dispatch_regression_tests.xml
```

The final disposable worker-route controls were executed with:

```bash
.venv/bin/python -m tools.expanded_v11.final_dispatch_controls
```

The explicit interrupted-target recheck was executed once in a new namespace using:

```bash
.venv/bin/python -m tools.expanded_v11.recheck_interrupted_count_control
```

Both modules are create-only; repeating them against the same directories is intentionally rejected. Original GC and exact-count investigation plans, controller completion receipts and worker argv are retained beside every unit. The original count_memory_cases/2 process eventually completed. Its apparent interruption was an incorrect inference from a lost session handle; the unnecessary recheck and possible concurrency overlap are documented in assessment_control_deviation.json. Sequential GC controls support the chosen policy.

The full synthetic-only graph pipeline was executed using:

```bash
/home/thilina-jayaranga/anaconda3/bin/python3 -m tools.expanded_v10.analysis --index assessments/pre-execution-compatibility-v9-20261104/synthetic_fixture_verified/index.json --output assessments/final-five-blocker-resolution-v11-20261104/SYNTHETIC_GRAPH_REGRESSION_NOT_RESULTS --synthetic
```

The V11 proposal and independent verification commands were:

```bash
.venv/bin/python -m tools.expanded_v11.package
.venv/bin/python -m tools.expanded_v11.preparation check assessments/final-five-blocker-resolution-v11-20261104/production_preparation_plan_PENDING.json
.venv/bin/python -m tools.expanded_v11.audit
```

The pending preparation command exits 2 before output creation. The other two modules publish new assessment artifacts only. Raw source/label diagnostic commands, outputs and hashes are in two_label_case_results.json, label_cases/*/input_probes.jsonl, checksum_memory_sanitizer_DIAGNOSTIC_ONLY/report.json and the per-control plans. These diagnostics do not replace the production golden oracle.
'''
    with (OUT/'verification_commands.md').open('x') as f:f.write(commands)
    entries=[dict(path=str(p.relative_to(OUT)),sha256=sha(p)) for p in sorted(OUT.rglob('*')) if p.is_file()]
    put('V11_artifact_fingerprints.json',dict(status='ASSESSMENT_NOT_APPROVED_SCIENTIFIC_DATA',files=entries,
        note='This inventory excludes itself and captures files present at final audit publication.'))
    print('INDEPENDENT_AUDIT_PASS',n,'PROPOSED',len(before),'PRESERVED_FILES',len(raw_audits),'COMPLETED_RAW_AUDITS')


if __name__=='__main__':main()

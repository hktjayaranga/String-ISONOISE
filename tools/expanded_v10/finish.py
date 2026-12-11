"""Publish final handover after all bounded probes and independent checks finish."""
from pathlib import Path
import xml.etree.ElementTree as ET
from .common import *


def test_summary(name):
    path=OUT/name;root=ET.parse(path).getroot()
    suites=list(root.iter('testsuite'))
    counts={key:sum(int(s.get(key,0)) for s in suites) for key in ['tests','failures','errors','skipped']}
    assert counts['failures']==counts['errors']==0
    return dict(path=str(path),sha256=sha(path),**counts)


def main():
    matrix=read(OUT/'updated_technical_compatibility_matrix_200.json');gate=read(OUT/'final_readiness_gate_report.json')
    preservation=read(OUT/'independent_preservation_and_consistency_verification_CORRECTED.json');assert preservation['status']=='PASS'
    deadlines=read(OUT/'seven_deadline_final_dispositions.json')['subjects']
    regression=[test_summary(name) for name in ['FINAL_ALL_regression_tests.xml','frozen_kernel_regression_tests.xml']]
    create(OUT/'controller_integration_verification_report.json',dict(engineering_fixture_tests='PASS',
        regression=regression,retained_completed_raw_integrations=191,
        new_completed_subjects=sum(r['status']=='COMPLETED' for r in deadlines),
        tests=['atomic create-only claims','duplicate protection','matching resume and changed-artifact rejection',
            'unfinished claim never retried','structured timeout distinct from semantic labels',
            'failed process and missing result null metrics','pending approvals reject before writes',
            'exact batch binding','input-domain governance and data gate','correction counts and call-label integrity',
            'genuine analysis rejected before publication without approvals'],
        approved_production_end_to_end='NOT_TESTED',final_controller_tests='PARTIAL',
        actual_query_budget_tests='PARTIAL',
        query_scope='Completed disposable integrations reconcile actual calls and equal budgets; incomplete cases lack a valid paired completion; no production data exists',
        protected_files=preservation['protected_files_checked'],historical_seven='PRESERVED',
        known_limitations=['Early profiling code was refined during the sequential disposable campaign; exact current controller/worker hashes are bound on the explicit diagnostic control, not retrospectively asserted for earlier instrumentation.',
            'Traceback displayed source lines can reflect updated instrumentation files; frozen scientific source files and benchmark source hashes remained unchanged.',
            'Two earlier failure-recording paths exhausted memory and did not preserve the initiating exception; their worker logs and resource profiles remain intact.',
            'The separate exec monitor cannot inspect workers in another PID namespace. Actual worker getrusage is retained, and the explicit diagnostic control samples within its own exec namespace.']))
    paths=[Path(x['path']) for x in read(V9/'implementation_manifest.json')]
    paths+=sorted((ROOT/'tools/expanded_v10').glob('*.py'))+[ROOT/'tests/unit/test_expanded_v10.py']
    implementation=[dict(path=str(p),sha256=sha(p)) for p in paths]
    create(OUT/'implementation_manifest.json',implementation)
    # Update only this new unsigned V10 draft to its final auditable implementation list.
    pending=read(OUT/'researcher_approval_record_PENDING.json')
    for decision in pending['decisions']:
        if decision['id'] in ('D2','D6'):
            path=OUT/'two_label_integrity_resolution_records_FINAL.json'
            decision['supporting_artifacts'].append(dict(path=str(path),sha256=sha(path)))
    pending['bindings']['implementation']=dict(path=str(OUT/'implementation_manifest.json'),sha256=sha(OUT/'implementation_manifest.json'),approval_status='PENDING_RESEARCHER_APPROVAL')
    import json
    (OUT/'researcher_approval_record_PENDING.json').write_text(json.dumps(pending,indent=2,sort_keys=True)+'\n')
    counts=matrix['counts'];compatible=counts.get('TECHNICALLY_COMPATIBLE',0);failed=counts.get('TECHNICAL_FAILURE',0);blocked=counts.get('BLOCKED_BY_SCIENTIFIC_POLICY',0)
    resolved=sum(r['status']=='COMPLETED' for r in deadlines)
    final=dict(TOTAL_SUBJECTS=200,TECHNICALLY_COMPATIBLE=compatible,TECHNICAL_FAILURES=failed,
        BLOCKED_BY_SCIENTIFIC_POLICY=blocked,NOT_TESTED=0,
        LABEL_INTEGRITY_ISSUES_RESOLVED=0,LABEL_INTEGRITY_ISSUES_REMAINING=2,
        DEADLINE_CASES_RESOLVED=resolved,DEADLINE_CASES_REMAINING=7-resolved,
        FINAL_CONTROLLER_TESTS='PARTIAL',ACTUAL_QUERY_BUDGET_TESTS='PARTIAL',RESULT_SCHEMA_READY='YES',GRAPH_PIPELINE_READY='YES',
        RESEARCHER_DECISIONS_OPEN=7,PRODUCTION_EVIDENCE_APPROVED='NO',FINAL_PROTOCOL_APPROVED='NO',FINAL_EXECUTION_READY='NO',
        NEW_RESERVED_FINAL_UNITS_EXECUTED=0,HISTORICAL_SEVEN_PRESERVED='YES')
    create(OUT/'required_final_reporting.json',final)
    lines=['# V10 compatibility blocker resolution','',
        '**No final scientific execution is authorized or performed.** This is a new disposable assessment. The old 44-subject continuation remains blocked and its seven completed units are preserved.',
        '',f'All 200 identities are accounted for: **{compatible} technically compatible within tested scope, {failed} technical failures under the proposed limits, {blocked} source-defined label-policy blockers, zero untested identities.** All 200 separately remain pending researcher approval. Four family counts remain 81 Codeflaws, 80 Syllables, 35 Checksum and four QuixBugs; 132 configurations; conditional 18,000 units.',
        '',f'Of seven previous 60-second deadline cases, {resolved} completed the 900-second disposable check and {7-resolved} remain incomplete. No N/D, learner, mutation/noise algorithm, benchmark source or recorded scientific label was changed. The exact two undefined-input cases remain unresolved policy choices; identifying their causes did not make their labels trustworthy.',
        '', '## Read these artifacts','',
        '- `nine_subject_failure_investigation.md`: all nine exact identities, limits, timings and disposition.',
        '- `label_integrity_investigation.md`, `two_label_integrity_resolution_records_FINAL.json`, `label_cases/`: exact inputs, expected-output provenance, repeated raw outputs, corrected strict source proposal and diagnostic builds; initial raw records retained.',
        '- `seven_deadline_final_dispositions.json`, `deadline_cases/`, `diagnostic_recheck/`: complete profiles, failure logs, completed raw evidence and explicit diagnostic-control history.',
        '- `updated_technical_compatibility_matrix_200.csv` and `.json`: technical status separate from governance.',
        '- `controller_integration_verification_report.json`, regression XML/logs: disposable versus approved-production verification scope.',
        '- `result_schema_analysis_pipeline_verification_FINAL.json`: saved metrics, corrections, partial/actual trusted-query evidence and current synthetic wrapper test; no scientific figures.',
        '- `remaining_approval_decision_matrix.md`, `researcher_approval_record_PENDING.json`, `label_policy_APPROVAL_DRAFT.json`: all D1–D7 pending, with exact added domain choices.',
        '- `expanded_fixed_evidence_protocol_APPROVAL_DRAFT.md`, `production_evidence_generation_plan.md`, `first_authorized_batch_instructions.md`: next actions and execution boundary.',
        '- `independent_preservation_and_consistency_verification_CORRECTED.json`: 72,915 protected files and 98 files across seven historical units checked; one preexisting baseline-omission snapshot has no before-content hash, with the initial failed check retained.',
        '- `implementation_manifest.json`, `assessment_artifact_manifest.json`, `verification_commands.md`: code/data provenance and reproducible checks.',
        '', '## Exact next researcher action','',
        'Review D1–D7 without reusing historical approvals. Decide the two input-domain/invalid-generation choices in D2/D6 and the resource/termination disposition of each remaining technical failure. Approve exact protocol/cohort/split/runtime and implementation fingerprints. Then implement and verify the selected clean-generation boundary, generate fresh train-only candidates and independently audit their labels, disjointness, protected seeds and all noise manifests. Dataset approval and final batch authorization are separate later steps.',
        '', 'The production precheck currently rejects pending D1 before writing evidence. There is no valid all-200 approved production-generation command while the source-defined isolated generation boundary is absent. No final protocol, candidate data or campaign was silently frozen.',
        '', '## Current reporting','', '```text']
    lines += [f'{k} = {v}' for k,v in final.items()]+['```']
    (OUT/'README.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps(final))


if __name__=='__main__':main()

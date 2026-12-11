"""Independent final read-back; no learning, scientific approval or final units."""
from collections import Counter
import subprocess
import sys
import xml.etree.ElementTree as ET
from .common import *


def pointer(value,path):
    for key in path.lstrip('/').split('/'):
        value=value[int(key)] if isinstance(value,list) else value[key]
    return value


def contextual_references():
    rows=read(OUT/'literal_path_reference_inventory.json')['missing_requires_context'];resolved=[]
    for row in rows:
        data=read(V11/row['origin']);path=row['path'];part=row['pointer']
        if part=='/build' and data['subject']['benchmark_family']=='QuixBugs':
            outcome='UNUSED_C_BUILD_DIRECTORY_FOR_PYTHON_ADAPTER'
        elif '#' in path:
            base,fragment=path.rsplit('#',1);source=read(base)
            context=pointer(data,part.rsplit('/',1)[0])
            if fragment=='assessment-derived-input':
                assert context['input_components']==source['input_components']
            else:
                candidates=[c for c in source['candidates'] if c['candidate_id']==fragment]
                assert len(candidates)==1 and candidates[0]['input_components']==context['input_components']
            outcome='VALID_JSON_PROVENANCE_FRAGMENT_NOT_A_LITERAL_FILENAME'
        elif row['origin'].startswith(('label_generation/0/','label_generation/1/')) and part=='/output':
            log=(V11/row['origin']).parent/'generation.log'
            assert "__main__.__spec__ is None" in log.read_text()
            outcome='INTENTIONALLY_ABSENT_OUTPUT_OF_RECORDED_FAILED_MODULE_LAUNCH'
        else:raise ValueError('Unresolved reference: '+str(row))
        resolved.append(dict(**row,resolution=outcome))
    create(OUT/'literal_path_reference_context_resolutions.json',dict(status='PASS_NO_UNEXPLAINED_MANDATORY_PATHS',
        resolutions=resolved,unresolved=0,
        archived_hash_discrepancies=10,archived_hash_discrepancy_reason='Superseded draft pointers and pre-audit code fingerprints; none is a current approved binding.'))


def actual_controller_readback():
    from tools.expanded_v11 import execution_controller as dispatcher
    from tools.expanded_v10.verification import audit_completed
    sources=[V11/'final_dispatch_controls/2',V11/'final_dispatch_controls/1']
    reports=[];prior=dispatcher.OUT;dispatcher.OUT=OUT
    try:
        for i,source in enumerate(sources):
            folder=OUT/'controller_disposable_checks'/str(i)
            receipt=read(folder/'completion.json');request=read(folder/'request.json')
            assert receipt['status']=='COMPLETED' and request['scope']=='DISPOSABLE_NONFINAL_SMOKE'
            audit=audit_completed(folder);result=read(folder/'result.json')
            assert set(result['conditions'])=={'NC','RND','SISON','FULL'}
            assert result['query_budget']['SISON']==result['query_budget']['RND']
            assert read(folder/'raw_evidence_bundle.json')==read(source/'raw_evidence_bundle.json')
            assert read(folder/'trace.json')==read(source/'trace.json')
            assert dispatcher.perform(request,timeout=900,resume=True)==receipt
            reports.append(dict(subject=request['subject']['subject_identifier'],execution_status='COMPLETED',
                raw_audit=audit,query_budget=result['query_budget'],resume_unchanged=True,
                raw_and_trace_equal=True,source_request=str(source/'request.json'),output=str(folder)))
    finally:dispatcher.OUT=prior
    # Preserve the initial audit-helper failure instead of changing controller results.
    old=OUT/'actual_controller_check_results.json'
    notes=OUT/'audit_development_notes';notes.mkdir(exist_ok=True)
    initial=read(old)
    old.rename(notes/'controller_helper_status_name_collision_initial.json')
    create(notes/'controller_helper_correction.json',dict(
        reason='The helper merged an independent audit status PASS into the execution status COMPLETED, then tested for COMPLETED and falsely reported aggregate FAIL. The unchanged worker/controller receipts were COMPLETED.',
        initial_helper_exit_status=1,controller_process_failures=0,scientific_or_unit_outputs_modified=False,
        correction='Keep execution and audit statuses in separate fields; independently re-read all raw evidence and durable completion receipts without rerunning units.'))
    create(OUT/'actual_controller_check_results.json',dict(status='PASS_DISPOSABLE_PRODUCTION_COMPATIBLE_PATH',
        subjects=reports,approved_production_execution='NOT_TESTED_NO_APPROVED_DATASET',
        reserved_units_executed=0))


def main():
    contextual_references();actual_controller_readback()
    root=ET.parse(OUT/'targeted_controller_and_audit_tests.xml').getroot();cases=list(root.iter('testcase'))
    assert len(cases)==31 and not any(c.tag in ('failure','error','skipped') for t in cases for c in t)
    assert '31 passed' in (OUT/'targeted_controller_and_audit_tests.log').read_text()
    required=['README.md','V11_artifact_fingerprints.json','exact_cohort_manifest_196_PROPOSED.json',
        'exact_split_plan_196_PROPOSED.json','unit_manifest_PROPOSED_NOT_AUTHORIZED.json',
        'updated_compatibility_inventory_200.json','updated_compatibility_inventory_200.csv',
        'three_subject_memory_investigation_and_remediation.md','codeflaws_123A_label_integrity_decision.md',
        'checksum_005_label_integrity_decision.md','researcher_approval_record_PENDING.json',
        'resource_policy_PROPOSED.json','implementation_manifest_PROPOSED.json',
        'three_target_feature_tree_prediction_equivalence.json','FINAL_targeted_regression_tests.xml',
        'FINAL_targeted_regression_tests.log','FINAL_new_dispatch_regression_tests.xml',
        'FINAL_new_dispatch_regression_tests.log','assessment_control_deviation.json',
        'production_evidence_generation_requirements.md','next_researcher_action.md',
        'independent_historical_preservation_report.json']
    assert all((V11/n).is_file() for n in required)
    create(OUT/'required_V11_artifacts_check.json',dict(status='PASS',
        artifacts=[dict(path=str(V11/n),sha256=sha(V11/n)) for n in required]))
    approval_path=OUT/'researcher_approval_record_CONSOLIDATED_PENDING.json'
    approval=read(approval_path)
    assert approval['signature'] is None and approval['final_execution_authorized'] is False
    assert len(approval['decisions'])==7 and all(d['researcher_approval_status']=='PENDING_RESEARCHER_APPROVAL' and d['human_authorization_evidence'] is None for d in approval['decisions'])
    for name,b in approval['bindings'].items():
        if b.get('path'):assert sha(b['path'])==b['sha256']
    command=[sys.executable,'-m','tools.expanded_v12.gate','inputs',str(OUT/'production_preparation_plan_CONSOLIDATED_PENDING.json')]
    checked=subprocess.run(command,cwd=ROOT,env=env(),capture_output=True,text=True,timeout=30)
    assert checked.returncode==2 and 'D1 is pending' in checked.stdout
    output=Path(read(OUT/'production_preparation_plan_CONSOLIDATED_PENDING.json')['output'])
    assert not output.exists()
    create(OUT/'consolidated_input_gate_check.json',dict(command=command,exit_status=checked.returncode,
        stdout=checked.stdout,stderr=checked.stderr,production_output_created=False))
    before=read(OUT/'V11_before.json')
    after={str(p.relative_to(V11)):sha(p) for p in V11.rglob('*') if p.is_file()}
    assert before==after
    protected=read(V11/'protected_before.json');bad=[]
    for name,h in protected.items():
        p=ROOT/name
        if not p.is_file() or sha(p)!=h:bad.append(name)
    assert not bad
    reserved=ROOT/'results/stage5/g2f600/revised-reserved-final-execution/raw'
    old_names={str(p.relative_to(reserved)) for p in (ROOT/n for n in protected) if p.is_relative_to(reserved)}
    current_names={str(p.relative_to(reserved)) for p in reserved.rglob('*') if p.is_file()}
    assert old_names==current_names
    from tools.expanded_v9.controller import enumerate_units
    reserved_ids={r['unit_id'] for r in enumerate_units(read(V11/'exact_cohort_manifest_196_PROPOSED.json'))}
    for p in (OUT/'controller_disposable_checks').rglob('request.json'):
        r=read(p);assert r['scope']=='DISPOSABLE_NONFINAL_SMOKE' and r['unit_id'] not in reserved_ids
    create(OUT/'final_preservation_and_execution_scope_check.json',dict(status='PASS',V11_files_unchanged=len(before),
        protected_old_files_unchanged=len(protected),previous_seven_preserved=True,
        historical_reserved_membership_unchanged=True,new_reserved_final_units_executed=0,
        frozen_scientific_algorithms_modified=False))
    status=dict(V11_files=638,current_proposal_invariants='PASS',supplied_original_ZIP='NOT_AVAILABLE',
        new_verified_zip_snapshot='PASS',archived_superseded_hash_references=10,unresolved_mandatory_references=0,
        subjects=196,configurations=128,unique_proposed_units=17640,deferrals=4,
        original_test_evidence_verified=238,new_targeted_tests_passed=31,
        controller_disposable_integration='PASS',actual_query_pairs=[[5,5],[6,6]],
        approved_production_controller_execution='BLOCKED_NOT_TESTED',
        D1_D7_pending=7,production_candidate_subjects_generated=0,production_dataset_approved=False,
        final_protocol_frozen=False,independent_production_readiness='BLOCKED',first_batch_authorized=False,
        historical_seven_preserved=True,new_reserved_final_units_executed=0)
    create(OUT/'final_status.json',status)
    write_docs(status,approval_path)
    files=[dict(path=str(p.relative_to(OUT)),sha256=sha(p)) for p in sorted(OUT.rglob('*')) if p.is_file()]
    create(OUT/'AUDIT_OUTPUT_FINGERPRINTS.json',dict(files=files,note='Excludes this index itself.'))
    print('FINAL_AUDIT_READBACK_PASS_PENDING_APPROVAL',len(before),'UNCHANGED_V11_FILES')


def write_docs(status,approval_path):
    text=f'''# Independent V11 package audit and consolidated approval

The active V11 proposal passes: 638 unchanged files; 196 exact archive-derived identities; four explicit deferrals; 128 configurations; 17,640 unique proposed units. All JSON/JSONL, CSV and XML files parse with strict checks. Every recorded payload hash matches. All current source, split, parameter, runtime, implementation and completion-artifact bindings match.

No original V11 ZIP was available. The existing repository ZIP predates V11. A new V11_filesystem_snapshot_NEWLY_CREATED.zip was created from the exact 638-file directory and independently verified by member CRC and SHA-256. It contains the V11 payload; external benchmark and supporting references remain external.

Ten stale hash references belong to archived superseded drafts under V11/corrections. They are preserved and disclosed, not current production inputs. The 16 apparent missing literal paths resolve to JSON provenance fragments, unused C-build paths in Python requests, and absent outputs from two documented failed module launches. No mandatory current reference remains unexplained. The original V11 disposable overlap deviation remains visible.

The 238 existing test results were checked against both JUnit cases and console logs. New targeted execution checks passed 31 tests, including exact frozen algorithm trace/RNG equivalence, the actual 1536-MiB OS limit rejecting a 2-GiB allocation, null failed metrics, timeout/descendant cleanup, interruption, incomplete claims, resume and approval rejection. Two sequential actual V11 dispatcher controls completed NC/RND/SISON/FULL and independently reconstructed raw metrics, corrections and trusted events: SISON/RND actual queries were 5/5 and 6/6. Their raw bundles and traces exactly matched existing development evidence. No source or scientific algorithm was changed.

The two disposable controller units themselves succeeded. An initial V12 helper incorrectly overwrote execution status COMPLETED with audit status PASS, producing a false aggregate FAIL. Both original receipts are retained; final reports independently re-read the raw artifacts and separate these statuses. The audit helper correction and the first relative-reference base correction are retained in audit_development_notes. No controller output was rewritten or unit rerun to conceal an error.

All 73,223 protected prior files and V11's entire 638-file package remain unchanged. The seven historical scientific units retain all 98 original expected file hashes; their reserved namespace membership is unchanged. New reserved-final executions: zero.

## Single pending approval record

Canonical record: `{approval_path}`. SHA-256: `{sha(approval_path)}`.
Read D1_D7_CONSOLIDATED_RESEARCHER_APPROVAL.md for the human-readable view. It binds exact source/reference/suite, input/seed/label, cohort, split, parameter, resource, implementation, analysis-policy and protocol fingerprints. Every D1–D7 choice remains pending. There is no approval signature, production dataset approval, protocol freeze or batch authorization.

## Production and final readiness

Zero of 196 fresh candidate production evidence packages have been generated. This is blocked by missing scientific input/execution approvals. The V11 preparation tool currently prepares fresh train-only source mirrors only; it is not a complete all-subject production clean-evidence generation dispatcher. That generation step and its independent repeated reference-label, source/hash, protected-seed, noise and leakage audits must be completed after input approval. Disposable evidence cannot be promoted.

The actual production-compatible dispatcher has passing disposable engineering checks. Genuine approved-production execution remains untested because approved production evidence does not exist. The read-only V12 gate additionally checks the explicit policy fingerprints and external protocol freeze before delegating to the V11 authorization checks. It currently blocks at D1 with exit status 2 and creates no production output.

Before the first real batch: approve D1–D7 and exact scientific inputs; generate and independently verify all 196 candidate evidence packages; approve their dataset and environment fingerprints; explicitly freeze the exact protocol; obtain a passing independent readiness report bound to those inputs; and authorize an exact finite list of unit IDs, campaign destination, resource policy and continuation/no-retry policy with external researcher evidence. Old 44-subject approvals cannot be reused. Separate full Grammar2Fix RQ1 is outside this campaign.
'''
    with (OUT/'README.md').open('x') as f:f.write(text)
    with (OUT/'verification_commands.md').open('x') as f:
        f.write('''# Executed verification

From the repository, using PYTHONPATH=src:., PYTHONDONTWRITEBYTECODE=1 and one BLAS/OpenMP thread:

```bash
.venv/bin/python -m tools.expanded_v12.package_audit
.venv/bin/python -m tools.expanded_v12.path_references
.venv/bin/python -m tools.expanded_v12.consolidate
.venv/bin/python -m tools.expanded_v12.controller_check
.venv/bin/python -m tools.expanded_v12.finalize
```

The initial controller-check helper exited 1 because it confused its audit status with its execution status; both actual unit receipts were COMPLETED. Finalization independently reconstructed both raw outputs and preserved the erroneous helper report. The initial generic reference report used an incorrect base for package-relative entries; its correction is preserved. Neither issue modified V11.

The targeted pytest command and complete output are recorded in targeted_controller_and_audit_tests.log/xml: test_expanded_v12.py, test_expanded_v11_controller.py, the V11 exact algorithm/RNG, fit-forwarding, no-retry, supervisor resource/descendant tests, and test_query_accounting.py. 31 passed. Existing V11 229+9 test evidence was read and checked against logs; it was not counted as new execution.

The consolidated input gate was actually executed, returned exit 2 (D1 pending), and created no production destination. Its exact argv/stdout/stderr are in consolidated_input_gate_check.json. The ZIP was tested by zipfile.testzip and every uncompressed member SHA-256 was compared with the independently captured V11 file snapshot.
''')


if __name__=='__main__':main()

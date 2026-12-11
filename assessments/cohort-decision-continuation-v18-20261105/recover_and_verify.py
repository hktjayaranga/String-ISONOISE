"""Read saved evidence only; never compile, execute a subject, approve, or generate.

Creates recovery reports beside the interrupted assessment. Does not rewrite any
approval-bound artifact or source implementation.
"""
import csv
import json
import re
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

from tools.expanded_v18.common import *
from tools.expanded_v18.authorization import (
    verify_inputs, verify_preservation, expected_configuration, implementation_snapshot,
)
from tools.expanded_v13.dependencies import snapshot
from tools.expanded_v7.packaging import source_input


def save(name, value):
    create(OUT / name, value)


def table(name, records):
    fields = list(dict.fromkeys(k for r in records for k in r))
    with (OUT / name).open('x', newline='') as f:
        writer = csv.DictWriter(f, fields)
        writer.writeheader()
        for r in records:
            writer.writerow({k: json.dumps(v, sort_keys=True) if isinstance(v, (dict, list)) else v for k, v in r.items()})


def evidence(name):
    p = OUT / name
    return dict(path=str(p), sha256=sha(p))


def main():
    review_before = sha(REVIEW)
    subjects, splits = verify_inputs()
    plan = verify_preservation()
    review = strict_read(REVIEW)
    assert review['configuration'] == expected_configuration()
    assert review['configuration_sha256'] == digest(review['configuration'])
    assert all(d['status'] == PENDING for d in review['decisions'])
    assert review['generation_approval'] == PENDING
    assert strict_read(OUT/'generator_implementation_16_1_0.json') == implementation_snapshot()
    assert strict_read(OUT/'runtime_dependencies_16_1_0.json') == snapshot()
    for group in ('scientific_bindings', 'generation_bindings'):
        for binding in review['configuration'][group].values():
            assert sha(binding['path']) == binding['sha256']
    assert not OUTPUT.exists()

    original = strict_read(ROOT/'assessments/grammar2fix-methodological-closure-v5-20261104/exact_proposed_cohort_manifest_200.json')['subjects']
    full = {key(s): s for s in original}
    original195, original_splits = previous.inventory()
    old = {key(s): s for s in original195}
    retained = {key(s): s for s in subjects}
    deferred_rows = strict_read(OUT/'deferrals_PROPOSED.json')['newly_proposed']
    assert set(old) == set(retained) | {key(s) for s in deferred_rows}
    assert len(full) == 200 and len(old) == 195 and len(retained) == 83
    for s in original:
        for role in ('buggy', 'golden'):
            assert sha(s[role+'_program_path']) == s[role+'_sha256']
    adjudication = {tuple(r['subject']): r for r in strict_read(OUT/'24_subject_adjudication.json')['subjects']}
    init = {tuple(r['subject']): r for r in strict_read(OUT/'initialization_identity_checks.json')['subjects']}
    blank = {tuple(r['subject']): r for r in strict_read(OUT/'blank_query_identity_checks.json')['subjects']}
    unsafe = {tuple(r['subject']): r for r in strict_read(OUT/'unsafe_query_diagnostics.json')['subjects']}
    risk = strict_read(OUT/'remaining_risk_review.json')['subjects']
    risk_by_identity = {tuple(r['subject']):r for r in risk}
    saved185 = strict_read(ROOT/'assessments/source-domain-closure-v17-20261105/final_remaining_185_domain_inventory.json')['subjects']
    query_records = {tuple(r['subject']): r for r in saved185}
    reports = strict_read(OUT/'memory_initialization_diagnostics.json')['reports']
    init_compile = {r['source_sha256']: r for r in reports}
    assert len(init) == 29 and len(blank) == 71 and not (set(init) & set(blank))

    records = []
    for ident in sorted(set(full)-set(retained)):
        s = full[ident]
        row = dict(subject=list(ident), buggy_program_path=s['buggy_program_path'], buggy_sha256=s['buggy_sha256'],
                   golden_program_path=s['golden_program_path'], golden_sha256=s['golden_sha256'],
                   original_suite_sha256_recorded=s['original_suite_sha256'],
                   decision_status='PROPOSED_DEFERRAL_PENDING_RESEARCHER_APPROVAL' if ident in old else 'PRIOR_DEFERRAL_PRESERVED',
                   based_on_learner_performance=False)
        if ident in init:
            r = init[ident]; ex = r['execution']; rep = init_compile[s['buggy_sha256']]
            assert r['source_sha256'] == s['buggy_sha256']
            assert r['protected_input'] == list(source_input(original_splits[ident]['protected_failing_input']))
            assert ex['input'] == r['protected_input'] and ex['exit_code'] != 0
            assert 'MemorySanitizer: use-of-uninitialized-value' in ex['stderr'] and r['label'] is None
            assert rep['compiler']['exit_code'] == 0 and sha(rep['source']) == s['buggy_sha256']
            binary = Path(ex['argv'][0]); assert binary.is_file()
            row.update(category='PROTECTED_INPUT_UNINITIALIZED_VALUE', affected='TRUSTED_INITIAL_FAILING_INPUT',
                       evidence=evidence('initialization_identity_checks.json'), input=r['protected_input'], input_fingerprint=digest(r['protected_input']),
                       diagnostic_binary_sha256=sha(binary), compiler_argv=rep['compiler']['argv'], diagnostic_stderr=ex['stderr'],
                       scientific_problem='Protected failing input reads indeterminate state; the saved FAIL cannot be accepted as a semantic label under the unchanged seed policy.',
                       necessity='Defer under current seed and generation protocol; a new seed/domain/algorithm policy has not been established or approved.',
                       confidence='CONFIRMED_MATCHED_SOURCE_AND_PROTECTED_INPUT_DIAGNOSTIC', label=None)
        elif ident in blank:
            r = blank[ident]; qr = risk_by_identity[ident]
            assert r['source_sha256'] == s['buggy_sha256'] and r['compile_exit'] == 0
            assert sha(qr['saved_query_path']) == qr['saved_query_sha256']
            assert r['query'] in rows(qr['saved_query_path']) and r['query']['input'] == [' ']
            assert r['exit_code'] != 0 and 'MemorySanitizer: use-of-uninitialized-value' in r['stderr'] and r['label'] is None
            binary = r['compile_argv'][-1]; assert sha(binary) == r['binary_sha256']
            text = Path(s['buggy_program_path']).read_text()
            row.update(category='WHITESPACE_QUERY_FAILED_SCAN_UNINITIALIZED_VALUE', affected='SAVED_FROZEN_GENERATION_QUERY',
                       evidence=evidence('blank_query_identity_checks.json'), input=r['query']['input'], input_fingerprint=digest(r['query']['input']),
                       query_provenance=dict(path=qr['saved_query_path'],sha256=qr['saved_query_sha256']),
                       diagnostic_binary_sha256=r['binary_sha256'], compiler_argv=r['compile_argv'], diagnostic_stderr=r['stderr'],
                       source_read_statements=[line for line in text.splitlines() if 'scanf' in line],
                       scientific_problem='Whitespace-only query causes string conversion to fail and leaves a local buffer uninitialized; subsequent program use is not a semantic bug observation.',
                       necessity='Removing held-out inputs cannot remove this actual learning query. Skipping, relabelling or changing it would alter the frozen workflow.',
                       confidence='CONFIRMED_MATCHED_SOURCE_AND_SAVED_QUERY_DIAGNOSTIC', label=None)
        elif ident in unsafe:
            r = unsafe[ident]; ad = adjudication[ident]
            assert ad['recommendation'] == 'DEFER'
            assert sha(r['query_file']) == r['query_file_sha256'] and r['query'] in rows(r['query_file'])
            assert r['source_hashes'] == {role:s[role+'_sha256'] for role in ('buggy','golden')}
            assert all(x['label'] is None for x in r['outcomes'])
            for finding in ad['findings']:
                assert sha(finding['path']) == finding['source_sha256']
                lines = Path(finding['path']).read_text().splitlines()
                for line in finding.get('source_lines',[]):
                    assert lines[line['line']-1] == line['statement']
            row.update(category='UNSAFE_GENERATED_QUERY_INDEX_OR_BUFFER', affected='SAVED_FROZEN_GENERATION_QUERY',
                       evidence=evidence('unsafe_query_diagnostics.json'), input=r['query']['input'], input_fingerprint=digest(r['query']['input']),
                       query_provenance=dict(path=r['query_file'],sha256=r['query_file_sha256']), source_evidence=ad['findings'],
                       diagnostics=r['outcomes'], scientific_problem=ad['justification'],
                       necessity='A validation-only amendment does not repair a witnessed unchecked array access in the frozen query path.',
                       confidence='CONFIRMED_SOURCE_COUNTEREXAMPLE_DIAGNOSTIC_LIMITATIONS_DISCLOSED', label=None)
        elif ident == ('Codeflaws','124-C-bug-5745829-5746012'):
            path=ROOT/'assessments/source-domain-closure-v17-20261105/124C_root_cause_and_input_review.json'
            r = strict_read(path); ex = r['exact_failure']
            assert ex['label'] is None and 'index -49 out of bounds' in bytes.fromhex(ex['ubsan_diagnostic']['stderr_hex']).decode()
            row.update(category='124C_PRODUCTION_UNCHECKED_LOWERCASE_OFFSET', affected='ACTUAL_PRODUCTION_GENERATION_QUERY',
                       evidence=dict(path=str(path),sha256=sha(path)), input=ex['input'], input_fingerprint=digest(ex['input']),
                       scientific_problem='A nonlowercase HSCFuzzer prefix produces index -49 into int[26] in unchanged source.',
                       source_evidence={role:Path(s[role+'_program_path']).read_text().splitlines()[15:19] for role in ('buggy','golden')},
                       diagnostic=ex, necessity='Frozen generation can leave the source-defined lowercase domain; unchanged execution cannot label this query.',
                       confidence='CONFIRMED_PRODUCTION_UBSAN_AND_SOURCE_COUNTEREXAMPLE', label=None)
        else:
            assert ident not in old
            row.update(category='PRIOR_APPROVED_DEFERRAL_PRESERVED', affected='PRIOR_V11_OR_V16_DECISION',
                       evidence=evidence('deferrals_PROPOSED.json'), confidence='PRIOR_DECISION_NOT_REASSESSED',
                       scientific_problem='See immutable prior source/label/resource decision; no new V18 diagnostic or classification is claimed.',
                       necessity='Preserve previously documented deferral without reopening earlier assessments.',
                       prior_evidence_directory=str(ROOT/'assessments/final-five-blocker-resolution-v11-20261104'))
        records.append(row)
    assert len(records) == 117
    assert sum(r['decision_status'].startswith('PROPOSED') for r in records) == 112
    save('exact_exclusion_evidence_inventory.json',dict(status='RECONCILED_NOT_APPROVED',subjects=records))
    table('exact_exclusion_evidence_inventory.csv',records)
    save('exact_retained_identity_inventory.json',dict(status=PENDING,subjects=subjects))
    table('exact_retained_identity_inventory.csv',subjects)
    unresolved = [r for r in risk if r['status']=='UNRESOLVED_POTENTIAL_RISK_NOT_EXCLUDED']
    assert len(unresolved)==43 and all(tuple(r['subject']) in retained for r in unresolved)
    for r in risk:
        if r['saved_query_path']:assert sha(r['saved_query_path'])==r['saved_query_sha256']
    save('exact_unresolved_risks_43.json',dict(status='RETAINED_WITH_UNRESOLVED_RISK_NOT_PRODUCTION_CERTIFIED',subjects=unresolved))
    table('exact_unresolved_risks_43.csv',unresolved)

    amendments=[];raw_calls=0;invocations=0
    for ident,ad in adjudication.items():
        if ad['recommendation']=='DEFER':continue
        original_split=original_splits[ident];new=splits[ident]
        assert new['training']==original_split['training']
        assert new['protected_failing_input']==original_split['protected_failing_input']
        assert digest(original_split)==ad['original_split_sha256'] and digest(new)==ad['amended_split_sha256']
        assert [r for r in original_split['validation'] if r not in new['validation']]==ad['removed_validation']
        for r in ad['removed_validation']:assert len(source_input(r)[0])==100
        assert sha(ad['previous_queries']['path'])==ad['previous_queries']['sha256']
        checks=rows(Path(ad['evidence'])/'checks.jsonl');raw=rows(Path(ad['evidence'])/'raw_program_executions.jsonl')
        assert len(checks)==ad['checked_distinct_inputs'] and len(raw)==ad['raw_program_executions']==4*len(checks)
        expected={source_input(r):r['label'].upper() for r in new['training']+new['validation']}
        assert set(expected)<= {tuple(r['input']) for r in checks}
        for r in checks:
            assert r['repeats'][0]==r['repeats'][1]
            computed='PASS' if r['repeats'][0]['buggy']==r['repeats'][0]['golden'] else 'FAIL'
            assert computed==r['observed_label'].upper()
            if tuple(r['input']) in expected:assert computed==expected[tuple(r['input'])]
        for r in raw:
            assert r['source_sha256']==retained[ident][r['role']+'_sha256']
            assert r['status']=='RETURNED' and r['ubsan_diagnostic']['returncode']==0 and not r['ubsan_diagnostic']['stderr_hex']
            progs=[q for q in r['normal_execution'] if q['program']]
            assert len(progs)==1 and progs[0]['returncode']==0
            invocations+=1+len(progs)
        raw_calls+=len(raw)
        counts=dict(Counter(r['label'].upper() for r in new['validation']))
        assert set(counts)=={'PASS','FAIL'} and counts==ad['retained_class_counts']
        amendments.append(dict(subject=list(ident),original_split_sha256=ad['original_split_sha256'],amended_split_sha256=ad['amended_split_sha256'],
            removed_validation=ad['removed_validation'],retained_class_counts=counts,training_and_protected_seed_unchanged=True,
            checked_distinct_inputs=len(checks),raw_role_calls=len(raw),evidence_path=ad['evidence'],
            checks_sha256=sha(Path(ad['evidence'])/'checks.jsonl'),raw_sha256=sha(Path(ad['evidence'])/'raw_program_executions.jsonl'),
            status='VERIFIED_SAVED_EVIDENCE_PENDING_D2_APPROVAL'))
    assert len(amendments)==13 and sum(len(r['removed_validation']) for r in amendments)==53
    save('thirteen_retention_verification.json',dict(subjects=amendments,raw_role_calls=raw_calls,normal_plus_ubsan_program_invocations=invocations))

    tests=[]
    for name in ('targeted_tests','final_targeted_tests','release_targeted_tests','controller_and_equivalence_tests'):
        cases=[]
        for c in ET.parse(OUT/(name+'.xml')).getroot().iter('testcase'):
            fail=c.find('failure');error=c.find('error');skip=c.find('skipped')
            cases.append(dict(classname=c.get('classname'),name=c.get('name'),seconds=c.get('time'),
                status='FAIL' if fail is not None or error is not None else 'SKIPPED' if skip is not None else 'PASS',
                failure=fail.text if fail is not None else error.text if error is not None else None))
        tests.append(dict(report=evidence(name+'.xml'),cases=cases,counts=dict(Counter(c['status'] for c in cases))))
    assert tests[0]['counts']==dict(PASS=45,FAIL=1)
    assert tests[1]['counts']==dict(PASS=46)
    assert tests[2]['counts']==dict(PASS=48)
    assert tests[3]['counts']==dict(PASS=16)
    save('recovered_test_case_inventory.json',dict(status='SAVED_JUNIT_AND_LOGS_REVIEWED_NO_TEST_RERUN',reports=tests))

    integration=strict_read(OUT/'release_disposable_integration_report.json')
    from tools.expanded_v18.verifier import inspect,reused_entries
    from tools.expanded_v10.verification import audit_completed
    current_integrations=[]
    for r in integration['subjects']:
        package=inspect(r['generation']['output'],expected_scope=DISPOSABLE)
        ext=r['external_verify'];assert ext['returncode']==0 and ext['worker_result']['result']['noise_manifests_checked']==90
        current_integrations.append(dict(subject=r['subject'],saved_generation_and_external_verification_valid=True,noise_assignments=90))
    query_counts=[]
    for r in integration['four_conditions']:
        for artifact in r['result']['artifacts']:assert sha(artifact['path'])==artifact['sha256']
        folder=Path(r['result']['artifacts'][0]['path']).parent
        reconstructed=audit_completed(folder)
        assert reconstructed['actual_queries']['SISON']==reconstructed['actual_queries']['RND']
        query_counts.append(reconstructed['actual_queries'])
    reused=reused_entries(plan);assert len(reused)==9
    historic=strict_read(ROOT/'assessments/grammar2fix-expanded-readiness-v3-20261103/previous_seven_preservation_audit.json')
    historical_files=0
    for u in historic['units']:
        for f in u['files']:
            assert sha(Path(u['canonical_path'])/f['relative_path'])==f['expected_sha256'];historical_files+=1
    assert len(historic['units'])==7
    assert sha(REVIEW)==review_before and not OUTPUT.exists()
    save('recovery_independent_verification.json',dict(status='PASS_FOR_RECORDED_INVARIANTS_NOT_PRODUCTION_APPROVAL',
        proposed_subjects=83,distinct_configurations=78,conditional_units=7470,
        family_counts=dict(Counter(s['benchmark_family'] for s in subjects)),new_deferrals=112,prior_deferrals=5,
        exact_exclusion_rows=len(records),unresolved_risks=43,amended_retention_subjects=13,removed_validation_identities=53,
        original_training_and_protected_inputs_unchanged=True,training_validation_overlap=0,
        implementation_and_dependency_fingerprints_match=True,configuration_sha256=review['configuration_sha256'],
        generation_version=VERSION,release_integrations=current_integrations,raw_actual_query_counts=query_counts,
        immutable_preserved_packages=len(reused),preserved_noise_assignments=810,
        historical_seven_units=len(historic['units']),historical_seven_files=historical_files,
        preserved_snapshot_files=len(strict_read(OUT/'prior_state_snapshot.json')['files']),
        incomplete_attempts_preserved=2,new_real_packages=0,new_reserved_final_units=0,
        real_continuation_output_absent=True,approval_record_unchanged=True,approval_status=PENDING,
        scope='READ_ONLY_RECONCILIATION_OF_SAVED_EXECUTIONS_NO_SUBJECT_EXECUTION_OR_DIAGNOSTIC_RERUN'))
    print(json.dumps(dict(status='RECOVERY_RECONCILIATION_COMPLETED',subjects=83,exclusions=117,risks=43,
        validation_removals=53,raw_role_calls=raw_calls,program_invocations=invocations,preserved=9,remaining=74)))


if __name__=='__main__':main()

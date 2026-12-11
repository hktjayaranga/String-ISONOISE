"""Independent full-population reconciliation and preservation, not a final launcher."""
from collections import Counter
import csv
import json
from pathlib import Path
import xml.etree.ElementTree as ET

from .common import *


def main():
    from .controller import enumerate_units
    from .schema import validate
    from tools.expanded_v7.readiness import inspect
    before=read(OUT/'protected_before.json')
    changed=[p for p,h in before.items() if not (ROOT/p).is_file() or sha(ROOT/p)!=h]
    roots={Path(p).parts[1] for p in before if p.startswith('assessments/')}
    added=[]
    for dirname in roots:
        added += [str(p.relative_to(ROOT)) for p in (ROOT/'assessments'/dirname).rglob('*')
            if p.is_file() and '__pycache__' not in p.parts and str(p.relative_to(ROOT)) not in before]
    added += [str(p.relative_to(ROOT)) for p in (ROOT/'results/stage5/g2f600').glob('revised-reserved-final*/**/*')
        if p.is_file() and '__pycache__' not in p.parts and str(p.relative_to(ROOT)) not in before]
    history=read(ROOT/'assessments/grammar2fix-expanded-readiness-v3-20261103/previous_seven_preservation_audit.json')
    herrors=[];hfiles=0
    for u in history['units']:
        for f in u['files']:
            p=Path(u['canonical_path'])/f['relative_path'];hfiles+=1
            if sha(p)!=f['expected_sha256']:herrors.append(str(p))
    assert not changed and not added and not herrors and len(history['units'])==7
    create(OUT/'historical_preservation.json',dict(status='PASS',protected_files=len(before),changed=changed,historical_additions=added,
        previous_seven_preserved=True,previous_seven_files_checked=hfiles,new_reserved_final_units_executed=0))
    cohort=read(COHORT);splits=read(SPLIT);expected={(s['benchmark_family'],s['subject_identifier']):s for s in cohort['subjects']}
    initial=read(OUT/'compatibility_matrix_200.json')['subjects'];rows=[];raw_checks=Counter();querychecks=0;code_sets=set()
    final_checks=read(OUT/'final_controller_all_subject_integration.json')['subjects']
    final_by={(r['family'],r['subject_id']):r for r in final_checks}
    for old in initial:
        key=old['family'],old['subject_id'];s=expected[key];out=Path(old['output'])
        clean=read(out/'independent_clean_label_audit.json');held=read(out/'heldout_repeat_audit.json');final=final_by[key]
        stages=dict(old['stages']);stages['independent_clean_reference']=clean['status'];stages['heldout_repeated_execution']=held['status']
        stages['final_controller_revision']=final['status']
        problems=[]
        if old['status']=='FAIL':problems.append(dict(kind='INITIAL_SMOKE_FAILURE',**old['failure_reason']))
        if clean['status']!='PASS':problems.append(dict(kind='CLEAN_REFERENCE_AUDIT',status=clean['status'],errors=clean.get('errors'),reason=clean.get('reason')))
        if held['status']!='PASS':problems.append(dict(kind='VALIDATION_AUDIT',status=held['status'],errors=held.get('errors'),reason=held.get('reason')))
        if final['status']!='COMPLETED':problems.append(dict(kind='FINAL_CONTROLLER_REVISION',status=final['status'],output=final.get('output')))
        status='FAIL' if problems else 'BLOCKED_PENDING_APPROVAL'
        if final.get('code_fingerprints'):
            code_sets.add(digest(final['code_fingerprints']))
            archive=read(OUT/'controller_smoke_revision_binding.json')
            for p,h in final['code_fingerprints'].items():
                assert (sha(archive['path']) if Path(p).name=='controller.py' else sha(p))==h
        for folder in [out/'conditions',out/'final_controller_revision_check']:
            p=folder/'result.json'
            if p.exists():
                row=validate(read(p));raw_checks['completed_units_reconstructed']+=1
                bundle=read(row['raw_evidence']['path'])
                for c in ['SISON','RND']:
                    log=folder/(c+'_trusted_calls.jsonl')
                    calls=[json.loads(x) for x in log.read_text().splitlines()] if log.exists() else []
                    returned=[x for x in calls if x['event']=='RETURNED' and x['status']=='LABELLED']
                    assert [x['input'] for x in returned]==bundle['queries'][c]
                    assert len(returned)==row['conditions'][c]['actual_trusted_queries']
                assert row['conditions']['SISON']['actual_trusted_queries']==row['conditions']['RND']['actual_trusted_queries']
                querychecks+=1
            else:raw_checks['incomplete_or_failed_units_without_metrics']+=1
        replay=read(out/'all_90_noise_manifests_replay.json') if (out/'all_90_noise_manifests_replay.json').exists() else None
        row=dict(family=key[0],subject_id=key[1],status=status,policy_status='BLOCKED_PENDING_APPROVAL',
            source_path=s['buggy_program_path'],source_sha256=s['buggy_sha256'],reference_path=s['golden_program_path'],reference_sha256=s['golden_sha256'],
            suite_sha256=s['original_suite_sha256'],configuration=configuration(s),language=s['language'],
            stages=stages,initial_smoke=old['status'],final_controller=final['status'],independent_clean_reference=clean['status'],
            validation_repeats=held['status'],original_execution_errors=old.get('execution_errors',[]),
            clean_training_count=clean.get('training_count'),validation_count=held.get('distinct_inputs'),
            noise_manifests_replayed=replay['units_checked'] if replay else 0,evidence=str(out),problems=problems,
            decision='Retained in proposed population; no eligibility exclusion based on performance')
        rows.append(row)
    assert len(rows)==200 and {(r['family'],r['subject_id']) for r in rows}==set(expected)
    assert len(code_sets)==1,'Final controller smoke revisions differ'
    create(OUT/'compatibility_matrix_200_FINAL.json',dict(scope='DISPOSABLE_NONFINAL_ENGINEERING',subjects=rows))
    columns=['family','subject_id','status','policy_status','final_controller','independent_clean_reference','validation_repeats',
        'clean_training_count','validation_count','noise_manifests_replayed','source_sha256','reference_sha256','configuration','evidence','problems','stages']
    with (OUT/'compatibility_matrix_200_FINAL.csv').open('x',newline='') as f:
        w=csv.DictWriter(f,fieldnames=columns);w.writeheader()
        for r in rows:w.writerow({k:json.dumps(r[k]) if isinstance(r[k],(dict,list)) else r[k] for k in columns})
    units=enumerate_units(cohort);assert units==read(OUT/'proposed_unit_manifest_18000.json')['units'] and len(units)==18000
    create(OUT/'proposed_unit_manifest_verification.json',dict(status='PASS',units=18000,unique_ids=len({u['unit_id'] for u in units}),
        family_units=dict(Counter(u['family'] for u in units)),conditions_per_unit=4,approved=False))
    readiness=inspect(cohort,splits,read(ROOT/'assessments/scientific-scope-closure-v8-20261104/researcher_approval_record_DRAFT.json'))
    assert readiness['status']=='BLOCKED_PENDING_APPROVAL' and not readiness['errors']
    from .controller import verify_source
    for s in cohort['subjects']:verify_source(s)
    tests={}
    for name in ['verified_regression_suite.xml','plot_failure_rejection_tests.xml','final_guard_tests.xml']:
        cases=ET.parse(OUT/name).findall('.//testcase');tests[name]=dict(tests=len(cases),
            failures=sum(c.find('failure') is not None or c.find('error') is not None for c in cases),skipped=sum(c.find('skipped') is not None for c in cases))
    assert sum(x['tests'] for x in tests.values())==174 and all(not x['failures'] and not x['skipped'] for x in tests.values())
    counts=dict(Counter(r['status'] for r in rows));families={f:dict(Counter(r['status'] for r in rows if r['family']==f)) for f in sorted({r['family'] for r in rows})}
    create(OUT/'controller_test_report.json',dict(status='PARTIAL',disposable_unit_fixture_tests='PASS',regressions=tests,
        final_revision_smokes=dict(Counter(r['status'] for r in final_checks)),
        positive_fully_approved_production_campaign='NOT_TESTED_NO_APPROVED_DATASET_OR_AUTHORIZATION',
        cases=['atomic success','duplicate unit','corrupt manifest','missing benchmark','source hash','incomplete training','leakage',
            'timeout','failed process','missing worker','interrupted execution','incomplete claim','repeated resume','query mismatch','missing metric',
            'absent approval','invalid attestation','process-group cleanup','clean audit false success flag'],final_units_executed=0))
    create(OUT/'production_readiness_verification.json',dict(status='BLOCKED_PENDING_APPROVAL_AND_TECHNICAL_FINDINGS',
        subjects_proposed=200,subjects_tested=200,compatibility_counts=counts,families=families,
        distinct_configurations=len({configuration(s) for s in cohort['subjects']}),proposed_units_verified=18000,
        fresh_clean_generation_completed=sum((Path(r['evidence'])/'fresh_clean/manifest.json').exists() for r in rows),
        independent_clean_label_audits=dict(Counter(r['independent_clean_reference'] for r in rows)),
        repeated_validation_audits=dict(Counter(r['validation_repeats'] for r in rows)),
        paired_query_checks_pass=querychecks,query_budget_verification='PARTIAL',raw_reconstruction_checks=dict(raw_checks),
        noise_manifests_replayed=sum(r['noise_manifests_replayed'] for r in rows),tests=tests,
        metric_schema='PASS',synthetic_figures='PASS',analysis_plan='DRAFT_PENDING_D6',
        independent_proposal_gate=readiness,approvals_open=7,production_evidence_approved=False,final_execution_authorized=False,
        historical_seven_preserved=True,frozen_science_modified=False,new_reserved_final_units_executed=0,
        critical_findings=[r for r in rows if r['status']=='FAIL']))
    implementation=sorted(list((ROOT/'tools/expanded_v9').glob('*.py'))+list((ROOT/'tools/expanded_v7').glob('*.py'))+
        list((ROOT/'src').rglob('*.py'))+[ROOT/'tests/unit/test_expanded_v9.py'])
    create(OUT/'implementation_manifest.json',[dict(path=str(p),sha256=sha(p)) for p in implementation])
    print(json.dumps(dict(status='VERIFICATION_COMPLETE_NOT_APPROVAL',counts=counts,families=families,tests=tests,
        historical_files_checked=len(before),previous_seven_files_checked=hfiles,paired_checks=querychecks),indent=2))


if __name__=='__main__':main()

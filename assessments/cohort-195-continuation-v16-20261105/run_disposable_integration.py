"""Real C/Python engineering checks only. Never approved candidate generation."""
import time
import json
from tools.expanded_v16.common import *
from tools.expanded_v16.continue_generation import run_subject
from tools.expanded_v16.verifier import inspect
from tools.expanded_v16.supervision import phase


def main():
    subjects,splits=inventory();records=[];packages=[]
    selected=[next(s for s in subjects if s['benchmark_family']=='IntroClass Checksum'),
        next(s for s in subjects if s['benchmark_family']=='QuixBugs' and s['subject_identifier']=='is_valid_parenthesization')]
    for i,subject in enumerate(selected):
        started=time.monotonic();folder=OUT/'disposable'/('approval-ready-fresh-%d'%i)
        result=run_subject(subject,splits[key(subject)],folder,scope=DISPOSABLE)
        assert result['status']=='COMPLETED_CANDIDATE_NOT_APPROVED',result
        package=inspect(folder,expected_scope=DISPOSABLE);before=files(folder)
        assert package['request']['generator_version']=='15.0.0'
        for _ in range(2):
            assert run_subject(subject,splits[key(subject)],folder,scope=DISPOSABLE,resume=True)['status']=='VERIFIED_EXISTING_NO_REEXECUTION'
        assert files(folder)==before
        external=phase(package['request'],'external_verify',OUT/'disposable'/('approval-ready-fresh-independent-%d'%i))
        assert external['status']=='COMPLETED',external
        assert files(folder)==before
        record=dict(subject=list(key(subject)),status='PASS',scope=DISPOSABLE,result=result,
            independent_verification=external,training_inputs=len(package['evidence'].T),
            validation_inputs=len(package['validation']),noise_assignments=90,read_only_resumes=2,
            runtime_seconds=time.monotonic()-started)
        records.append(record);packages.append(package);print(json.dumps(record),flush=True)
    # Production-compatible four-condition kernel on previously used disposable C
    # evidence, with a test-only output redirection; no algorithm/parameter changes.
    from tools.expanded_v11 import execution_controller as controller
    from tools.expanded_v10.verification import audit_completed
    from tools.expanded_v9.common import environment_snapshot
    package=packages[0];folder=OUT/'disposable/approval-ready-four-condition-ENGINEERING-NOT-FINAL'
    settings=dict(scope='DISPOSABLE_NONFINAL_SMOKE',subject=package['request']['subject'],
        receipt=package['receipt'],evidence=str(package['root']/'evidence'),validation=package['validation'],
        build=package['build'].get('build_root'),seed=101,rate=.2,
        unit_id='DISPOSABLE_V16_ENGINEERING_ONLY_NOT_A_FINAL_UNIT',output=str(folder),
        unit_timeout=120,resource_mode='GC_ONLY',
        algorithm_sha256=digest({str(p.relative_to(ROOT)):sha(p) for p in sorted((ROOT/'src').rglob('*.py'))}),
        environment_sha256=digest(environment_snapshot()))
    old=controller.OUT;controller.OUT=OUT/'disposable'
    try:result=controller.perform(settings,timeout=120)
    finally:controller.OUT=old
    assert result['status']=='COMPLETED',result
    audit=audit_completed(folder)
    raw=read(folder/'result.json')
    assert set(raw['conditions'])=={'NC','RND','SISON','FULL'} and raw['N']==30 and raw['D']==22
    assert raw['conditions']['SISON']['actual_trusted_queries']==raw['conditions']['RND']['actual_trusted_queries']
    report=dict(status='PASS',scope='DISPOSABLE_NONFINAL_ENGINEERING_ONLY',subjects=records,
        four_condition_controller=result,four_condition_raw_audit=audit,
        four_conditions_present=True,N=30,D=22,actual_equal_query_budget=True,
        condition_performance_not_a_scientific_result=True,
        real_candidate_packages_generated=0,production_continuation_executed=False,new_final_units=0)
    create(OUT/'approval_ready_disposable_integration_report.json',report)
    print(json.dumps(dict(status='PASS',actual_query_audit=audit,real_candidate_packages_generated=0,new_final_units=0)),flush=True)


if __name__=='__main__':main()

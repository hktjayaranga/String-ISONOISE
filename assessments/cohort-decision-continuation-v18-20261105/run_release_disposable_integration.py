"""Cross-family disposable generation and existing four-condition kernel only."""
import time
from tools.expanded_v18.common import *
from tools.expanded_v18.continue_generation import run_subject
from tools.expanded_v18.verifier import inspect
from tools.expanded_v18.supervision import phase


def main():
    subjects,splits=inventory()
    chosen=[next(s for s in subjects if s['subject_identifier']=='131-A-bug-18069181-18073244'),
        next(s for s in subjects if s['benchmark_family']=='IntroClass Checksum'),
        next(s for s in subjects if s['buggy_sha256'].startswith('e835fdce7431ac')),
        next(s for s in subjects if s['subject_identifier']=='is_valid_parenthesization')]
    records=[];packages=[]
    for i,s in enumerate(chosen):
        folder=OUT/'disposable'/('release-fresh-integration-%d'%i);started=time.monotonic()
        result=run_subject(s,splits[key(s)],folder,scope=DISPOSABLE)
        assert result['status']=='COMPLETED_CANDIDATE_NOT_APPROVED',result
        package=inspect(folder,expected_scope=DISPOSABLE);before=files(folder)
        for _ in range(2):assert run_subject(s,splits[key(s)],folder,scope=DISPOSABLE,resume=True)['status']=='VERIFIED_EXISTING_NO_REEXECUTION'
        external=phase(package['request'],'external_verify',OUT/'disposable'/('release-external-integration-%d'%i))
        assert external['status']=='COMPLETED',external
        assert files(folder)==before
        row=dict(subject=list(key(s)),status='PASS',scope=DISPOSABLE,generation=result,external_verify=external,
            noise_assignments=90,training_count=len(package['evidence'].T),validation_count=len(package['validation']),
            read_only_resumes=2,elapsed_seconds=time.monotonic()-started)
        records.append(row);packages.append(package);append(OUT/'release_disposable_integration_progress.jsonl',row)
    from tools.expanded_v11 import execution_controller as controller
    from tools.expanded_v10.verification import audit_completed
    from tools.expanded_v9.common import environment_snapshot
    condition_records=[]
    for i,package in enumerate(packages[:2]):
        folder=OUT/'disposable'/('release-four-conditions-%d-NOT-FINAL'%i)
        settings=dict(scope='DISPOSABLE_NONFINAL_SMOKE',subject=package['request']['subject'],receipt=package['receipt'],
            evidence=str(package['root']/'evidence'),validation=package['validation'],build=package['build'].get('build_root'),
            seed=101,rate=.2,unit_id='DISPOSABLE_V18_16_1_ENGINEERING_NOT_FINAL_%d'%i,output=str(folder),
            unit_timeout=120,resource_mode='GC_ONLY',
            algorithm_sha256=digest({str(p.relative_to(ROOT)):sha(p) for p in sorted((ROOT/'src').rglob('*.py'))}),
            environment_sha256=digest(environment_snapshot()))
        old=controller.OUT;controller.OUT=OUT/'disposable'
        try:result=controller.perform(settings,timeout=120)
        finally:controller.OUT=old
        assert result['status']=='COMPLETED',result
        audit=audit_completed(folder);raw=read(folder/'result.json')
        assert set(raw['conditions'])=={'NC','RND','SISON','FULL'} and raw['N']==30 and raw['D']==22
        assert raw['conditions']['SISON']['actual_trusted_queries']==raw['conditions']['RND']['actual_trusted_queries']
        condition_records.append(dict(subject=list(key(package['request']['subject'])),status='PASS',
            result=result,raw_audit=audit,actual_sison_queries=raw['conditions']['SISON']['actual_trusted_queries'],
            actual_rnd_queries=raw['conditions']['RND']['actual_trusted_queries'],performance_not_a_scientific_result=True))
    create(OUT/'release_disposable_integration_report.json',dict(status='PASS',scope=DISPOSABLE,subjects=records,
        four_conditions=condition_records,N=30,D=22,production_packages_generated=0,reserved_final_units_executed=0))


if __name__=='__main__':main()

"""Bounded C/Python engineering checks only. Never approved production evidence."""
import time
from pathlib import Path
from tools.expanded_v13.common import *
from tools.expanded_v13.generate import run_subject
from tools.expanded_v13.verifier import inspect
from tools.expanded_v13.supervision import phase
from tools.expanded_v13.dependencies import implementation_snapshot


def main():
    subjects,splits=inventory()
    selected=[next(s for s in subjects if s['benchmark_family']=='IntroClass Checksum'),
        next(s for s in subjects if s['benchmark_family']=='QuixBugs' and s['subject_identifier']=='is_valid_parenthesization')]
    expected=['c93be4653e05383f8c9384ce81f6b8d13f778e743e9b4e3349ee6b65d223f108',
        'e7946d8f24b8c6f1c9ede054f656f3dadaf934157d1fd5db046ef4c38579af33']
    records=[]
    for index,(subject,old_fingerprint) in enumerate(zip(selected,expected)):
        start=time.monotonic();folder=LOCAL_REVIEW/'disposable'/('clean-%d'%index)
        result=run_subject(subject,splits[key(subject)],folder,scope=DISPOSABLE)
        assert result['status']=='COMPLETED_CANDIDATE_NOT_APPROVED',result
        package=inspect(folder,expected_scope=DISPOSABLE)
        assert package['request']['generator_version']=='14.0.0'
        assert package['request']['implementation']==implementation_snapshot()
        assert result['semantic_fingerprint']==old_fingerprint
        before=files(folder)
        resume=[run_subject(subject,splits[key(subject)],folder,scope=DISPOSABLE,resume=True) for _ in range(2)]
        assert all(r['status']=='VERIFIED_EXISTING_NO_REEXECUTION' for r in resume)
        assert files(folder)==before
        audit=phase(package['request'],'external_verify',LOCAL_REVIEW/'disposable'/('independent-%d'%index))
        assert audit['status']=='COMPLETED',audit
        assert files(folder)==before
        report=read(folder/'verification/all_90_noise_replay.json')
        assert report['units_checked']==90
        records.append(dict(subject=key(subject),scope=DISPOSABLE,status='PASS',result=result,
            independent_audit=audit,read_only_resume_count=2,training_inputs=len(package['evidence'].T),
            validation_inputs=len(package['validation']),noise_replays=90,
            matches_v13_semantic_fingerprint=True,elapsed_seconds=time.monotonic()-start))
        print(json.dumps(records[-1]),flush=True)
    create(LOCAL_REVIEW/'disposable_generation_results.json',dict(status='PASS',
        scope=DISPOSABLE,subjects=records,production_packages_generated=0,final_units_executed=0))


if __name__=='__main__':main()

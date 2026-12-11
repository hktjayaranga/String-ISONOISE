"""Disposable engineering checks. No fabricated scientific approval records."""
import json
import os
from pathlib import Path
import shutil
import sys
import pytest
from tools.expanded_v13.common import OUT,DISPOSABLE,CANDIDATE,read,sha,files,create


@pytest.fixture
def package(tmp_path):
    original=OUT/'disposable/parenthesization-b'
    if not (original/'package_completion.json').exists():pytest.fail('Required real disposable generation evidence is missing')
    target=tmp_path/'package';shutil.copytree(original,target)
    return target


def test_scientific_approval_pending_before_output(tmp_path):
    from tools.expanded_v13.generate import generate
    from tools.expanded_v13.common import LOCAL_REVIEW
    path=tmp_path/'pending.json';create(path,read(LOCAL_REVIEW/'RESEARCHER_APPROVAL.json'))
    before=files(tmp_path)
    with pytest.raises(ValueError,match='D1.*pending'):generate(path)
    assert files(tmp_path)==before


def test_wrong_canonical_hash_rejected(tmp_path):
    from tools.expanded_v13.authorization import require_generation
    from tools.expanded_v13.common import LOCAL_REVIEW
    a=read(LOCAL_REVIEW/'RESEARCHER_APPROVAL.json')
    a['configuration']['canonical_scientific_record_sha256']='bad'
    p=tmp_path/'bad.json';create(p,a)
    with pytest.raises(ValueError,match='proposal identity'):require_generation(p)


def test_existing_complete_resume_is_read_only(package):
    from tools.expanded_v13.generate import run_subject
    r=read(package/'subject_request.json');before=files(package)
    for _ in range(2):
        assert run_subject(r['subject'],r['split'],package,scope=DISPOSABLE,resume=True)['status']=='VERIFIED_EXISTING_NO_REEXECUTION'
    assert before==files(package)
    with pytest.raises(FileExistsError):run_subject(r['subject'],r['split'],package,scope=DISPOSABLE)


def test_incomplete_resume_never_starts_worker(tmp_path,monkeypatch):
    from tools.expanded_v13.generate import run_subject
    from tools.expanded_v13 import supervision
    target=tmp_path/'incomplete';target.mkdir();calls=[]
    monkeypatch.setattr(supervision,'phase',lambda *a,**k:calls.append(1))
    with pytest.raises((ValueError,FileNotFoundError)):run_subject({}, {},target,scope=DISPOSABLE,resume=True)
    assert not calls and not list(target.iterdir())


@pytest.mark.parametrize('operation',['missing','corrupt','duplicate','null_label','bad_hash','missing_audit','bad_validation'])
def test_invalid_evidence_rejected(package,operation):
    from tools.expanded_v13.verifier import inspect
    p=package/'evidence/evidence.jsonl'
    if operation=='missing':p.unlink()
    if operation=='corrupt':p.write_text('{bad JSON}\n')
    if operation=='duplicate':p.write_text(p.read_text()+p.read_text().splitlines()[0]+'\n')
    if operation=='null_label':
        rows=[json.loads(s) for s in p.read_text().splitlines()];rows[0]['label']=None
        p.write_text(''.join(json.dumps(r)+'\n' for r in rows))
    if operation=='bad_hash':(package/'sources/preparation_receipt.json').write_text('{}')
    if operation=='missing_audit':(package/'verification/clean_reference_evidence.jsonl').unlink()
    if operation=='bad_validation':
        rows=read(package/'validation.json');rows[0]['label']='Fail' if rows[0]['label']=='Pass' else 'Pass'
        (package/'validation.json').write_text(json.dumps(rows))
    with pytest.raises((ValueError,KeyError,TypeError,FileNotFoundError)):inspect(package,expected_scope=DISPOSABLE)


def test_disposable_never_promoted_by_verifier(package):
    from tools.expanded_v13.verifier import inspect
    with pytest.raises(ValueError,match='cannot be production'):inspect(package)


def test_split_leakage_and_protected_seed_rejected(package):
    from tools.expanded_v7.packaging import verify_split
    r=read(package/'subject_request.json');split=r['split']
    split['validation'].append(split['training'][0])
    with pytest.raises(ValueError,match='leakage'):verify_split(r['subject'],split)
    split=r['split'];split['validation'].pop();split['protected_failing_input']=split['validation'][0]
    with pytest.raises(ValueError,match='protected'):verify_split(r['subject'],split)


def test_bad_source_hash_rejected(package):
    from tools.expanded_v7.packaging import verify_split
    r=read(package/'subject_request.json');r['subject']['buggy_sha256']='wrong'
    with pytest.raises(ValueError,match='hash'):verify_split(r['subject'],r['split'])


def test_heldout_is_blocked_before_program_execution(package):
    from tools.expanded_v13.runtime import RawExecutions,UnlabelledExecution
    from tools.expanded_v13.resources import POLICY
    r=read(package/'subject_request.json');receipt=read(package/'source_receipt.json');log=[]
    b=RawExecutions(r['subject'],receipt,read(package/'build_receipt.json'),POLICY,log.append,heldout=receipt['validation_inputs'])
    with pytest.raises(UnlabelledExecution):b.execute('golden',receipt['validation_inputs'][0])
    assert len(log)==1 and log[0]['label'] is None and 'execution' not in log[0]
    with pytest.raises(UnlabelledExecution):b.execute('buggy',receipt['protected_seed'])
    assert 'execution' not in log[-1]


@pytest.mark.parametrize('code,expected',[
    ('def lcs_length(a,b): return len(a)+len(b)','RETURNED'),
    ('def lcs_length(a,b): raise ValueError("diagnostic exception")','EXCEPTION'),
    ('def lcs_length(a,b):\n while True: pass','TIMEOUT')])
def test_real_python_execution_status_and_cleanup(tmp_path,code,expected):
    from tools.expanded_v7.bounded_quix import run_python
    source=tmp_path/'lcs_length.py';source.write_text(code+'\n')
    result=run_python(source,'lcs_length',('ab','c'),timeout=2)
    assert result['status']==expected
    if expected=='RETURNED':assert result['value']==3
    else:assert 'value' not in result
    with pytest.raises(ProcessLookupError):os.kill(result['pid'],0)


def test_real_timeout_and_memory_bound_are_unlabelled(tmp_path):
    from tools.expanded_v11.supervision import run
    code='from tools.expanded_v13.resources import limits,POLICY;limits(2,POLICY);bytearray(2*1024**3)'
    r=run([sys.executable,'-c',code],tmp_path/'memory.log',4)
    assert r['status']=='PROCESS_FAILED' and 'MemoryError' in (tmp_path/'memory.log').read_text()
    r=run([sys.executable,'-c','import time;time.sleep(10)'],tmp_path/'timeout.log',.3)
    assert r['status']=='TIMEOUT' and r['returncode'] is not None


def test_interruption_cleanup_and_failure_receipt(tmp_path,monkeypatch):
    from tools.expanded_v11 import supervision
    original=supervision.os.wait4;calls=[]
    def once(pid,options):
        if not calls:calls.append(pid);raise KeyboardInterrupt
        return original(pid,options)
    monkeypatch.setattr(supervision.os,'wait4',once)
    r=supervision.run([sys.executable,'-c','import time;time.sleep(10)'],tmp_path/'interrupt.log',3)
    assert r['status']=='INTERRUPTED' and r['returncode'] is not None


def test_generation_interruption_stops_without_publication(tmp_path,monkeypatch):
    from tools.expanded_v13.generate import run_subject
    from tools.expanded_v13 import supervision,dependencies
    calls=[]
    def interrupted(*a,**k):calls.append(1);raise KeyboardInterrupt
    monkeypatch.setattr(supervision,'phase',interrupted)
    monkeypatch.setattr(dependencies,'snapshot',lambda:{'scope':'SYNTHETIC_TEST_ONLY'})
    monkeypatch.setattr(dependencies,'implementation_snapshot',lambda:[])
    root=tmp_path/'interrupted'
    result=run_subject({}, {},root,scope=DISPOSABLE)
    assert result['status']=='INTERRUPTED' and len(calls)==1
    assert read(root/'generation_failure.json')['label'] is None
    assert not (root/'package_completion.json').exists()


def test_changed_generation_resource_policy_rejected():
    from tools.expanded_v13.resources import validate,POLICY
    with pytest.raises(ValueError):validate(dict(POLICY,direct_oracle_seconds=3))


def test_immutable_package_cannot_host_external_audit(package):
    from tools.expanded_v13.supervision import phase
    r=read(package/'subject_request.json');r['output']=str(package)
    with pytest.raises(ValueError,match='immutable'):phase(r,'external_verify',package/'new-audit')


def test_independent_execution_rejects_wrong_clean_truth(package,tmp_path):
    from tools.expanded_v13.verifier import inspect,execute_independently
    from tools.expanded_v13.resources import POLICY
    from string_isonoise.models import Label
    data=inspect(package,expected_scope=DISPOSABLE);before=files(package)
    first=min(data['evidence'].T)
    data['evidence'].T[first]=Label.FAIL if data['evidence'].T[first] is Label.PASS else Label.PASS
    with pytest.raises(ValueError,match='clean-label disagreement'):execute_independently(data,tmp_path/'new_execution',POLICY)
    assert before==files(package)


def test_actual_sanitizer_failure_is_unlabelled(tmp_path):
    from tools.expanded_v13.build import build
    from tools.expanded_v13.resources import POLICY
    from tools.expanded_v13.runtime import RawExecutions,UnlabelledExecution
    sid='113-A-bug-1-2';root=tmp_path/'SYNTHETIC_C_ONLY';bench=root/sid;bench.mkdir(parents=True)
    bug=bench/'113-A-1.c';gold=bench/'113-A-2.c'
    bug.write_text('#include <stdio.h>\nint main(void){int a[1];volatile int i=3;a[i]=1;puts("ok");return 0;}\n')
    gold.write_text('#include <stdio.h>\nint main(void){puts("ok");return 0;}\n')
    (bench/'input-0').write_text('abc\n');(bench/'output-0').write_text('ok\n')
    subject=dict(benchmark_family='Codeflaws',subject_identifier=sid,buggy_program_path=str(bug),golden_program_path=str(gold))
    receipt=dict(mirror_root=str(root),protected_seed=['abc'])
    built=build(subject,receipt,tmp_path/'build',POLICY);records=[]
    backend=RawExecutions(subject,receipt,built,POLICY,records.append)
    with pytest.raises(UnlabelledExecution):backend.execute('buggy',('abc',))
    assert records[0]['label'] is None and records[0]['status']=='UNLABELLED_EXECUTION'
    assert 'value' not in records[0] and records[0]['ubsan_diagnostic']['returncode']!=0


def test_dataset_verifier_rejects_disposable_population_before_output(tmp_path):
    from tools.expanded_v13.verify_dataset import verify
    p=tmp_path/'fake.json';create(p,dict(scope=DISPOSABLE,subject_count=196))
    with pytest.raises(ValueError,match='196 fresh'):verify(p,tmp_path/'MUST_NOT_EXIST')
    assert not (tmp_path/'MUST_NOT_EXIST').exists()

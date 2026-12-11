"""Disposable C/Python adapter fixtures only. No accepted subjects or learners."""
from pathlib import Path
import json
import pytest
from string_isonoise.models import Label
from string_isonoise.exceptions import UpstreamError, OracleExecutionTimeout
from string_isonoise.oracle.c_trusted_oracle import resolve_c_subject, build_c_subject, CProgramTrustedOracle
from tools.expanded_v7.bounded_quix import StrictQuixOracle, UnlabelledExecution
from tools.final_grid_v2.worker_guard import observe_c_calls

C_NAMES=['Codeflaws','IntroClass Checksum','IntroClass Syllables']
BODY='char b[1024];if(!fgets(b,sizeof b,stdin))return 1;fputs(b,stdout);return 0;'

def toy_c(tmp_path,family,body=BODY,golden=BODY):
    root=tmp_path/'SYNTHETIC_SOURCE_ONLY';root.mkdir()
    source=lambda code:'#include <stdio.h>\n#include <signal.h>\nint main(void){'+code+'}\n'
    if family=='Codeflaws':
        uid='1-A-bug-1-2';folder=root/uid;folder.mkdir();bug=folder/'1-A-1.c';gold=folder/'1-A-2.c'
        (folder/'input-1').write_text('fixture\n');(folder/'output-1').write_text('fixture\n');adapter='Codeflaws'
    else:
        assignment='checksum' if 'Checksum' in family else 'syllables';uid=assignment+'/'+'0'*128+'/001';folder=root/uid;folder.mkdir(parents=True);bug=folder/(assignment+'.c');gold=root/assignment/'tests'/(assignment+'.c');gold.parent.mkdir(parents=True)
        tests=gold.parent/'whitebox';tests.mkdir();(tests/'1.in').write_text('fixture\n');(tests/'1.out').write_text('fixture\n');adapter='IntroClass'
    bug.write_text(source(body));gold.write_text(source(golden))
    spec=resolve_c_subject(adapter,root,uid,require_binaries=False,build_root=tmp_path/'SYNTHETIC_BUILD',kill_grace_seconds=.1)
    build_c_subject(spec,timeout_seconds=2)
    return spec

@pytest.mark.parametrize('family',C_NAMES)
def test_c_success_and_namespace(tmp_path,family):
    spec=toy_c(tmp_path,family);assert CProgramTrustedOracle(spec,timeout_seconds=.2)(('fixture',))==Label.PASS
    assert not spec.build_dir.is_relative_to(spec.root)

@pytest.mark.parametrize('family',C_NAMES)
def test_c_differential_label(tmp_path,family):
    spec=toy_c(tmp_path,family,body='puts("different");return 0;')
    assert CProgramTrustedOracle(spec,timeout_seconds=.2)(('fixture',))==Label.FAIL

@pytest.mark.parametrize('family',C_NAMES)
@pytest.mark.parametrize('body',['return 7;','raise(SIGSEGV);return 0;'])
def test_c_crash_record(tmp_path,family,body):
    spec=toy_c(tmp_path,family,body=body);log=tmp_path/'observation';log.mkdir()
    with observe_c_calls(log):
        with pytest.raises(UpstreamError):CProgramTrustedOracle(spec,timeout_seconds=.2)(('fixture',))
    event=json.loads((log/'c_execution_events.jsonl').read_text().splitlines()[0]);assert event['kind']=='C_PROGRAM_EXIT' and event['role']=='buggy' and event['returncode']!=0

@pytest.mark.parametrize('family',C_NAMES)
def test_c_timeout_unlabelled(tmp_path,family):
    spec=toy_c(tmp_path,family,body='for(;;){}')
    with pytest.raises(OracleExecutionTimeout):CProgramTrustedOracle(spec,timeout_seconds=.1)(('fixture',))

@pytest.mark.parametrize('exit_code',[124,137])
def test_c_legacy_timeout_ambiguity(tmp_path,exit_code):
    spec=toy_c(tmp_path,'Codeflaws',body=f'return {exit_code};')
    with pytest.raises(OracleExecutionTimeout):CProgramTrustedOracle(spec,timeout_seconds=1)(('fixture',))

@pytest.mark.parametrize('family',C_NAMES)
def test_c_utf8_and_source_guard(tmp_path,family):
    spec=toy_c(tmp_path,family,body='putchar(255);return 0;')
    with pytest.raises(UpstreamError):CProgramTrustedOracle(spec,timeout_seconds=.2)(('fixture',))
    spec.buggy_source.write_text(spec.buggy_source.read_text()+'/*tampered fixture*/')
    with pytest.raises(Exception,match='stale'):spec.verify()

@pytest.mark.parametrize('family',C_NAMES)
def test_c_input_integrity_guard(tmp_path,family):
    spec=toy_c(tmp_path,family)
    for value in [('nul\0',),('one','two')]:
        with pytest.raises(Exception):CProgramTrustedOracle(spec,timeout_seconds=.2)(value)

NAMES=[('lcs_length',2),('longest_common_subsequence',2),('levenshtein',2),('is_valid_parenthesization',1)]

def toy_python(tmp_path,name,arity,body,golden=None):
    for role,text in [('python_programs',body),('correct_python_programs',golden or body)]:
        folder=tmp_path/role;folder.mkdir(exist_ok=True)
        (folder/(name+'.py')).write_text('def '+name+'('+','.join('x'+str(i) for i in range(arity))+'):\n    '+text+'\n')
    return StrictQuixOracle(tmp_path,name,timeout_seconds=.2)

@pytest.mark.parametrize('name,arity',NAMES)
def test_python_normal(tmp_path,name,arity):
    oracle=toy_python(tmp_path,name,arity,'return 1')
    assert oracle(tuple('fixture' for _ in range(arity)))==Label.PASS
    assert len(oracle.records)==2 and all(r['status']=='RETURNED' for r in oracle.records)

@pytest.mark.parametrize('name,arity',NAMES)
def test_python_differential(tmp_path,name,arity):
    oracle=toy_python(tmp_path,name,arity,'return 1','return 2')
    assert oracle(tuple('fixture' for _ in range(arity)))==Label.FAIL

@pytest.mark.parametrize('name,arity',NAMES)
@pytest.mark.parametrize('body,expected',[('raise ValueError("SYNTHETIC")','EXCEPTION'),('return {1}','EXCEPTION'),('import os;os._exit(17)','CRASH'),('import os;os._exit(0)','TRANSPORT_ERROR'),('import time;time.sleep(5)','TIMEOUT')])
def test_python_unlabelled(tmp_path,name,arity,body,expected):
    oracle=toy_python(tmp_path,name,arity,body)
    with pytest.raises(UnlabelledExecution) as result:oracle(tuple('fixture' for _ in range(arity)))
    assert result.value.record['status']==expected and result.value.record['implementation_role']=='buggy'

@pytest.mark.parametrize('name,arity',NAMES)
def test_python_arity_guard(tmp_path,name,arity):
    oracle=toy_python(tmp_path,name,arity,'return 1')
    with pytest.raises(ValueError):oracle(tuple('fixture' for _ in range(arity+1)))

"""New audit parsing and actual V11 execution containment, using disposable data."""
import sys
import pytest
from tools.expanded_v12.common import strict_json,create,read,digest,OUT


@pytest.mark.parametrize('value',['{"x":1,"x":2}','{"x":NaN}','{"x":Infinity}'])
def test_audit_rejects_ambiguous_or_nonfinite_json(value):
    with pytest.raises(ValueError):strict_json(value)


def request(tmp_path,command):
    return dict(scope='DISPOSABLE_NONFINAL_SMOKE',unit_id='V12_SYNTHETIC_EXECUTION_FIXTURE',
        output=str(tmp_path/'unit'),seed=101,rate=.05,algorithm_sha256='SYNTHETIC',
        environment_sha256='SYNTHETIC',_fixture_command=[sys.executable,'-c',command])


def test_real_os_memory_limit_becomes_unlabelled_failed_unit(tmp_path):
    from tools.expanded_v11.execution_controller import perform
    code='''
from tools.expanded_v9.common import worker_limits
import resource,sys,json
worker_limits(3)
print(json.dumps({'address_space_limit':resource.getrlimit(resource.RLIMIT_AS)[0]}),flush=True)
try:bytearray(2*1024**3)
except MemoryError:
 print('EXPECTED_MEMORY_LIMIT_REJECTION',flush=True)
 sys.exit(12)
raise AssertionError('Allocation must be rejected under the unchanged cap')
'''
    row=perform(request(tmp_path,code),timeout=5,fixture=True)
    log=(tmp_path/'unit/worker.log').read_text()
    assert row['status']=='PROCESS_FAILED' and row['execution']['returncode']==12
    assert '1610612736' in log and 'EXPECTED_MEMORY_LIMIT_REJECTION' in log
    failed=read(tmp_path/'unit/failed_result.json')
    assert failed['metrics'] is None and all(c['metrics'] is None for c in failed['conditions'].values())


def test_resume_of_incomplete_claim_never_starts_a_second_process(tmp_path):
    from tools.expanded_v11.execution_controller import perform
    marker=tmp_path/'MUST_NOT_RUN'
    settings=request(tmp_path,f'from pathlib import Path;Path({str(marker)!r}).write_text("bad")')
    output=tmp_path/'unit';output.mkdir()
    create(output/'claim.json',dict(settings_sha256=digest(settings),unit_id=settings['unit_id'],status='CLAIMED'))
    first=perform(settings,timeout=1,fixture=True,resume=True)
    second=perform(settings,timeout=1,fixture=True,resume=True)
    assert first==second and first['status']=='INCOMPLETE' and not marker.exists()


def test_actual_supervisor_interruption_records_null_metrics_and_reaps(tmp_path,monkeypatch):
    from tools.expanded_v11.execution_controller import perform
    import tools.expanded_v11.supervision as supervision
    original=supervision.os.wait4;calls=[]
    def once(pid,options):
        if not calls:
            calls.append(pid)
            raise KeyboardInterrupt
        return original(pid,options)
    monkeypatch.setattr(supervision.os,'wait4',once)
    row=perform(request(tmp_path,'import time;time.sleep(10)'),timeout=2,fixture=True)
    assert row['status']=='INTERRUPTED' and row['execution']['returncode'] is not None
    assert read(tmp_path/'unit/failed_result.json')['metrics'] is None
    assert row['execution']['resources']['peak_rss_kib']>0


def test_new_consolidated_input_gate_remains_pending():
    from tools.expanded_v12.gate import check_inputs
    with pytest.raises(ValueError,match='D1.*pending'):
        check_inputs(OUT/'production_preparation_plan_CONSOLIDATED_PENDING.json')

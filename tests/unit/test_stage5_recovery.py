import importlib.util
from pathlib import Path
import pytest
from string_isonoise.experiment.runner import fingerprint,source_identity,run_unit
from string_isonoise.experiment import audited_unit
from string_isonoise.exceptions import ConfigurationError

spec=importlib.util.spec_from_file_location('recover',Path('tools/stage5/recover_uncapped_pilot.py'));m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

def inventory(tmp_path,n=2700):
    return [dict(original_id=str(i),outcome='timeout' if i<48 else 'OracleExecutionTimeout' if i<129 else 'completed',settings=dict(unit_output=str(tmp_path/'original'/str(i)),N=10,D=0,seed=101,rate=.05,source_sha256=source_identity(),oracle_execution_timeout_seconds=2,c_kill_grace_seconds=2),result_sha256='result',receipt_sha256='receipt') for i in range(n)]

def test_exact_failure_set_and_unchanged_science(tmp_path):
    old=inventory(tmp_path);rows=m.retry_rows(old,tmp_path/'retry');m.validate_mapping(rows,old)
    assert len(rows)==129 and all(int(r['original_id'])<129 for r in rows)
    assert m.retry_rows(old,tmp_path/'retry')==rows
    assert all(r['attempt']==1 for r in rows)

@pytest.mark.parametrize('change',['duplicate','missing','parameter','timeout','original_path','success'])
def test_invalid_mapping_rejected(tmp_path,change):
    old=inventory(tmp_path);rows=m.retry_rows(old,tmp_path/'retry')
    if change=='duplicate':rows[-1]=rows[0]
    elif change=='missing':rows.pop()
    elif change=='parameter':rows[0]['settings']['D']=5
    elif change=='timeout':rows[0]['settings']['oracle_execution_timeout_seconds']=4
    elif change=='original_path':rows[0]['settings']['unit_output']=old[0]['settings']['unit_output'];rows[0]['settings_sha256']=fingerprint(rows[0]['settings'])
    elif change=='success':rows[0]['original_id']='200'
    with pytest.raises(AssertionError):m.validate_mapping(rows,old)

def test_separate_retry_executes_once_and_preserves_original(tmp_path,monkeypatch):
    import subprocess,sys,json
    old=inventory(tmp_path,1);p=Path(old[0]['settings']['unit_output']);p.mkdir(parents=True);(p/'receipt.json').write_text('original failure receipt')
    row=m.retry_rows(old,tmp_path/'retry')[0];settings={**row['settings'],'audited_unit':True}
    real=subprocess.Popen;calls=[]
    code="import sys,json,pathlib;from string_isonoise.experiment.runner import fingerprint;p=pathlib.Path(sys.argv[1]);s=json.loads(p.read_text());(p.parent/'result.json').write_text(json.dumps(dict(settings=s,configuration_sha256=fingerprint(s),outcome='completed')))"
    def popen(args,**kw):calls.append(args);return real([sys.executable,'-c',code,args[-1]],**kw)
    monkeypatch.setattr(audited_unit.subprocess,'Popen',popen)
    first=run_unit(settings,600);second=run_unit(settings,600)
    assert len(calls)==1 and first==second and (p/'receipt.json').read_text()=='original failure receipt'
    assert json.loads((Path(settings['unit_output'])/'receipt.json').read_text())['timeout_seconds']==600
    (Path(settings['unit_output'])/'worker.log').write_text('corruption')
    with pytest.raises(ConfigurationError):run_unit(settings,600)


def analysis_module():
    s=importlib.util.spec_from_file_location('recovery_analysis',Path('tools/stage5/analyse_uncapped_recovery.py'));v=importlib.util.module_from_spec(s);s.loader.exec_module(v);return v


def test_selection_strict_eligibility_near_tie_and_no_hidden_tiebreak():
    a=analysis_module()
    rows=[dict(N=10,D=0,eligible=True,f1=.60,sison_queries=8),dict(N=20,D=15,eligible=True,f1=.605,sison_queries=4),dict(N=30,D=29,eligible=False,f1=.99,sison_queries=0)]
    assert a.select(rows)['selected']==[dict(N=20,D=15)]
    rows.append(dict(N=25,D=18,eligible=True,f1=.601,sison_queries=4))
    assert a.select(rows)['status']=='unresolved_tie'
    assert a.select([rows[2]])['status']=='NO_FEASIBLE_PARAMETER_CANDIDATE'


def test_retry_sensitivity_preserves_original_success_and_failure_history():
    a=analysis_module();original=[dict(original_id=str(i),outcome='timeout' if i<129 else 'completed',marker='original') for i in range(130)]
    retries=[dict(original_id=str(i),outcome='completed' if i<80 else 'timeout',marker='retry') for i in range(129)]
    combined=a.combined_rows(original,retries)
    assert sum(r['outcome']=='completed' for r in combined)==81
    assert combined[0]['original_outcome']=='timeout' and combined[0]['recovered_by_retry']
    assert combined[129]['marker']=='original' and original[0]['outcome']=='timeout'
    with pytest.raises(AssertionError):a.combined_rows(original,retries[:-1])

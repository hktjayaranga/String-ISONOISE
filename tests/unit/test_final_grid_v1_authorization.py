"""Finite-scope/fingerprint negative tests with entirely synthetic manifests."""
from pathlib import Path
import copy
import pytest
from tools.final_grid_v1.common import IntegrityError,PendingApproval,read,sha
from tools.final_grid_v1.evidence_store import create
import tools.final_grid_v1.authorization as auth

def synthetic_campaign(tmp_path,monkeypatch):
    import tools.final_95.authorization as inherited
    monkeypatch.setattr(inherited,'static_check',lambda c:None)
    monkeypatch.setattr(auth,'ROOT',tmp_path);output=tmp_path/'results/expanded-fixed-v9/v11/scientific-fixture';monkeypatch.setattr(auth,'FINAL_OUTPUT',output)
    units=[dict(unit_id='fixture-'+str(i),family='SYNTHETIC',subject_id='toy',rate=.05,seed=101+i,repetition=i+1,N=30,D=22,conditions=['NC','RND','SISON','FULL']) for i in range(3)]
    grid=tmp_path/'grid';create(grid,dict(units=units));remaining=tmp_path/'remaining';create(remaining,dict(unit_count=2,unit_ids=['fixture-1','fixture-2'],units=units[1:]))
    hist=tmp_path/'history';create(hist,dict(units=[dict(u,status='VERIFIED' if i==0 else 'UNATTEMPTED',output=str(output/u['unit_id'])) for i,u in enumerate(units)]))
    stages=tmp_path/'stages';create(stages,dict(stages=[dict(unit_count=2,unit_ids=['fixture-1','fixture-2'])]))
    controls=tmp_path/'controls';create(controls,dict(max_concurrent_units=1,whole_unit_seconds=900,verifier_seconds=120,memory_management='GC_ONLY',automatic_retry=False))
    source=tmp_path/'tools/final_grid_v1/test_guard.py';source.parent.mkdir(parents=True);source.write_text('# SYNTHETIC')
    impl=tmp_path/'implementation';create(impl,[dict(path=str(source),sha256=sha(source))])
    c=dict(output=str(output),unit_manifest=str(grid),remaining_manifest=str(remaining),history_inventory=str(hist),stage_manifest=str(stages),execution_controls=str(controls),implementation=str(impl),execution_version='final-grid-execution-1.0.0',consumed_root=str(tmp_path/'results/expanded-fixed-v9/v11/final-grid-consumed-v1'),epoch_root=str(tmp_path/'results/expanded-fixed-v9/v11/epoch-fixture'),study_lock=str(tmp_path/'results/expanded-fixed-v9/v11/final-grid-study.lock'))
    return c

def rewrite(path,mutate):
    import json
    value=read(path);mutate(value);Path(path).write_text(json.dumps(value))

def test_inspect_synthetic_scope(tmp_path,monkeypatch):
    c=synthetic_campaign(tmp_path,monkeypatch);assert auth.inspect(c)['unit_count']==2

@pytest.mark.parametrize('kind',['duplicate','reverse','outside','coordinates','history','stage','missing_code'])
def test_invalid_manifests(tmp_path,monkeypatch,kind):
    c=synthetic_campaign(tmp_path,monkeypatch)
    if kind=='duplicate':rewrite(c['remaining_manifest'],lambda m:m['unit_ids'].append(m['unit_ids'][0]))
    elif kind=='reverse':rewrite(c['remaining_manifest'],lambda m:m['unit_ids'].reverse())
    elif kind=='outside':rewrite(c['remaining_manifest'],lambda m:m['unit_ids'].__setitem__(0,'fixture-unauthorized'))
    elif kind=='coordinates':rewrite(c['remaining_manifest'],lambda m:m['units'][0].__setitem__('seed',999))
    elif kind=='history':rewrite(c['history_inventory'],lambda m:m['units'][1].__setitem__('status','INTERRUPTED'))
    elif kind=='stage':rewrite(c['stage_manifest'],lambda m:m['stages'][0]['unit_ids'].reverse())
    else:rewrite(c['implementation'],lambda m:m.clear())
    with pytest.raises(IntegrityError):auth.inspect(c)

@pytest.mark.parametrize('name,value',[('max_concurrent_units',2),('whole_unit_seconds',901),('verifier_seconds',121),('memory_management','EXACT_DOCUMENT_COUNT_REPLAY_GC'),('automatic_retry',True)])
def test_scientific_control_mismatch(tmp_path,monkeypatch,name,value):
    c=synthetic_campaign(tmp_path,monkeypatch);rewrite(c['execution_controls'],lambda m:m.__setitem__(name,value))
    with pytest.raises(IntegrityError):auth.inspect(c)

def test_pending_approval_is_not_authority(tmp_path,monkeypatch):
    import tools.final_95.authorization as inherited
    c=synthetic_campaign(tmp_path,monkeypatch);monkeypatch.setattr(inherited,'authorize',lambda c:{'bindings':{}})
    with pytest.raises(IntegrityError,match='Pending/mismatched'):auth.authorize_campaign(c)

def test_explicit_amendment_flag_required(tmp_path,monkeypatch):
    import tools.final_95.authorization as inherited
    c=synthetic_campaign(tmp_path,monkeypatch);b={}
    for name in auth.EXTRA:
        if name not in c:
            p=tmp_path/name;create(p,dict(default='STOP_STUDY'));c[name]=str(p)
        b[name]=dict(approval_status='APPROVED',path=c[name],sha256=sha(c[name]))
    monkeypatch.setattr(inherited,'authorize',lambda c:{'bindings':b,'execution_amendments_authorized':False})
    with pytest.raises(PendingApproval):auth.authorize_campaign(c)

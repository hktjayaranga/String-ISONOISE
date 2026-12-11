"""Disposable V10 containment and publication regressions; no final authorization."""
import copy
import json
from pathlib import Path
import sys

import pytest

from tools.expanded_v9.common import create, read, digest, V7, COHORT, SPLIT
from tools.expanded_v9.fixtures import build
from tools.expanded_v9.schema import validate
from tools.expanded_v10.controller import perform
from tools.expanded_v10.worker import classify


@pytest.fixture(scope='module')
def row(tmp_path_factory):
    index=read(build(tmp_path_factory.mktemp('v10-fixture')/'synthetic'))
    return next(read(r['path']) for r in index['results'] if read(r['path'])['status']=='COMPLETED')


def request(tmp_path, row, code):
    return dict(scope='SYNTHETIC_TEST_DATA',unit_id=row['unit_id'],output=str(tmp_path/'unit'),
        seed=17,rate=.1,algorithm_sha256='SYNTHETIC',environment_sha256='SYNTHETIC',
        _fixture_command=[sys.executable,'-c',code])


def test_new_controller_success_resume_and_no_overwrite(tmp_path,row):
    source=tmp_path/'source.json';create(source,row)
    s=request(tmp_path,row,f'import shutil;shutil.copyfile({str(source)!r},{str(tmp_path/"unit/result.json")!r})')
    result=perform(s,timeout=3,fixture=True)
    assert result['status']=='COMPLETED'
    assert perform(s,timeout=3,resume=True,fixture=True)==result
    with pytest.raises(FileExistsError):perform(s,timeout=3,fixture=True)
    changed=dict(s,seed=29)
    with pytest.raises(ValueError):perform(changed,timeout=3,resume=True,fixture=True)
    validate(read(tmp_path/'unit/result.json'))


@pytest.mark.parametrize('code,status',[
    ('raise SystemExit(9)','PROCESS_FAILED'),('pass','INCOMPLETE'),
    ('import time;time.sleep(3)','TIMEOUT')])
def test_new_controller_incomplete_no_metrics(tmp_path,row,code,status):
    result=perform(request(tmp_path,row,code),timeout=.2,fixture=True)
    assert result['status']==status and result['metrics_available'] is False
    assert validate(read(tmp_path/'unit/failed_result.json'))['metrics'] is None


def test_inner_timeout_propagates_from_failed_transport(tmp_path,row):
    path=tmp_path/'unit/execution_failure.json'
    record=dict(status='TIMEOUT',error_type='UnitDeadlineExceeded',reason='fixture',metrics=None,label=None)
    code=f'import json;open({str(path)!r},"w").write({json.dumps(record)!r});raise SystemExit(1)'
    result=perform(request(tmp_path,row,code),timeout=3,fixture=True)
    assert result['status']=='TIMEOUT'
    assert result['execution']['transport_status']=='PROCESS_FAILED'
    assert read(tmp_path/'unit/failed_result.json')['metrics'] is None


def test_no_implicit_retry_of_interrupted_claim(tmp_path,row):
    s=request(tmp_path,row,'raise SystemExit("should never run")')
    p=Path(s['output']);p.mkdir();create(p/'claim.json',dict(settings_sha256=digest(s)))
    assert perform(s,timeout=3,fixture=True,resume=True)['status']=='INCOMPLETE'
    assert not (p/'completion.json').exists()


def test_pending_approval_rejected_before_output(tmp_path):
    c=dict(approval=str(V7/'researcher_approval_record_DRAFT.json'),cohort=str(COHORT),split=str(SPLIT),
        protocol=str(V7/'revised_scientific_protocol_APPROVAL_DRAFT.md'))
    with pytest.raises(ValueError):
        perform(dict(scope='APPROVED_FINAL',campaign=c,output=str(tmp_path/'forbidden')),timeout=1)
    assert not (tmp_path/'forbidden').exists()


def test_containment_hooks_restored_even_on_error(tmp_path,row):
    from tools.expanded_v9 import controller
    out,runner=controller.OUT,controller.run
    s=request(tmp_path,row,'pass');s['scope']='UNAPPROVED'
    with pytest.raises(ValueError):perform(s,timeout=3,fixture=True)
    assert controller.OUT==out and controller.run is runner


def test_structured_timeout_is_not_a_semantic_label():
    from string_isonoise.oracle.trusted_oracle import UnitDeadlineExceeded
    assert classify(UnitDeadlineExceeded('fixture'))=='TIMEOUT'
    error=RuntimeError('strict execution');error.record={'status':'TIMEOUT'}
    assert classify(error)=='TIMEOUT'
    assert classify(ValueError('bad label'))=='PROCESS_FAILED'


def test_unchanged_completed_result_matches_raw_metrics(tmp_path,row):
    original=copy.deepcopy(row)
    validate(row)
    assert row==original


@pytest.mark.parametrize('field',['confirmed_noisy','corrected_noisy','runtime_seconds'])
def test_new_saved_record_consistency_checks(row,field):
    from tools.expanded_v10.verification import validate_record
    broken=copy.deepcopy(row)
    broken['conditions']['SISON'][field]=-1
    with pytest.raises(ValueError):validate_record(broken)


def test_new_record_consistency_accepts_hand_checked_fixture(row):
    from tools.expanded_v10.verification import validate_record
    assert validate_record(row)==row


@pytest.mark.parametrize('damage',[None,'pending','hash','duplicate','unknown'])
def test_exact_first_batch_guard(tmp_path,damage):
    from tools.expanded_v10.controller import approved_batch
    from tools.expanded_v10.common import sha
    p=tmp_path/'batch.json';ids=['fixture-a']
    if damage=='duplicate':ids*=2
    elif damage=='unknown':ids=['unknown']
    create(p,dict(scope='SYNTHETIC_TEST_DATA',unit_ids=ids))
    record=dict(scope='SYNTHETIC_TEST_DATA',bindings=dict(batch=dict(approval_status='APPROVED',path=str(p),sha256=sha(p))))
    if damage=='pending':record['bindings']['batch']['approval_status']='PENDING_RESEARCHER_APPROVAL'
    elif damage=='hash':record['bindings']['batch']['sha256']='wrong'
    if damage:
        with pytest.raises(ValueError):approved_batch(record,p,[dict(unit_id='fixture-a')])
    else:assert approved_batch(record,p,[dict(unit_id='fixture-a')])==[dict(unit_id='fixture-a')]


@pytest.mark.parametrize('sid,value,expected',[
    ('CODE',['abc'],True),('CODE',['#'],False),('CODE',['ABC'],False),
    ('CODE',['two words'],True),('CODE',['a'*1001],False),
    ('CODE',['xxxyxxx'],False),('CODE',['aa'],False),
    ('CODE',[''],True),('CODE',[' '],True),('CODE',['abcd'],True),
    ('CHECKSUM',[' '],False),('CHECKSUM',[''],False),
    ('CHECKSUM',['a b'],True),('CHECKSUM',['a'*999],True),
    ('CHECKSUM',['a'*1000],False),('CHECKSUM',['-n'],False),
    ('CHECKSUM',['-e'],False),('CHECKSUM',[' -n '],True)])
def test_candidate_domain_boundary_preserves_internal_space_bug(sid,value,expected):
    from tools.expanded_v10.policy import CODE,CHECKSUM,source_defined
    assert source_defined(value,{'CODE':CODE,'CHECKSUM':CHECKSUM}[sid]) is expected


def test_new_label_policy_is_not_implicitly_approved():
    from tools.expanded_v10.policy import approved_policy
    with pytest.raises(ValueError,match='approval'):approved_policy({'bindings':{}})


@pytest.mark.parametrize('damage',[None,'identity','implicit_label','generation'])
def test_policy_binding_and_unsupported_generation_fail_closed(tmp_path,damage):
    from tools.expanded_v10.policy import CODE,CHECKSUM,approved_policy
    from tools.expanded_v10.common import sha
    p=tmp_path/'policy.json'
    policy=dict(scope='SYNTHETIC_TEST_DATA',status='APPROVED',mode='REJECT_UNDEFINED_INPUTS',
        subject_ids=[CODE,CHECKSUM],invalid_outcome='UNLABELLED_ABORT',generation_policy='STOP_ON_UNDEFINED_INPUT')
    if damage=='identity':policy['subject_ids']=[]
    elif damage=='implicit_label':policy['invalid_outcome']='Fail'
    elif damage=='generation':policy['generation_policy']='silently_filter'
    create(p,policy)
    record=dict(scope='SYNTHETIC_TEST_DATA',bindings=dict(label_policy=dict(approval_status='APPROVED',path=str(p),sha256=sha(p))))
    if damage:
        with pytest.raises(ValueError):approved_policy(record)
    else:assert approved_policy(record)==policy


def test_production_precheck_rejects_pending_without_creating_outputs(tmp_path):
    from tools.expanded_v10.production_check import check
    plan=dict(approval=str(V7/'researcher_approval_record_DRAFT.json'),cohort=str(COHORT),split=str(SPLIT),
        protocol=str(V7/'revised_scientific_protocol_APPROVAL_DRAFT.md'))
    before=set(tmp_path.rglob('*'))
    with pytest.raises(ValueError,match='pending'):check(plan)
    assert set(tmp_path.rglob('*'))==before


@pytest.mark.parametrize('error',[MemoryError(),OSError('fixture')])
def test_optional_diagnostics_do_not_mask_kernel_error(monkeypatch,tmp_path,error):
    import tools.expanded_v10.worker as worker
    def fail(*a,**kw):raise error
    monkeypatch.setattr(worker,'append',fail)
    assert worker.diagnostic_append(tmp_path/'optional.jsonl',{}) is False


def test_v10_analysis_never_promotes_disposable_results(tmp_path):
    from tools.expanded_v10.analysis import produce
    index=tmp_path/'index.json';create(index,{'scope':'DISPOSABLE_NONFINAL_SMOKE'})
    with pytest.raises(ValueError):produce(index,tmp_path/'forbidden')
    assert not (tmp_path/'forbidden').exists()


def test_v10_analysis_approval_rejection_precedes_publication(tmp_path,monkeypatch):
    from tools.expanded_v10 import analysis
    index=tmp_path/'index.json';create(index,{'scope':'APPROVED_FINAL','campaign_path':'fixture'})
    def reject(path):raise ValueError('pending fixture approval')
    monkeypatch.setattr(analysis,'approved_campaign_check',reject)
    with pytest.raises(ValueError,match='pending'):analysis.produce(index,tmp_path/'forbidden')
    assert not (tmp_path/'forbidden').exists()


def test_v10_regeneration_rejects_before_output(tmp_path,monkeypatch):
    from tools.expanded_v10 import regenerate
    def reject(path):raise ValueError('pending fixture approval')
    monkeypatch.setattr(regenerate,'approved_campaign_check',reject)
    with pytest.raises(ValueError):regenerate.regenerate('fixture',tmp_path/'forbidden')
    assert not (tmp_path/'forbidden').exists()


@pytest.mark.parametrize('relative,accepted',[
    ('results/expanded-fixed-v9/future-not-created',True),
    ('results/stage5/future-not-created',False),
    ('assessments/future-not-created',False)])
def test_check_and_run_share_final_destination_rule(relative,accepted):
    from tools.expanded_v10.controller import final_destination
    from tools.expanded_v10.common import ROOT
    path=ROOT/relative
    if accepted:assert final_destination(path)==path
    else:
        with pytest.raises(ValueError):final_destination(path)
    assert not path.exists()


@pytest.mark.parametrize('seed,accepted',[('xxxyxxx',False),('abc',True)])
def test_production_domain_gate_checks_actual_training_inputs(tmp_path,monkeypatch,seed,accepted):
    from tools.expanded_v10 import policy
    from string_isonoise.models import Label
    import string_isonoise.grammar2fix.evidence_loader as loader
    from types import SimpleNamespace
    monkeypatch.setattr(policy,'approved_policy',lambda record:{'scope':'SYNTHETIC_TEST_DATA'})
    monkeypatch.setattr(loader,'load_evidence',lambda path:SimpleNamespace(T={(seed,):Label.FAIL}))
    p=tmp_path/'data.json';create(p,dict(scope='SYNTHETIC_TEST_DATA',subjects=[dict(subject_id=policy.CODE,evidence='fixture',validation=[dict(input=['abcd'],label='Pass')])]))
    if accepted:policy.verify_dataset_domains({'production_dataset':str(p)},{})
    else:
        with pytest.raises(ValueError,match='undefined-input'):policy.verify_dataset_domains({'production_dataset':str(p)},{})


def test_incomplete_costs_preserve_zero_unknown_and_unavailable_yield():
    from tools.expanded_v10.analysis import incomplete_costs
    row=dict(unit_id='fixture',subject_id='one',family='SYNTHETIC',status='TIMEOUT',
        conditions={'SISON':dict(partial_completed_trusted_queries=0,attempted_calls=1)})
    values=incomplete_costs([row]);s=next(v for v in values if v['condition']=='SISON')
    r=next(v for v in values if v['condition']=='RND')
    assert s['completed_trusted_calls_observed']==0 and s['query_yield'] is None
    assert r['completed_trusted_calls_observed'] is None and r['cost_evidence']=='NOT_RECORDED'


@pytest.mark.parametrize('completed,attempted',[(-1,1),(True,1),(2,1)])
def test_incomplete_costs_reject_bad_counts(completed,attempted):
    from tools.expanded_v10.analysis import incomplete_costs
    with pytest.raises(ValueError):
        incomplete_costs([dict(unit_id='fixture',subject_id='one',family='SYNTHETIC',status='TIMEOUT',
            conditions={'SISON':dict(partial_completed_trusted_queries=completed,attempted_calls=attempted)})])

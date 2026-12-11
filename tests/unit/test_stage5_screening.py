"""Clean-screening tests: synthetic scores never become research observations."""
from copy import deepcopy
from pathlib import Path
import pytest

from string_isonoise.models import Label
from string_isonoise.exceptions import ConfigurationError
from string_isonoise.evaluation import clean_validation
from string_isonoise.stage4.common import atomic, digest, hashes
from string_isonoise.stage5 import screening as s
from string_isonoise.stage5.allocation import freeze_allocation, load_allocation, proposal
from string_isonoise.stage5.handoff import subject_key
from test_stage5_preparation import entry


@pytest.mark.parametrize('validation', [{}, {('aa',):Label.FAIL}, {('bb',):Label.PASS}, {('cc',):Label.FAIL}])
def test_unsuitable_never_builds_learner(validation, evidence, context, monkeypatch):
    monkeypatch.setattr(clean_validation,'build_detection_oracle',lambda *a:pytest.fail('Unsuitable suite trained learner'))
    out=s.assess(evidence,context,validation)
    assert out['outcome']=='INSUFFICIENT_VALIDATION' and out['accepted'] is None
    assert 'metrics' not in out


def test_metrics_overlap_and_no_label_leakage(evidence,context,monkeypatch):
    original=dict(evidence);fits=[]
    def build(T,ctx):
        assert T==original and ctx==context
        fits.append(dict(T));return lambda x:Label.PASS if x[0].startswith('b') else Label.FAIL
    monkeypatch.setattr(clean_validation,'build_detection_oracle',build)
    validation={('aa',):Label.FAIL,('bb',):Label.PASS,('cc',):Label.FAIL,('dd',):Label.PASS}
    out=s.assess(evidence,context,validation)
    assert out['outcome']=='DEVELOPMENT_METRICS_RECORDED' and out['accepted'] is None
    assert out['overlap_removed']==1 and out['validation_size']==3 and len(fits)==1
    assert out['metrics']['Pass']['precision']==1 and out['metrics']['Pass']['recall']==.5
    assert out['metrics']['Fail']['precision']==.5 and out['metrics']['Fail']['recall']==1
    assert out['metrics']['accuracy']==pytest.approx(2/3)
    assert out['predicted_class_counts']=={'Pass':1,'Fail':2} and evidence==original


@pytest.mark.parametrize('criteria,outcome', [({'policy':'noncollapse_only'},'CLEAN_VALIDATION_ACCEPTED'),
    ({'policy':'per_class_min_f1','min_f1':{'Pass':.8,'Fail':.8}},'CLEAN_F1_BELOW_THRESHOLD')])
def test_both_gate_policies(criteria,outcome,evidence,context,monkeypatch):
    # Thresholds here are synthetic test inputs, not proposed research settings.
    monkeypatch.setattr(clean_validation,'build_detection_oracle',lambda *a:lambda x:Label.PASS if x==('bb',) else Label.FAIL)
    out=s.assess(evidence,context,{('bb',):Label.PASS,('cc',):Label.FAIL,('dd',):Label.PASS},criteria)
    assert out['outcome']==outcome and out['accepted']==(outcome=='CLEAN_VALIDATION_ACCEPTED')


def test_one_class_training_is_secondary_when_truth_unsuitable(context):
    T={('aa',):Label.FAIL,('a',):Label.FAIL}
    out=s.assess(T,context,{('bb',):Label.PASS})
    assert out['one_class_training'] and out['outcome']=='INSUFFICIENT_VALIDATION'
    out=s.assess(T,context,{('bb',):Label.PASS,('cc',):Label.FAIL})
    assert out['one_class_training'] and out['one_class_collapse'] and out['outcome']=='ONE_CLASS_TRAINING'
    assert out['predicted_class_counts']=={'Pass':0,'Fail':2}


def test_collapse_with_two_training_classes(evidence,context,monkeypatch):
    monkeypatch.setattr(clean_validation,'build_detection_oracle',lambda *a:lambda x:Label.PASS)
    out=s.assess(evidence,context,{('bb',):Label.PASS,('cc',):Label.FAIL})
    assert out['outcome']=='ONE_CLASS_COLLAPSE' and not out['one_class_training']


@pytest.fixture
def campaign(tmp_path,monkeypatch):
    monkeypatch.setattr(s,'revalidate_cached',lambda request:None)  # synthetic receipt chain only
    rows=[entry(tmp_path,'quixbugs','lcs_length'),entry(tmp_path,'codeflaws','113-A-bug-1-2'),
          entry(tmp_path,'introclass','checksum/'+'a'*128+'/001')]
    for e in rows:
        cp=Path(e['evidence']).parent/'completion.json';atomic(cp,{'campaign_identity':'fixture'})
        e['completion_manifest']=str(cp)
    h=tmp_path/'handoff.json';atomic(h,rows)
    exposure={subject_key(e):[{'reason':'synthetic development'}] for e in rows[:2]}
    proposed=proposal(rows,exposure,digest(h));p=tmp_path/'proposal.json';atomic(p,proposed)
    freeze_allocation(p,h,tmp_path/'allocation',{'approved_by':'researcher','statement':'synthetic test approval'})
    return h,tmp_path/'allocation/subject-allocation.json',tmp_path/'screen',rows


def fake_worker(request,output,timeout):
    atomic(output/'request.json',request);(output/'execution.log').write_text('synthetic worker')
    e=request['entry'];r=dict(subject_key=subject_key(e),benchmark=e['benchmark'],subject_id=e['subject_id'],
                           allocation=request['allocation'],outcome='DEVELOPMENT_METRICS_RECORDED',accepted=None)
    atomic(output/'result.json',r);return r


def test_allocation_freeze_and_changes(campaign):
    h,a,_,_=campaign
    assert load_allocation(a,h)['proposal']['counts']=={'development':2,'reserved_final':1}
    a.write_text(a.read_text().replace('reserved_final','development'))
    with pytest.raises(ConfigurationError,match='hash mismatch'):load_allocation(a,h)


def test_freeze_requires_approval_and_preserves_output(campaign,tmp_path):
    h,a,_,_=campaign
    p=tmp_path/'proposal.json'
    with pytest.raises(ConfigurationError,match='approval'):freeze_allocation(p,h,tmp_path/'new',{})
    with pytest.raises(ConfigurationError,match='already exists'):
        freeze_allocation(p,h,a.parent,{'approved_by':'researcher','statement':'again'})


def test_final_group_blocked_before_queries(campaign,monkeypatch):
    h,a,o,_=campaign
    monkeypatch.setattr(s,'bounded_screen',lambda *a:pytest.fail('Final benchmark execution'))
    for group in ['reserved_final','all']:
        with pytest.raises(ConfigurationError,match='approved frozen clean policy'):s.run(h,a,o,group=group)
    assert not o.exists()


def test_campaign_resume_and_accounting(campaign,monkeypatch):
    h,a,o,_=campaign;monkeypatch.setattr(s,'bounded_screen',fake_worker)
    report=s.run(h,a,o)
    assert report['total']==3 and report['counts']=={'DEVELOPMENT_METRICS_RECORDED':2,'NOT_SCREENED':1}
    assert not report['final_performance_evaluated']
    before=hashes(o/'subjects')
    monkeypatch.setattr(s,'bounded_screen',lambda *a:pytest.fail('Repeated verified screening'))
    assert s.run(h,a,o,resume=True)==report
    assert hashes(o/'subjects')==before
    assert s.summary(o,write=False)==report


def test_partial_attempt_retained_and_recovered(campaign,monkeypatch):
    h,a,o,_=campaign
    def interrupt(request,output,timeout):
        (output/'execution.log').write_text('interrupted');raise KeyboardInterrupt()
    monkeypatch.setattr(s,'bounded_screen',interrupt)
    with pytest.raises(KeyboardInterrupt):s.run(h,a,o)
    assert s.summary(o)['counts']=={'INTERRUPTED':1,'NOT_SCREENED':2}
    monkeypatch.setattr(s,'bounded_screen',fake_worker)
    assert s.run(h,a,o,resume=True)['counts']['DEVELOPMENT_METRICS_RECORDED']==2
    assert len(list(o.glob('subjects/*/attempts/*')))==3
    assert any(p.read_text()=='interrupted' for p in o.glob('subjects/*/attempts/*/execution.log'))


def test_failed_attempt_needs_explicit_retry(campaign,monkeypatch):
    h,a,o,_=campaign
    def fail(request,output,timeout):
        r=fake_worker(request,output,timeout);r['outcome']='VALIDATION_EXECUTION_FAILED';atomic(output/'result.json',r);return r
    monkeypatch.setattr(s,'bounded_screen',fail)
    assert s.run(h,a,o)['counts']['VALIDATION_EXECUTION_FAILED']==2
    monkeypatch.setattr(s,'bounded_screen',fake_worker)
    assert s.run(h,a,o,resume=True)['counts']['VALIDATION_EXECUTION_FAILED']==2
    assert s.run(h,a,o,resume=True,retry_failed=True)['counts']['DEVELOPMENT_METRICS_RECORDED']==2
    assert len(list(o.glob('subjects/*/attempts/*')))==4


@pytest.mark.parametrize('change',['artifact','manifest','source','timeout'])
def test_resume_rejects_changes(campaign,monkeypatch,change):
    h,a,o,_=campaign;monkeypatch.setattr(s,'bounded_screen',fake_worker);s.run(h,a,o)
    if change=='artifact':next(o.glob('subjects/*/attempts/*/result.json')).write_text('{}')
    elif change=='manifest':
        m=s.read_json(o/'manifest.json');m['allocation_subjects']=[];atomic(o/'manifest.json',m)
    elif change=='source':monkeypatch.setattr(s,'source_identity',lambda:'changed')
    with pytest.raises(ConfigurationError):s.run(h,a,o,resume=True,timeout=181 if change=='timeout' else 180)


def test_unexpected_worker_exception_is_not_success(campaign,tmp_path,monkeypatch):
    *_,rows=campaign
    def bug(*a):raise RuntimeError('unexpected defect')
    monkeypatch.setattr(s,'verify_entry',bug)
    r=s.screen_one(dict(entry=rows[0],allocation='development',criteria=None,campaign_identity='fixture'),tmp_path/'worker')
    assert r['outcome']=='INTERNAL_ERROR' and 'unexpected defect' in r['reason']


def test_validation_execution_failure_keeps_training_diagnostic(campaign,tmp_path,monkeypatch):
    from string_isonoise.exceptions import OracleExecutionTimeout
    *_,rows=campaign
    monkeypatch.setattr(s,'verify_entry',lambda *a:dict(training_labels={'Fail':3},one_class_training=True))
    def timeout(*a):raise OracleExecutionTimeout('fixture','golden',('x',),2)
    monkeypatch.setattr(s,'load_unit',timeout)
    r=s.screen_one(dict(entry=rows[0],allocation='development',criteria=None,campaign_identity='fixture'),tmp_path/'worker')
    assert r['outcome']=='VALIDATION_EXECUTION_FAILED' and r['one_class_training']
    assert 'metrics' not in r and r['timeout']['implementation_role']=='golden'


def test_cached_success_rechecks_benchmark(campaign,monkeypatch):
    h,a,o,_=campaign;monkeypatch.setattr(s,'bounded_screen',fake_worker);s.run(h,a,o)
    def changed(request):raise ConfigurationError('Changed executable')
    monkeypatch.setattr(s,'revalidate_cached',changed)
    monkeypatch.setattr(s,'bounded_screen',lambda *a:pytest.fail('Unexpected rerun'))
    with pytest.raises(ConfigurationError,match='Changed executable'):s.run(h,a,o,resume=True)
    with pytest.raises(ConfigurationError,match='Changed executable'):s.summary(o,write=False,revalidate=True)


def test_bounded_worker_timeout_has_no_invented_labels(campaign,tmp_path):
    *_,rows=campaign
    output=tmp_path/'bounded';output.mkdir()
    result=s.bounded_screen(dict(entry=rows[0],allocation='development',criteria=None,campaign_identity='fixture'),output,.001)
    assert result['outcome']=='VALIDATION_EXECUTION_FAILED' and result['timeout']
    assert 'metrics' not in result and result['accepted'] is None


def test_policy_approval_and_source_binding(campaign,tmp_path,monkeypatch):
    h,a,o,_=campaign
    path=tmp_path/'policy/policy.json'
    policy=dict(status='FROZEN_APPROVED_CLEAN_POLICY',approval={'approved_by':'researcher','statement':'test only'},
                criteria={'policy':'noncollapse_only'},allocation_sha256=digest(a),source_sha256=s.source_identity())
    atomic(path,policy);atomic(path.parent/'receipt.json',{'policy_sha256':digest(path)})
    assert s.policy_for(path,a)==policy['criteria']
    monkeypatch.setattr(s,'source_identity',lambda:'changed')
    with pytest.raises(ConfigurationError,match='changed after policy freeze'):s.policy_for(path,a)


def test_post_training_identity_failure_invalidates_acceptance(campaign,tmp_path,monkeypatch,evidence,context):
    from types import SimpleNamespace
    *_,rows=campaign
    rows[0]['source_reference_identity']={}
    monkeypatch.setattr(s,'verify_entry',lambda *a:dict(training_labels={'Pass':1,'Fail':3},one_class_training=False))
    monkeypatch.setattr(s,'load_unit',lambda *a:(SimpleNamespace(T=evidence),context,{('bb',):Label.PASS,('cc',):Label.FAIL}))
    monkeypatch.setattr(s,'raw_label',lambda oracle,x,*a,**kw:Label.PASS if x==('bb',) else Label.FAIL)
    monkeypatch.setattr(s,'QuixBugsOracle',lambda *a,**kw:None)
    monkeypatch.setattr(s,'assess',lambda *a:dict(outcome='CLEAN_VALIDATION_ACCEPTED',accepted=True,metrics={'fixture':True}))
    def changed(*a):raise ConfigurationError('Evidence changed during scoring')
    monkeypatch.setattr(s,'load_training',changed)
    result=s.screen_one(dict(entry=rows[0],allocation='development',criteria={'policy':'noncollapse_only'},campaign_identity='fixture'),tmp_path/'worker')
    assert result['outcome']=='VALIDATION_EXECUTION_FAILED' and result['accepted'] is None
    assert 'metrics' not in result and result['invalidated_metrics']=={'fixture':True}

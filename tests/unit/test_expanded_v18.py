"""Disposable tests only; synthetic approval fixtures never edit real records."""
import copy
import json
from pathlib import Path
import pytest
from tools.expanded_v18 import common as c,authorization as auth


def test_exact_scientific_delta_and_no_performance_selection():
    subjects,splits=auth.verify_inputs()
    assert len(subjects)==83 and c.CONFIGURATIONS==78
    original,old=c.previous.inventory()
    assert len(original)==195
    amended={k for k in splits if splits[k]!=old[k]}
    assert len(amended)==13
    for k in amended:
        assert splits[k]['training']==old[k]['training']
        assert splits[k]['protected_failing_input']==old[k]['protected_failing_input']
        expected=copy.deepcopy(old[k]);expected['validation']=splits[k]['validation']
        assert expected==splits[k]
        assert all(x in old[k]['validation'] for x in splits[k]['validation'])
    plan=c.expected_plan();assert len(plan['reuse'])==9 and len(plan['remaining'])==74


def test_real_pending_approval_cannot_generate():
    from tools.expanded_v18.continue_generation import generate
    before=c.sha(c.REVIEW)
    with pytest.raises(ValueError,match='D1 amendment is pending'):generate(c.REVIEW)
    assert c.sha(c.REVIEW)==before and not c.OUTPUT.exists()


@pytest.fixture
def synthetic_review():
    r=c.read(c.REVIEW)
    for d in r['decisions']:d['status']='APPROVED'
    r['generation_approval']='APPROVED'
    r['researcher']=dict(name='SYNTHETIC TEST ONLY NOT AN APPROVAL',reviewed_on='2026-11-05',confirmation=c.CONFIRMATION)
    return r


def test_synthetic_review_in_memory(synthetic_review):
    auth.validate_review(synthetic_review)
    assert all(d['status']==c.PENDING for d in c.read(c.REVIEW)['decisions'])


@pytest.mark.parametrize('case',['D1','D2','D6','generation','name','date','confirmation','choice','hash','extra','version','float_count','final'])
def test_invalid_approval_rejected(synthetic_review,case):
    r=synthetic_review
    if case in ('D1','D2','D6'):next(d for d in r['decisions'] if d['id']==case)['status']=c.PENDING
    elif case=='generation':r['generation_approval']=c.PENDING
    elif case=='name':r['researcher']['name']=None
    elif case=='date':r['researcher']['reviewed_on']='2026-02-30'
    elif case=='confirmation':r['researcher']['confirmation']='PENDING'
    elif case=='choice':r['decisions'][0]['choice']='SYNTHETIC WRONG CHOICE'
    elif case=='hash':r['configuration_sha256']='0'*64
    elif case=='extra':r['researcher_signature']='NOT_SUPPORTED'
    elif case=='version':r['configuration']['generator_version']='15.0.0'
    elif case=='float_count':r['configuration']['subject_count']=83.0;r['configuration_sha256']=c.digest(r['configuration'])
    elif case=='final':r['configuration']['final_execution_authorized']=True
    with pytest.raises((ValueError,TypeError)):auth.validate_review(r)


@pytest.mark.parametrize('value,valid',[(('a',),True),(('X!9'*33,),True),(('a'*100,),False),(('',),False),(('a b',),False),(('a\n',),False),(('\0',),False),(('é',),False),(('a','b'),False)])
def test_exact_buffer_domain(value,valid):
    policy=next(p for p in c.read(c.OUT/c.SCIENCE_FILES['domains'])['subjects'].values() if 'min_ascii' in p)
    assert c.source_domain(value,policy) is valid


def test_guard_aborts_without_execution_and_restores(monkeypatch):
    from tools.expanded_v13 import runtime
    from tools.expanded_v18.domain_guard import guarded_executions
    calls=[]
    class Fake:
        def __init__(self):
            self.subject={'subject_identifier':next(k for k,p in c.read(c.OUT/c.SCIENCE_FILES['domains'])['subjects'].items() if 'min_ascii' in p)}
            self.failed=False;self.rows=[];self.sink=self.rows.append
        def execute(self,role,x):
            if self.failed:raise runtime.UnlabelledExecution({'reason':'latched'})
            calls.append((role,x));return ('UNCHANGED',role,x)
    monkeypatch.setattr(runtime,'RawExecutions',Fake)
    with guarded_executions():
        backend=runtime.RawExecutions()
        assert backend.execute('buggy',('abc',))==Fake().execute('buggy',('abc',))
        before=len(calls)
        with pytest.raises(runtime.UnlabelledExecution):backend.execute('golden',('a'*100,))
        assert len(calls)==before and backend.rows[-1]['label'] is None and backend.rows[-1]['program_executed'] is False
        with pytest.raises(runtime.UnlabelledExecution):backend.execute('buggy',('abc',))
    assert runtime.RawExecutions is Fake


def test_nine_mixed_producers_and_failed_attempts_preserved():
    from tools.expanded_v18.verifier import reused_entries,inspect
    plan=auth.verify_preservation();entries=reused_entries(plan)
    assert len(entries)==9 and {e['producer_provenance']['version'] for e in entries}=={'14.0.0','15.0.0'}
    for p in (c.PRIOR_ROOT/'subjects/007-ddb1c185053344071243',c.SECOND_ROOT/'subjects/009-752c49c87e32aba1eefa'):
        with pytest.raises(ValueError,match='Failed/incomplete'):inspect(p)


@pytest.fixture
def campaign(tmp_path,monkeypatch):
    from tools.expanded_v18 import continue_generation as g
    subjects=[dict(benchmark_family='SYNTHETIC_NOT_SCIENCE',subject_identifier='fixture-%03d'%i) for i in range(c.TOTAL)]
    splits={c.key(s):{'SYNTHETIC':True} for s in subjects};output=tmp_path/'SYNTHETIC_OUTPUT'
    authorization=tmp_path/'SYNTHETIC_NOT_RESEARCHER_APPROVAL.json';c.create(authorization,dict(SYNTHETIC=True))
    calls=[];state={'fail':None,'interrupt':False}
    def entry(i,origin):return dict(family=subjects[i]['benchmark_family'],subject_id=subjects[i]['subject_identifier'],receipt_path=str(tmp_path/str(i)),producer_provenance=dict(version='SYNTHETIC',origin=origin))
    plan=dict(output=str(output),remaining=[list(c.key(s)) for s in subjects[c.REUSED:]],dataset_manifest='SYNTHETIC_dataset.json')
    monkeypatch.setattr(g,'require_generation',lambda p:({},plan));monkeypatch.setattr(g,'inventory',lambda:(subjects,splits))
    monkeypatch.setattr(g,'reused_entries',lambda p:[entry(i,'PRESERVED_VERIFIED_CANDIDATE') for i in range(c.REUSED)])
    monkeypatch.setattr(g,'derive_science',lambda:(None,None,set(),None))
    def run(subject,split,folder,**kwargs):
        i=subjects.index(subject)
        if folder.exists():
            if not kwargs['resume'] or not (folder/'SYNTHETIC_COMPLETE.json').exists():raise ValueError('Incomplete fixture, no retry')
        else:
            calls.append(i);folder.mkdir(parents=True)
            if state['fail']==i:return dict(status='UNLABELLED_GENERATION_FAILURE',label=None)
            c.create(folder/'SYNTHETIC_COMPLETE.json',dict(i=i))
        return dict(status='COMPLETED_CANDIDATE_NOT_APPROVED')
    monkeypatch.setattr(g,'run_subject',run);monkeypatch.setattr(g,'inspect',lambda p:None)
    monkeypatch.setattr(g,'dataset_entry',lambda p:entry(c.read(p/'SYNTHETIC_COMPLETE.json')['i'],'FRESH_V18_CONTINUATION'))
    return g,authorization,output,calls,state


def test_all_83_fixture_identities_once_and_safe_resumes(campaign):
    g,a,out,calls,state=campaign
    assert g.generate(a)['subject_count']==83 and calls==list(range(9,83))
    before=c.files(out)
    for _ in range(2):assert g.generate(a,resume=True)['fresh']==74
    assert c.files(out)==before and calls==list(range(9,83))
    with pytest.raises(ValueError,match='no implicit retry'):g.generate(a)


def test_failure_never_continues_or_retries(campaign):
    g,a,out,calls,state=campaign;state['fail']=11
    r=g.generate(a);assert r['status']=='STOPPED_UNLABELLED_NO_RETRY' and r['generated_complete']==2 and calls==[9,10,11]
    before=c.files(out)
    with pytest.raises(ValueError,match='Terminal failed'):g.generate(a,resume=True)
    assert c.files(out)==before


def test_approval_drift_between_subjects_stops(campaign,monkeypatch):
    g,a,out,calls,state=campaign;original=g.run_subject
    def changed(*args,**kwargs):
        result=original(*args,**kwargs);a.write_text('{"SYNTHETIC_CHANGED":true}');return result
    monkeypatch.setattr(g,'run_subject',changed)
    with pytest.raises(ValueError,match='Authorization record changed'):g.generate(a)
    assert calls==[9] and not (out/'SYNTHETIC_dataset.json').exists()


def test_lock_and_incomplete_disposable_refused(tmp_path,monkeypatch):
    from tools.expanded_v18 import continue_generation as g
    root=tmp_path/'lock';root.mkdir()
    with g.campaign_lock(root):
        with pytest.raises(ValueError,match='already running'):
            with g.campaign_lock(root):pass
    incomplete=tmp_path/'incomplete';incomplete.mkdir();calls=[]
    monkeypatch.setattr(g,'phase',lambda *a,**k:calls.append(1))
    with pytest.raises(FileNotFoundError):g.run_subject({}, {},incomplete,scope=c.DISPOSABLE,resume=True)
    assert not calls


def test_external_audit_rejects_synthetic_scope(tmp_path,monkeypatch):
    from tools.expanded_v18 import verify as v
    monkeypatch.setattr(v,'require_generation',lambda p:({},{}))
    p=tmp_path/'fixture.json';c.create(p,dict(scope=c.DISPOSABLE,subject_count=83))
    with pytest.raises(ValueError):v.verify(p,tmp_path/'output','SYNTHETIC')


def test_fingerprints_and_resources_match_real_pending_binding():
    record=c.read(c.REVIEW)
    assert record['configuration']==auth.expected_configuration()
    b=record['configuration']['generation_bindings']
    assert c.read(b['implementation']['path'])==auth.implementation_snapshot()
    assert c.read(b['dependencies']['path'])==auth.snapshot()
    assert b['resources']['sha256']=='e326735945a9bd221799467c9d5687725f734241b4f05663887dcd7633801512'


def test_known_scanf_and_gets_bounds_reject_without_changing_valid_values():
    scanf=dict(mode='KNOWN_STRING_READ_BOUNDS',reads=[dict(function='scanf',capacity_bytes=5)])
    gets=dict(mode='KNOWN_STRING_READ_BOUNDS',reads=[dict(function='gets',capacity_bytes=5)])
    assert c.source_domain(('abc',),scanf) and c.source_domain((' a b ',),scanf)
    assert not c.source_domain((' ',),scanf) and not c.source_domain(('abcde',),scanf)
    assert c.source_domain((' ',),gets) and c.source_domain(('',),gets)
    assert not c.source_domain(('abcde',),gets)


def test_all_diagnosed_identity_deferrals_and_retained_nine():
    subjects,_,deferred,_=c.derive_science();retained={c.key(s) for s in subjects}
    initial=c.read(c.OUT/'initialization_identity_checks.json')['subjects']
    blank=c.read(c.OUT/'blank_query_identity_checks.json')['subjects']
    assert len(initial)==29 and len(blank)==71
    assert all(tuple(r['subject']) in deferred and r['status']=='DETECTED_UNINITIALIZED_VALUE_USE' for r in initial+blank)
    assert len(deferred)==112 and len(retained)==83
    assert all(tuple(r['subject']) in retained for r in c.expected_plan()['reuse'])

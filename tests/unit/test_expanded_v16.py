"""Disposable/synthetic tests only; never writes a real researcher approval."""
import copy
import json
from pathlib import Path
import shutil
import pytest
from tools.expanded_v16 import common as c,authorization as auth


def test_exact_single_deferral_grid_and_analysis():
    subjects,splits=auth.verify_inputs()
    assert len(subjects)==195 and c.DEFERRED not in splits
    assert len({(s['buggy_sha256'],s['golden_sha256'],s['original_suite_sha256']) for s in subjects})==127
    old=c.read(c.CANONICAL)['bindings'];original=c.read(old['unit_manifest']['path'])['units']
    new=c.read(c.OUT/c.SCIENCE_FILES['unit_manifest'])['units']
    assert new==[r for r in original if (r['family'],r['subject_id'])!=c.DEFERRED]
    assert len(new)==len({r['unit_id'] for r in new})==17550
    assert c.read(c.OUT/c.SCIENCE_FILES['analysis_policy'])['population']==195


def test_real_pending_gate_blocks_before_output():
    from tools.expanded_v16.continue_generation import generate
    before=c.sha(c.REVIEW)
    with pytest.raises(ValueError,match='D1 amendment is pending'):generate(c.REVIEW)
    assert c.sha(c.REVIEW)==before and not c.OUTPUT.exists()


@pytest.fixture
def synthetic_review():
    a=c.read(c.REVIEW)
    for d in a['decisions']:d['status']='APPROVED'
    a['generation_approval']='APPROVED'
    a['researcher']=dict(name='SYNTHETIC TEST ONLY — NOT RESEARCHER APPROVAL',reviewed_on='2026-11-05',confirmation=c.CONFIRMATION)
    return a


def test_synthetic_complete_review_in_memory_only(synthetic_review):
    auth.validate_review(synthetic_review)
    assert all(d['status']==c.PENDING for d in c.read(c.REVIEW)['decisions'])


@pytest.mark.parametrize('kind',['D1','D2','D6','generation','name','date','confirmation','choice','extra','hash','version','cohort_count','final'])
def test_incomplete_or_different_approval_rejected(synthetic_review,kind):
    a=synthetic_review
    if kind in ('D1','D2','D6'):next(d for d in a['decisions'] if d['id']==kind)['status']=c.PENDING
    if kind=='generation':a['generation_approval']=c.PENDING
    if kind=='name':a['researcher']['name']=None
    if kind=='date':a['researcher']['reviewed_on']='2026-02-30'
    if kind=='confirmation':a['researcher']['confirmation']='PENDING'
    if kind=='choice':a['decisions'][0]['choice']='A different subject'
    if kind=='extra':a['researcher_signature']='unsupported'
    if kind=='hash':a['configuration_sha256']='0'*64
    if kind=='version':a['configuration']['generator_version']='14.0.0'
    if kind=='cohort_count':a['configuration']['subject_count']=196
    if kind=='final':a['configuration']['final_execution_authorized']=True
    with pytest.raises(ValueError):auth.validate_review(a)


@pytest.mark.parametrize('kind',['cohort','split','analysis_policy','unit_manifest','noise_plan','input_fingerprints','source_fingerprints'])
def test_scientific_file_change_rejected(tmp_path,monkeypatch,kind):
    for name in c.SCIENCE_FILES.values():shutil.copyfile(c.OUT/name,tmp_path/name)
    shutil.copyfile(c.OUT/'deferrals_PENDING.json',tmp_path/'deferrals_PENDING.json')
    p=tmp_path/c.SCIENCE_FILES[kind];value=c.read(p)
    value['SYNTHETIC_UNAUTHORIZED_EDIT']=True;p.write_text(json.dumps(value))
    monkeypatch.setattr(auth,'OUT',tmp_path)
    with pytest.raises(ValueError,match='single-subject deferral'):auth.verify_inputs()


def test_preserved_producer_and_failed_attempt_are_immutable():
    from tools.expanded_v16.verifier import inspect
    plan=auth.verify_preservation()
    before=c.files(c.PRIOR_ROOT)
    package=inspect(plan['reuse'][0]['package'])
    assert package['request']['generator_version']=='14.0.0'
    with pytest.raises(ValueError,match='Failed/incomplete'):
        inspect(c.PRIOR_ROOT/'subjects/007-ddb1c185053344071243')
    assert c.files(c.PRIOR_ROOT)==before


def test_generation_cannot_select_reused_or_deferred_subject(tmp_path,monkeypatch):
    from tools.expanded_v16 import continue_generation as g
    subjects,splits=c.inventory();plan=c.expected_plan()
    monkeypatch.setattr(g,'require_generation',lambda p:({},plan))
    with pytest.raises(ValueError,match='188 approved'):
        g.run_subject(subjects[0],splits[c.key(subjects[0])],tmp_path/'forbidden',scope=c.CANDIDATE,authorization='SYNTHETIC')
    original=c.read(c.read(c.CANONICAL)['bindings']['cohort']['path'])['subjects']
    deferred=next(s for s in original if c.key(s)==c.DEFERRED)
    with pytest.raises(ValueError,match='188 approved'):
        g.run_subject(deferred,{},tmp_path/'forbidden',scope=c.CANDIDATE,authorization='SYNTHETIC')
    assert not (tmp_path/'forbidden').exists()


def test_incomplete_disposable_resume_never_invokes_worker(tmp_path,monkeypatch):
    from tools.expanded_v16 import continue_generation as g
    root=tmp_path/'incomplete';root.mkdir();calls=[]
    monkeypatch.setattr(g,'phase',lambda *a,**k:calls.append(1))
    with pytest.raises(FileNotFoundError):g.run_subject({}, {},root,scope=c.DISPOSABLE,resume=True)
    assert not calls and not list(root.iterdir())


def test_interrupt_records_unlabelled_and_never_retries(tmp_path,monkeypatch):
    from tools.expanded_v16 import continue_generation as g
    monkeypatch.setattr(g,'snapshot',lambda:{'scope':'SYNTHETIC_TEST_ONLY'})
    monkeypatch.setattr(g,'implementation_snapshot',lambda:[])
    def stop(*a,**k):raise KeyboardInterrupt
    monkeypatch.setattr(g,'phase',stop)
    root=tmp_path/'interrupted'
    r=g.run_subject({}, {},root,scope=c.DISPOSABLE)
    assert r['status']=='INTERRUPTED' and r['label'] is None
    assert not (root/'package_completion.json').exists()
    with pytest.raises(ValueError,match='Failed/incomplete'):g.run_subject({}, {},root,scope=c.DISPOSABLE,resume=True)


def test_concurrent_controller_lock_rejected_and_released(tmp_path):
    from tools.expanded_v16.continue_generation import campaign_lock
    with campaign_lock(tmp_path):
        with pytest.raises(ValueError,match='already running'):
            with campaign_lock(tmp_path):pass
    with campaign_lock(tmp_path):pass


@pytest.fixture
def campaign_fixture(tmp_path,monkeypatch):
    """195 named SYNTHETIC subjects; fake workers create no labelled evidence."""
    from tools.expanded_v16 import continue_generation as g
    subjects=[dict(benchmark_family='SYNTHETIC_NOT_SCIENTIFIC',subject_identifier='fixture-%03d'%i) for i in range(195)]
    split={c.key(s):{'SYNTHETIC':True} for s in subjects}
    authpath=tmp_path/'SYNTHETIC_NOT_RESEARCHER_APPROVAL.json';c.create(authpath,dict(SYNTHETIC_TEST_DATA_NOT_SCIENTIFIC_RESULTS=True))
    output=tmp_path/'SYNTHETIC_CANDIDATES_ONLY';calls=[]
    def entry(i,origin):
        return dict(family=subjects[i]['benchmark_family'],subject_id=subjects[i]['subject_identifier'],
            receipt_path=str(tmp_path/('fixture_receipt_%03d.json'%i)),
            producer_provenance=dict(version='SYNTHETIC_FIXTURE',origin=origin))
    preserved=[entry(i,'PRESERVED_RUN_001') for i in range(7)]
    plan=dict(output=str(output),remaining=[list(c.key(s)) for s in subjects[7:]],dataset_manifest='SYNTHETIC_dataset.json')
    monkeypatch.setattr(g,'require_generation',lambda p:({},plan))
    monkeypatch.setattr(g,'inventory',lambda:(subjects,split))
    monkeypatch.setattr(g,'reused_entries',lambda p:copy.deepcopy(preserved))
    state={'fail_index':None}
    def fake_run(subject,split,folder,**kwargs):
        i=subjects.index(subject)
        if folder.exists():
            if not kwargs['resume'] or not (folder/'SYNTHETIC_COMPLETE.json').exists():raise ValueError('Incomplete fixture; no retry')
        else:
            calls.append(i);folder.mkdir(parents=True)
            if state['fail_index']==i:
                return dict(status='UNLABELLED_GENERATION_FAILURE',label=None,metrics=None)
            c.create(folder/'SYNTHETIC_COMPLETE.json',dict(scope='SYNTHETIC_TEST_DATA_NOT_SCIENTIFIC_RESULTS',i=i))
        return dict(status='COMPLETED_CANDIDATE_NOT_APPROVED')
    monkeypatch.setattr(g,'run_subject',fake_run)
    monkeypatch.setattr(g,'inspect',lambda p:None)
    monkeypatch.setattr(g,'dataset_entry',lambda p:entry(c.read(p/'SYNTHETIC_COMPLETE.json')['i'],'FRESH_195_CONTINUATION'))
    return g,authpath,output,calls,state


def test_complete_fixture_continuation_195_once_and_read_only_resumes(campaign_fixture):
    g,authpath,output,calls,state=campaign_fixture
    assert g.generate(authpath)['status']=='CANDIDATES_COMPLETE_NOT_APPROVED'
    assert calls==list(range(7,195))
    assert len(list((output/'checkpoints').glob('*.json')))==195
    before=c.files(output)
    for _ in range(2):assert g.generate(authpath,resume=True)['subject_count']==195
    assert calls==list(range(7,195)) and c.files(output)==before
    with pytest.raises(ValueError,match='no implicit retry'):g.generate(authpath)


def test_fixture_failure_stops_without_next_subject_or_retry(campaign_fixture):
    g,authpath,output,calls,state=campaign_fixture;state['fail_index']=9
    r=g.generate(authpath)
    assert r['status']=='STOPPED_UNLABELLED_NO_RETRY' and r['generated_complete']==2
    assert calls==[7,8,9] and not (output/'SYNTHETIC_dataset.json').exists()
    before=c.files(output)
    with pytest.raises(ValueError,match='Terminal failed'):g.generate(authpath,resume=True)
    assert c.files(output)==before and calls==[7,8,9]


def test_fixture_extra_subject_and_changed_checkpoint_rejected(campaign_fixture):
    g,authpath,output,calls,state=campaign_fixture;g.generate(authpath)
    extra=output/'subjects/unapproved';extra.mkdir()
    with pytest.raises(ValueError,match='Extra/duplicated'):g.generate(authpath,resume=True)
    extra.rmdir()
    cp=next((output/'checkpoints').glob('*.json'));cp.write_text('{}')
    with pytest.raises(ValueError,match='Checkpoint changed'):g.generate(authpath,resume=True)


def test_raw_label_checker_rejects_wrong_validation_without_reexecution(tmp_path):
    from tools.expanded_v16.verifier import inspect,check_raw_audit
    source=c.LOCAL_REVIEW/'disposable/clean-1'
    target=tmp_path/'DISPOSABLE_TEST_COPY';shutil.copytree(source,target)
    p=inspect(target,expected_scope=c.DISPOSABLE)
    p['validation'][0]['label']='Fail' if p['validation'][0]['label']=='Pass' else 'Pass'
    with pytest.raises(ValueError,match='Held-out label disagreement'):check_raw_audit(p)


def test_dataset_verifier_rejects_disposable_scope_before_output(tmp_path,monkeypatch):
    from tools.expanded_v16 import verify as v
    monkeypatch.setattr(v,'require_generation',lambda p:({},{}))
    p=tmp_path/'SYNTHETIC.json';c.create(p,dict(scope=c.DISPOSABLE,subject_count=195))
    with pytest.raises(ValueError,match='never disposable'):v.verify(p,tmp_path/'forbidden','SYNTHETIC')
    assert not (tmp_path/'forbidden').exists()


def test_rehashed_implementation_and_dependency_mismatch_fail(tmp_path,monkeypatch,synthetic_review):
    monkeypatch.setattr(auth,'validate_review',lambda a:None)
    monkeypatch.setattr(auth,'prior_require_generation',lambda p:(c.read(c.PRIOR_AUTH),{}))
    monkeypatch.setattr(auth,'verify_inputs',lambda:None)
    monkeypatch.setattr(auth,'verify_preservation',lambda:{'scope':'SYNTHETIC_TEST_ONLY'})
    p=tmp_path/'SYNTHETIC_REVIEW_NOT_REAL.json';c.create(p,synthetic_review)
    original=auth.implementation_snapshot
    monkeypatch.setattr(auth,'implementation_snapshot',lambda:[{'SYNTHETIC_UNAUTHORIZED_IMPLEMENTATION':True}])
    with pytest.raises(ValueError,match='implementation changed'):auth.require_generation(p)
    monkeypatch.setattr(auth,'implementation_snapshot',original)
    monkeypatch.setattr(auth,'snapshot',lambda:{'SYNTHETIC_CHANGED_DEPENDENCIES':True})
    with pytest.raises(ValueError,match='dependencies changed'):auth.require_generation(p)


def test_synthetic_full_gate_control_flow_read_only(tmp_path,monkeypatch,synthetic_review):
    monkeypatch.setattr(auth,'prior_require_generation',lambda p:(c.read(c.PRIOR_AUTH),{}))
    monkeypatch.setattr(auth,'verify_inputs',lambda:None)
    monkeypatch.setattr(auth,'verify_preservation',lambda:c.expected_plan())
    bindings=synthetic_review['configuration']['generation_bindings']
    monkeypatch.setattr(auth,'implementation_snapshot',lambda:c.read(bindings['implementation']['path']))
    monkeypatch.setattr(auth,'snapshot',lambda:c.read(bindings['dependencies']['path']))
    p=tmp_path/'SYNTHETIC_NOT_RESEARCHER_APPROVAL.json';c.create(p,synthetic_review)
    before=c.files(tmp_path)
    a,plan=auth.require_generation(p)
    assert a==synthetic_review and len(plan['remaining'])==188
    assert c.files(tmp_path)==before and not c.OUTPUT.exists()


def test_duplicate_approval_keys_fail_closed(tmp_path):
    p=tmp_path/'bad.json';p.write_text('{"schema_version":15,"schema_version":15}')
    with pytest.raises(ValueError):auth.require_generation(p)


def test_noise_progress_records_exact_90_and_restores_hook(tmp_path,context,evidence):
    from types import SimpleNamespace
    from tools.expanded_v16.noise_recording import record_noise
    from tools.expanded_v13 import noise_contract
    original=noise_contract.verify_noise
    e=SimpleNamespace(T=evidence,context=context,metadata={'run_id':'SYNTHETIC_NOISE_RECORDING_ONLY'})
    with record_noise(tmp_path):r=noise_contract.verify_noise(e,subject='SYNTHETIC_ONLY')
    assert noise_contract.verify_noise is original
    assert len(c.rows(tmp_path/'noise_replay_progress.jsonl'))==90
    assert c.read(tmp_path/'noise_replay_status.json')['verified']==90
    assert r==original(e,subject='SYNTHETIC_ONLY')


def test_noise_infeasibility_has_no_fabricated_dose_and_no_retry(tmp_path,context):
    from types import SimpleNamespace
    from string_isonoise.models import Label
    from string_isonoise.exceptions import InfeasibleNoise
    from tools.expanded_v16.noise_recording import record_noise
    from tools.expanded_v13 import noise_contract
    original=noise_contract.verify_noise
    e=SimpleNamespace(T={context.f:Label.FAIL},context=context,metadata={'run_id':'SYNTHETIC_INFEASIBLE'})
    with pytest.raises(InfeasibleNoise):
        with record_noise(tmp_path):noise_contract.verify_noise(e,subject='SYNTHETIC_ONLY')
    r=c.read(tmp_path/'noise_replay_status.json')
    assert r['verified']==0 and r['remaining']==90 and r['failed_seed']==101 and r['failed_requested_rate']==.05
    assert r['actual_flips_for_failed_assignment'] is None and r['alias_repetitions'] is None
    assert noise_contract.verify_noise is original


@pytest.mark.parametrize('module,args',[
    ('tools.expanded_v16.continue_generation',['--check']),
    ('tools.expanded_v16.verify',['/tmp/NONEXISTENT_SYNTHETIC_DATASET.json','--output','/tmp/MUST_NOT_BE_CREATED_V16'])])
def test_actual_pending_cli_returns_json_and_exit_2(module,args):
    import subprocess,sys
    r=subprocess.run([sys.executable,'-m',module,'--authorization',str(c.REVIEW),*args],capture_output=True,text=True,timeout=15)
    assert r.returncode==2 and 'Traceback' not in r.stderr
    result=json.loads(r.stdout)
    assert 'D1 amendment is pending' in result['reason'] and result['production_dataset_approved'] is False
    assert not c.OUTPUT.exists()


def test_check_cli_success_control_flow_uses_no_generation(monkeypatch,capsys):
    from tools.expanded_v16 import continue_generation as g
    import sys
    monkeypatch.setattr(sys,'argv',['SYNTHETIC_TEST_CLI','--authorization','SYNTHETIC_NOT_REAL','--check'])
    monkeypatch.setattr(g,'require_generation',lambda p:({},dict(remaining=list(range(188)))))
    monkeypatch.setattr(g,'reused_entries',lambda p:list(range(7)))
    monkeypatch.setattr(g,'generate',lambda *a,**k:pytest.fail('Read-only check attempted generation'))
    g.main()
    assert json.loads(capsys.readouterr().out)['status']=='AUTHORIZATION_CHECKED_NO_GENERATION'


def test_campaign_stops_if_approval_bytes_change_between_subjects(campaign_fixture,monkeypatch):
    g,authpath,output,calls,state=campaign_fixture;original=g.run_subject
    def changed(*args,**kwargs):
        result=original(*args,**kwargs)
        authpath.write_text(authpath.read_text()+'\n')  # Synthetic fixture only.
        return result
    monkeypatch.setattr(g,'run_subject',changed)
    with pytest.raises(ValueError,match='Authorization record changed'):
        g.generate(authpath)
    assert calls==[7] and not (output/'SYNTHETIC_dataset.json').exists()

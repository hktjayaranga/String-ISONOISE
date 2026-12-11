"""Disposable consent/runtime boundary tests. Never runs a controller or fit."""
import json
from pathlib import Path
import pytest
from tools.final_grid_v2 import consent, runtime_binding as rb, authorization as auth
from tools.final_grid_v2.common import read,sha,IntegrityError,SafetyError

def write(p,value):p.write_text(json.dumps(value));return str(p)

def attest_fixture(c,ev):
    """Explicit synthetic attestations only; never touches production consent."""
    Path(c['consent_request']).write_text('DISPOSABLE ONLY\nCONSENT_TERMS_SHA256: '+sha(c['consent_terms']))
    Path(ev).write_text(consent.phrase(c['consent_request'])+'\nSynthetic Researcher')
    if Path(c['researcher_consent']).exists():
        r=read(c['researcher_consent']);r.update(terms_sha256=sha(c['consent_terms']),request_sha256=sha(c['consent_request']),evidence=dict(path=str(ev),sha256=sha(ev)))
        write(Path(c['researcher_consent']),r)

@pytest.fixture
def case(tmp_path,monkeypatch):
    # Inert identities only, deliberately not any real experimental identity.
    ids=['SYNTHETIC-'+str(i) for i in range(8486)]
    c={}
    for key,val in dict(implementation=[],historical_fingerprints={'files':[]},remaining_manifest={'unit_count':8486,'unit_ids':ids},unit_manifest={'units':[{'unit_id':u} for u in ids]},history_inventory={'units':[{'unit_id':u,'status':'UNATTEMPTED'} for u in ids]},execution_controls={'start_available_memory_bytes':100,'run_available_memory_bytes':50,'min_free_disk_bytes':1,'min_free_inodes':1},failure_policy={'default':'STOP_STUDY'},analysis_contract={'kind':'fixed'},acceptance_receipt={'status':'PASS'}).items():
        c[key]=write(tmp_path/key,val)
    c.update(consent_terms=str(tmp_path/'terms'),consent_request=str(tmp_path/'request'),researcher_consent=str(tmp_path/'CONSENT.json'),approval_template=str(tmp_path/'template'),approval=str(tmp_path/'pending'),host_qualification=str(tmp_path/'old-qualification'),output=str(tmp_path))
    acceptance=read(c['acceptance_receipt']);acceptance['implementation_sha256']=sha(c['implementation']);write(Path(c['acceptance_receipt']),acceptance)
    Path(c['approval_template']).write_text('{}');Path(c['consent_request']).write_text('DISPOSABLE PROSPECTIVE AMENDMENT')
    base=write(tmp_path/'base.json',c)
    bindings={k:{'path':v,'sha256':sha(v)} for k,v in c.items() if Path(v).is_file() and k!='consent_request'}
    write(Path(c['consent_terms']),dict(model=consent.MODEL,campaign=c,bindings=bindings,invariants={'decisions':'D1-D7','memory_management':'GC_ONLY','retries':False,'substitutions':False}))
    ev=tmp_path/'external-fixture-attestation';ev.write_text(consent.phrase(c['consent_request'])+'\nSynthetic Researcher')
    attest_fixture(c,ev)
    return c,base,ev

def test_record_stale_qualification(case,monkeypatch):
    c,base,ev=case
    monkeypatch.setattr(rb,'validate_qualification',lambda *a:(_ for _ in ()).throw(IntegrityError('Qualification from another boot')))
    consent.record(base,ev,'Synthetic Researcher');assert consent.validate_consent(c)['final_execution_authorized'] is False
    with pytest.raises(IntegrityError,match='another boot'):rb.live_checks(c)

def test_record_low_ram(case,monkeypatch):
    c,base,ev=case
    monkeypatch.setattr(rb,'validate_qualification',lambda *a:None)
    monkeypatch.setattr(rb,'host_snapshot',lambda *a:dict(available_memory_bytes=1,free_disk_bytes=999,free_inodes=999))
    consent.record(base,ev,'Synthetic Researcher');consent.validate_consent(c)
    with pytest.raises(SafetyError):rb.live_checks(c)

def test_no_consent_rejected(case):
    c,base,ev=case
    with pytest.raises(FileNotFoundError):consent.validate_consent(c)
    with pytest.raises(FileNotFoundError):rb.bind(base,'unused','unused-output')

@pytest.mark.parametrize('key',['implementation','execution_controls','failure_policy','analysis_contract','remaining_manifest','history_inventory','unit_manifest'])
def test_changed_bound_terms(case,key):
    c,base,ev=case;consent.record(base,ev,'Synthetic Researcher')
    Path(c[key]).write_text('{}')
    with pytest.raises(IntegrityError):consent.validate_consent(c)

def test_explicit_evidence_and_duplicate(case):
    c,base,ev=case
    with pytest.raises(IntegrityError):consent.record(base,ev,'Someone Else')
    consent.record(base,ev,'Synthetic Researcher')
    with pytest.raises(FileExistsError):consent.record(base,ev,'Synthetic Researcher')

@pytest.mark.parametrize('kind',['duplicate','historical','unauthorized'])
def test_scope_cannot_be_signed(case,kind):
    c,base,ev=case;m=read(c['remaining_manifest'])
    if kind=='duplicate':m['unit_ids'][1]=m['unit_ids'][0]
    else:m['unit_ids'][1]='HISTORICAL' if kind=='historical' else 'UNAUTHORIZED'
    write(Path(c['remaining_manifest']),m)
    terms=read(c['consent_terms']);terms['bindings']['remaining_manifest']['sha256']=sha(c['remaining_manifest']);write(Path(c['consent_terms']),terms)
    with pytest.raises(IntegrityError):consent.record(base,ev,'Synthetic Researcher')

def test_ready_requires_both_and_projection(case,monkeypatch):
    c,base,ev=case;consent.record(base,ev,'Synthetic Researcher')
    runtime=dict(c,consent_campaign=base,approval='new',host_qualification='newq')
    assert rb.validate_projection(runtime)==c
    monkeypatch.setattr(rb,'validate_qualification',lambda *a:None)
    monkeypatch.setattr(rb,'host_snapshot',lambda *a:dict(available_memory_bytes=999,free_disk_bytes=999,free_inodes=999))
    rb.live_checks(runtime)
    runtime['failure_policy']='substitute'
    with pytest.raises(IntegrityError):rb.validate_projection(runtime)

@pytest.mark.parametrize('kind',['boot','qualification','consent'])
def test_final_gate_rejects_changed_runtime_binding(case,monkeypatch,kind):
    c,base,ev=case;consent.record(base,ev,'Synthetic Researcher')
    q=Path(c['host_qualification']);q.write_text('{}')
    runtime=dict(c,consent_campaign=base)
    b=dict(model=consent.MODEL,consent_sha256=sha(c['researcher_consent']),qualification_sha256=sha(q),boot_id='')
    from tools.final_grid_v2.common import identity
    b['boot_id']=identity()['boot_id']
    b[{'boot':'boot_id','qualification':'qualification_sha256','consent':'consent_sha256'}[kind]]='wrong'
    write(Path(c['approval']),dict(runtime_binding=b))
    monkeypatch.setattr(auth,'inspect',lambda c:None)
    with pytest.raises(IntegrityError):auth.authorize_campaign(runtime)

def test_unit_gate_rejects_unlisted_before_worker(case,monkeypatch):
    c,base,ev=case;monkeypatch.setattr(auth,'authorize_campaign',lambda c:None)
    for uid in ['HISTORICAL','UNAUTHORIZED']:
        with pytest.raises(IntegrityError,match='outside finite'):auth.authorize_unit(c,uid,{})

@pytest.mark.parametrize('mode',['ready','stale','low_ram','absent_consent'])
def test_complete_execution_gate(case,monkeypatch,mode):
    c,base,ev=case
    if mode!='absent_consent':consent.record(base,ev,'Synthetic Researcher')
    q=Path(c['host_qualification']);q.write_text('{}')
    runtime=dict(c,consent_campaign=base)
    from tools.final_grid_v2.common import identity
    write(Path(c['approval']),dict(runtime_binding=dict(model=consent.MODEL,consent_sha256=sha(c['researcher_consent']) if mode!='absent_consent' else 'absent',qualification_sha256=sha(q),boot_id=identity()['boot_id'])))
    # Isolate expensive inherited science-file validation with an explicit inert stub.
    # Exercise real v2 consent, runtime identity, qualification and health gates.
    import tools.final_95.authorization as inherited
    monkeypatch.setattr(auth,'inspect',lambda c:None)
    monkeypatch.setattr(auth,'preflight_absence',lambda c:None)
    acceptance=read(c['acceptance_receipt']);acceptance['implementation_sha256']=sha(c['implementation']);write(Path(c['acceptance_receipt']),acceptance)
    terms=read(c['consent_terms']);terms['bindings']['acceptance_receipt']['sha256']=sha(c['acceptance_receipt']);write(Path(c['consent_terms']),terms)
    if mode!='absent_consent':
        r=read(c['researcher_consent']);r['terms_sha256']=sha(c['consent_terms']);write(Path(c['researcher_consent']),r)
        record=read(c['approval']);record['runtime_binding']['consent_sha256']=sha(c['researcher_consent']);write(Path(c['approval']),record)
    # Additional inherited bindings are inert fixture files, not scientific inputs.
    for key in auth.EXTRA:
        if key not in runtime:runtime[key]=write(Path(base).parent/key,{})
    # Extra bindings must not change the approved projection.
    updated={k:v for k,v in runtime.items() if k!='consent_campaign'}
    write(Path(base),updated);terms=read(c['consent_terms']);terms['campaign']=updated;write(Path(c['consent_terms']),terms)
    if mode!='absent_consent':
        r=read(c['researcher_consent']);r['terms_sha256']=sha(c['consent_terms']);write(Path(c['researcher_consent']),r)
        record=read(c['approval']);record['runtime_binding']['consent_sha256']=sha(c['researcher_consent']);write(Path(c['approval']),record)
    attest_fixture(updated,ev)
    if mode!='absent_consent':
        record=read(c['approval']);record['runtime_binding']['consent_sha256']=sha(c['researcher_consent']);write(Path(c['approval']),record)
    bindings={key:dict(path=runtime[key],sha256=sha(runtime[key]),approval_status='APPROVED') for key in auth.EXTRA}
    monkeypatch.setattr(inherited,'authorize',lambda c:dict(bindings=bindings,execution_amendments_authorized=True))
    from tools.final_grid_v2 import resources
    def qualification(c,controls):
        if mode=='stale':raise IntegrityError('Qualification from another boot')
    monkeypatch.setattr(resources,'validate_qualification',qualification)
    monkeypatch.setattr(rb,'validate_qualification',qualification)
    monkeypatch.setattr(rb,'host_snapshot',lambda *a:dict(available_memory_bytes=1 if mode=='low_ram' else 999,free_disk_bytes=999,free_inodes=999))
    if mode=='ready':assert auth.execution_gate(runtime)['execution_amendments_authorized']
    else:
        with pytest.raises((IntegrityError,SafetyError,FileNotFoundError)):auth.execution_gate(runtime)

def test_real_qualification_validation_and_boot_rebinding(case,monkeypatch,tmp_path):
    c,base,ev=case
    c['runtime_bindings_root']=str(tmp_path/'bindings')
    # Minimal official-shaped administrative template; no real scientific subjects.
    write(Path(c['approval_template']),dict(bindings={'campaign':{'path':base},'host_qualification':{'path':c['host_qualification']}},decisions=[{'id':'D1'}],batches=[]))
    controls=read(c['execution_controls']);controls['containment']='DELEGATED_CGROUP_V2';write(Path(c['execution_controls']),controls)
    write(Path(base),c)
    terms=read(c['consent_terms']);terms['campaign']=c
    for b in terms['bindings'].values():b['sha256']=sha(b['path'])
    write(Path(c['consent_terms']),terms)
    attest_fixture(c,ev)
    consent.record(base,ev,'Synthetic Researcher');original=sha(c['researcher_consent'])
    from tools.final_grid_v2 import resources
    current={'boot_id':'DISPOSABLE-BOOT-ONE'}
    monkeypatch.setattr(resources,'identity',lambda:dict(current))
    monkeypatch.setattr(rb,'identity',lambda:dict(current))
    monkeypatch.setattr(rb,'host_snapshot',lambda p:dict(available_memory_bytes=999,free_disk_bytes=999,free_inodes=999))
    monkeypatch.setattr(auth,'inspect',lambda c:None)
    monkeypatch.setattr(auth,'preflight_absence',lambda c:None)
    tests=[]
    for name in ['normal','timeout','local_oom','nested_setsid_cleanup','systemd_main_death_cleanup','service_policy','detached_service_completion']:
        path=tmp_path/(name+'.json');write(path,{'scope':'INERT_QUALIFICATION_RECEIPT_NOT_REAL_HOST_TEST'})
        tests.append(dict(test=name,passed=True,receipt_path=str(path),receipt_sha256=sha(path)))
    def make_q(boot,name):
        return write(tmp_path/name,dict(status='PASS',scope='DISPOSABLE_HOST_QUALIFICATION',boot_id=boot,implementation_sha256=sha(c['implementation']),controls_sha256=sha(c['execution_controls']),environment_sha256='fixture-env',tests=tests))
    # environment binding in the approved base fixture must be present before consent.
    # Add to base/terms and regenerate only disposable fixture consent from its evidence.
    c['environment_sha256']='fixture-env';write(Path(base),c)
    terms=read(c['consent_terms']);terms['campaign']=c;write(Path(c['consent_terms']),terms)
    r=read(c['researcher_consent']);r['terms_sha256']=sha(c['consent_terms']);write(Path(c['researcher_consent']),r)
    attest_fixture(c,ev)
    original=sha(c['researcher_consent'])
    q1=make_q(current['boot_id'],'q1');one=rb.bind(base,q1,Path(c['runtime_bindings_root'])/'one')
    assert read(read(one)['approval'])['runtime_binding']['consent_sha256']==original
    current['boot_id']='DISPOSABLE-BOOT-TWO'
    with pytest.raises(IntegrityError,match='another boot'):rb.live_checks(read(one))
    # Reboot leaves the scientific consent valid, but requires a fresh qualified binding.
    consent.validate_consent(c)
    q2=make_q(current['boot_id'],'q2');two=rb.bind(base,q2,Path(c['runtime_bindings_root'])/'two')
    assert sha(c['researcher_consent'])==original
    assert read(read(two)['approval'])['runtime_binding']['boot_id']==current['boot_id']
    with pytest.raises(IntegrityError,match='already exists'):rb.bind(base,q2,Path(c['runtime_bindings_root'])/'two')
    # A raw qualification receipt mutation invalidates the live gate.
    Path(tests[0]['receipt_path']).write_text('tamper')
    with pytest.raises(IntegrityError,match='raw receipt'):rb.live_checks(read(two))

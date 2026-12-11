"""Independent fixtures for prospective controller, schema and reporting safety."""
import copy
import json
import os
from pathlib import Path
import signal
import subprocess
import sys

import pytest

from tools.expanded_v9.common import read,create,digest,sha,run,OUT,COHORT,SPLIT,V7
from tools.expanded_v9.controller import enumerate_units,perform,authorize
from tools.expanded_v9.fixtures import build
from tools.expanded_v9.schema import validate


@pytest.fixture(scope='module')
def synthetic(tmp_path_factory):
    output=tmp_path_factory.mktemp('v9')/'synthetic';index=build(output)
    return read(index)


@pytest.fixture
def row(synthetic):
    return copy.deepcopy(next(read(x['path']) for x in synthetic['results'] if read(x['path'])['status']=='COMPLETED'))


def test_exact_proposed_units():
    units=enumerate_units(read(COHORT))
    assert len(units)==len({x['unit_id'] for x in units})==18000
    from collections import Counter
    assert set(Counter((u['family'],u['subject_id']) for u in units).values())=={90}
    assert {u['seed'] for u in units}=={101*i for i in range(1,31)}
    assert all(u['N']==30 and u['D']==22 and len(u['conditions'])==4 for u in units)


def test_duplicate_unit_identity_rejected():
    cohort=read(COHORT);cohort['subjects'].append(cohort['subjects'][0])
    with pytest.raises(ValueError):enumerate_units(cohort)


def test_valid_fixture_raw_reconstruction(row):assert validate(row) is row


@pytest.mark.parametrize('kind',['metric','query','noise','direction','missing_metric','bad_labels','leakage','duplicate','raw_hash','count'])
def test_schema_rejects_contradictory_evidence(row,tmp_path,kind):
    raw=read(row['raw_evidence']['path'])
    if kind=='metric':row['conditions']['SISON']['detection']['f1']=.12345
    elif kind=='query':row['conditions']['RND']['actual_trusted_queries']+=1
    elif kind=='noise':row['realized_fraction']=.991
    elif kind=='direction':row['direction_detection']['FAIL_TO_PASS']['tp']+=1
    elif kind=='missing_metric':del row['conditions']['NC']['recovery']
    elif kind=='bad_labels':raw['validation'][0]['label']=None
    elif kind=='leakage':raw['validation'][0]=raw['clean_training'][0]
    elif kind=='duplicate':raw['validation'].append(raw['validation'][0])
    elif kind=='raw_hash':row['raw_evidence']['sha256']='bad'
    elif kind=='count':row['mutable_count']=True
    with pytest.raises((ValueError,KeyError)):
        validate(row) if kind=='raw_hash' else validate(row,raw=raw)


def test_undefined_precision_but_defined_zero_f1(synthetic):
    row=next(read(x['path']) for x in synthetic['results'] if read(x['path'])['conditions'].get('SISON',{}).get('actual_trusted_queries')==0)
    m=row['conditions']['SISON']['detection']
    assert m['precision'] is None and m['recall']==0 and m['f1']==0
    assert row['conditions']['SISON']['selection_yield']['yield'] is None


def test_no_fail_truth_is_not_measured_zero(synthetic):
    rows=[read(x['path']) for x in synthetic['results']]
    r=next(x for x in rows if x['status']=='COMPLETED' and x['conditions']['NC']['recovery']['FAIL']['support']==0)
    assert r['conditions']['NC']['recovery']['FAIL']['f1'] is None


def settings(tmp_path,row,command=None):
    s=dict(scope='SYNTHETIC_TEST_DATA',unit_id=row['unit_id'],output=str(tmp_path/'unit'),seed=17,rate=.1,
        algorithm_sha256='SYNTHETIC',environment_sha256='SYNTHETIC')
    if command:s['_fixture_command']=command
    return s


def test_controller_atomic_success_duplicate_resume_and_corruption(row,tmp_path):
    source=tmp_path/'source.json';create(source,row)
    code='import shutil,sys;shutil.copyfile(sys.argv[1],sys.argv[2])'
    request=settings(tmp_path,row,[sys.executable,'-c',code,str(source),str(tmp_path/'unit/result.json')])
    report=perform(request,timeout=3,fixture=True)
    assert report['status']=='COMPLETED'
    with pytest.raises(FileExistsError):perform(request,timeout=3,fixture=True)
    assert perform(request,timeout=3,fixture=True,resume=True)==report
    assert perform(request,timeout=3,fixture=True,resume=True)==report
    (tmp_path/'unit/result.json').write_text('{}')
    with pytest.raises(ValueError):perform(request,timeout=3,fixture=True,resume=True)


@pytest.mark.parametrize('command,timeout,status',[
    ([sys.executable,'-c','import time;time.sleep(3)'],.02,'TIMEOUT'),
    ([sys.executable,'-c','raise SystemExit(4)'],3,'PROCESS_FAILED'),
    ([sys.executable,'-c','pass'],3,'INCOMPLETE')])
def test_controller_timeout_failed_process_missing_result(row,tmp_path,command,timeout,status):
    request=settings(tmp_path,row,command);r=perform(request,timeout=timeout,fixture=True)
    assert r['status']==status and not r['metrics_available']
    assert validate(read(tmp_path/'unit/failed_result.json'))['metrics'] is None
    assert perform(request,timeout=3,fixture=True,resume=True)==r


def test_missing_worker_is_explicit_failed_process(tmp_path):
    report=run(['/definitely/missing/worker'],tmp_path/'log',1)
    assert report['status']=='PROCESS_FAILED' and report['returncode'] is None


def test_incomplete_claim_is_not_automatically_retried(row,tmp_path):
    s=settings(tmp_path,row);p=Path(s['output']);p.mkdir();create(p/'claim.json',dict(settings_sha256=digest(s)))
    r=perform(s,timeout=3,fixture=True,resume=True)
    assert r['status']=='INCOMPLETE' and not (p/'completion.json').exists()


def test_interrupted_execution_explicit(row,tmp_path,monkeypatch):
    from tools.expanded_v9 import controller
    monkeypatch.setattr(controller,'run',lambda *a,**k:dict(status='INTERRUPTED',runtime_seconds=.1,returncode=-2))
    r=perform(settings(tmp_path,row),timeout=3,fixture=True)
    assert r['status']=='INTERRUPTED' and not r['metrics_available']


def test_exclusive_atomic_publication(tmp_path):
    p=tmp_path/'x.json';create(p,{'a':1})
    with pytest.raises(FileExistsError):create(p,{'a':2})
    assert read(p)=={'a':1}


def test_absent_approval_no_output(tmp_path):
    campaign=dict(approval=str(V7/'researcher_approval_record_DRAFT.json'),cohort=str(COHORT),split=str(SPLIT),
        protocol=str(V7/'revised_scientific_protocol_APPROVAL_DRAFT.md'))
    with pytest.raises(ValueError):authorize(campaign)
    with pytest.raises(ValueError):perform(dict(scope='APPROVED_FINAL',campaign=campaign,output=str(tmp_path/'forbidden')),timeout=1)
    assert not (tmp_path/'forbidden').exists()


def test_invalid_signature_rejected(tmp_path,monkeypatch):
    # This fixture bypasses only the external-human-record loader, never grants a real approval.
    import tools.expanded_v7.approval as approval
    monkeypatch.setattr(approval,'require_approval',lambda *a,**k:None)
    p=tmp_path/'invalid.json';create(p,dict(scope='EXPANDED_200_FIXED_EVIDENCE',final_execution_authorized=True,signature='invalid'))
    with pytest.raises(ValueError,match='attestation'):authorize(dict(approval=str(p),cohort='',split='',protocol=''))


@pytest.mark.parametrize('bad',['missing_source','bad_hash','missing_training','leaked_validation'])
def test_packaging_invalid_inputs(tmp_path,bad):
    from tools.expanded_v7.packaging import verify_split
    cohort=read(COHORT)['subjects'][0];s=read(SPLIT)['subjects'][0]
    if bad=='missing_source':cohort['buggy_program_path']=str(tmp_path/'missing.c')
    if bad=='bad_hash':cohort['buggy_sha256']='bad'
    if bad=='missing_training':s['training']=[]
    if bad=='leaked_validation':s['validation'].append(s['training'][0])
    with pytest.raises((ValueError,FileNotFoundError)):verify_split(cohort,s)


def test_corrupt_manifest_fails_without_output(tmp_path):
    bad=tmp_path/'bad.json';bad.write_text('{bad')
    with pytest.raises(json.JSONDecodeError):read(bad)


def test_process_group_cleanup(tmp_path):
    pidfile=tmp_path/'pid'
    code="import subprocess,time,sys; p=subprocess.Popen([sys.executable,'-c','import time;time.sleep(30)']);open(sys.argv[1],'w').write(str(p.pid));time.sleep(30)"
    r=run([sys.executable,'-c',code,str(pidfile)],tmp_path/'log',.3)
    assert r['status']=='TIMEOUT'
    if pidfile.exists():
        stat=Path('/proc')/pidfile.read_text()/'stat'
        assert not stat.exists() or stat.read_text().split()[2]=='Z'


def test_analysis_rejects_duplicate_missing_and_synthetic_as_real(synthetic,tmp_path):
    from tools.expanded_v9.analysis import ingest
    p=tmp_path/'index.json';create(p,synthetic)
    with pytest.raises(ValueError):ingest(p,False)
    bad=copy.deepcopy(synthetic);bad['results'].append(bad['results'][0]);q=tmp_path/'dupe.json';create(q,bad)
    with pytest.raises(ValueError):ingest(q,True)
    bad=copy.deepcopy(synthetic);bad['results'][0]['sha256']='bad';q=tmp_path/'corrupt.json';create(q,bad)
    with pytest.raises(ValueError):ingest(q,True)


def test_graph_exports_are_reproducible_and_marked(synthetic,tmp_path):
    p=tmp_path/'index.json';create(p,synthetic)
    python='/home/thilina-jayaranga/anaconda3/bin/python3'
    if not Path(python).exists():pytest.fail('Documented plotting runtime missing')
    from tools.expanded_v9.common import env
    outputs=[]
    for name in ['synthetic_a','synthetic_b']:
        out=tmp_path/name
        proc=subprocess.run([python,'-m','tools.expanded_v9.analysis','--index',str(p),'--output',str(out),'--synthetic'],
            env=env(),capture_output=True,text=True,timeout=50)
        assert proc.returncode==0,proc.stderr;outputs.append(out)
        assert len(list(out.glob('*.pdf')))==len(list(out.glob('*.svg')))==len(list(out.glob('*.png')))==6
        assert read(out/'analysis_manifest.json')['warning'].startswith('SYNTHETIC_TEST_DATA')
        assert all('SYNTHETIC_TEST_DATA' in f.read_text() for f in out.glob('*.svg'))
    for a in outputs[0].glob('*'):
        assert sha(a)==sha(outputs[1]/a.name),a.name


def test_noise_seed_tampering_rejected(row):
    row['noise_seed']+=1
    with pytest.raises(ValueError):validate(row)


@pytest.mark.parametrize('bad',[None,'missing','duplicate','false_match_flag'])
def test_independent_reference_gate_does_not_trust_status_flag(tmp_path,monkeypatch,bad):
    from string_isonoise.models import Label
    import string_isonoise.grammar2fix.evidence_loader as loader
    from types import SimpleNamespace
    monkeypatch.setattr(loader,'load_evidence',lambda _:SimpleNamespace(T={('a',):Label.FAIL,('b',):Label.PASS}))
    rows=[dict(input=['a'],recorded_label='Fail',observed_label='Fail',status='MATCH'),dict(input=['b'],recorded_label='Pass',observed_label='Pass',status='MATCH')]
    if bad=='missing':rows.pop()
    elif bad=='duplicate':rows[1]=rows[0]
    elif bad=='false_match_flag':rows[0]['observed_label']='Pass'
    p=tmp_path/'audit.jsonl';p.write_text(''.join(json.dumps(r)+'\n' for r in rows))
    package=dict(clean_reference_evidence=str(p),clean_reference_sha256=sha(p),evidence='FIXTURE')
    from tools.expanded_v9.controller import verify_clean_reference_evidence
    if bad:
        with pytest.raises(ValueError):verify_clean_reference_evidence(package)
    else:verify_clean_reference_evidence(package)


def test_cross_runtime_analysis_remains_blocked_without_bound_approval(tmp_path):
    from tools.expanded_v9.governance import check
    p=tmp_path/'campaign.json';create(p,dict(approval=str(V7/'researcher_approval_record_DRAFT.json'),environment='unapproved'))
    with pytest.raises(ValueError):check(p)


@pytest.mark.parametrize('damage',['missing_raw','contradictory_metric'])
def test_no_charts_published_without_valid_raw_evidence(synthetic,tmp_path,damage):
    from tools.expanded_v9.analysis import produce
    index=copy.deepcopy(synthetic);r=read(index['results'][0]['path'])
    if damage=='missing_raw':r['raw_evidence']['path']=str(tmp_path/'missing.json')
    else:r['conditions']['SISON']['detection']['f1']=.987654
    result=tmp_path/'changed.json';create(result,r);index['results'][0]=dict(path=str(result),sha256=sha(result))
    path=tmp_path/'index.json';create(path,index);output=tmp_path/'synthetic_should_not_exist'
    with pytest.raises((ValueError,FileNotFoundError)):produce(path,output,synthetic=True)
    assert not output.exists()


@pytest.mark.parametrize('damage',[None,'source','suite'])
def test_final_source_guard(damage):
    from tools.expanded_v9.controller import verify_source
    s=read(COHORT)['subjects'][0]
    if damage:s['buggy_sha256' if damage=='source' else 'original_suite_sha256']='wrong'
    if damage:
        with pytest.raises(ValueError):verify_source(s)
    else:verify_source(s)


@pytest.mark.parametrize('damage',[None,'output','missing','hash'])
def test_final_campaign_output_binding(tmp_path,damage):
    from tools.expanded_v9.controller import verify_bound_campaign
    campaign={'output':'SYNTHETIC_FIXTURE_ONLY'};p=tmp_path/'campaign.json';create(p,campaign)
    record=dict(scope='DISPOSABLE_GOVERNANCE_FIXTURE',bindings=dict(campaign=dict(path=str(p),sha256=sha(p),approval_status='APPROVED')))
    if damage=='output':campaign['output']='DIFFERENT_FIXTURE_DESTINATION'
    elif damage=='missing':record['bindings']={}
    elif damage=='hash':record['bindings']['campaign']['sha256']='wrong'
    if damage:
        with pytest.raises(ValueError):verify_bound_campaign(campaign,record)
    else:verify_bound_campaign(campaign,record)


def test_realized_dose_alias_weighting_is_prespecified():
    from tools.expanded_v9.analysis import summaries
    rows=[]
    for seed,values in [(17,[0.,1.,.5]),(29,[1.,1.,1.])]:
        for rate,dose,value in zip([.05,.1,.2],[.25,.25,.5],values):
            rows.append(dict(family='FIXTURE',configuration='same',subject_id='one',condition='SISON',metric='f1',
                seed=seed,requested_rate=rate,realized_fraction=dose,value=value))
    result=summaries(rows,True)
    assert len(result)==2 and all(r['defined_seed_count']==2 for r in result)
    assert {r['dose']:r['value'] for r in result}=={.25:.75,.5:.75}

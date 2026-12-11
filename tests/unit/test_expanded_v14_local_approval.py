"""Local review fixtures are SYNTHETIC, not researcher approval or generation.

No test changes the real PENDING review file, scientific evidence or sources.
"""
import copy
import datetime
import json
import sys
from pathlib import Path
import pytest
from tools.expanded_v13 import authorization as gate, dependencies
from tools.expanded_v13.common import CANONICAL, LOCAL_REVIEW, read, create, sha, digest, files


@pytest.fixture
def review():
    return read(LOCAL_REVIEW/'RESEARCHER_APPROVAL.json')


@pytest.fixture
def canonical():
    return read(CANONICAL)


@pytest.fixture
def synthetic_review(review):
    # In-memory unit fixture only, never a scientific approval record.
    for decision in review['decisions']:decision['status']='APPROVED'
    review['generation_approval']='APPROVED'
    review['researcher']=dict(name='SYNTHETIC UNIT FIXTURE — NOT RESEARCHER APPROVAL',
        reviewed_on='2026-11-05',confirmation=gate.CONFIRMATION)
    return review


@pytest.fixture
def runtime_snapshot(review,monkeypatch):
    b=review['configuration']['generation_bindings']
    implementation=read(b['generator_implementation']['path'])
    runtime=read(b['dependencies']['path'])
    monkeypatch.setattr(dependencies,'snapshot',lambda:copy.deepcopy(runtime))
    return implementation,runtime


def test_all_seven_decisions_pending_and_file_not_modified(review,canonical):
    p=LOCAL_REVIEW/'RESEARCHER_APPROVAL.json';before=sha(p)
    assert all(d['status']==gate.PENDING for d in review['decisions'])
    assert review['generation_approval']==gate.PENDING
    with pytest.raises(ValueError,match='D1.*pending'):gate.validate_review(review,canonical)
    assert sha(p)==before


def test_complete_synthetic_local_review_validates_read_only(synthetic_review,canonical,runtime_snapshot,tmp_path,monkeypatch):
    monkeypatch.setattr(gate,'verify_baseline',lambda:(canonical,[]))
    p=tmp_path/'SYNTHETIC_TEST_ONLY.json';create(p,synthetic_review);before=files(tmp_path)
    a,plan=gate.require_generation(p)
    assert a==synthetic_review and plan['subject_count']==196
    assert plan['seed']==17 and plan['final_execution_authorized'] is False
    assert files(tmp_path)==before  # No approvals, outputs or keys are created by the gate.
    assert 'tools.expanded_v13.attestation' not in sys.modules


@pytest.mark.parametrize('index',range(7))
def test_any_pending_scientific_decision_blocks(synthetic_review,canonical,index):
    synthetic_review['decisions'][index]['status']=gate.PENDING
    with pytest.raises(ValueError,match='pending'):gate.validate_review(synthetic_review,canonical)


@pytest.mark.parametrize('kind',['generation','name','date','confirmation','wrong_date','duplicate','choice','unknown_field','population','final','version','binding','configuration_hash'])
def test_incomplete_or_changed_review_rejected(synthetic_review,canonical,kind):
    a=synthetic_review;c=a['configuration']
    if kind=='generation':a['generation_approval']=gate.PENDING
    if kind=='name':a['researcher']['name']=' '
    if kind=='date':a['researcher']['reviewed_on']=None
    if kind=='wrong_date':a['researcher']['reviewed_on']='2026-02-30'
    if kind=='confirmation':a['researcher']['confirmation']='PENDING'
    if kind=='duplicate':a['decisions'][1]=copy.deepcopy(a['decisions'][0])
    if kind=='choice':a['decisions'][0]['choice']='A different cohort'
    if kind=='unknown_field':a['researcher_signature']='obsolete'
    if kind=='population':c['subject_count']=200
    if kind=='final':c['final_execution_authorized']=True
    if kind=='version':c['generator_version']='13.1.0'
    if kind=='binding':c['scientific_bindings']['split']['sha256']='0'*64
    if kind!='configuration_hash':a['configuration_sha256']=digest(c)
    else:a['configuration_sha256']='0'*64
    with pytest.raises(ValueError):gate.validate_review(a,canonical)


@pytest.mark.parametrize('name',['generator_implementation','dependencies','generation_resources','generation_plan'])
def test_binding_hash_drift_fails_closed(review,name,runtime_snapshot):
    c=review['configuration'];c['generation_bindings'][name]['sha256']='0'*64
    with pytest.raises(ValueError,match='Changed or missing'):gate.verify_generation_bindings(c)


def test_generator_content_change_rejected(review,runtime_snapshot,monkeypatch):
    implementation,_=runtime_snapshot
    wrong=copy.deepcopy(implementation);wrong[0]['sha256']='0'*64
    monkeypatch.setattr(dependencies,'implementation_snapshot',lambda:wrong)
    with pytest.raises(ValueError,match='implementation'):gate.verify_generation_bindings(review['configuration'])


def test_dependency_change_rejected(review,runtime_snapshot,monkeypatch):
    monkeypatch.setattr(dependencies,'snapshot',lambda:{'SYNTHETIC_CHANGED_RUNTIME':True})
    with pytest.raises(ValueError,match='runtime/dependencies'):gate.verify_generation_bindings(review['configuration'])


@pytest.mark.parametrize('kind',['split','seed','scope','output','retry','final','resources'])
def test_rehashed_wrong_plan_or_resource_policy_rejected(review,runtime_snapshot,tmp_path,kind):
    c=review['configuration'];name='generation_resources' if kind=='resources' else 'generation_plan'
    b=c['generation_bindings'][name];value=read(b['path'])
    if kind=='split':value['split_sha256']='0'*64
    if kind=='seed':value['seed']=999
    if kind=='scope':value['scope']='FINAL_SCIENCE'
    if kind=='output':value['output']=str(tmp_path/'unsafe')
    if kind=='retry':value['resume']='Always retry'
    if kind=='final':value['final_execution_authorized']=True
    if kind=='resources':value['learning_seconds']=601
    p=tmp_path/'SYNTHETIC_CHANGED_POLICY.json';create(p,value)
    b.update(path=str(p),sha256=sha(p))
    with pytest.raises(ValueError):gate.verify_generation_bindings(c)


def test_pending_real_generation_blocks_before_any_output(tmp_path):
    from tools.expanded_v13.generate import generate
    p=LOCAL_REVIEW/'RESEARCHER_APPROVAL.json';before=sha(p)
    output=Path(read(read(p)['configuration']['generation_bindings']['generation_plan']['path'])['output'])
    assert not output.exists()
    with pytest.raises(ValueError,match='D1.*pending'):generate(p)
    assert sha(p)==before and not output.exists()


def test_duplicate_json_fields_rejected_before_approval(tmp_path,monkeypatch,canonical):
    monkeypatch.setattr(gate,'verify_baseline',lambda:(canonical,[]))
    p=tmp_path/'bad.json';p.write_text('{"schema_version":14,"schema_version":14}')
    with pytest.raises(ValueError):gate.require_generation(p)


def test_old_signature_authorization_is_not_silently_accepted(tmp_path,monkeypatch,canonical):
    monkeypatch.setattr(gate,'verify_baseline',lambda:(canonical,[]))
    p=tmp_path/'legacy.json';create(p,dict(status='APPROVED_FOR_CANDIDATE_GENERATION_ONLY',generator_version='13.1.0'))
    with pytest.raises(ValueError,match='Malformed'):gate.require_generation(p)


def test_active_generator_has_no_signing_imports_or_runtime_binding(review):
    root=Path(gate.__file__).parent
    assert not (root/'attestation.py').exists()
    for p in root.glob('*.py'):
        assert '.attestation import' not in p.read_text()
        assert 'openssl' not in p.read_text().lower()
    runtime=read(review['configuration']['generation_bindings']['dependencies']['path'])
    assert 'authorization_verifier' not in runtime

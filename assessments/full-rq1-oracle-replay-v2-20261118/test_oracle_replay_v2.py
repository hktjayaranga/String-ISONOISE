"""Nine fixed synthetic/saved-model regression groups. PREPARED, NOT EXECUTED.
No subject programs, validation label collection, native learning or retries.
"""
import ast,copy,json,random
from pathlib import Path
from unittest.mock import patch
import numpy as np
import pytest
from tools.full_rq1_campaign_v3.common import ROOT,load,new_json,sha
from tools.full_rq1_oracle_replay_v2.contract import order_binding,restore_order,capture_rng,isolated_rng,replay_predictions
from tools.full_rq1_oracle_replay_v2.model import finish_export,evaluate,verify_model_evidence,verify_training
from tools.full_rq1_oracle_replay_v2 import admission

B=ROOT/'assessments/full-rq1-oracle-replay-v2-20261118'


@pytest.fixture(autouse=True)
def no_source_or_learning(request,monkeypatch):
    # Imports define production entry points; calling them is forbidden in this phase.
    import subprocess,os
    from tools.full_rq1_oracle_replay_v2 import worker,executor
    from tools.full_rq1_campaign_v3 import worker as old_worker
    from tools.full_rq1_campaign_v3 import adapters
    m=load(B/'REGRESSION_MANIFEST_PENDING.json');root=Path(m['output_root'])
    assert root.exists() and load(root/'request.json')['manifest_sha256']==sha(B/'REGRESSION_MANIFEST_PENDING.json')
    calls=[]
    def forbidden(*a,**k):
        calls.append('FORBIDDEN_SOURCE_PROCESS_OR_LEARNING');raise AssertionError('Regression scope forbids execution')
    for obj,key in ((subprocess,'Popen'),(subprocess,'run'),(os,'system'),(worker,'run'),(old_worker,'run'),
                    (executor.RealExecutor,'__call__'),(adapters.SourcePair,'__call__'),(adapters,'compile_sources')):
        monkeypatch.setattr(obj,key,forbidden)
    yield
    new_json(root/('scope-'+request.node.name+'.json'),{'test_id':request.node.name,
        'source_and_learning_entrypoints_blocked':True,'blocked_requests':calls,'source_executions':0,'learning_runs':0})


def scratch(name):
    root=Path(load(B/'REGRESSION_MANIFEST_PENDING.json')['output_root'])
    path=root/'scratch'/name;path.mkdir(parents=True,exist_ok=False);return path


def graph():
    return {'parsers':[{'states':{'S':{'transitions':{'x':'q1','M':'q5'}},'q5':{'transitions':None},'q1':{'transitions':{'any_o':'self'}}}}]}


def test_transition_order_survives_sorted_json():
    g=graph();binding=order_binding(g);loaded=json.loads(json.dumps(g,sort_keys=True))
    assert list(loaded['parsers'][0]['states']['S']['transitions'])==['M','x']
    restored=restore_order(loaded,binding)
    assert list(restored['parsers'][0]['states'])==['S','q5','q1']
    assert list(restored['parsers'][0]['states']['S']['transitions'])==['x','M']


def test_graph_tampering_rejected():
    g=graph();binding=order_binding(g);g['parsers'][0]['states']['S']['transitions']['x']='q5'
    with pytest.raises(RuntimeError):restore_order(g,binding)
    m=load(B/'CONTINUATION_80_CONFIGURATION_DRAFT.json')
    assert admission.verify_replay_manifest(m)
    with pytest.raises(RuntimeError):admission.verify_execution_authority(m,m['plan']['learning'][0])
    # Actual production routes must point to the additive pipeline, not old replay.
    source=(ROOT/'tools/full_rq1_oracle_replay_v2/executor.py').read_text()
    for name in ('worker','evaluation','verify_run'):assert 'tools.full_rq1_oracle_replay_v2.'+name in source
    m['plan']['learning'][0]['noise_seed']=-1
    with pytest.raises(RuntimeError):admission.verify_replay_manifest(m)


def test_duplicate_transition_order_rejected():
    g=graph();b=order_binding(g);b['branches'][0]['transitions']['S']=['M','M']
    with pytest.raises(RuntimeError):restore_order(g,b)


def test_missing_state_order_rejected():
    g=graph();b=order_binding(g);b['branches'][0]['states'].pop()
    with pytest.raises(RuntimeError):restore_order(g,b)
    from tools.full_rq1_ivp_case_study_v1.profile import MANIFEST
    original=load(MANIFEST);job=original['plan']['learning'][0]
    settings={'authorization_context':{'contract':{'oracle_replay':admission.replay_contract()}},
              'seed':job['seed'],'rate':job['rate'],'run_id':job['job_id'],'noise_seed':job['noise_seed'],
              'source':{'canonical_identity':job['subject']}}
    with pytest.raises(RuntimeError):admission.verify_replay_worker(settings)  # Consumed seed 101 forbidden.


def test_same_rng_snapshot_exact_sequence():
    before=capture_rng();predict=lambda _:str(np.random.choice(['PASS','FAIL']))
    with patch('numpy.random.seed',side_effect=AssertionError('No new seed')),patch('random.seed',side_effect=AssertionError('No new seed')):
        assert replay_predictions(predict,list(range(32)),before)==replay_predictions(predict,list(range(32)),before)
    # Worker learning body remains exactly the pinned implementation before export.
    old=(ROOT/'tools/full_rq1_campaign_v3/worker.py').read_text();new=(ROOT/'tools/full_rq1_oracle_replay_v2/worker.py').read_text()
    start="    subject = settings['source']";end="        new_json(out/'complete_oracle.json'"
    assert old[old.index(start):old.index(end)]==new[new.index(start):new.index('        from .model import finish_export')]
    assert 'verify_replay_worker(settings)' in new and 'finish_export(namespace,cases,recorder.codec,out)' in new


def test_replay_preserves_callers_numpy_and_python_rng():
    before=capture_rng();replay_predictions(lambda _:float(np.random.random())+random.random(),range(5),before)
    assert capture_rng()==before


def test_failed_prediction_preserves_rng():
    before=capture_rng()
    def fail(_):np.random.random();random.random();raise ValueError('synthetic')
    with pytest.raises(ValueError):replay_predictions(fail,[0],before)
    assert capture_rng()==before
    broken=copy.deepcopy(before);broken['numpy']['position']=10000
    with pytest.raises(RuntimeError):
        with isolated_rng(broken):pass
    assert capture_rng()==before


def saved_model(jid):
    manifest=load(B/'REGRESSION_MANIFEST_PENDING.json')
    p=ROOT/'data/full-rq1-campaign-ivp256-case-study-v1-001/runs'/jid/'worker_output/complete_oracle.json'
    assert sha(p)==manifest['fixtures'][str(p)]
    return load(p)


def roundtrip(jid,name):
    from string_isonoise.grammar2fix.complete_oracle import CompleteOracle
    from string_isonoise.grammar2fix.serialization import Serialization
    from tools.full_rq1_ivp_case_study_v1.profile import MANIFEST
    old=load(MANIFEST);subject=old['subjects'][0];training=load(subject['training']['path'])
    validation=load(subject['validation']['path']);g=saved_model(jid)
    native=CompleteOracle(g,Serialization(1,subject['allowed_characters']));work=scratch(name)
    output=work/'worker_output';output.mkdir()
    namespace={'parser_list':native.parsers,'multiple_inputs':False,
               'evaluate_tcase':lambda parsers,text:not any(p.isAccepting(text) for p in parsers)}
    outer=capture_rng()
    with isolated_rng(outer):
        # Captures actual native predictions; uses no seed and does not run learning.
        finish_export(namespace,training['cases'],native.codec,output)
    proof=load(output/'oracle_replay_training.json')
    with patch('numpy.random.seed',side_effect=AssertionError('No new seed')),patch('random.seed',side_effect=AssertionError('No new seed')):
        verify_training(output,training,subject['allowed_characters'])
        evaluate(subject['validation']['path'],work/'held_out_evaluation',output,subject['allowed_characters'],1)
        metrics=verify_model_evidence(work,validation,training,subject['allowed_characters'])
    assert capture_rng()==outer and metrics['n']==256
    assert len(load(work/'held_out_evaluation/predictions.json'))==256
    return work,training,validation,subject


def test_noisy10_saved_model_exposes_random_evaluation_and_replays():
    from string_isonoise.grammar2fix.complete_oracle import CompleteOracle
    from string_isonoise.grammar2fix.serialization import Serialization
    from tools.full_rq1_ivp_case_study_v1.profile import MANIFEST
    subject=load(MANIFEST)['subjects'][0];data=load(subject['validation']['path'])
    value=tuple(data['validation'][2]['input']);oracle=CompleteOracle(saved_model('rq1-3f4181cbcc0b558b32810ea5'),Serialization(1))
    with patch('numpy.random.choice',side_effect=lambda keys:keys[0]):a=oracle(value)
    with patch('numpy.random.choice',side_effect=lambda keys:keys[-1]):b=oracle(value)
    assert a is not b
    work,training,validation,subject=roundtrip('rq1-3f4181cbcc0b558b32810ea5','noisy10')
    path=work/'held_out_evaluation/predictions.json';rows=load(path)
    rows[0]['predicted_label']='FAIL' if rows[0]['predicted_label']=='PASS' else 'PASS'
    path.write_text(json.dumps(rows))  # Only this new synthetic scratch evidence.
    with pytest.raises(RuntimeError):verify_model_evidence(work,validation,training,subject['allowed_characters'])
    assert path.exists()  # Raw failed evidence is retained, never replaced/deleted.


def test_noisy20_saved_model_exposes_training_prediction_mismatch_and_replays():
    from string_isonoise.grammar2fix.complete_oracle import CompleteOracle
    from string_isonoise.grammar2fix.serialization import Serialization
    oracle=CompleteOracle(saved_model('rq1-069ee370ce099a2755fd6e29'),Serialization(1));value=(')()(',)
    with patch('numpy.random.choice',side_effect=lambda keys:keys[0]):a=oracle(value)
    with patch('numpy.random.choice',side_effect=lambda keys:keys[-1]):b=oracle(value)
    assert a is not b
    work,training,validation,subject=roundtrip('rq1-069ee370ce099a2755fd6e29','noisy20')
    proof=work/'worker_output/oracle_replay_training.json';saved=load(proof)
    # An altered post-state is not excused even when predictions happen to agree.
    saved['rng_after']['numpy']['keys'][0] ^= 1;proof.write_text(json.dumps(saved))
    with pytest.raises(RuntimeError):verify_model_evidence(work,validation,training,subject['allowed_characters'])

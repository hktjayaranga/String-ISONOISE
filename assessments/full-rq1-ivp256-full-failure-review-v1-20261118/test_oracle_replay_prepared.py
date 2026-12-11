"""Nine regression cases PREPARED ONLY; no permission to execute yet."""
import copy
import json
import random
import numpy as np
import pytest
from tools.full_rq1_oracle_replay_v1.contract import order_binding,restore_order,capture_rng,isolated_rng,replay_predictions


def graph():
    return {'parsers':[{'states':{'S':{'transitions':{'x':'q1','M':'q5'}},'q5':{'transitions':None},'q1':{'transitions':{'any_o':'self'}}}}]}


def test_transition_order_survives_sorted_json():
    g=graph();binding=order_binding(g);loaded=json.loads(json.dumps(g,sort_keys=True))
    assert list(loaded['parsers'][0]['states']['S']['transitions'])==['M','x']
    assert list(restore_order(loaded,binding)['parsers'][0]['states']['S']['transitions'])==['x','M']


def test_graph_tampering_rejected():
    g=graph();binding=order_binding(g);g['parsers'][0]['states']['S']['transitions']['x']='q5'
    with pytest.raises(RuntimeError):restore_order(g,binding)


def test_duplicate_transition_order_rejected():
    g=graph();b=order_binding(g);b['branches'][0]['transitions']['S']=['M','M']
    with pytest.raises(RuntimeError):restore_order(g,b)


def test_missing_state_order_rejected():
    g=graph();b=order_binding(g);b['branches'][0]['states'].pop()
    with pytest.raises(RuntimeError):restore_order(g,b)


def test_same_rng_snapshot_exact_sequence():
    state=capture_rng();predict=lambda _:str(np.random.choice(['PASS','FAIL']))
    a=replay_predictions(predict,list(range(32)),state);b=replay_predictions(predict,list(range(32)),state)
    assert a==b


def test_replay_preserves_callers_numpy_and_python_rng():
    before=capture_rng()
    replay_predictions(lambda _:float(np.random.random())+random.random(),range(5),before)
    assert capture_rng()==before


def test_failed_prediction_preserves_rng():
    before=capture_rng()
    def fail(_):
        np.random.random();random.random();raise ValueError('synthetic')
    with pytest.raises(ValueError):replay_predictions(fail,[0],before)
    assert capture_rng()==before



def saved_model(jid):
    from pathlib import Path
    import hashlib
    root=Path(__file__).resolve().parents[2]
    path=root/'data/full-rq1-campaign-ivp256-case-study-v1-001/runs'/jid/'worker_output/complete_oracle.json'
    expected={'rq1-3f4181cbcc0b558b32810ea5':'95ed4db350e24e9d4d692d0a00bd0db8a7146ffb2be7843e80699f1dfc8cc5ba',
              'rq1-069ee370ce099a2755fd6e29':'784ce544ea4493e2282cd6febf5e5d93bda44d67c9a31321a0f2c0fd875b2071'}
    assert hashlib.sha256(path.read_bytes()).hexdigest()==expected[jid]
    return json.loads(path.read_text()),root


def test_noisy10_saved_model_exposes_random_evaluation_and_replays():
    # No subjects or learning are invoked: evaluate the immutable saved model only.
    from unittest.mock import patch
    from string_isonoise.grammar2fix.complete_oracle import CompleteOracle
    from string_isonoise.grammar2fix.serialization import Serialization
    g,root=saved_model('rq1-3f4181cbcc0b558b32810ea5')
    data=json.loads((root/'assessments/full-rq1-ivp-256-admission-pilot-v1-20261118/FROZEN_DATASET.json').read_text())
    value=tuple(data['validation'][2]['input']);oracle=CompleteOracle(g,Serialization(1))
    with patch('numpy.random.choice',side_effect=lambda keys:keys[0]):a=oracle(value)
    with patch('numpy.random.choice',side_effect=lambda keys:keys[-1]):b=oracle(value)
    assert a is not b
    state=capture_rng();inputs=[tuple(r['input']) for r in data['validation']]
    assert replay_predictions(lambda x:oracle(x).value,inputs,state)==replay_predictions(lambda x:oracle(x).value,inputs,state)


def test_noisy20_saved_model_exposes_training_prediction_mismatch_and_replays():
    from unittest.mock import patch
    from string_isonoise.grammar2fix.complete_oracle import CompleteOracle
    from string_isonoise.grammar2fix.serialization import Serialization
    g,_=saved_model('rq1-069ee370ce099a2755fd6e29');oracle=CompleteOracle(g,Serialization(1))
    value=(')()(',)
    with patch('numpy.random.choice',side_effect=lambda keys:keys[0]):a=oracle(value)
    with patch('numpy.random.choice',side_effect=lambda keys:keys[-1]):b=oracle(value)
    assert a is not b
    state=capture_rng()
    assert replay_predictions(lambda x:oracle(x).value,[value],state)==replay_predictions(lambda x:oracle(x).value,[value],state)

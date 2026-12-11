"""Additive ordered-artifact/RNG replay support; not integrated or executed.

These helpers preserve native parser choices. They never replace a random
transition, weaken comparisons, import a subject or launch a learning process.
Worker/evaluator/verifier integration and RNG-policy approval remain required.
"""
import copy
import random
from contextlib import contextmanager
import numpy as np
from tools.full_rq1_campaign_v3.common import digest,require


def order_binding(graph):
    return {'graph_sha256':digest(graph),'branches':[
        {'states':list(b['states']), 'transitions':{
            name:None if state['transitions'] is None else list(state['transitions'])
            for name,state in b['states'].items()}} for b in graph['parsers']]}


def restore_order(graph,binding):
    require(binding['graph_sha256']==digest(graph),'Graph/order fingerprint mismatch')
    require(len(binding['branches'])==len(graph['parsers']),'Parser order count changed')
    graph=copy.deepcopy(graph)
    for branch,order in zip(graph['parsers'],binding['branches'],strict=True):
        names=order['states'];states=branch['states']
        require(len(names)==len(set(names)) and set(names)==set(states),'State order identities changed')
        require(set(order['transitions'])==set(states),'Missing transition order evidence')
        branch['states']={name:states[name] for name in names}
        for name,state in branch['states'].items():
            keys=order['transitions'][name];trans=state['transitions']
            if trans is None:require(keys is None,'Null transition order changed');continue
            require(type(keys) is list and len(keys)==len(set(keys)) and set(keys)==set(trans),
                    'Transition order identities changed')
            state['transitions']={key:trans[key] for key in keys}
    return graph


def _lists(value):
    return [_lists(x) for x in value] if isinstance(value,tuple) else value


def _tuples(value):
    return tuple(_tuples(x) for x in value) if isinstance(value,list) else value


def capture_rng():
    algorithm,keys,position,gaussian,cached=np.random.get_state()
    return {'numpy':{'algorithm':algorithm,'keys':[int(v) for v in keys],
                     'position':int(position),'has_gaussian':int(gaussian),'cached_gaussian':float(cached)},
            'python':_lists(random.getstate())}


def _restore(snapshot):
    n=snapshot['numpy']
    require(n['algorithm']=='MT19937' and len(n['keys'])==624 and
            all(type(k) is int and 0<=k<2**32 for k in n['keys']) and
            type(n['position']) is int and 0<=n['position']<=624 and n['has_gaussian'] in (0,1),
            'Unsupported or malformed NumPy RNG snapshot')
    np.random.set_state((n['algorithm'],np.array(n['keys'],dtype=np.uint32),n['position'],n['has_gaussian'],n['cached_gaussian']))
    random.setstate(_tuples(snapshot['python']))


@contextmanager
def isolated_rng(snapshot):
    previous=capture_rng()
    try:
        _restore(snapshot)
        yield
    finally:_restore(previous)


def replay_predictions(predict,inputs,snapshot):
    with isolated_rng(snapshot):
        result=[predict(value) for value in inputs]
        after=capture_rng()
    return {'predictions':result,'rng_before':copy.deepcopy(snapshot),'rng_after':after}

from random import Random
import pytest
from string_isonoise.core.algorithm import string_isonoise, validate_parameters
from string_isonoise.models import Label, LabelledTest, Status
from string_isonoise.exceptions import ConfigurationError


def test_uncapped_multiple_queries_and_natural_stop(context, evidence):
    calls=[]
    def hr(x):
        assert x not in calls
        calls.append(x)
        return Label.FAIL
    result=string_isonoise(evidence,LabelledTest(context.f,Label.FAIL),0,1,hr,context,Random(0),
        learner=lambda *a: lambda x: Label.FAIL, disagreement=lambda *a,**k:1)
    assert result.QR==len(calls)==2
    assert len(result.V)==2
    assert result.status is Status.COMPLETED
    assert not any(d.get('corrected') for d in result.trace[-1].decisions)
    assert result.trace[-1].decisions[0]['cache_hit']
    assert result.trace[-1].decisions[1]['cache_hit'] is False

@pytest.mark.parametrize('args',[(0,0),(1,1),(None,0),(True,0)])
def test_invalid_parameters(args):
    with pytest.raises(ConfigurationError):validate_parameters(*args)


def test_more_than_previous_largest_cap_and_exact_random_match(context):
    from string_isonoise.experiment.random_relabelling import random_relabelling
    T={context.f:Label.FAIL,("a",):Label.FAIL,**{(f"x{i}",):Label.PASS for i in range(12)}}
    calls=[]
    def trusted(x):
        assert x not in calls
        calls.append(x)
        return Label.FAIL
    result=string_isonoise(dict(T),LabelledTest(context.f,Label.FAIL),0,1,trusted,context,Random(0),
        learner=lambda *a:lambda x:Label.FAIL,disagreement=lambda *a,**k:1)
    assert result.QR==len(result.C)==len(calls)==12
    assert len(result.trace)==13 and all(d['cache_hit'] for d in result.trace[-1].decisions)
    assert not any(d['corrected'] for d in result.trace[-1].decisions)
    rnd=random_relabelling(T,context,lambda x:Label.FAIL,result.QR,Random(101))
    replay=random_relabelling(T,context,lambda x:Label.FAIL,result.QR,Random(101))
    assert rnd.QR==12 and len(set(rnd.selected))==12 and rnd.selected==replay.selected
    assert context.f not in rnd.selected and ("a",) not in rnd.selected
    zero=random_relabelling(T,context,lambda x:pytest.fail('zero must not query'),0,Random(101))
    assert zero.QR==0 and zero.selected==[] and zero.T==T

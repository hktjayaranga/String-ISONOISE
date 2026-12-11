import pytest
from string_isonoise.core.trusted_set import trusted_inputs, general_inputs
from string_isonoise.exceptions import InvalidEvidence
from string_isonoise.models import Label, LabelledTest


@pytest.mark.parametrize("explicit_tf", [False, True])
@pytest.mark.parametrize("fmin_label", [Label.FAIL, Label.PASS])
def test_structural_protection(context, evidence, explicit_tf, fmin_label):
    tf = LabelledTest(context.f, Label.FAIL)
    evidence[("a",)] = fmin_label
    kwargs = {"tf": tf} if explicit_tf else {}
    assert trusted_inputs(evidence, context, **kwargs) == {tf.input, ("a",)}
    assert general_inputs(evidence, context, **kwargs) == [("b",), ("c",)]


@pytest.mark.parametrize("explicit_tf", [False, True])
def test_seed_required(context, evidence, explicit_tf):
    evidence[context.f] = Label.PASS
    kwargs = {"tf": LabelledTest(context.f, Label.FAIL)} if explicit_tf else {}
    with pytest.raises(InvalidEvidence):
        trusted_inputs(evidence, context, **kwargs)

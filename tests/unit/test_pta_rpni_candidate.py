import pytest
from string_isonoise.models import Label
from string_isonoise.exceptions import InvalidEvidence
from string_isonoise.evaluation.pta_rpni_candidate import build_pta_rpni_candidate


def test_semantics(context, evidence):
    oracle = build_pta_rpni_candidate(evidence, context)
    assert oracle(("aa",)) is Label.FAIL
    assert oracle(("b",)) is Label.PASS
    assert oracle(("UNSEEN",)) is Label.PASS


def test_all_pass(context):
    oracle = build_pta_rpni_candidate({("x",): Label.PASS}, context)
    assert oracle(("x",)) is oracle(("unknown",)) is Label.PASS


def test_empty_failure(context):
    with pytest.raises(InvalidEvidence):
        build_pta_rpni_candidate({("",): Label.FAIL}, context)


def test_raw_boolean_rejected(context):
    with pytest.raises(InvalidEvidence):
        build_pta_rpni_candidate({("a",): False}, context)

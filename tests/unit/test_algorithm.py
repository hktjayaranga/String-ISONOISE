from random import Random
import pytest
from string_isonoise.core.algorithm import string_isonoise
from string_isonoise.core.context import Grammar2FixContext
from string_isonoise.exceptions import InvalidEvidence, MutationSpaceExhausted
from string_isonoise.models import Label, LabelledTest, Status


def test_strict_threshold_trusted_skipped(context, evidence):
    seen = []

    def score(t, *args, **kwargs):
        seen.append(t.input)
        return 1

    result = string_isonoise(
        evidence,
        LabelledTest(context.f, Label.FAIL),
        1,
        2,
        lambda x: (_ for _ in ()).throw(AssertionError()),
        context,
        Random(0),
        disagreement=score,
    )
    assert seen == [("b",), ("c",)]
    assert result.QR == 0 and result.status is Status.COMPLETED
    assert result.T[context.f] is Label.FAIL
    assert result.T[("a",)] is Label.FAIL


@pytest.mark.parametrize(
    "tf, stored_label, message",
    [
        (LabelledTest(("aa",), Label.PASS), Label.FAIL, "tf must be labelled Fail"),
        (LabelledTest(("a",), Label.FAIL), Label.FAIL, "tf input must equal context.f"),
        (LabelledTest(("aa",), Label.FAIL), None, "f must exist and be labelled Fail"),
        (LabelledTest(("aa",), Label.FAIL), Label.PASS, "f must exist and be labelled Fail"),
    ],
    ids=["wrong-trusted-label", "trusted-input-mismatch", "missing-trusted-test", "conflicting-stored-label"],
)
def test_invalid_trusted_test(context, evidence, tf, stored_label, message):
    if stored_label is None:
        del evidence[context.f]
    else:
        evidence[context.f] = stored_label
    before = dict(evidence)

    def unexpected(*args, **kwargs):
        raise AssertionError("Invalid tf must be rejected before learning, scoring or querying HR")

    with pytest.raises(InvalidEvidence, match=message):
        string_isonoise(
            evidence,
            tf,
            0,
            1,
            unexpected,
            context,
            Random(0),
            learner=unexpected,
            disagreement=unexpected,
        )
    assert evidence == before


def test_descending_restart_cache_and_rebuild(context, evidence):
    builds, queries = [], []

    def learner(T, ctx):
        builds.append(dict(T))
        return lambda x: Label.FAIL

    def score(t, *args, **kwargs):
        return 3 if t.input == ("b",) else 2

    def HR(x):
        queries.append(x)
        return Label.PASS if x == ("c",) else Label.FAIL

    result = string_isonoise(
        evidence,
        LabelledTest(context.f, Label.FAIL),
        0,
        3,
        HR,
        context,
        Random(0),
        learner=learner,
        disagreement=score,
    )
    assert queries == [("b",), ("c",)]
    assert result.QR == len(result.V) == 2
    assert [c.input for c in result.C] == [("b",), ("c",)]
    assert evidence[("b",)] is Label.FAIL and evidence[("c",)] is Label.PASS
    assert len(result.trace) == 3
    assert all(i.ranked == [("b",), ("c",)] for i in result.trace)
    assert result.trace[1].decisions[0]["cache_hit"]
    assert result.trace[2].decisions[0]["cache_hit"]
    assert len(builds) == 6  # OD, ON, corrected OD, ON, corrected OD, ON
    assert result.status is Status.COMPLETED


def test_multi_input_tie_uses_serialized_order():
    context = Grammar2FixContext.from_input(("zz", "x"), "z_x")
    evidence = {
        context.f: Label.FAIL,
        ("a", "x"): Label.FAIL,
        ("a0", "x"): Label.FAIL,
    }
    queries = []

    def HR(x):
        queries.append(x)
        return Label.FAIL

    assert context.serialize(("a", "x")) == "a_x"
    assert context.serialize(("a0", "x")) == "a0_x"
    result = string_isonoise(
        evidence,
        LabelledTest(context.f, Label.FAIL),
        0,
        1,
        HR,
        context,
        Random(0),
        learner=lambda T, c: lambda x: Label.FAIL,
        disagreement=lambda *a, **k: 1,
    )
    expected = [("a0", "x"), ("a", "x")]
    assert result.trace[0].ranked == expected
    assert queries == expected
    assert result.QR == 2 and result.status is Status.COMPLETED


def test_skip_pass_prediction_on_recorded_pass(context, evidence):
    evidence[("c",)] = Label.PASS
    result = string_isonoise(
        evidence,
        LabelledTest(context.f, Label.FAIL),
        0,
        1,
        lambda x: (_ for _ in ()).throw(AssertionError()),
        context,
        Random(0),
        learner=lambda T, c: lambda x: Label.PASS,
        disagreement=lambda *a, **k: 1,
    )
    assert result.QR == 0 and result.status is Status.COMPLETED


def test_mutation_exception_preserves_partial_audit(context, evidence):
    calls = []

    def score(t, *args, **kwargs):
        calls.append(t.input)
        if len(calls) == 2:
            raise MutationSpaceExhausted("1000 attempts")
        return 1

    with pytest.raises(MutationSpaceExhausted) as caught:
        string_isonoise(
            evidence,
            LabelledTest(context.f, Label.FAIL),
            0,
            1,
            lambda x: Label.PASS,
            context,
            Random(0),
            disagreement=score,
        )
    audit = caught.value.audit
    assert audit["QR"] == 0
    assert len(audit["trace"][0].scores) == 1
    assert "status" not in audit

from random import Random
from string_isonoise.core.disagreement import calculate_string_disagreement
from string_isonoise.models import Label, LabelledTest


def test_exact_trials_removal_pseudo_labels_and_no_permanent_neighbours(context, evidence):
    before = dict(evidence)
    calls, pseudos = [], []

    def learner(T, ctx):
        assert ("b",) not in T
        assert T[("z",)] is Label.FAIL
        calls.append(dict(T))
        return lambda x: Label.FAIL

    def OD(x):
        pseudos.append(x)
        return Label.FAIL

    def mutate(x, reduced, ctx, rng):
        assert ("b",) not in reduced
        return ("z",)

    result = calculate_string_disagreement(
        LabelledTest(("b",), Label.PASS), OD, evidence, 4, context, Random(0), learner=learner, mutator=mutate
    )
    assert result == 4
    assert len(calls) == len(pseudos) == 4
    assert evidence == before
    # HR is deliberately absent from the function's parameters and dependencies.

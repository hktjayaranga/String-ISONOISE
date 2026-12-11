from random import Random
import pytest
from string_isonoise.core import mutation as m
from string_isonoise.core.context import Grammar2FixContext
from string_isonoise.exceptions import MutationSpaceExhausted


class Controlled:
    def __init__(self, choices):
        self.choices = iter(choices)
        self.operator_draws = []

    def randint(self, a, b):
        assert (a, b) == (1, 19)
        return 1

    def choice(self, pool):
        if pool == m.OPERATORS:
            self.operator_draws.append(tuple(pool))
        return next(self.choices)

    def randrange(self, stop):
        return stop - 1

    def shuffle(self, chars):
        pass


def test_insert_end_and_alphabet():
    assert len(m.INSERTION_ALPHABET) == len(set(m.INSERTION_ALPHABET)) == 64
    assert m.mutate_component("ab", Controlled(["Insert", "Z"])) == "abZ"


def test_delete_final():
    assert m.mutate_component("ab", Controlled(["Delete"])) == "a"


@pytest.mark.parametrize("s", ["", "a"])
def test_inapplicable_delete_is_redrawn(s):
    rng = Controlled(["Delete", "Shuffle"])
    assert m.mutate_component(s, rng) == s
    assert rng.operator_draws == [m.OPERATORS, m.OPERATORS]


def test_candidates_exclude_original_and_training(context):
    for seed in range(20):
        candidate = m.mutate_string(("a",), {("b",)}, context, Random(seed))
        assert candidate not in {("a",), ("b",)}
        assert context.serialize(candidate)


def test_exhaustion_exact_attempts(context, monkeypatch):
    calls = []

    def same(s, rng):
        calls.append(s)
        return s

    monkeypatch.setattr(m, "mutate_component", same)
    with pytest.raises(MutationSpaceExhausted):
        m.mutate_string(("a",), {}, context, Random(0))
    assert len(calls) == 1000


def test_domain_and_representation_exhaustion(context):
    with pytest.raises(MutationSpaceExhausted):
        m.mutate_string(("a",), {}, context, Random(0), valid=lambda x: False)


def test_components_separate(monkeypatch):
    seen = []

    def mutate(s, rng):
        seen.append(s)
        return s + "X"

    monkeypatch.setattr(m, "mutate_component", mutate)
    context = Grammar2FixContext.from_input(("a", "b"), "a_b")
    assert m.mutate_string(("a", "b"), {}, context, Random(0)) == ("aX", "bX")
    assert seen == ["a", "b"]

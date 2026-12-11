from random import Random
from typing import Callable, Mapping
from ..models import Label, LabelledTest, Oracle, ProgramInput
from ..exceptions import InvalidEvidence, ConfigurationError
from .context import Grammar2FixContext
from .detection_oracle import build_detection_oracle
from .mutation import mutate_string


def calculate_string_disagreement(
    t: LabelledTest,
    OD: Oracle,
    T: Mapping[ProgramInput, Label],
    N: int,
    context: Grammar2FixContext,
    rng: Random,
    *,
    learner: Callable = build_detection_oracle,
    mutator: Callable = mutate_string,
) -> int:
    if type(N) is not int or N < 1:
        raise ConfigurationError("N must be a positive integer")
    if T.get(t.input) != t.label:
        raise InvalidEvidence("Target must be present with its recorded label")
    reduced = {x: y for x, y in T.items() if x != t.input}
    count = 0
    for _ in range(N):
        neighbour = mutator(t.input, reduced, context, rng)
        if neighbour == t.input or neighbour in reduced:
            raise InvalidEvidence("Mutator returned an ineligible neighbour")
        temporary = dict(reduced)
        temporary[neighbour] = OD(neighbour)
        alternative = learner(temporary, context)
        count += alternative(t.input) != t.label
    return count


CalculateStringDisagreement = calculate_string_disagreement

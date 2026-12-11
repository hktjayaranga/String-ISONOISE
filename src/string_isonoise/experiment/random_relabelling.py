from random import Random
from dataclasses import dataclass
from ..models import Label, TrainingSet, ProgramInput, Correction, Oracle
from ..core.trusted_set import general_inputs
from ..exceptions import ConfigurationError, InvalidEvidence


@dataclass
class RandomResult:
    T: TrainingSet
    selected: list[ProgramInput]
    C: list[Correction]
    QR: int


def random_relabelling(Tnoisy, context, HR: Oracle, query_count: int, rng: Random) -> RandomResult:
    if type(query_count) is not int or query_count < 0:
        raise ConfigurationError("query_count must be a nonnegative integer")
    eligible = general_inputs(Tnoisy, context)
    selected = rng.sample(eligible, min(query_count, len(eligible)))
    T, C = dict(Tnoisy), []
    for x in selected:
        new = HR(x)
        if not isinstance(new, Label):
            raise InvalidEvidence("HR must return Label")
        if new != T[x]:
            C.append(Correction(x, T[x], new))
            T[x] = new
    return RandomResult(T, selected, C, len(selected))

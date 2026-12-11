from typing import Mapping
from ..models import Label, LabelledTest, ProgramInput, validate_training
from ..exceptions import InvalidEvidence
from .context import Grammar2FixContext


def trusted_inputs(
    T: Mapping[ProgramInput, Label], context: Grammar2FixContext, *, tf: LabelledTest | None = None
) -> set[ProgramInput]:
    validate_training(T)
    f = context.f if tf is None else tf.input
    if T.get(f) is not Label.FAIL:
        raise InvalidEvidence("Trusted initial f must exist and be labelled Fail")
    return {f} | {x for x in T if context.serialize(x) == context.fmin}


def general_inputs(
    T: Mapping[ProgramInput, Label], context: Grammar2FixContext, *, tf: LabelledTest | None = None
) -> list[ProgramInput]:
    return sorted(set(T) - trusted_inputs(T, context, tf=tf))

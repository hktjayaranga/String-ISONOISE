"""Historical PTA + modified-RPNI candidate, preserved from production at e74644f."""

from dataclasses import dataclass
from typing import Mapping, Any
from ..models import Label, ProgramInput, validate_training
from ..exceptions import InvalidEvidence
from ..grammar2fix.dfa_adapter import load_dfa
from ..core.context import Grammar2FixContext


@dataclass(frozen=True)
class PTARPNICandidate:
    context: Grammar2FixContext
    dfa: Any = None

    def __call__(self, x: ProgramInput) -> Label:
        s = self.context.serialize(x)
        return Label.FAIL if self.dfa is not None and self.dfa.isAccepting(s) else Label.PASS


def build_pta_rpni_candidate(
    T: Mapping[ProgramInput, Label], context: Grammar2FixContext
) -> PTARPNICandidate:
    validate_training(T)
    Fs = sorted({context.serialize(x) for x, y in T.items() if y is Label.FAIL})
    Ps = sorted({context.serialize(x) for x, y in T.items() if y is Label.PASS})
    if set(Fs) & set(Ps) or "" in Fs:
        raise InvalidEvidence("DFA requires disjoint Fail/Pass strings and no empty failing example")
    if not Fs:
        return PTARPNICandidate(context)
    DFA = load_dfa()
    initial = DFA()
    initial.gen_dfa(Fs)
    return PTARPNICandidate(context, DFA.conv_rpni_merge(initial, Ps, context.fmin))

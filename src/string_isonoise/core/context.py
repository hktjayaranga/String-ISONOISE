from dataclasses import dataclass
from typing import Callable
from ..models import ProgramInput
from ..exceptions import InvalidEvidence
from ..grammar2fix.serialization import Serialization


@dataclass(frozen=True)
class Grammar2FixContext:
    """Exactly Gamma_G2F; benchmark/oracle/provenance state lives elsewhere."""

    f: ProgramInput
    fmin: str
    multiple_inputs: bool
    serialize: Callable[[ProgramInput], str]
    deserialize: Callable[[str], ProgramInput]

    def __post_init__(self) -> None:
        if not isinstance(self.fmin, str) or not self.fmin:
            raise InvalidEvidence("fmin must be a non-empty upstream minimized string")
        if type(self.multiple_inputs) is not bool or self.multiple_inputs != (len(self.f) > 1):
            raise InvalidEvidence("multiple_inputs must agree with input arity")
        if self.deserialize(self.serialize(self.f)) != self.f:
            raise InvalidEvidence("Initial f does not round trip")

    @classmethod
    def from_input(cls, f: ProgramInput, fmin: str, allowed_characters: str | None = None):
        codec = Serialization(len(f), allowed_characters)
        return cls(f, fmin, len(f) > 1, codec.serialize, codec.deserialize)

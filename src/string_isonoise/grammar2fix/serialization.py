from dataclasses import dataclass
from ..models import ProgramInput
from ..exceptions import RepresentationError


@dataclass(frozen=True)
class Serialization:
    arity: int
    allowed_characters: str | None = None

    def __post_init__(self) -> None:
        if type(self.arity) is not int or self.arity < 1:
            raise RepresentationError("arity must be a positive integer")

    def serialize(self, x: ProgramInput) -> str:
        if not isinstance(x, tuple) or len(x) != self.arity or not all(isinstance(s, str) for s in x):
            raise RepresentationError(f"Expected {self.arity} string components")
        if self.arity > 1 and any("_" in s for s in x):
            raise RepresentationError("Underscore in a component is ambiguous for multi-input encoding")
        if self.allowed_characters is not None and any(
            c not in self.allowed_characters for s in x for c in s
        ):
            raise RepresentationError("Input violates configured character representation")
        return "_".join(x) if self.arity > 1 else x[0]

    def deserialize(self, s: str) -> ProgramInput:
        x = tuple(s.split("_")) if self.arity > 1 else (s,)
        if self.serialize(x) != s:
            raise RepresentationError("Serialization is not invertible")
        return x

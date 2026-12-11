from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum
from typing import Callable, Iterable, Mapping, TypeAlias
import hashlib
import json
from .exceptions import InvalidEvidence

ProgramInput: TypeAlias = tuple[str, ...]


class Label(str, Enum):
    PASS = "Pass"
    FAIL = "Fail"

    def flipped(self) -> Label:
        return Label.FAIL if self is Label.PASS else Label.PASS


Oracle: TypeAlias = Callable[[ProgramInput], Label]
TrainingSet: TypeAlias = dict[ProgramInput, Label]


def canonical_id(x: ProgramInput) -> str:
    return hashlib.sha256(json.dumps(x, ensure_ascii=True, separators=(",", ":")).encode()).hexdigest()


@dataclass(frozen=True)
class LabelledTest:
    input: ProgramInput
    label: Label


@dataclass(frozen=True)
class ProvenanceRecord:
    input: ProgramInput
    query_order: int
    stage: str
    branch_id: str
    branch_fmin: str | None = None
    cache_hit: bool = False


@dataclass(frozen=True)
class Correction:
    input: ProgramInput
    old: Label
    new: Label


class Status(str, Enum):
    COMPLETED = "completed"


@dataclass
class IterationTrace:
    iteration: int
    scores: dict[str, int]
    suspicious: list[ProgramInput]
    ranked: list[ProgramInput]
    decisions: list[dict] = field(default_factory=list)


@dataclass
class AlgorithmRunResult:
    T: TrainingSet
    OD: Oracle
    C: list[Correction]
    QR: int
    status: Status
    V: TrainingSet
    trace: list[IterationTrace]


@dataclass(frozen=True)
class NoiseManifest:
    subject: str
    run_id: str
    evidence_sha256: str
    rate: float
    seed: int
    eligible: tuple[ProgramInput, ...]
    selected: tuple[Correction, ...]
    number_requested: int
    number_applied: int
    schema_version: int = 1


def training_set(tests: Iterable[LabelledTest]) -> TrainingSet:
    result: TrainingSet = {}
    for t in tests:
        if not isinstance(t.input, tuple) or not t.input or not all(isinstance(s, str) for s in t.input):
            raise InvalidEvidence("Inputs must be nonempty tuples of string components")
        if not isinstance(t.label, Label):
            raise InvalidEvidence("Recorded labels must be Label.Pass/Fail values")
        if t.input in result and result[t.input] != t.label:
            raise InvalidEvidence(f"Conflicting labels for {t.input!r}")
        result[t.input] = t.label
    return result


def validate_training(T: Mapping[ProgramInput, Label]) -> None:
    training_set(LabelledTest(x, y) for x, y in T.items())

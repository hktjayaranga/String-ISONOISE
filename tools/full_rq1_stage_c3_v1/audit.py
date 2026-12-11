"""Strict semantic adapter and append-only, hash-chained query evidence."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Protocol

from string_isonoise.grammar2fix.query_recorder import QueryRecorder
from string_isonoise.models import Label

from .contract import FrozenSplit, IntegrationError, input_identity, require


STATES = frozenset({"RETURNED", "INVALID_INPUT", "UNDEFINED_EXECUTION", "CRASH", "TIMEOUT", "INCONCLUSIVE"})


class UnlabelledExecution(IntegrationError):
    def __init__(self, record: dict):
        self.record = record
        super().__init__(f"Unlabelled execution: {record.get('outcome')}")


class Backend(Protocol):
    def execute(self, role: str, value: tuple[str, ...]) -> dict: ...


class EventLog:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.stream = path.open("xb")
        self.path = path
        self.previous = "0" * 64
        self.count = 0

    def append(self, record: dict) -> dict:
        row = dict(record, sequence=self.count, previous_sha256=self.previous)
        content = json.dumps(row, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
        digest = hashlib.sha256(content).hexdigest()
        row["row_sha256"] = digest
        self.stream.write(json.dumps(row, sort_keys=True, separators=(",", ":"), allow_nan=False).encode() + b"\n")
        self.stream.flush()
        self.previous = digest
        self.count += 1
        return row

    def close(self) -> None:
        self.stream.close()


class StrictExecutionOracle:
    """All physical calls are guarded before execution and retain nonsemantic outcomes."""

    def __init__(self, backend: Backend, split: FrozenSplit, log: EventLog, phase):
        self.backend, self.split, self.log, self.phase = backend, split, log, phase

    def run(self, role: str, value: tuple[str, ...]) -> tuple[str, object]:
        require(role in {"buggy", "golden"}, "Unexpected implementation role")
        x = tuple(value)
        phase = self.phase()
        identity = input_identity(x)
        try:
            self.split.guard(x, phase)
        except IntegrationError:
            self.log.append(dict(event="BLOCKED_VALIDATION_COLLISION", phase=phase, role=role,
                                 input_sha256=identity, label=None))
            raise
        self.log.append(dict(event="ROLE_REQUEST_STARTED", phase=phase, role=role,
                             input_sha256=identity, label=None))
        try:
            result = self.backend.execute(role, x)
        except BaseException as exc:
            self.log.append(dict(event="ROLE_REQUEST_ERROR", phase=phase, role=role,
                                 input_sha256=identity, error_type=type(exc).__name__,
                                 error=str(exc), label=None))
            raise UnlabelledExecution(dict(outcome="INCONCLUSIVE", error_type=type(exc).__name__, reason=str(exc))) from exc
        if type(result) is not dict or result.get("outcome") not in STATES:
            self.log.append(dict(event="ROLE_REQUEST_ERROR", phase=phase, role=role,
                                 input_sha256=identity, error_type="InvalidBackendStatus",
                                 error="Backend returned invalid status", label=None))
            raise UnlabelledExecution(dict(outcome="INCONCLUSIVE", reason="Backend returned invalid status"))
        state = result["outcome"]
        if state == "RETURNED" and "value" not in result:
            self.log.append(dict(event="ROLE_REQUEST_ERROR", phase=phase, role=role,
                                 input_sha256=identity, error_type="MissingComparableValue",
                                 error="Defined execution missing comparable value", label=None))
            raise UnlabelledExecution(dict(outcome="INCONCLUSIVE", reason="Comparable value missing"))
        self.log.append(dict(event="ROLE_REQUEST_FINISHED", phase=phase, role=role,
                             input_sha256=identity, outcome=state,
                             evidence_sha256=result.get("evidence_sha256"),
                             physical_execution_count=result.get("physical_execution_count"),
                             pair_cache_hit=result.get("pair_cache_hit"), label=None))
        if state != "RETURNED":
            raise UnlabelledExecution(result)
        return "returned", result["value"]

    def label(self, value: tuple[str, ...]) -> Label:
        buggy = self.run("buggy", value)[1]
        golden = self.run("golden", value)[1]
        return Label.PASS if buggy == golden else Label.FAIL


class AuditedRecorder(QueryRecorder):
    """Same upstream Bernoulli/caching implementation, with extra logical-query audit."""

    def __init__(self, *args, split: FrozenSplit, log: EventLog, **kwargs):
        super().__init__(*args, **kwargs)
        self.split, self.log = split, log

    def begin(self, f):
        self.split.guard(f, "protected_seed")
        require(input_identity(f) == self.split.protected_id, "Changed protected failing input")
        super().begin(f)
        self.log.append(dict(event="PROTECTED_FAIL_SEED", input_sha256=self.split.protected_id,
                             true_label="FAIL", recorded_label="FAIL"))

    def record(self, x, true_label: Label, cache_hit: bool) -> Label:
        self.split.guard(x, "learning")
        require(true_label in {Label.PASS, Label.FAIL}, "Nonsemantic oracle truth")
        answer = super().record(x, true_label, cache_hit)
        event = self.events[-1]
        self.log.append(dict(event="LOGICAL_HUMAN_QUERY", input_sha256=input_identity(x),
                             true_label=true_label.value, recorded_label=answer.value,
                             cache_hit=cache_hit, new_input=event["new_input"],
                             injected_now=event["injected_now"], stage=self.stage,
                             branch_id=self.branch_id))
        return answer

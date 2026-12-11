"""Frozen input identities and source bindings for a prospective RQ1 run."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path


class IntegrationError(RuntimeError):
    pass


def require(ok: bool, reason: str) -> None:
    if not ok:
        raise IntegrationError(reason)


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def input_identity(value: tuple[str, ...] | list[str]) -> str:
    require(isinstance(value, (tuple, list)) and all(type(x) is str for x in value), "Invalid string input")
    raw = json.dumps(list(value), ensure_ascii=True, separators=(",", ":")).encode()
    return hashlib.sha256(raw).hexdigest()


def validate_sources(bindings: dict[str, dict[str, str]]) -> None:
    require(bool(bindings), "Source bindings are required")
    for role, binding in bindings.items():
        require(role in {"buggy", "golden", "training_suite", "validation"}, "Unexpected source role")
        path = Path(binding["path"])
        require(path.is_absolute() and path.is_file() and not path.is_symlink(), f"Missing or linked {role}")
        require(sha(path) == binding["sha256"], f"Changed {role} fingerprint")


class FrozenSplit:
    """Only identities, never validation labels, may enter a learning worker."""

    def __init__(self, validation: list[dict], training: list[tuple[str, ...]], protected: tuple[str, ...]):
        require(len(validation) >= 20, "Fewer than 20 frozen validation inputs")
        labels = [row.get("label") for row in validation]
        require(labels.count("PASS") >= 5 and labels.count("FAIL") >= 5, "Validation class minimum absent")
        require(all(label in {"PASS", "FAIL"} for label in labels), "Nonsemantic validation label")
        ids = [input_identity(row["input"]) for row in validation]
        require(len(ids) == len(set(ids)), "Duplicate validation input")
        train_ids = {input_identity(x) for x in training}
        require(bool(train_ids), "Training-only pre-scan suite required")
        require(not train_ids.intersection(ids), "Training/validation overlap")
        require(input_identity(protected) in train_ids, "Protected failing input absent from training")
        self.validation_ids = frozenset(ids)
        self.training_ids = frozenset(train_ids)
        self.training_order = tuple(input_identity(x) for x in training)
        self.protected_id = input_identity(protected)

    def guard(self, value: tuple[str, ...] | list[str], phase: str) -> str:
        identity = input_identity(value)
        require(identity not in self.validation_ids, f"Held-out collision during {phase}: {identity}")
        return identity

    def worker_binding(self) -> dict:
        """Deliberately omit held-out values and labels."""
        return {"validation_input_sha256": sorted(self.validation_ids),
                "training_input_sha256": list(self.training_order),
                "protected_input_sha256": self.protected_id}

    @classmethod
    def from_worker_binding(cls, binding: dict) -> "FrozenSplit":
        """Reconstruct only opaque identities; no held-out values or labels."""
        require(type(binding) is dict and set(binding) == {
            "validation_input_sha256", "training_input_sha256", "protected_input_sha256"},
            "Worker split binding contains unexpected data")
        validation, training, protected = (binding["validation_input_sha256"],
                                           binding["training_input_sha256"],
                                           binding["protected_input_sha256"])
        valid_hash = lambda x: type(x) is str and re.fullmatch(r"[0-9a-f]{64}", x) is not None
        require(type(validation) is list and len(validation) >= 20 and
                len(set(validation)) == len(validation) and all(map(valid_hash, validation)),
                "Invalid opaque held-out identities")
        require(type(training) is list and bool(training) and all(map(valid_hash, training)) and
                valid_hash(protected) and protected in training and not set(validation).intersection(training),
                "Invalid opaque training/protected identities")
        obj = cls.__new__(cls)
        obj.validation_ids = frozenset(validation)
        obj.training_ids = frozenset(training)
        obj.training_order = tuple(training)
        obj.protected_id = protected
        return obj

    def guard_loaded_suite(self, cases: list) -> list:
        require(type(cases) is list and all(type(case) in (list, tuple) and len(case) == 2 for case in cases),
                "Malformed pre-scan suite")
        actual = tuple(self.guard(case[0], "pre_scan_suite") for case in cases)
        require(actual == self.training_order, "Pre-scan suite identity/order changed")
        return cases

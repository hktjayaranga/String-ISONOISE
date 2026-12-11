from dataclasses import asdict, is_dataclass
from enum import Enum
from pathlib import Path
import json
import hashlib
from .models import canonical_id, Label, LabelledTest, training_set
from .exceptions import InvalidEvidence


def json_value(value):
    if is_dataclass(value):
        return json_value(asdict(value))
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, dict):
        return {str(k): json_value(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [json_value(v) for v in value]
    return value


def write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(json_value(value), indent=2, sort_keys=True, allow_nan=False) + "\n")


def read_json(path: Path):
    return json.loads(path.read_text())


def write_jsonl(path: Path, rows) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(json.dumps(json_value(row), sort_keys=True, allow_nan=False) + "\n" for row in rows)
    )


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def evidence_rows(T):
    return [dict(input=x, label=T[x], id=canonical_id(x)) for x in sorted(T)]


def read_labels(path: Path):
    rows = read_jsonl(path)
    for row in rows:
        if (
            not isinstance(row.get("input"), list)
            or not row["input"]
            or not all(isinstance(s, str) for s in row["input"])
        ):
            raise InvalidEvidence("JSON input must be an array of string components")
        if row.get("id", canonical_id(tuple(row["input"]))) != canonical_id(tuple(row["input"])):
            raise InvalidEvidence("Canonical input identity mismatch")
    return training_set(LabelledTest(tuple(row["input"]), Label(row["label"])) for row in rows)


def evidence_digest(T) -> str:
    return hashlib.sha256(json.dumps(json_value(evidence_rows(T)), sort_keys=True).encode()).hexdigest()

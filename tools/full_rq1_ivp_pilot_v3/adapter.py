"""Strict Boolean V4 pair execution for the pinned QuixBugs RQ1 subject."""

from __future__ import annotations

import json
import time
from pathlib import Path

from tools.full_rq1_validation_v4.execution import evaluate_python
from tools.full_rq1_stage_c3_v1.contract import require, sha


class V4BooleanPair:
    def __init__(self, subject: dict, attempt: Path, resources: dict, deadline: float):
        require(subject.get("canonical_identity") == "QuixBugs/is_valid_parenthesization" and
                subject.get("python_return_type") == "bool", "Wrong strict Boolean subject")
        require(attempt.is_dir() and not attempt.is_symlink(), "Source-call attempt missing")
        for role in ("buggy", "golden"):
            require(sha(attempt / f"{role}.py") == subject[f"{role}_sha256"],
                    f"Changed {role} source copy")
        require(deadline > time.monotonic(), "Source-call deadline exhausted")
        self.subject, self.attempt, self.resources, self.deadline = subject, attempt, resources, deadline
        self.index = 0

    def __call__(self, value: tuple[str, ...]) -> dict:
        require(time.monotonic() < self.deadline, "Source-call deadline exhausted")
        index = self.index
        self.index += 1
        result = evaluate_python(self.subject, value, self.attempt, index, self.resources, self.deadline)
        records = result.get("records", {})
        evidence = {"input": list(value), "outcome": result["outcome"],
                    "reason": result.get("reason"), "records": records,
                    "canonical_identity": self.subject["canonical_identity"]}
        if result["outcome"] in {"DEFINED_PASS", "DEFINED_FAIL"}:
            values = {}
            for role in ("buggy", "golden"):
                record = records[role]
                path = Path(record["result_path"])
                require(sha(path) == record["result_sha256"], "Changed typed result")
                row = json.loads(path.read_text(encoding="utf-8"))
                require(row.get("status") == "RETURNED" and row.get("type") == "bool" and
                        type(row.get("value")) is bool, "Non-Boolean source return")
                values[role] = row["value"]
            require((values["buggy"] == values["golden"]) ==
                    (result["outcome"] == "DEFINED_PASS"), "Pair label disagrees with raw Booleans")
            evidence["values"] = values
        receipt = self.attempt / "calls" / f"{index:03d}" / "pair_result.json"
        with receipt.open("x", encoding="utf-8") as stream:
            json.dump(evidence, stream, sort_keys=True, indent=2)
            stream.write("\n")
        return {"outcome": result["outcome"], "reason": result.get("reason"),
                "values": evidence.get("values"),
                "physical_execution_count": len(records), "evidence_sha256": sha(receipt)}

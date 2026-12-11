"""Use Stage B strict source execution for future approved C3 learning calls.

Construction is inert. Calling this adapter requires an already prepared,
separately authorized attempt, compiled C bindings when relevant, and an empty
private per-call cgroup. It has no default resource values or CLI.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

from tools.full_rq1_validation_v1.execution import evaluate_c, evaluate_python

from .contract import require, sha


class StageBSourcePairEvaluator:
    def __init__(self, *, family: str, subject: dict, attempt: Path, resources: dict,
                 deadline: float, c_build: dict | None = None):
        require(family in {"QuixBugs", "Codeflaws", "IntroClass Syllables", "IntroClass Checksum"},
                "Unsupported benchmark family")
        require(type(subject) is dict and type(subject.get("canonical_identity")) is str,
                "Canonical subject binding missing")
        require(attempt.is_absolute() and attempt.is_dir() and not attempt.is_symlink(),
                "Prepared create-only attempt missing")
        require(type(resources) is dict and type(resources.get("cgroup_path")) is str and
                Path(resources["cgroup_path"]).is_absolute(), "Private call cgroup not bound")
        require(type(deadline) in (int, float) and deadline > time.monotonic(), "Finite deadline missing")
        require(family == "QuixBugs" or type(c_build) is dict, "Approved C build missing")
        self.family, self.subject, self.attempt = family, subject, attempt
        self.resources, self.deadline, self.c_build = resources, deadline, c_build
        self.index = 0

    def __call__(self, value: tuple[str, ...]) -> dict:
        require(time.monotonic() < self.deadline, "Whole learning deadline exhausted")
        index = self.index
        self.index += 1
        if self.family == "QuixBugs":
            result = evaluate_python(self.subject, value, self.attempt, index,
                                     self.resources, self.deadline)
        else:
            result = evaluate_c(self.subject, value, self.attempt, index,
                                self.c_build, self.resources, self.deadline)
        outcome = result["outcome"]
        records = result.get("records", {})
        evidence = {"outcome": outcome, "reason": result.get("reason"),
                    "records": records, "input": list(value), "canonical_identity": self.subject["canonical_identity"]}
        if outcome in {"DEFINED_PASS", "DEFINED_FAIL"}:
            if self.family == "QuixBugs":
                values = {}
                for role in ("buggy", "golden"):
                    path = Path(records[role]["result_path"])
                    require(sha(path) == records[role]["result_sha256"], "Python typed result changed")
                    row = json.loads(path.read_text(encoding="utf-8"))
                    require(row.get("status") == "RETURNED" and row.get("type") in {"bool", "int", "str"},
                            "Nonsemantic Python output")
                    values[role] = [row["type"], row["value"]]
            else:
                values = {}
                for role in ("buggy", "golden"):
                    row = records[f"{role}_normal"]
                    path = Path(row["stdout_path"])
                    require(sha(path) == row["stdout_sha256"], "C stdout changed")
                    values[role] = path.read_bytes().decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
            require((values["buggy"] == values["golden"]) == (outcome == "DEFINED_PASS"),
                    "Strict executor output/label mismatch")
            evidence["values"] = values
        case = self.attempt / "calls" / f"{index:03d}"
        require(case.is_dir(), "Strict executor did not preserve raw call directory")
        receipt = case / "pair_result.json"
        with receipt.open("x", encoding="utf-8") as stream:
            json.dump(evidence, stream, sort_keys=True, ensure_ascii=True)
            stream.write("\n")
        return {"outcome": outcome, "reason": result.get("reason"),
                "values": evidence.get("values"), "physical_execution_count": len(records),
                "evidence_sha256": sha(receipt)}

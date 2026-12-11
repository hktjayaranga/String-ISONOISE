"""Adapter for a future authorized strict pair evaluator.

The evaluator is injected by a separately approved source-specific controller.
It must supply complete raw buggy/reference execution evidence. No default
evaluator, benchmark path or executable authorization exists in this version.
"""

from __future__ import annotations

from typing import Callable
import re

from tools.full_rq1_validation_v1.contract import validate_input

from .contract import FrozenSplit, input_identity, require, validate_sources


class StrictPairBackend:
    def __init__(self, *, domain: dict, split: FrozenSplit, source_bindings: dict,
                 evaluate_pair: Callable[[tuple[str, ...]], dict]):
        validate_sources(source_bindings)
        # Held-out values and labels are deliberately unavailable to this worker.
        require(set(source_bindings) >= {"buggy", "golden", "training_suite"} and
                "validation" not in source_bindings, "Incomplete or leaking worker source binding")
        require(callable(evaluate_pair), "Strict source executor missing")
        self.domain, self.split = domain, split
        self.evaluate_pair = evaluate_pair
        self.cache: dict[str, dict] = {}
        self.pair_evaluations = 0
        self.role_requests = 0

    def execute(self, role: str, value: tuple[str, ...]) -> dict:
        require(role in {"buggy", "golden"}, "Unknown source role")
        self.role_requests += 1
        identity = self.split.guard(value, "source_adapter")
        if not validate_input(value, self.domain):
            return {"outcome": "INVALID_INPUT", "reason": "Approved source domain rejected input",
                    "physical_execution_count": 0}
        cached = identity in self.cache
        if not cached:
            result = self.evaluate_pair(value)
            require(type(result) is dict and result.get("outcome") in {
                "DEFINED_PASS", "DEFINED_FAIL", "INVALID_INPUT", "UNDEFINED_EXECUTION",
                "CRASH", "TIMEOUT", "INCONCLUSIVE"}, "Strict pair evaluator returned invalid outcome")
            require(type(result.get("evidence_sha256")) is str and
                    re.fullmatch(r"[0-9a-f]{64}", result["evidence_sha256"]) is not None,
                    "Raw pair evidence hash absent")
            count = result.get("physical_execution_count")
            require(type(count) is int and count >= 0 and
                    (count > 0 or result["outcome"] not in {"DEFINED_PASS", "DEFINED_FAIL"}),
                    "Physical execution count absent")
            if result["outcome"] in {"DEFINED_PASS", "DEFINED_FAIL"}:
                values = result.get("values")
                require(type(values) is dict and set(values) == {"buggy", "golden"},
                        "Comparable role outputs absent")
                # A semantic outcome must agree with the actual typed/stdout outputs.
                require((values["buggy"] == values["golden"]) == (result["outcome"] == "DEFINED_PASS"),
                        "Pair label/output disagreement")
            self.cache[identity] = result
            self.pair_evaluations += 1
        result = self.cache[identity]
        base = {"evidence_sha256": result["evidence_sha256"],
                "physical_execution_count": 0 if cached else result.get("physical_execution_count", 0),
                "pair_cache_hit": cached}
        if result["outcome"] not in {"DEFINED_PASS", "DEFINED_FAIL"}:
            return dict(base, outcome=result["outcome"], reason=result.get("reason"))
        return dict(base, outcome="RETURNED", value=result["values"][role])

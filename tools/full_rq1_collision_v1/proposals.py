"""Class-blind proposal plan for a future separately authorized collector.

This computes input identities only. It does not execute, label, retain source
outcomes, or create a real validation collection attempt.
"""

from __future__ import annotations

from .envelope import (PINNED_DELTA_SHA256, ROUTE, derive_exclusions, file_sha,
                       identity, require, valid_domain, validate_config)

V4_GENERATOR_SHA256 = "ea4efcbc513c400912907b03162f1d64c4c564774f218e442acae4935a229da7"


def plan_proposals(config: dict) -> dict:
    validate_config(config)
    from tools.full_rq1_validation_v4 import contract as v4

    require(file_sha(v4.__file__) == V4_GENERATOR_SHA256, "Pinned V4 generator changed")
    values = [list(v4.generate(config["canonical_subject"], index, config["domain"]))
              for index in range(500)]
    require(all(valid_domain(value, config["domain"]) for value in values),
            "V4 proposal outside approved domain")
    unique_values = list({identity(value): value for value in values}.values())
    excluded = {row["input_sha256"] for row in
                derive_exclusions(config, unique_values)["excluded"]}
    seen = set()
    rows = []
    selected = []
    for index, value in enumerate(values):
        key = identity(value)
        if key in seen:
            disposition = "DUPLICATE_PROPOSAL"
        else:
            seen.add(key)
            if key in excluded:
                disposition = "EXCLUDED_QUERY_ENVELOPE_OR_SUITE"
            elif len(selected) >= 64:
                disposition = "NOT_EXECUTED_RETENTION_FULL"
            else:
                disposition = "PLANNED_ELIGIBLE_EXECUTION"
                selected.append({"proposal_index": index, "input": value, "input_sha256": key})
        rows.append({"proposal_index": index, "input": value,
                     "input_sha256": key, "disposition": disposition})
    return {"schema": "full-rq1-class-blind-proposal-plan-v1",
            "canonical_subject": config["canonical_subject"], "family": config["family"],
            "upstream_delta_sha256": PINNED_DELTA_SHA256,
            "v4_generator_sha256": V4_GENERATOR_SHA256, "envelope_route": ROUTE,
            "proposal_bound": 500, "execution_bound": 64,
            "proposals": rows, "planned_eligible_executions": selected,
            "source_execution_authorized": False}

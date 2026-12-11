"""Create-only, data-only construction of a prospective RQ1 held-out set.

This module never launches a subject program or learner. A candidate pool must
already have independently auditable raw source records; construction does not
authorize collection, accept the set, or authorize learning.
"""

from __future__ import annotations

import json
import os
from collections import Counter
from pathlib import Path

from .envelope import (CollisionPolicyError, canonical_bytes, derive_exclusions,
                       digest, file_sha, identity, require, valid_domain, validate_config)


def read_json(path: Path, expected_sha256: str) -> dict:
    require(path.is_absolute() and path.is_file() and not path.is_symlink() and
            file_sha(path) == expected_sha256, "Bound JSON changed")
    value = json.loads(path.read_text(encoding="utf-8"))
    require(type(value) is dict, "Expected JSON object")
    return value


def _raw_label(raw: dict, config: dict, value: list[str]) -> str:
    require(type(raw) is dict and set(raw) == {
        "canonical_subject", "input", "source_sha256", "buggy", "golden"},
        "Malformed source evidence")
    require(raw["canonical_subject"] == config["canonical_subject"] and
            raw["input"] == value and raw["source_sha256"] == config["source_sha256"],
            "Raw source record belongs to another subject/input/source")
    for role in ("buggy", "golden"):
        record = raw[role]
        require(type(record) is dict and set(record) == {"outcome", "output"} and
                record["outcome"] == "DEFINED_OUTPUT", "Undefined or invalid source execution")
        if config["output_contract"] == "C_FULL_STDOUT":
            require(type(record["output"]) is str, "C full stdout must be a string")
        elif config["output_contract"] == "PYTHON_BOOL":
            require(type(record["output"]) is bool, "Strict Boolean output required")
        else:
            canonical_bytes(record["output"])
    return ("PASS" if canonical_bytes(raw["buggy"]["output"]) ==
            canonical_bytes(raw["golden"]["output"]) else "FAIL")


def validate_pool(pool: dict, config: dict) -> list[dict]:
    require(type(pool) is dict and set(pool) == {
        "schema", "canonical_subject", "family", "source_sha256", "domain_sha256",
        "training_suite_sha256", "cases"}, "Candidate pool schema changed")
    require(pool["schema"] == "full-rq1-source-evidence-pool-v1" and
            pool["canonical_subject"] == config["canonical_subject"] and
            pool["family"] == config["family"] and
            pool["source_sha256"] == config["source_sha256"] and
            pool["domain_sha256"] == digest(config["domain"]) and
            pool["training_suite_sha256"] == config["training_suite_sha256"],
            "Candidate pool bindings changed")
    require(type(pool["cases"]) is list, "Missing ordered candidate pool")
    seen = set()
    cases = []
    for row in pool["cases"]:
        require(type(row) is dict and set(row) == {
            "input", "input_sha256", "label", "raw_record_path", "raw_record_sha256"},
            "Candidate row fields changed")
        value = row["input"]
        require(valid_domain(value, config["domain"]), "Invalid candidate input")
        key = identity(value)
        require(key == row["input_sha256"] and key not in seen, "Duplicate or changed input identity")
        seen.add(key)
        raw = read_json(Path(row["raw_record_path"]), row["raw_record_sha256"])
        require(row["label"] == _raw_label(raw, config, value), "Candidate semantic label mismatch")
        cases.append(row)
    return cases


def construct(config: dict, pool: dict) -> dict:
    validate_config(config)
    cases = validate_pool(pool, config)
    envelope = derive_exclusions(config, [row["input"] for row in cases])
    excluded_ids = {row["input_sha256"] for row in envelope["excluded"]}
    retained = [row for row in cases if row["input_sha256"] not in excluded_ids]
    labels = Counter(row["label"] for row in retained)
    excluded = [{**row, "label": next(case["label"] for case in cases
                                        if case["input_sha256"] == row["input_sha256"])}
                for row in envelope["excluded"]]
    adequate = len(retained) >= 20 and labels["PASS"] >= 5 and labels["FAIL"] >= 5
    return {
        "schema": "full-rq1-prospective-validation-construction-v1",
        "status": "READY_FOR_INDEPENDENT_ACCEPTANCE" if adequate else "INSUFFICIENT_VALIDATION_EVIDENCE",
        "canonical_subject": config["canonical_subject"], "family": config["family"],
        "config_sha256": digest(config), "pool_sha256": digest(pool),
        "source_sha256": config["source_sha256"],
        "training_suite_sha256": config["training_suite_sha256"],
        "domain_sha256": digest(config["domain"]),
        "envelope": envelope, "excluded": excluded, "validation": retained,
        "candidate_count": len(cases), "excluded_count": len(excluded),
        "validation_count": len(retained), "label_counts": dict(sorted(labels.items())),
        "adequacy": {"minimum_inputs": 20, "minimum_pass": 5, "minimum_fail": 5,
                     "satisfied": adequate},
        "learning_authorized": False,
    }


def create_only(config_path: Path, config_sha256: str, pool_path: Path,
                pool_sha256: str, output: Path) -> dict:
    """Persist a reviewable derivation; it is never an accepted validation set."""
    config = read_json(config_path, config_sha256)
    pool = read_json(pool_path, pool_sha256)
    result = construct(config, pool)
    require(output.is_absolute() and not output.exists() and output.parent.is_dir() and
            not output.parent.is_symlink(), "Create-only output unavailable")
    output.mkdir(mode=0o700, exist_ok=False)
    for name, value in (("construction.json", result),
                        ("bindings.json", {"config_path": str(config_path),
                                           "config_sha256": config_sha256,
                                           "pool_path": str(pool_path),
                                           "pool_sha256": pool_sha256})):
        path = output / name
        with path.open("x", encoding="utf-8") as stream:
            json.dump(value, stream, ensure_ascii=True, sort_keys=True, indent=2)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
    inventory = {name: file_sha(output / name) for name in ("bindings.json", "construction.json")}
    with (output / "file_inventory.json").open("x", encoding="utf-8") as stream:
        json.dump(inventory, stream, sort_keys=True, indent=2)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    return result

"""Independent, non-executing reconstruction of a prospective validation freeze."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from .envelope import (ROUTE, canonical_bytes, digest, file_sha,
                       identity, require, valid_domain, validate_config)


def _load(path: Path) -> dict:
    require(path.is_file() and not path.is_symlink(), f"Missing evidence file: {path}")
    value = json.loads(path.read_text(encoding="utf-8"))
    require(type(value) is dict, "Malformed evidence JSON")
    return value


def _subseq(candidate: str, source: str) -> bool:
    # Independent dynamic-programming reconstruction, not envelope._is_subsequence.
    reachable = {0}
    for char in source:
        next_positions = set(reachable)
        for pos in reachable:
            if pos < len(candidate) and candidate[pos] == char:
                next_positions.add(pos + 1)
        reachable = next_positions
    return len(candidate) in reachable


def _minimizer_possible(value: list[str], seed: list[str]) -> bool:
    flat = seed[0] if len(seed) == 1 else "_".join(seed)
    multi = len(seed) > 1
    candidates = ["_".join(value)]
    if multi and len(value) == 2 and value[1] == "":
        candidates.append(value[0])
    for raw in candidates:
        decoded = raw.split("_")
        if multi and len(decoded) == 1:
            decoded.append("")
        if decoded == value and _subseq(raw, flat):
            return True
    return False


def _expected_label(row: dict, config: dict) -> str:
    raw_path = Path(row["raw_record_path"])
    require(raw_path.is_absolute() and file_sha(raw_path) == row["raw_record_sha256"],
            "Raw record fingerprint changed")
    raw = _load(raw_path)
    require(raw.get("canonical_subject") == config["canonical_subject"] and
            raw.get("input") == row["input"] and
            raw.get("source_sha256") == config["source_sha256"],
            "Raw record identity/source mismatch")
    for role in ("buggy", "golden"):
        item = raw.get(role)
        require(type(item) is dict and set(item) == {"outcome", "output"} and
                item["outcome"] == "DEFINED_OUTPUT", "Unlabelled raw execution")
        if config["output_contract"] == "C_FULL_STDOUT":
            require(type(item["output"]) is str, "C stdout type changed")
        elif config["output_contract"] == "PYTHON_BOOL":
            require(type(item["output"]) is bool, "Strict Boolean output required")
        else:
            canonical_bytes(item["output"])
    return "PASS" if canonical_bytes(raw["buggy"]["output"]) == \
                     canonical_bytes(raw["golden"]["output"]) else "FAIL"


def verify_directory(directory: Path) -> dict:
    require(directory.is_absolute() and directory.is_dir() and not directory.is_symlink(),
            "Missing create-only construction directory")
    require({p.name for p in directory.iterdir()} ==
            {"bindings.json", "construction.json", "file_inventory.json"},
            "Unexpected or missing construction file")
    inventory = _load(directory / "file_inventory.json")
    require(inventory == {name: file_sha(directory / name)
                          for name in ("bindings.json", "construction.json")},
            "Construction file inventory mismatch")
    bindings = _load(directory / "bindings.json")
    require(set(bindings) == {"config_path", "config_sha256", "pool_path", "pool_sha256"},
            "Binding schema changed")
    for role in ("config", "pool"):
        path = Path(bindings[f"{role}_path"])
        require(path.is_absolute() and file_sha(path) == bindings[f"{role}_sha256"],
                f"{role} binding changed")
    config = _load(Path(bindings["config_path"]))
    pool = _load(Path(bindings["pool_path"]))
    validate_config(config)
    require(set(pool) == {"schema", "canonical_subject", "family", "source_sha256",
                          "domain_sha256", "training_suite_sha256", "cases"} and
            pool.get("schema") == "full-rq1-source-evidence-pool-v1" and
            pool.get("canonical_subject") == config["canonical_subject"] and
            pool.get("family") == config["family"] and
            pool.get("source_sha256") == config["source_sha256"] and
            pool.get("domain_sha256") == digest(config["domain"]) and
            pool.get("training_suite_sha256") == config["training_suite_sha256"] and
            type(pool.get("cases")) is list, "Candidate pool binding mismatch")
    original = _load(directory / "construction.json")
    expected_excluded = []
    expected_retained = []
    mandatory = {identity(x) for x in config["original_suite_inputs"] + config["training_inputs"] +
                 config["planned_prescan_inputs"] + config["protected_seed_candidates"]}
    seen = set()
    for row in pool["cases"]:
        require(type(row) is dict and set(row) == {
            "input", "input_sha256", "label", "raw_record_path", "raw_record_sha256"},
            "Candidate row changed")
        value = row["input"]
        require(valid_domain(value, config["domain"]), "Outside-domain candidate")
        key = identity(value)
        require(key == row["input_sha256"] and key not in seen, "Candidate identity changed/duplicated")
        seen.add(key)
        require(row["label"] == _expected_label(row, config), "Raw label does not reconstruct")
        reasons = []
        if key in mandatory:
            reasons.append("TRAINING_PRESCAN_OR_PROTECTED")
        if any(_minimizer_possible(value, seed) for seed in config["protected_seed_candidates"]):
            reasons.append("PINNED_DELTA_MINIMIZE_SUBSEQUENCE")
        if reasons:
            expected_excluded.append({"input": value, "input_sha256": key,
                                      "reasons": reasons, "label": row["label"]})
        else:
            expected_retained.append(row)
    counts = Counter(row["label"] for row in expected_retained)
    adequate = len(expected_retained) >= 20 and counts["PASS"] >= 5 and counts["FAIL"] >= 5
    require(original.get("schema") == "full-rq1-prospective-validation-construction-v1" and
            original.get("canonical_subject") == config["canonical_subject"] and
            original.get("family") == config["family"] and
            original.get("config_sha256") == digest(config) and
            original.get("pool_sha256") == digest(pool) and
            original.get("source_sha256") == config["source_sha256"] and
            original.get("training_suite_sha256") == config["training_suite_sha256"] and
            original.get("domain_sha256") == digest(config["domain"]) and
            original.get("excluded") == expected_excluded and
            original.get("validation") == expected_retained and
            original.get("candidate_count") == len(seen) and
            original.get("excluded_count") == len(expected_excluded) and
            original.get("validation_count") == len(expected_retained) and
            original.get("label_counts") == dict(sorted(counts.items())) and
            original.get("adequacy") == {"minimum_inputs": 20, "minimum_pass": 5,
                                         "minimum_fail": 5, "satisfied": adequate} and
            original.get("status") == ("READY_FOR_INDEPENDENT_ACCEPTANCE" if adequate else
                                       "INSUFFICIENT_VALIDATION_EVIDENCE") and
            original.get("learning_authorized") is False,
            "Construction content does not independently reconstruct")
    envelope = original.get("envelope")
    require(type(envelope) is dict and envelope.get("route") == ROUTE and
            envelope.get("schema") == "full-rq1-query-envelope-result-v1" and
            envelope.get("canonical_subject") == config["canonical_subject"] and
            envelope.get("family") == config["family"] and
            envelope.get("covered_phases") == ["original_suite", "planned_pre_scan",
                                                "protected_seed", "DeltaMinimize.find_minimize_input"] and
            envelope.get("uncovered_adaptive_phases") == ["grammar_extension",
                                                        "character_fuzzing", "HSC_fuzzing",
                                                        "secondary_delta_minimization_from_adaptive_failures"] and
            envelope.get("config_sha256") == digest(config) and
            envelope.get("pool_input_sha256") == digest([x["input"] for x in pool["cases"]]) and
            envelope.get("excluded") == [{k: v for k, v in row.items() if k != "label"}
                                          for row in expected_excluded] and
            envelope.get("retained") == [{"input": row["input"], "input_sha256": row["input_sha256"]}
                                         for row in expected_retained],
            "Envelope does not independently reconstruct")
    return {"result": "VERIFIED_CONSTRUCTION_ONLY" if adequate else
                      "VERIFIED_INSUFFICIENT_EVIDENCE", "subject": config["canonical_subject"],
            "candidate_count": len(seen), "excluded_count": len(expected_excluded),
            "validation_count": len(expected_retained), "label_counts": dict(sorted(counts.items())),
            "construction_sha256": file_sha(directory / "construction.json"),
            "file_inventory_sha256": file_sha(directory / "file_inventory.json"),
            "learning_authorized": False}

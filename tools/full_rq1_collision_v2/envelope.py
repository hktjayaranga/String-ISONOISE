"""Class-blind query envelope for pinned Grammar2Fix delta minimization.

The pinned DeltaMinimize emits order-preserving subsequences of the flattened
protected seed. Test membership against a proposed pool instead of enumerating
2**len(seed) strings. Later grammar/fuzzing queries are not covered; the live
FrozenSplit guard must remain fail closed.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path


FAMILIES = frozenset({"Codeflaws", "IntroClass Syllables", "IntroClass Checksum", "QuixBugs"})
ROUTE = "pinned-DeltaMinimize-subsequence-v1"
PINNED_DELTA_SHA256 = "8e934bdf568c65d620eeb3f6b8f4e41e43efeb6ec61367fecce39f2366965a13"


class CollisionPolicyError(ValueError):
    pass


def require(condition: bool, message: str) -> None:
    if not condition:
        raise CollisionPolicyError(message)


def canonical_bytes(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, ensure_ascii=True, allow_nan=False,
                      separators=(",", ":")).encode("utf-8")


def digest(value: object) -> str:
    return hashlib.sha256(canonical_bytes(value)).hexdigest()


def file_sha(path: str | Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def identity(value: object) -> str:
    require(type(value) in (list, tuple) and bool(value) and all(type(s) is str for s in value),
            "Input must be a nonempty list of strings")
    return hashlib.sha256(json.dumps(list(value), ensure_ascii=True,
                                   separators=(",", ":")).encode("utf-8")).hexdigest()


def valid_domain(value: object, domain: dict) -> bool:
    """The approved Stage B V4 component/transport lexical contract."""
    if type(value) not in (list, tuple) or type(domain) is not dict:
        return False
    rules = domain.get("components")
    if type(rules) is not list or len(value) != len(rules) or not rules:
        return False
    if domain.get("transport") not in {"PYTHON_TYPED_JSON", "GNU_ECHO_ONE_ARGUMENT"}:
        return False
    for part, rule in zip(value, rules):
        if type(part) is not str or type(rule) is not dict:
            return False
        if set(rule) != {"min_length", "max_length", "alphabet", "first_alphabet"}:
            return False
        lo, hi = rule["min_length"], rule["max_length"]
        if type(lo) is not int or type(hi) is not int or lo < 0 or hi < lo or not lo <= len(part) <= hi:
            return False
        if type(rule["alphabet"]) is not str or type(rule["first_alphabet"]) is not str:
            return False
        if any(ord(c) >= 128 or c not in rule["alphabet"] for c in part):
            return False
        if part and part[0] not in rule["first_alphabet"]:
            return False
        if domain["transport"] == "GNU_ECHO_ONE_ARGUMENT" and any(c in "\n\r\0-" for c in part):
            return False
        if len(rules) > 1 and "_" in part:
            return False
    return True


def flatten_seed(seed: list[str] | tuple[str, ...]) -> tuple[str, bool]:
    identity(seed)
    return (seed[0], False) if len(seed) == 1 else ("_".join(seed), True)


def _upstream_decodes(raw: str, multiple_inputs: bool) -> tuple[str, ...]:
    parts = raw.split("_")
    if multiple_inputs and len(parts) == 1:
        parts.append("")
    return tuple(parts)


def _is_subsequence(candidate: str, source: str) -> bool:
    pos = 0
    for char in source:
        if pos < len(candidate) and candidate[pos] == char:
            pos += 1
    return pos == len(candidate)


def minimizer_may_query(value: list[str] | tuple[str, ...], seed: list[str] | tuple[str, ...]) -> bool:
    """Exact pool-membership over-approximation for ddmin's deletion queries.

    The special second witness covers the pinned multiple-input append-empty
    branch when no underscore remains after deletion.
    """
    identity(value)
    raw_seed, multi = flatten_seed(seed)
    joined = "_".join(value)
    witnesses = [joined]
    if multi and len(value) == 2 and value[1] == "":
        witnesses.append(value[0])
    return any(_upstream_decodes(raw, multi) == tuple(value) and
               _is_subsequence(raw, raw_seed) for raw in witnesses)


def validate_config(config: dict) -> None:
    require(type(config) is dict and set(config) == {
        "schema", "canonical_subject", "family", "source_paths", "source_sha256",
        "training_suite_path", "training_suite_sha256",
        "upstream_delta_path", "upstream_delta_sha256", "domain", "output_contract", "training_inputs",
        "protected_seed_candidates", "planned_prescan_inputs", "original_suite_inputs"},
            "Envelope config fields changed")
    require(config["schema"] == "full-rq1-query-envelope-v1" and
            type(config["canonical_subject"]) is str and bool(config["canonical_subject"]) and
            config["family"] in FAMILIES, "Wrong envelope subject or family")
    expected_output = ("C_FULL_STDOUT" if config["family"] != "QuixBugs" else
                       "PYTHON_BOOL" if config["canonical_subject"] ==
                       "QuixBugs/is_valid_parenthesization" else "PYTHON_TYPED_JSON")
    require(config["output_contract"] == expected_output, "Wrong subject output contract")
    require(type(config["source_sha256"]) is dict and set(config["source_sha256"]) == {"buggy", "golden"},
            "Source bindings missing")
    require(type(config["source_paths"]) is dict and set(config["source_paths"]) == {"buggy", "golden"},
            "Source paths missing")
    for name in ("buggy", "golden"):
        path = Path(config["source_paths"][name])
        require(path.is_absolute() and path.is_file() and not path.is_symlink() and
                file_sha(path) == config["source_sha256"][name], "Source fingerprint changed")
    suite = Path(config["training_suite_path"])
    require(suite.is_absolute() and suite.is_file() and not suite.is_symlink() and
            file_sha(suite) == config["training_suite_sha256"], "Suite fingerprint changed")
    delta = Path(config["upstream_delta_path"])
    require(delta.is_absolute() and delta.is_file() and not delta.is_symlink() and
            config["upstream_delta_sha256"] == PINNED_DELTA_SHA256 and
            file_sha(delta) == PINNED_DELTA_SHA256, "Pinned minimizer changed")
    training = config["training_inputs"]
    seeds = config["protected_seed_candidates"]
    prescan = config["planned_prescan_inputs"]
    original = config["original_suite_inputs"]
    require(type(training) is list and bool(training) and type(seeds) is list and bool(seeds) and
            type(prescan) is list and type(original) is list and bool(original),
            "Original/training/seed/pre-scan lists missing")
    for group in (training, seeds, prescan, original):
        require(all(valid_domain(x, config["domain"]) for x in group), "Input outside approved domain")
        ids = [identity(x) for x in group]
        require(len(ids) == len(set(ids)), "Duplicate configured input")
    training_ids = {identity(x) for x in training}
    # Use every training input as a possible seed regardless of its true label.
    # This is conservative and prevents labels/seed-selection outcomes from
    # determining the validation envelope.
    require({identity(x) for x in seeds} == training_ids,
            "Envelope must cover every training input as a possible seed")
    require({identity(x) for x in prescan} == training_ids,
            "Planned pre-scan must cover the complete training inventory")
    require(training_ids <= {identity(x) for x in original},
            "Training input absent from original-suite inventory")


def derive_exclusions(config: dict, pool_inputs: list[list[str]]) -> dict:
    """Pure construction. Neither labels nor execution outcomes are accepted."""
    validate_config(config)
    require(type(pool_inputs) is list, "Candidate pool must be a list")
    require(all(valid_domain(x, config["domain"]) for x in pool_inputs),
            "Invalid candidate pool input")
    pool_ids = [identity(x) for x in pool_inputs]
    require(len(pool_ids) == len(set(pool_ids)), "Duplicate candidate-pool identity")
    mandatory = {identity(x) for x in config["original_suite_inputs"] + config["training_inputs"] +
                 config["planned_prescan_inputs"] + config["protected_seed_candidates"]}
    excluded = []
    retained = []
    for value, key in zip(pool_inputs, pool_ids):
        reasons = []
        if key in mandatory:
            reasons.append("TRAINING_PRESCAN_OR_PROTECTED")
        if any(minimizer_may_query(value, seed) for seed in config["protected_seed_candidates"]):
            reasons.append("PINNED_DELTA_MINIMIZE_SUBSEQUENCE")
        row = {"input": list(value), "input_sha256": key}
        if reasons:
            excluded.append({**row, "reasons": reasons})
        else:
            retained.append(row)
    return {
        "schema": "full-rq1-query-envelope-result-v1", "route": ROUTE,
        "canonical_subject": config["canonical_subject"], "family": config["family"],
        "config_sha256": digest(config), "pool_input_sha256": digest(pool_inputs),
        "covered_phases": ["original_suite", "planned_pre_scan", "protected_seed",
                           "DeltaMinimize.find_minimize_input"],
        "uncovered_adaptive_phases": ["grammar_extension", "character_fuzzing", "HSC_fuzzing",
                                      "secondary_delta_minimization_from_adaptive_failures"],
        "excluded": excluded, "retained": retained,
    }

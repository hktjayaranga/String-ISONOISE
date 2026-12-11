"""Fail-closed contracts for a future, separately approved validation campaign.

This module contains no approval, default resource policy, or executable manifest.
All file paths and hashes are checked before an attempt may be created.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import string
from dataclasses import dataclass
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[2]
PACKAGE = Path(__file__).resolve().parent
CAMPAIGN = "FULL_RQ1_VALIDATION_COLLECTION_V1"
STRICT_BOOLEAN_SUBJECT = "QuixBugs/is_valid_parenthesization"
TRANCHE = ROOT / "assessments/full-rq1-stage-a-v2-approval-20261107/FULL_RQ1_VALIDATION_INITIAL_RANKED_TRANCHE_20_PENDING.json"
STATIC_REVIEW = ROOT / "assessments/full-rq1-validation-preparation-review-v1-20261107/FULL_RQ1_STATIC_SOURCE_REVIEW_20_v1.json"
STAGE_A_APPROVAL = ROOT / "assessments/full-rq1-stage-a-v2-approval-20261107/FULL_RQ1_STAGE_A_V2_RESEARCHER_APPROVAL.json"
PREPARATION_APPROVAL = ROOT / "assessments/full-rq1-validation-preparation-review-v1-20261107/FULL_RQ1_VALIDATION_PREPARATION_RESEARCHER_APPROVAL_v1.json"
BOUND_SHA256 = {
    TRANCHE: "2d1452539da6105a14dd070b406d3e2049645149857350f43ce00052e35ffae2",
    STATIC_REVIEW: "c504a9dc348559780ae404fae16ac9190e73257811bed56197d733c3d06ceebb",
    STAGE_A_APPROVAL: "eb82c6b7323b1610e6e42281cb0c841af35c40fed829f1db94d10c07b89e3846",
    PREPARATION_APPROVAL: "de68262ff2e140dc93b16701564aca16246775d8c438adf2e9375ee6556521eb",
}
IMPLEMENTATION_FILES = (
    "__init__.py", "contract.py", "execution.py", "python_worker.py",
    "collector.py", "verifier.py", "cli.py",
)
OUTCOMES = frozenset({
    "DEFINED_PASS", "DEFINED_FAIL", "INVALID_INPUT", "UNDEFINED_EXECUTION",
    "CRASH", "TIMEOUT", "INCONCLUSIVE",
})
SEMANTIC = frozenset({"DEFINED_PASS", "DEFINED_FAIL"})
FINAL_FRONTIER = frozenset({"RQ1_ELIGIBLE", "INELIGIBLE_PREEXECUTION", "INSUFFICIENT_VALIDATION"})
SAFE_STATIC = "DOMAIN_PLAUSIBLE_UNVERIFIED"
HEX64 = re.compile(r"[0-9a-f]{64}\Z")
ATTEMPT_ID = re.compile(r"[a-z0-9][a-z0-9_-]{0,63}\Z")


class ContractError(RuntimeError):
    """A missing or altered scientific/authorization binding."""


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ContractError(message)


def sha256(path: Path | str) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def json_bytes(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode("utf-8")


def input_bytes(value: tuple[str, ...] | list[str]) -> bytes:
    require(isinstance(value, (tuple, list)) and all(type(v) is str for v in value), "Input must be strings")
    return json.dumps(list(value), ensure_ascii=True, separators=(",", ":")).encode("utf-8")


def input_sha256(value: tuple[str, ...] | list[str]) -> str:
    return hashlib.sha256(input_bytes(value)).hexdigest()


def load_json(path: Path | str, expected_sha256: str | None = None) -> dict:
    path = Path(path)
    require(path.is_file(), f"Missing bound JSON: {path}")
    if expected_sha256 is not None:
        require(HEX64.fullmatch(expected_sha256) is not None, "Malformed SHA-256 binding")
        require(sha256(path) == expected_sha256, f"SHA-256 mismatch: {path}")
    value = json.loads(path.read_text(encoding="utf-8"))
    require(type(value) is dict, f"Expected JSON object: {path}")
    return value


def checked_path(path: str, expected_sha256: str) -> Path:
    require(type(path) is str and type(expected_sha256) is str, "Path and digest required")
    p = Path(path)
    require(p.is_absolute() and p.is_file(), f"Unsafe or missing file: {p}")
    require(sha256(p) == expected_sha256, f"Source fingerprint mismatch: {p}")
    return p


def suite_sha256(row: dict) -> str:
    target = Path(row["original_test_suite_path"])
    require(target.is_absolute() and target.exists() and not target.is_symlink(), "Missing original suite")
    if row["benchmark_family"] == "QuixBugs":
        return sha256(target)
    require(target.is_dir(), "C original suite must be a directory")
    inputs = [p for p in target.iterdir() if p.is_file() and p.name.endswith("in") and "_" not in p.name]
    require(bool(inputs), "Original suite has no inputs")
    digest = hashlib.sha256()
    for inp, out in sorted((p, p.with_name(p.name.replace("in", "out"))) for p in inputs):
        for part in (inp, out):
            require(part.is_file() and not part.is_symlink(), f"Missing original suite case: {part}")
            digest.update(str(part).encode("utf-8"))
            digest.update(b"\0")
            digest.update(bytes.fromhex(sha256(part)))
    return digest.hexdigest()


def original_inputs(row: dict) -> list[tuple[str, ...]]:
    path = Path(row["original_test_suite_path"])
    if row["benchmark_family"] == "QuixBugs":
        values = []
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                case = json.loads(line)
                require(type(case) is list and len(case) == 2, "Malformed QuixBugs original case")
                values.append(tuple(case[0]))
        return values
    values = []
    for inp in sorted(path.iterdir()):
        if inp.is_file() and inp.name.endswith("in") and "_" not in inp.name:
            values.append((inp.read_text(encoding="utf-8").rstrip("\n"),))
    return values


def domain_for(family: str, rank: int) -> dict | None:
    """Exact Stage-A proposed lexical domains. Other ranks fail closed in v1."""
    letters = string.ascii_lowercase + string.ascii_uppercase
    alnum = letters + string.digits
    if family == "IntroClass Syllables" and rank in (1, 4, 5, 7, 8):
        return {"components": [{"min_length": 1, "max_length": 10 if rank == 4 else 18,
                                "alphabet": letters + " ", "first_alphabet": letters}],
                "transport": "GNU_ECHO_ONE_ARGUMENT"}
    if family == "IntroClass Checksum" and rank in (3, 4, 7, 8):
        if rank == 3:
            return {"components": [{"min_length": 1, "max_length": 2,
                                    "alphabet": string.digits, "first_alphabet": string.digits}],
                    "transport": "GNU_ECHO_ONE_ARGUMENT"}
        return {"components": [{"min_length": 1, "max_length": 32,
                                "alphabet": alnum + " ", "first_alphabet": alnum}],
                "transport": "GNU_ECHO_ONE_ARGUMENT"}
    if family == "QuixBugs" and rank in (1, 2, 3, 4):
        bound = {1: 20, 2: 8, 3: 4, 4: 3}[rank]
        alphabet = "()" if rank == 1 else "abc"
        return {"components": [{"min_length": 0, "max_length": bound,
                                "alphabet": alphabet, "first_alphabet": alphabet}
                               for _ in range(1 if rank == 1 else 2)],
                "transport": "PYTHON_TYPED_JSON"}
    return None


def validate_input(value: tuple[str, ...], domain: dict) -> bool:
    components = domain["components"]
    if len(value) != len(components):
        return False
    for item, rule in zip(value, components):
        if type(item) is not str or not rule["min_length"] <= len(item) <= rule["max_length"]:
            return False
        if any(ord(ch) >= 128 or ch not in rule["alphabet"] for ch in item):
            return False
        if item and item[0] not in rule["first_alphabet"]:
            return False
        if domain["transport"] == "GNU_ECHO_ONE_ARGUMENT" and any(ch in "\n\r\0-" for ch in item):
            return False
        if len(components) > 1 and "_" in item:
            return False
    return True


def generate(identity: str, index: int, domain: dict) -> tuple[str, ...]:
    require(type(index) is int and 0 <= index < 500, "Proposal index outside frozen bound")
    require(type(identity) is str and bool(identity), "Canonical identity required")
    block = 0
    buffer = bytearray()

    def draw() -> int:
        nonlocal block
        if not buffer:
            seed = f"full-rq1-validation-v1\n{identity}\n{index}\n{block}".encode("utf-8")
            buffer.extend(hashlib.sha256(seed).digest())
            block += 1
        return buffer.pop(0)

    result = []
    for component in domain["components"]:
        low, high = component["min_length"], component["max_length"]
        require(0 <= low <= high <= 255, "Invalid domain length")
        length = low + draw() % (high - low + 1)
        chars = []
        for position in range(length):
            alphabet = component["first_alphabet"] if position == 0 else component["alphabet"]
            require(bool(alphabet), "Empty domain alphabet")
            chars.append(alphabet[draw() % len(alphabet)])
        result.append("".join(chars))
    value = tuple(result)
    require(validate_input(value, domain), "Generator/domain inconsistency")
    return value


def _positive_number(value: Any, field: str) -> float:
    require(type(value) in (int, float) and math.isfinite(value) and value > 0, f"Invalid {field}")
    return float(value)


def validate_resources(resources: dict) -> None:
    require(type(resources) is dict, "Missing resource policy")
    numeric = ("per_call_wall_seconds", "compiler_wall_seconds", "whole_attempt_seconds",
               "kill_grace_seconds", "address_space_bytes", "output_cap_bytes",
               "file_cap_bytes", "aggregate_memory_bytes", "max_pids",
               "call_cpu_soft_seconds", "call_cpu_hard_seconds",
               "compiler_cpu_soft_seconds", "compiler_cpu_hard_seconds")
    require(set(resources) == set(numeric) | {"cgroup_path"}, "Resource policy fields changed")
    for key in numeric:
        _positive_number(resources[key], key)
    integer = ("address_space_bytes", "output_cap_bytes", "file_cap_bytes", "aggregate_memory_bytes",
               "max_pids", "call_cpu_soft_seconds", "call_cpu_hard_seconds",
               "compiler_cpu_soft_seconds", "compiler_cpu_hard_seconds")
    require(all(type(resources[key]) is int for key in integer), "Byte, pid and CPU limits must be integers")
    require(resources["call_cpu_soft_seconds"] < resources["call_cpu_hard_seconds"], "CPU soft/hard order")
    require(resources["compiler_cpu_soft_seconds"] < resources["compiler_cpu_hard_seconds"], "Compiler CPU order")
    require(resources["per_call_wall_seconds"] < resources["whole_attempt_seconds"], "Whole-attempt deadline too small")
    require(type(resources["cgroup_path"]) is str and Path(resources["cgroup_path"]).is_absolute(), "Dedicated cgroup path required")


def verify_cgroup(resources: dict) -> None:
    cgroup = Path(resources["cgroup_path"])
    require(cgroup.is_dir() and not cgroup.is_symlink(), "Dedicated cgroup absent")
    for name, limit in (("memory.max", resources["aggregate_memory_bytes"]), ("pids.max", resources["max_pids"])):
        value = (cgroup / name).read_text().strip()
        require(value.isdigit() and 0 < int(value) <= int(limit), f"Unbounded or mismatched cgroup {name}")
    require((cgroup / "cgroup.procs").read_text().strip() == "", "Dedicated cgroup already contains processes")
    require((cgroup / "cgroup.kill").is_file(), "Whole-cgroup cleanup is unavailable")


@dataclass(frozen=True)
class AuthorizedContext:
    manifest_path: Path
    authorization_path: Path
    manifest: dict
    authorization: dict
    subject: dict
    exclusion_hashes: frozenset[str]
    attempt_path: Path


def authorize(manifest_path: Path | str, authorization_path: Path | str, identity: str, attempt_id: str) -> AuthorizedContext:
    """Validate every binding before creating any output or launching a child."""
    for path, digest in BOUND_SHA256.items():
        require(sha256(path) == digest, f"Historical RQ1 binding changed: {path}")
    manifest_path, authorization_path = Path(manifest_path), Path(authorization_path)
    manifest = load_json(manifest_path)
    authorization = load_json(authorization_path)
    require(manifest.get("schema_version") == "1.0" and manifest.get("campaign") == CAMPAIGN, "Wrong campaign manifest")
    require(manifest.get("status") == "APPROVED_FOR_EXECUTABLE_COLLECTION", "Manifest not executable-approved")
    require(authorization.get("schema_version") == "1.0" and authorization.get("campaign") == CAMPAIGN, "Wrong campaign authorization")
    require(authorization.get("status") == "APPROVED_EXECUTABLE_COLLECTION", "Researcher executable approval missing")
    require(authorization.get("manifest_sha256") == sha256(manifest_path), "Approval/manifest mismatch")
    require(type(authorization.get("researcher_name")) is str and bool(authorization["researcher_name"].strip()), "Researcher name missing")
    require(type(authorization.get("review_date")) is str and re.fullmatch(r"\d{4}-\d{2}-\d{2}", authorization["review_date"]), "Review date missing")
    require(authorization.get("confirmation") == manifest.get("required_researcher_confirmation") and
            type(authorization.get("confirmation")) is str and bool(authorization["confirmation"]), "Exact researcher confirmation missing")
    require(type(identity) is str and type(attempt_id) is str and ATTEMPT_ID.fullmatch(attempt_id), "Invalid identity/attempt ID")
    subjects = manifest.get("subjects")
    require(type(subjects) is list and subjects and len({x.get("canonical_identity") for x in subjects}) == len(subjects), "Invalid permitted subject list")
    permitted = authorization.get("permitted_subjects")
    require(type(permitted) is list and len(permitted) == len(subjects) and
            set(permitted) == {x["canonical_identity"] for x in subjects}, "Authorization subject scope mismatch")
    subject = next((x for x in subjects if x["canonical_identity"] == identity), None)
    require(subject is not None and subject.get("attempt_id") == attempt_id, "Unauthorized subject or attempt")
    require(set(manifest.get("implementation_sha256", {})) == set(IMPLEMENTATION_FILES), "Implementation list mismatch")
    for name, digest in manifest["implementation_sha256"].items():
        require(sha256(PACKAGE / name) == digest, f"Implementation changed: {name}")
    resources = manifest.get("resources")
    validate_resources(resources)
    verify_cgroup(resources)
    root = Path(manifest.get("output_root", ""))
    require(root.is_absolute() and root.parent == ROOT / "data" and
            root.name.startswith("full-rq1-validation-") and not root.is_symlink(), "Unauthorized output root")
    require(authorization.get("output_root") == str(root), "Output namespace not approved")
    attempt = root / attempt_id
    require(not attempt.exists() and not attempt.is_symlink(), "Create-only attempt already exists")
    tranche = load_json(TRANCHE, BOUND_SHA256[TRANCHE])
    review = load_json(STATIC_REVIEW, BOUND_SHA256[STATIC_REVIEW])
    ranked = next((x for x in tranche["initial_tranche_candidates"] if x["canonical_identity"] == identity), None)
    static = next((x for x in review["candidate_reviews"] if x["canonical_identity"] == identity), None)
    require(ranked is not None and static is not None, "Subject outside ranked review tranche")
    require(static["static_review_category"] == SAFE_STATIC, "Static source/semantic risk is not cleared in v1")
    for key in ("benchmark_family", "rank_in_family", "ranking_sha256", "buggy_program_path", "buggy_sha256",
                "golden_program_path", "golden_sha256", "original_test_suite_path", "original_test_suite_sha256"):
        require(subject.get(key) == ranked[key], f"Subject binding changed: {key}")
    proposed = domain_for(subject["benchmark_family"], subject["rank_in_family"])
    require(proposed is not None and subject.get("domain") == proposed, "Proposed source domain changed")
    checked_path(subject["buggy_program_path"], subject["buggy_sha256"])
    checked_path(subject["golden_program_path"], subject["golden_sha256"])
    require(suite_sha256(subject) == subject["original_test_suite_sha256"], "Original suite changed")
    if identity == STRICT_BOOLEAN_SUBJECT:
        training_path = manifest.get("training_only_suite_snapshot_path")
        training_sha = manifest.get("training_only_suite_snapshot_sha256")
        require(type(training_path) is str and type(training_sha) is str and
                training_sha == subject["original_test_suite_sha256"],
                "Training-only suite binding missing or differs from original suite")
        checked_path(training_path, training_sha)
    if subject["benchmark_family"] == "QuixBugs":
        runtime = subject.get("python_execution")
        require(type(runtime) is dict and set(runtime) == {"interpreter_path", "interpreter_sha256"}, "Python runtime binding missing")
        checked_path(runtime["interpreter_path"], runtime["interpreter_sha256"])
        require(subject.get("python_function") == identity.split("/", 1)[1], "Python function identity changed")
        if identity == STRICT_BOOLEAN_SUBJECT:
            require(subject.get("python_return_type") == "bool", "Strict Boolean return contract missing")
    else:
        compiler = subject.get("c_execution")
        require(type(compiler) is dict and set(compiler) == {"compiler_path", "compiler_sha256", "normal_flags", "diagnostic_flags"}, "C compiler binding missing")
        checked_path(compiler["compiler_path"], compiler["compiler_sha256"])
        require(type(compiler["normal_flags"]) is list and type(compiler["diagnostic_flags"]) is list and
                all(type(flag) is str for flags in (compiler["normal_flags"], compiler["diagnostic_flags"]) for flag in flags),
                "Compiler flags malformed")
        require("-fsanitize=address,undefined" in compiler["diagnostic_flags"] and
                "-fno-sanitize-recover=all" in compiler["diagnostic_flags"], "Diagnostic compiler flags missing")
    decision = load_json(subject["source_decision_path"], subject["source_decision_sha256"])
    require(decision.get("canonical_identity") == identity and decision.get("status") == "CLEARED_FOR_COLLECTION" and
            decision.get("domain_sha256") == hashlib.sha256(json_bytes(proposed)).hexdigest() and
            decision.get("buggy_sha256") == subject["buggy_sha256"] and
            decision.get("golden_sha256") == subject["golden_sha256"], "Source decision incomplete or mismatched")
    if identity == STRICT_BOOLEAN_SUBJECT:
        require(decision.get("python_return_type") == "bool", "Source decision lacks strict Boolean contract")
    frontier = load_json(subject["frontier_path"], subject["frontier_sha256"])
    require(frontier.get("campaign") == CAMPAIGN and frontier.get("benchmark_family") == subject["benchmark_family"], "Wrong rank-frontier record")
    predecessors = sorted((x for x in tranche["initial_tranche_candidates"]
                           if x["benchmark_family"] == subject["benchmark_family"] and
                           x["rank_in_family"] < subject["rank_in_family"]), key=lambda x: x["rank_in_family"])
    prior = frontier.get("prior_decisions")
    require(type(prior) is list and len(prior) == len(predecessors), "Incomplete rank frontier")
    for expected, actual in zip(predecessors, prior):
        require(actual.get("canonical_identity") == expected["canonical_identity"] and
                actual.get("status") in FINAL_FRONTIER and
                type(actual.get("evidence_sha256")) is str and HEX64.fullmatch(actual["evidence_sha256"]) and
                type(actual.get("evidence_path")) is str,
                "Higher-ranked candidate is unresolved")
        require(sha256(actual["evidence_path"]) == actual["evidence_sha256"], "Rank-frontier evidence changed")
    exclusions = load_json(subject["exclusions_path"], subject["exclusions_sha256"])
    require(exclusions.get("canonical_identity") == identity, "Wrong exclusion set")
    for key in ("original_suite_inputs", "training_inputs", "prescan_inputs", "protected_inputs"):
        require(type(exclusions.get(key)) is list and all(type(v) is list and all(type(s) is str for s in v) for v in exclusions[key]), f"Malformed {key}")
    original = {input_sha256(x) for x in original_inputs(subject)}
    declared = {input_sha256(x) for x in exclusions["original_suite_inputs"]}
    require(original == declared, "Original suite collision set incomplete")
    protected = {input_sha256(x) for x in exclusions["protected_inputs"]}
    require(subject.get("protected_failing_input_sha256") in protected and len(protected) >= 1, "Protected failing input not bound")
    require(exclusions["training_inputs"] and exclusions["prescan_inputs"], "Training/pre-scan identity sets missing")
    if identity == STRICT_BOOLEAN_SUBJECT:
        ordered = [list(value) for value in original_inputs(subject)]
        require(len(ordered) == 3 and exclusions["original_suite_inputs"] == ordered and
                exclusions["training_inputs"] == ordered and exclusions["prescan_inputs"] == ordered and
                exclusions["protected_inputs"] == [["(("]],
                "Frozen three-case training/pre-scan/protected exclusions changed")
    receipt = load_json(subject["prescan_isolation_receipt_path"], subject["prescan_isolation_receipt_sha256"])
    require(receipt.get("canonical_identity") == identity and receipt.get("status") == "VERIFIED" and
            receipt.get("exclusions_sha256") == subject["exclusions_sha256"] and
            receipt.get("training_only_prescan") is True, "Training-only pre-scan not independently verified")
    if identity == STRICT_BOOLEAN_SUBJECT:
        require(receipt.get("receipt_type") == "PRE_COLLECTION_TRAINING_ONLY_CONFIGURATION_VERIFICATION" and
                receipt.get("actual_prescan_executed") is False and
                receipt.get("live_c3_worker_route_verified") is False and
                receipt.get("training_only_suite_snapshot_path") == training_path and
                receipt.get("training_only_suite_snapshot_sha256") == training_sha,
                "Configuration-only pre-scan receipt scope changed")
    excluded = frozenset(input_sha256(x) for key in
                         ("original_suite_inputs", "training_inputs", "prescan_inputs", "protected_inputs")
                         for x in exclusions[key])
    return AuthorizedContext(manifest_path, authorization_path, manifest, authorization, subject, excluded, attempt)

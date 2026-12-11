"""Read-only foundation for a future, separately authorized reserved-final worker.

There is no CLI, worker import, subject dispatch, or receipt writer here. A future
worker must repeat the production preflight immediately before dispatch and bind
its own reviewed code and researcher execution approval. Preparation approval is
never an execution credential.
"""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import sys

from string_isonoise.exceptions import ConfigurationError
from string_isonoise.experiment.runner import fingerprint, source_identity
from string_isonoise.evaluation.clean_validation import validate_acceptance_config
from tools.stage5 import audit_revised_final_preparation as independent
from tools.stage5 import revised_final_preparation as preparation
from tools.stage5 import revised_final_protocol_gate as gate


ROOT = Path(__file__).resolve().parents[2]
PACKAGE = ROOT / "results/stage5/g2f600/revised-reserved-final-preparation"
PROTOCOL = ROOT / "docs/protocol-records/REVISED_RESERVED_FINAL_PROTOCOL_30_REPETITIONS_REVIEW_READY_DRAFT.md"
SUCCESSOR_APPROVAL = preparation.SUCCESSOR_PREPARATION_APPROVAL
PINNED_SHA256 = {
    "protocol": "2b20e09d93738759a370604e27c47ef05ff98a816c42cb605ea4e19bce5589af",
    "successor_approval": "61bee69a8d154f98efa03c200ad36848334ae4f49d5a9d98e88f5cb3231d8f64",
    "plan": "fac23b2f38da175a7e3236d47bbf1959965e2e4296ce3da136b13997ad9eac6d",
    "index": "48d403cdbb66e102c9596c7e4bafe974b29ca2e5224567d2fa303fb905f70edf",
    "preparation_code": "8a97448c51072e14acd954abdc8bbb24e65362a52c394fd365880733204d25f9",
    "independent_auditor_code": "253b229792818a855f7ab7ed0c5ee8b72afd48d38423a9bd27bb5211233a4c59",
    "phase1_gate_code": "25288b1d085cd69e78f0c6ad6741a3ac2ece1446f4bca3f30503c5edb683a7a1",
}
DEVELOPMENT_SOURCE_IDENTITY = "a14e42ca6dffc19abd9e537642ba1c6daa6fb99fea24b66aa14824e9a170567d"
CONDITIONS = ("NC", "RND", "SISON", "FULL")
CLEAN_ACCEPTANCE = {"policy": "per_class_min_f1", "min_f1": {"Pass": 0.50, "Fail": 0.50}}
REQUIRED_TERMINAL_ARTIFACTS = ("settings.json", "worker.log", "result.json", "receipt.json")
REQUIRED_COMPLETED_ARTIFACTS = (
    "validation.jsonl", "NC.jsonl", "RND.jsonl", "SISON.jsonl", "FULL.jsonl",
    "trace.json", "confirmed_noise.json", "verified_cache.json", "random_selected.json",
)


def _require(ok: bool, message: str) -> None:
    if not ok:
        raise ConfigurationError(message)


def _regular_bytes(path: Path) -> bytes:
    return gate._regular_bytes(path)


def _pinned_bytes(path: Path, expected: str) -> bytes:
    raw = _regular_bytes(path)
    _require(sha256(raw).hexdigest() == expected, f"Pinned final evidence changed: {path}")
    return raw


def _strict_json(raw: bytes, path: Path) -> dict:
    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=gate._unique_pairs,
                           parse_constant=gate._reject_json_constant)
    except (UnicodeError, ValueError) as exc:
        raise ConfigurationError(f"Malformed final preparation JSON: {path}") from exc
    _require(isinstance(value, dict), f"Invalid final preparation JSON: {path}")
    return value


def _pinned_code_and_approval() -> str:
    paths = {
        "protocol": PROTOCOL,
        "successor_approval": SUCCESSOR_APPROVAL,
        "preparation_code": Path(preparation.__file__),
        "independent_auditor_code": Path(independent.__file__),
        "phase1_gate_code": Path(gate.__file__),
        "plan": PACKAGE / "experiment-plan.json",
        "index": PACKAGE / "package-index.json",
    }
    for name, path in paths.items():
        _pinned_bytes(path, PINNED_SHA256[name])
    _require(source_identity() == DEVELOPMENT_SOURCE_IDENTITY,
             "Frozen scientific source identity changed")
    approved = preparation.require_preparation_approval()
    independently_approved = independent.require_preparation_approval_independent()
    _require(approved == independently_approved == PINNED_SHA256["successor_approval"],
             "Final preparation authorization differs")
    return approved


@dataclass(frozen=True)
class VerifiedPackage:
    """A read-only planning snapshot; never an execution authorization token."""

    plan: dict
    index: dict
    subject_bindings: dict
    audit: dict
    root: Path


def _manifest_path(root: Path, relative: str) -> Path:
    _require(isinstance(relative, str) and relative.startswith("noise-manifests/") and
             len(Path(relative).parts) == 2 and not Path(relative).is_absolute() and
             Path(relative).parts[1].endswith(".json"), "Unsafe final manifest path")
    path = root / relative
    _require(path.parent == root / "noise-manifests", "Manifest escaped package")
    return path


def _check_package_snapshot(plan: dict, index: dict, audit: dict, root: Path,
                            subject_bindings: dict, approved_final_subjects: list, *,
                            expected_subjects: int = 44,
                            expected_rates: tuple = (0.05, 0.10, 0.20),
                            expected_seeds: tuple = tuple(101 * i for i in range(1, 31)),
                            expected_units: int = 3960, expected_prepared: int = 3947,
                            expected_infeasible: int = 13) -> None:
    """Check contract-critical structure; independent.audit_approved_package checks science."""
    _require(audit.get("verdict") == "PASS" and audit.get("planned_units") == expected_units and
             audit.get("prepared_manifests") == expected_prepared and
             audit.get("infeasible_units") == expected_infeasible and
             audit.get("package_index_sha256") == PINNED_SHA256["index"] and
             audit.get("execution_authorized") is False,
             "Independent final preparation audit is incomplete")
    config = plan.get("configuration")
    _require(isinstance(config, dict) and config.get("N") == 30 and config.get("D") == 22 and
             config.get("conditions") == list(CONDITIONS) and
             config.get("noise_rates") == list(expected_rates) and
             config.get("seeds") == list(expected_seeds) and
             config.get("repetitions") == len(expected_seeds) and
             config.get("planned_units") == expected_units and
             config.get("whole_unit_timeout_seconds") == 900 and
             config.get("oracle_execution_timeout_seconds") == 2 and
             config.get("c_kill_grace_seconds") == 2 and
             isinstance(config.get("final_subjects"), list) and
             all(isinstance(subject, str) for subject in config["final_subjects"]) and
             len(config["final_subjects"]) == expected_subjects and
             len(set(config["final_subjects"])) == expected_subjects and
             isinstance(approved_final_subjects, list) and
             len(approved_final_subjects) == expected_subjects and
             set(config["final_subjects"]) == set(approved_final_subjects) and
             set(config["final_subjects"]) <= set(subject_bindings),
             "Frozen final configuration differs")
    units = plan.get("units")
    _require(plan.get("planned_units") == expected_units and isinstance(units, list) and
             len(units) == expected_units and
             len({u["unit_id"] for u in units}) == expected_units and
             index.get("execution_authorized") is False and
             index.get("planned_units") == expected_units and
             index.get("plan_sha256") == PINNED_SHA256["plan"] and
             index.get("preparation_approval_sha256") == PINNED_SHA256["successor_approval"] and
             index.get("preparation_code_sha256") == PINNED_SHA256["preparation_code"],
             "Final plan or index identity differs")
    manifest_index = index.get("manifest_sha256")
    _require(isinstance(manifest_index, dict), "Missing final manifest index")
    expected_keys = {
        (subject, rate, repetition, seed)
        for subject in config["final_subjects"]
        for rate in config["noise_rates"]
        for repetition, seed in enumerate(config["seeds"], 1)
    }
    actual_keys = {
        (u["subject_key"], u["requested_rate"], u["repetition_index"], u["base_seed"])
        for u in units
    }
    _require(len(actual_keys) == expected_units and actual_keys == expected_keys,
             "Final subject, rate, repetition or seed grid changed")
    prepared, infeasible, expected_paths = 0, 0, set()
    for unit in units:
        _require(unit.get("N") == 30 and unit.get("D") == 22 and
                 unit.get("conditions") == list(CONDITIONS) and
                 unit.get("subject_key") in subject_bindings and
                 unit.get("approved_protocol_sha256") == PINNED_SHA256["protocol"] and
                 unit.get("historical_watchdog_sha256") ==
                 preparation.HISTORICAL_WATCHDOG["watchdog_sha256"] and
                 unit.get("live_watchdog_sha256") ==
                 preparation.LIVE_WATCHDOG["watchdog_sha256"] and
                 unit.get("whole_unit_timeout_seconds") == 900 and
                 unit.get("oracle_execution_timeout_seconds") == 2 and
                 unit.get("c_kill_grace_seconds") == 2,
                 "Final unit scientific settings differ")
        relative = unit.get("manifest_path")
        path = _manifest_path(root, relative)
        if unit.get("manifest_status") == "PREPARED":
            prepared += 1
            _require(unit.get("execution_eligible") is True and
                     unit.get("unit_output") == "raw/" + unit["unit_id"] and
                     unit.get("infeasible_reason") is None and
                     manifest_index.get(relative) == unit.get("manifest_sha256") and
                     relative not in expected_paths and
                     sha256(_regular_bytes(path)).hexdigest() == unit["manifest_sha256"],
                     "Runnable final manifest differs from audited plan")
            expected_paths.add(relative)
        elif unit.get("manifest_status") == "INFEASIBLE_NOISE":
            infeasible += 1
            _require(unit.get("execution_eligible") is False and
                     unit.get("unit_output") is None and
                     unit.get("manifest_sha256") is None and
                     isinstance(unit.get("infeasible_reason"), str) and
                     bool(unit["infeasible_reason"]) and relative not in manifest_index and
                     not path.exists() and not path.is_symlink(),
                     "Infeasible final unit became runnable or lost its reason")
        else:
            raise ConfigurationError("Unknown final preparation unit status")
    _require(prepared == expected_prepared and infeasible == expected_infeasible and
             set(manifest_index) == expected_paths,
             "Final preparation accounting differs from the pinned package")


def verify_prepared_package() -> VerifiedPackage:
    """Production read-only preflight. It never grants execution or writes a file."""
    _require(sys.flags.optimize == 0, "Optimized Python is not approved for final preflight")
    _require(PACKAGE == ROOT / "results/stage5/g2f600/revised-reserved-final-preparation" and
             PROTOCOL == ROOT / "docs/protocol-records/REVISED_RESERVED_FINAL_PROTOCOL_30_REPETITIONS_REVIEW_READY_DRAFT.md" and
             SUCCESSOR_APPROVAL == preparation.SUCCESSOR_PREPARATION_APPROVAL,
             "Final preparation path changed")
    _pinned_code_and_approval()
    metadata, count = gate.require_final_protocol_approval()
    _require(count == 3960, "Final protocol grid changed")
    audit = independent.audit_approved_package()
    plan = _strict_json(_pinned_bytes(PACKAGE / "experiment-plan.json", PINNED_SHA256["plan"]),
                        PACKAGE / "experiment-plan.json")
    index = _strict_json(_pinned_bytes(PACKAGE / "package-index.json", PINNED_SHA256["index"]),
                         PACKAGE / "package-index.json")
    _check_package_snapshot(plan, index, audit, PACKAGE, metadata["subject_bindings"],
                            metadata["final_subjects"])
    _pinned_code_and_approval()  # Reject drift while the independent audit ran.
    return VerifiedPackage(plan, index, metadata["subject_bindings"], audit, PACKAGE)


def unit_contract(package: VerifiedPackage, unit_id: str) -> dict:
    """Describe one verified unit; this is not a runnable settings object."""
    _require(isinstance(package, VerifiedPackage) and isinstance(unit_id, str),
             "Unverified final unit request")
    rows = [u for u in package.plan["units"] if u["unit_id"] == unit_id]
    _require(len(rows) == 1, "Unknown or duplicated final unit identity")
    unit = rows[0]
    subject = unit["subject_key"]
    _require(subject in package.subject_bindings, "Unbound final subject")
    binding = package.subject_bindings[subject]
    accepted = unit["manifest_status"] == "PREPARED"
    if accepted:
        manifest = _manifest_path(package.root, unit["manifest_path"])
        _require(sha256(_regular_bytes(manifest)).hexdigest() == unit["manifest_sha256"],
                 "Final manifest changed since preflight")
    else:
        _require(unit["manifest_status"] == "INFEASIBLE_NOISE" and
                 unit["execution_eligible"] is False and unit["unit_output"] is None,
                 "Unrecognized non-runnable final unit")
        manifest = None
    identity = {
        "unit_id": unit_id,
        "plan_sha256": PINNED_SHA256["plan"],
        "package_index_sha256": PINNED_SHA256["index"],
        "preparation_approval_sha256": PINNED_SHA256["successor_approval"],
        "manifest_sha256": unit["manifest_sha256"],
    }
    validate_acceptance_config(CLEAN_ACCEPTANCE, final=True)
    return {
        "status": "RUNNABLE_CONTRACT_ONLY" if accepted else "INFEASIBLE_NOISE_NOT_RUNNABLE",
        "execution_authorized": False,
        "unit_id": unit_id,
        "unit_provenance_sha256": fingerprint(identity),
        "provenance": dict(unit),
        "baseline_evidence_path": binding["evidence"],
        "manifest_path": str(manifest) if manifest else None,
        "unit_output_relative": unit["unit_output"] if accepted else None,
        "infeasible_reason": unit["infeasible_reason"] if not accepted else None,
        "protected_inputs": "trusted initial f and every stored input serializing to fmin",
        "noise_policy": "read the frozen manifest; never redraw or reveal flips to SISON scoring or RND sampling",
        "c_provenance": {
            "historical_platform": preparation.HISTORICAL_PLATFORM,
            "live_platform": preparation.LIVE_PLATFORM,
            "historical_watchdog": preparation.HISTORICAL_WATCHDOG,
            "live_watchdog": preparation.LIVE_WATCHDOG,
        },
        "clean_validation": {
            "stage": "before_noise_injection",
            "candidate_inputs_sha256": unit["validation_candidate_inputs_sha256"],
            "heldout_inputs_sha256": unit["heldout_validation_inputs_sha256"],
            "remove_training_overlap": True,
            "both_classes_required": True,
            "one_class_collapse_rejected": True,
            "criteria": CLEAN_ACCEPTANCE,
        },
        "paired_evaluation": {
            "conditions": list(CONDITIONS),
            "one_shared_clean_and_noisy_input_set": True,
            "one_shared_heldout_suite": True,
            "rnd_new_trusted_queries_equal_actual_sison_new_trusted_queries": True,
            "sison_algorithm": "string_isonoise.core.algorithm.string_isonoise",
            "detection_set": "union_suspicious",
            "rnd_algorithm": "string_isonoise.experiment.random_relabelling.random_relabelling",
            "recovery_learner": "string_isonoise.core.detection_oracle.build_detection_oracle",
            "principal": "recovery.SISON.Fail.f1 - recovery.RND.Fail.f1",
            "secondary": ["recovery.SISON.Fail.f1 - recovery.NC.Fail.f1",
                          "recovery.SISON.Fail.f1 - recovery.FULL.Fail.f1"],
        },
        "terminal_receipt_contract": None if not accepted else {
            "unit_provenance_sha256": fingerprint(identity),
            "timeout_seconds": 900,
            "required_terminal_artifacts": list(REQUIRED_TERMINAL_ARTIFACTS),
            "required_if_completed": list(REQUIRED_COMPLETED_ARTIFACTS),
            "required_receipt_fields": ["started", "completed", "elapsed_seconds",
                                        "worker_exit_code", "timeout_seconds",
                                        "settings_sha256", "artifacts", "noise_manifest",
                                        "noise_sha256", "unit_provenance_sha256"],
            "noise_sha256": unit["manifest_sha256"],
            "settings_sha256": "MUST_BIND_FUTURE_REVIEWED_FINAL_SETTINGS",
            "artifact_sha256": "MUST_HASH_EACH_PUBLISHED_ARTIFACT",
            "completed_result": "requires all four paired suites, query-match check, detection and recovery metrics",
            "unsuccessful_result": "requires classified reason; no fabricated scientific metrics",
            "publication": "CREATE_ONLY; verified terminal receipt reused, partial output blocks retry",
        },
        "full_grid_primary_status": "INCONCLUSIVE",
    }


def require_final_execution_authorization() -> None:
    """Fail closed until a separately reviewed worker and direct approval exist."""
    raise ConfigurationError(
        "Reserved-final execution is not implemented or authorized; preparation approval is insufficient"
    )


def final_execution_authorization_specification() -> dict:
    """Prospective record requirements, not a validator or approval record."""
    return {
        "scope": "reserved-final execution only, subject to separate researcher approval",
        "must_bind": ["reviewed final worker and auditor SHA-256", "scientific source identity",
                      "reviewed final preflight foundation SHA-256",
                      "approved protocol and approval SHA-256", "development parameter freeze SHA-256",
                      "successor preparation approval SHA-256", "plan and package-index SHA-256",
                      "all terminal receipt and recovery rules", "exact execution output namespace"],
        "current_status": "NOT_AUTHORIZED",
    }

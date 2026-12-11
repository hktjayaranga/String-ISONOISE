"""Benchmark-specific timeout preparation for a future approved Stage 5 pilot.

This module has no campaign entry point and creates no experiment plan. The
historical 600-second configuration and evidence remain untouched. New units
record the updated source identity separately.
"""
from pathlib import Path
from functools import lru_cache
import hashlib
import json

from string_isonoise.configuration import load_config, resolve_path, validate_pilot
from string_isonoise.exceptions import ConfigurationError
from string_isonoise.experiment.audited_unit import verify as verify_receipt
from string_isonoise.experiment.runner import (
    REVISED_TIMEOUT_EXECUTION_IDENTITY, REVISED_TIMEOUT_PROTOCOL_VERSION,
    _units, fingerprint, run_unit, source_identity,
)
from string_isonoise.stage4.common import digest

ROOT = Path(__file__).resolve().parents[2]
POLICY_PATH = ROOT / "config/stage5_revised_benchmark_timeout_900.yaml"
HISTORICAL_CONFIG = ROOT / "config/pilot.yaml"
HISTORICAL_SUBJECTS = ROOT / "config/subjects_stage5_g2f600_pilot.yaml"
REVISED_SUBJECT_OVERRIDES = ROOT / "config/subjects_stage5_revised_timeout_overrides.yaml"
REVISED_OUTPUT = ROOT / "results/stage5/g2f600/revised-benchmark-timeout-pilot"
IDENTITY = REVISED_TIMEOUT_EXECUTION_IDENTITY
POLICY_DOCUMENT = ROOT / "docs/STAGE5_PROBLEM2_TIMEOUT_POLICY_VERIFICATION.md"
P2_APPROVAL = ROOT / "docs/protocol-records/stage5-problem2-timeout-approval.json"
P2_ORIGINAL_APPROVAL = ROOT / "docs/protocol-records/stage5-problem2-timeout-approval-original-c6dd5cd6.json"
P2_ORIGINAL_APPROVAL_SHA256 = "c963b5215f9e043b16509c440ab7cc0c5683d5a17b81f407b8b753e3e527dcbc"
P2_PRIOR_APPROVAL = ROOT / "docs/protocol-records/stage5-problem2-timeout-approval-original-04e930f7.json"
P2_PRIOR_APPROVAL_SHA256 = "64182656132c520514d18cdd6de93c71424552f810fb0a2c56fdefbb4c031dd3"
P2_REBOUND_SOURCE_IDENTITY = "a14e42ca6dffc19abd9e537642ba1c6daa6fb99fea24b66aa14824e9a170567d"
# The researcher's exact scoped P2 reconciliation authorization in this chat.
P2_APPROVAL_STATEMENT_SHA256 = "3e35183d38dd5e04067b6c76bd368887613f662abadf38632229dfce67c78986"


def load_policy(path=POLICY_PATH):
    policy = load_config(Path(path))
    expected = dict(status="approved_researcher",
                    historical_config="config/pilot.yaml",
                    subjects="config/subjects_stage5_g2f600_pilot.yaml",
                    subject_overrides="config/subjects_stage5_revised_timeout_overrides.yaml",
                    output="results/stage5/g2f600/revised-benchmark-timeout-pilot",
                    timeout_seconds=900,
                    oracle_execution_timeout_seconds={"QuixBugs": None, "IntroClass": 2, "Codeflaws": 2},
                    c_kill_grace_seconds=2, execution_identity=IDENTITY,
                    protocol_version=REVISED_TIMEOUT_PROTOCOL_VERSION)
    if policy != expected:
        raise ConfigurationError("Revised Stage 5 timeout policy differs from benchmark-specific values")
    if (ROOT / policy["historical_config"]).resolve() != HISTORICAL_CONFIG or \
       (ROOT / policy["subjects"]).resolve() != HISTORICAL_SUBJECTS or \
       (ROOT / policy["subject_overrides"]).resolve() != REVISED_SUBJECT_OVERRIDES or \
       (ROOT / policy["output"]).resolve() != REVISED_OUTPUT:
        raise ConfigurationError("Revised Stage 5 timeout policy paths changed")
    return policy


def p2_approval_bindings():
    """Bind the scoped decision to reviewed policy, allocation, and execution source."""
    files = {
        "policy": POLICY_PATH,
        "policy_document": POLICY_DOCUMENT,
        "subject_overrides": REVISED_SUBJECT_OVERRIDES,
        "development_subjects": HISTORICAL_SUBJECTS,
        "experiment_config": HISTORICAL_CONFIG,
        "development_allocation": ROOT / "results/stage5/g2f600/corpus-report/clean-accepted-subjects.json",
        "historical_plan": ROOT / "results/stage5/g2f600/uncapped-pilot-preparation/experiment-plan.json",
        "planner_code": ROOT / "tools/stage5/revised_timeout_900.py",
        "scientific_adapter_code": ROOT / "tools/stage5/audit_revised_timeout_900.py",
    }
    return {**{name: digest(path) for name, path in files.items()},
            "source_identity": source_identity()}


def validate_p2_approval(record):
    """Validate only P2; a separate combined approval still gates all units."""
    if not P2_ORIGINAL_APPROVAL.is_file() or digest(P2_ORIGINAL_APPROVAL) != P2_ORIGINAL_APPROVAL_SHA256:
        raise ValueError("Original Problem 2 approval provenance is missing or changed")
    if not P2_PRIOR_APPROVAL.is_file() or digest(P2_PRIOR_APPROVAL) != P2_PRIOR_APPROVAL_SHA256:
        raise ValueError("Prior Problem 2 approval provenance is missing or changed")
    if not isinstance(record, dict) or set(record) != {
        "status", "approved_by", "source", "statement", "policy_version", "scopes", "bindings"
    }:
        raise ValueError("Invalid scoped Problem 2 approval record")
    if (record["status"] != "APPROVED_REVISED_BENCHMARK_TIMEOUT_POLICY" or
        record["approved_by"] != "researcher" or
        record["source"] != "direct user message in this chat" or
        not isinstance(record["statement"], str) or
        hashlib.sha256(record["statement"].encode()).hexdigest() != P2_APPROVAL_STATEMENT_SHA256 or
        record["policy_version"] != REVISED_TIMEOUT_PROTOCOL_VERSION or
        record["scopes"] != [f"P2.{number}" for number in range(1, 9)]):
        raise ValueError("Problem 2 approval scope, version, or statement is invalid")
    if not isinstance(record["bindings"], dict) or \
       record["bindings"].get("source_identity") != P2_REBOUND_SOURCE_IDENTITY:
        raise ValueError("Problem 2 source rebinding differs from researcher decision")
    if load_policy(POLICY_PATH)["protocol_version"] != record["policy_version"] or \
       record["bindings"] != p2_approval_bindings():
        raise ValueError("Stale or incompatible Problem 2 approval identity")


def require_p2_approval():
    if not P2_APPROVAL.is_file():
        raise ConfigurationError("PENDING_P2_RESEARCHER_APPROVAL: scoped timeout record is absent")
    try:
        validate_p2_approval(json.loads(P2_APPROVAL.read_text()))
    except (OSError, ValueError, TypeError, KeyError) as exc:
        raise ConfigurationError("Invalid or stale scoped Problem 2 approval record") from exc
    return {"p2_approval_sha256": digest(P2_APPROVAL)}


def load_subject_overrides(subjects=None):
    """Verify a separate, development-only delta against the audited handoff."""
    frozen = load_config(HISTORICAL_SUBJECTS)
    if subjects is not None and subjects != frozen:
        raise ConfigurationError("Revised planner requires the unchanged frozen subject allocation")
    overlay = load_config(REVISED_SUBJECT_OVERRIDES)
    if set(overlay) != {"historical_subjects", "historical_subjects_sha256", "pilot_subject_overrides"} or \
       (ROOT / overlay["historical_subjects"]).resolve() != HISTORICAL_SUBJECTS or \
       overlay["historical_subjects_sha256"] != digest(HISTORICAL_SUBJECTS):
        raise ConfigurationError("Revised subject overrides do not bind to frozen historical subjects")
    expected = {key for key in frozen["pilot_subjects"]
                if frozen["subject_bindings"][key]["benchmark_type"] == "QuixBugs"}
    if set(overlay["pilot_subject_overrides"]) != expected or any(
        override != {"oracle_execution_timeout_seconds": None}
        or frozen["subject_bindings"][key]["oracle_execution_timeout_seconds"] != 2
        for key, override in overlay["pilot_subject_overrides"].items()
    ):
        raise ConfigurationError("Revised subject overrides must contain only development QuixBugs null deadlines")
    if any(frozen["subject_bindings"][key]["oracle_execution_timeout_seconds"] != 2 or
           (frozen["subject_bindings"][key]["benchmark_type"] != "QuixBugs" and
            frozen["subject_bindings"][key]["c_kill_grace_seconds"] != 2)
           for key in frozen["pilot_subjects"]):
        raise ConfigurationError("Frozen subject bindings differ from the reviewed 2-second baseline")
    return overlay["pilot_subject_overrides"]


@lru_cache(maxsize=2)
def _development_bindings(subjects_sha256):
    frozen = load_config(HISTORICAL_SUBJECTS)
    return {key: frozen["subject_bindings"][key] for key in frozen["pilot_subjects"]}


def effective_config(base_config, policy):
    """Preview timeout wiring; caller must supply a later approved scientific protocol."""
    if policy != load_policy():
        raise ConfigurationError("Unknown revised Stage 5 timeout policy")
    if base_config != load_config(HISTORICAL_CONFIG) or \
       base_config["oracle_execution_timeout_seconds"] != 2 or \
       base_config["timeout_seconds"] != 600 or base_config.get("audited_units") is not True:
        raise ConfigurationError("Revised Stage 5 requires the unchanged audited historical base configuration")
    if resolve_path(base_config["output"]) == REVISED_OUTPUT:
        raise ConfigurationError("Use an independent base protocol, not an existing revised output")
    config = {**base_config, "timeout_seconds": policy["timeout_seconds"],
              "output": policy["output"],
              "execution_identity": policy["execution_identity"]}
    validate_pilot(config)
    return config


def planned_units(subjects, base_config, policy, parameters, *, synthetic_test_only=False):
    """Read-only settings generator; includes the timeout in fresh unit identities."""
    config = effective_config(base_config, policy)
    overrides = (None if synthetic_test_only else load_subject_overrides(subjects))
    output = resolve_path(config["output"])
    if output.exists():
        raise ConfigurationError("Revised output already exists; refuse an ambiguous plan")
    for original in _units(subjects, config, "pilot", parameters):
        if original["oracle_execution_timeout_seconds"] != 2:
            raise ConfigurationError("Frozen subject binding unexpectedly overrides the reviewed baseline")
        if original["benchmark_type"] != "QuixBugs" and original["c_kill_grace_seconds"] != 2:
            raise ConfigurationError("C-program kill grace must remain 2 seconds")
        identity = {k: v for k, v in original.items() if k != "unit_output"}
        if identity["benchmark_type"] == "QuixBugs":
            if overrides is not None and identity["subject_key"] not in overrides:
                raise ConfigurationError("Unreviewed QuixBugs subject override")
            identity["oracle_execution_timeout_seconds"] = None
        identity["whole_unit_timeout_seconds"] = policy["timeout_seconds"]
        identity["execution_identity"] = policy["execution_identity"]
        identity["protocol_version"] = policy["protocol_version"]
        identity["timeout_policy_sha256"] = digest(POLICY_PATH)
        identity["subject_timeout_overrides_sha256"] = digest(REVISED_SUBJECT_OVERRIDES)
        from string_isonoise.stage5.noise_policy import POLICY as NOISE_POLICY, load_policy as load_noise_policy
        load_noise_policy()
        identity["noise_rate_policy_sha256"] = digest(NOISE_POLICY)
        identity["noise_manifests"] = str(output / "noise-manifests")
        token = fingerprint(identity)
        yield {**identity, "unit_output": str(output / "raw" / token)}


def check_revised_settings(settings, policy):
    if policy != load_policy() or settings.get("whole_unit_timeout_seconds") != 900 or \
       settings.get("execution_identity") != IDENTITY or \
       settings.get("protocol_version") != REVISED_TIMEOUT_PROTOCOL_VERSION or \
       settings.get("audited_unit") is not True:
        raise ConfigurationError("Settings do not identify the revised 900-second audited protocol")
    family = settings.get("benchmark_type")
    binding = _development_bindings(digest(HISTORICAL_SUBJECTS)).get(settings.get("subject_key"))
    if binding is None or family != binding["benchmark_type"] or \
       settings.get("subject") != binding["subject"]:
        raise ConfigurationError("Revised unit is not a frozen development subject binding")
    expected_timeout = policy["oracle_execution_timeout_seconds"]
    if family not in expected_timeout or \
       (family == "QuixBugs" and ("oracle_execution_timeout_seconds" not in settings or
                                    settings["oracle_execution_timeout_seconds"] is not None)) or \
       (family != "QuixBugs" and (type(settings.get("oracle_execution_timeout_seconds")) is not int or
                                  settings["oracle_execution_timeout_seconds"] != expected_timeout[family])):
        raise ConfigurationError("Individual executable timeout differs from benchmark policy")
    if family != "QuixBugs" and (type(settings.get("c_kill_grace_seconds")) is not int or
                                 settings["c_kill_grace_seconds"] != 2):
        raise ConfigurationError("C-program kill grace must remain 2 seconds")
    if settings.get("timeout_policy_sha256") != digest(POLICY_PATH) or \
       settings.get("subject_timeout_overrides_sha256") != digest(REVISED_SUBJECT_OVERRIDES):
        raise ConfigurationError("Revised timeout policy or subject override identity changed")
    if settings.get("source_sha256") != source_identity():
        raise ConfigurationError("Scientific source identity changed after revised planning")
    identity = {k: v for k, v in settings.items() if k != "unit_output"}
    expected = REVISED_OUTPUT / "raw" / fingerprint(identity)
    if resolve_path(settings["unit_output"]) != expected:
        raise ConfigurationError("Revised unit output identity or namespace changed")
    return expected


def run_revised_unit(settings, policy):
    """Future supervised execution path; never called by timeout preparation."""
    check_revised_settings(settings, policy)
    from string_isonoise.stage5.noise_policy import require_approved_preflight
    require_approved_preflight(settings)
    return run_unit(settings, policy["timeout_seconds"])


def verify_revised_unit(settings, policy):
    """Read-only receipt check for a future independent scientific auditor."""
    output = check_revised_settings(settings, policy)
    from string_isonoise.stage5.noise_policy import require_approved_preflight
    require_approved_preflight(settings)
    return verify_receipt(output, settings, policy["timeout_seconds"])

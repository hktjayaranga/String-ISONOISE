"""Prospective, final-only execution approval. No approval is created here.

The researcher must review the worker and independent auditor *after* their
hashes have been frozen. Preparation approval is never an execution approval.
"""
from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
import sys

from string_isonoise.exceptions import ConfigurationError
from string_isonoise.experiment.runner import source_identity
from string_isonoise.runtime_environment import validate_runtime_environment
from tools.stage5 import revised_final_execution_foundation as foundation
from tools.stage5 import revised_final_protocol_gate as protocol_gate


ROOT = Path(__file__).resolve().parents[2]
APPROVAL = ROOT / "docs/protocol-records/stage5-revised-final-execution-approval.json"
OUTPUT = ROOT / "results/stage5/g2f600/revised-reserved-final-execution"
WORKER = ROOT / "tools/stage5/revised_final_execution_worker.py"
AUDITOR = ROOT / "tools/stage5/audit_revised_final_results.py"
OUTPUT_STORE = ROOT / "tools/stage5/revised_final_output_store.py"
AUTHORIZATION_CODE = ROOT / "tools/stage5/revised_final_execution_authorization.py"
FOUNDATION = ROOT / "tools/stage5/revised_final_execution_foundation.py"
DEVELOPMENT_FREEZE_APPROVAL = ROOT / "docs/protocol-records/stage5-revised-development-parameter-freeze-approval.json"
PILOT = {
    "unit_id": "c2d03b72143fbd32ca12e24a0d220192fc6f3f57e9ca54cf80f3a75d3117ea73",
    "subject_key": "codeflaws:118-A-bug-18073097-18080639",
    "requested_rate": 0.05,
    "repetition_index": 1,
    "base_seed": 101,
    "N": 30,
    "D": 22,
    "manifest_status": "PREPARED",
    "execution_eligible": True,
}
SCOPE = ("exactly the preselected revised Stage 5 reserved-final pilot unit ID, including an "
         "independent bound C oracle recheck of held-out truth after the scientific deadline; "
         "no other or subsequent unit, bulk launch, evidence replacement, parameter tuning or protocol change")


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ConfigurationError(message)


def _hash(path: Path) -> str:
    return sha256(protocol_gate._regular_bytes(path)).hexdigest()


def approved_pilot_row() -> dict:
    """Verify the prospective metadata-only first eligible unit in the pinned plan."""
    path = foundation.PACKAGE / "experiment-plan.json"
    plan = foundation._strict_json(
        foundation._pinned_bytes(path, foundation.PINNED_SHA256["plan"]), path)
    units = plan.get("units")
    _require(isinstance(units, list) and len(units) == 3960 and
             len({row["unit_id"] for row in units}) == 3960,
             "Frozen final unit grid differs")
    eligible = [row for row in units if row.get("manifest_status") == "PREPARED" and
                row.get("execution_eligible") is True]
    _require(len(eligible) == 3947, "Frozen eligible final grid differs")
    selected = min(eligible, key=lambda row: (
        row["subject_key"], row["requested_rate"], row["repetition_index"],
        row["base_seed"], row["unit_id"]))
    _require(all(selected.get(key) == value for key, value in PILOT.items()) and
             all(type(selected.get(key)) is int for key in ("repetition_index", "base_seed", "N", "D")) and
             type(selected.get("requested_rate")) is float and
             type(selected.get("execution_eligible")) is bool,
             "Preselected pilot differs from the frozen metadata-only rule")
    return selected


def require_pilot_unit(unit: dict) -> None:
    """Require the approved identity and scientific coordinates, not just an ID."""
    _require(isinstance(unit, dict) and
             all(unit.get(key) == value for key, value in PILOT.items()) and
             all(type(unit.get(key)) is int for key in ("repetition_index", "base_seed", "N", "D")) and
             type(unit.get("requested_rate")) is float and
             type(unit.get("execution_eligible")) is bool,
             "Unit is not the approved final pilot")


def current_bindings() -> dict:
    """Read current identities; this is a proposed approval, not authorization."""
    pilot = approved_pilot_row()
    return {
        "approved_pilot": {key: pilot[key] for key in PILOT},
        "worker_sha256": _hash(WORKER),
        "independent_results_auditor_sha256": _hash(AUDITOR),
        "output_store_sha256": _hash(OUTPUT_STORE),
        "execution_authorization_code_sha256": _hash(AUTHORIZATION_CODE),
        "phase3a_foundation_sha256": _hash(FOUNDATION),
        "scientific_source_identity": source_identity(),
        "approved_protocol_sha256": _hash(foundation.PROTOCOL),
        "protocol_approval_sha256": _hash(protocol_gate.APPROVAL),
        "development_parameter_freeze_sha256": _hash(protocol_gate.DEVELOPMENT_FREEZE),
        "development_parameter_freeze_approval_sha256": _hash(DEVELOPMENT_FREEZE_APPROVAL),
        "subject_allocation_sha256": _hash(protocol_gate.SUBJECTS),
        "successor_preparation_approval_sha256": _hash(foundation.SUCCESSOR_APPROVAL),
        "preparation_code_sha256": _hash(ROOT / "tools/stage5/revised_final_preparation.py"),
        "independent_preparation_auditor_sha256": _hash(ROOT / "tools/stage5/audit_revised_final_preparation.py"),
        "experiment_plan_sha256": _hash(foundation.PACKAGE / "experiment-plan.json"),
        "package_index_sha256": _hash(foundation.PACKAGE / "package-index.json"),
        "output_namespace": str(OUTPUT),
        "conditions": list(foundation.CONDITIONS),
        "N": 30, "D": 22,
        "whole_unit_timeout_seconds": 900,
        "oracle_execution_timeout_seconds": 2,
        "c_kill_grace_seconds": 2,
        "historical_platform": foundation.preparation.HISTORICAL_PLATFORM,
        "live_platform": foundation.preparation.LIVE_PLATFORM,
        "historical_watchdog": foundation.preparation.HISTORICAL_WATCHDOG,
        "live_watchdog": foundation.preparation.LIVE_WATCHDOG,
        "runtime_dependencies": validate_runtime_environment(),
        "completion_rule": "3960 scientifically valid paired units required; otherwise INCONCLUSIVE",
        "retry_rule": "no automatic retry of terminal or partial attempts",
    }


def approval_statement(bindings: dict) -> str:
    binding_sha = sha256(json.dumps(bindings, sort_keys=True, separators=(",", ":"),
                                    allow_nan=False).encode()).hexdigest()
    return (
        "I approve create-only execution of exactly one preselected revised Stage 5 "
        "reserved-final pilot unit ID " + PILOT["unit_id"] +
        " (subject " + PILOT["subject_key"] + ", requested noise rate 0.05, "
        "repetition 1, base seed 101) using reviewed worker SHA-256 " +
        bindings["worker_sha256"] +
        " and independent results auditor SHA-256 " +
        bindings["independent_results_auditor_sha256"] +
        ", bound to Phase 3A SHA-256 " + bindings["phase3a_foundation_sha256"] +
        ", plan SHA-256 " + bindings["experiment_plan_sha256"] +
        ", package-index SHA-256 " + bindings["package_index_sha256"] +
        ", protocol SHA-256 " + bindings["approved_protocol_sha256"] +
        ", output namespace " + bindings["output_namespace"] +
        ", complete execution-bindings SHA-256 " + binding_sha +
        ", fixed N=30/D=22 and paired NC/RND/SISON/FULL conditions, an independent "
        "bound C oracle recheck of held-out truth outside the 900-second scientific deadline, "
        "create-only publication, preservation of the 13 INFEASIBLE_NOISE units, and the "
        "recorded runtime, failure, receipt and completeness rules. No bulk or subsequent "
        "unit, evidence replacement, retuning or change to the approved full-grid "
        "INCONCLUSIVE status is authorized."
    )


def validate_approval(record: dict, bindings: dict) -> None:
    _require(isinstance(bindings, dict) and bindings.get("approved_pilot") == PILOT and
             bindings.get("experiment_plan_sha256") == foundation.PINNED_SHA256["plan"],
             "Final approval is not bound to the exact frozen pilot")
    require_pilot_unit(bindings["approved_pilot"])
    _require(isinstance(record, dict) and set(record) == {
        "schema_version", "status", "approved_by", "source", "statement", "scope", "bindings"
    }, "Malformed final execution approval schema")
    _require(record["schema_version"] == 1 and
             record["status"] == "APPROVED_REVISED_STAGE5_RESERVED_FINAL_EXECUTION_ONLY" and
             record["approved_by"] == "researcher" and
             record["source"] == "direct user message in this chat" and
             record["statement"] == approval_statement(bindings) and
             record["scope"] == SCOPE and record["bindings"] == bindings,
             "Final execution approval does not match the reviewed identities and scope")


def require_approval() -> str:
    """Fail before subject access when the future direct approval is absent."""
    _require(sys.flags.optimize == 0, "Optimized Python is not approved for final execution")
    _require(_hash(FOUNDATION) ==
             "89f5dd9dfc34b27da2b64bd999d4e0b5e83a65c099e5e606111db617c2e762ef",
             "Phase 3A foundation changed")
    _require(source_identity() == foundation.DEVELOPMENT_SOURCE_IDENTITY,
             "Frozen scientific source identity changed")
    _require(_hash(foundation.PROTOCOL) == foundation.PINNED_SHA256["protocol"] and
             _hash(protocol_gate.APPROVAL) == protocol_gate.APPROVAL_SHA256 and
             _hash(protocol_gate.DEVELOPMENT_FREEZE) == protocol_gate.DEVELOPMENT_FREEZE_SHA256 and
             _hash(DEVELOPMENT_FREEZE_APPROVAL) ==
             "63c86081d0f85e2738f404987f38b5d789ae3e4940834bd47136d30d1046f616" and
             _hash(protocol_gate.SUBJECTS) == protocol_gate.SUBJECTS_SHA256 and
             _hash(ROOT / "tools/stage5/revised_final_preparation.py") ==
             foundation.PINNED_SHA256["preparation_code"] and
             _hash(ROOT / "tools/stage5/audit_revised_final_preparation.py") ==
             foundation.PINNED_SHA256["independent_auditor_code"] and
             _hash(foundation.SUCCESSOR_APPROVAL) == foundation.PINNED_SHA256["successor_approval"] and
             _hash(foundation.PACKAGE / "experiment-plan.json") == foundation.PINNED_SHA256["plan"] and
             _hash(foundation.PACKAGE / "package-index.json") == foundation.PINNED_SHA256["index"],
             "Final protocol or preparation package changed")
    raw = protocol_gate._regular_bytes(APPROVAL)
    try:
        record = json.loads(raw.decode("utf-8"), object_pairs_hook=protocol_gate._unique_pairs,
                            parse_constant=protocol_gate._reject_json_constant)
    except (ValueError, UnicodeError) as exc:
        raise ConfigurationError("Malformed final execution approval") from exc
    validate_approval(record, current_bindings())
    return sha256(raw).hexdigest()


def require_approved_unit(unit_id: str) -> str:
    """Require future approval and its single prospective pilot before subject access."""
    approval_sha = require_approval()
    _require(type(unit_id) is str and unit_id == PILOT["unit_id"],
             "Final unit ID is outside the single-unit execution approval")
    return approval_sha

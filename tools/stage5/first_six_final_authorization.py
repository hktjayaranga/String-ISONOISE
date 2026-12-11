"""Prospective authorization contract for six specified, unexecuted final units.

This module creates no approval. The original pilot approval and its recovery or
publication approvals never authorize another scientific execution.
"""
from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
import sys

from string_isonoise.exceptions import ConfigurationError
from string_isonoise.experiment.runner import source_identity
from string_isonoise.grammar2fix.evidence_loader import load_evidence
from string_isonoise.io import evidence_digest
from string_isonoise.runtime_environment import validate_runtime_environment
from tools.stage5 import revised_final_execution_authorization as historical
from tools.stage5 import revised_final_execution_foundation as foundation
from tools.stage5 import revised_final_protocol_gate as gate
from tools.stage5 import recover_revised_final_pilot_audit as recovery


ROOT = foundation.ROOT
OUTPUT = historical.OUTPUT
APPROVAL = ROOT / "docs/protocol-records/stage5-revised-final-first-six-execution-approval.json"
LEDGER = ROOT / "results/stage5/g2f600/revised-reserved-final-first-six-attempt"
UNIT_IDS = (
    "659fc82312706275b4a7ae4a64b1533106c68e88fa553af2b90f3f0071739dae",
    "23c1088425ce6e6ae431292a2341b01d0c2252c8a6c8fdd90cd0f34be139dedc",
    "0bc351577714cbe2cd3005d8501d8f20c1a8c8be98005f3ecc9a7fb6a7a9bef1",
    "ca982fccf5dc669ecdcd16109537c0e0d6448371097b95c1378d249fefff9bf9",
    "ea9b47c123c45ec48b69286ed09051dfe7445b9ff4bc430d92d46e0c8837d7ab",
    "f6b9c45642963a2b5074595e49aaec6e7d344c40f09ce45d5aa8ccd629b8a9ca",
)
SIXTH_MANIFEST_SHA256 = "bc5937e7c75affc7157f8f048b13d9fb599e6285199a3bb176a1eb90c48f66e8"
SCOPE = ("Exactly the six ordered PREPARED units in the frozen final plan; one "
         "sequential attempt per unit, create-only evidence, independent audit before "
         "publication, stop on unresolved failure, no automatic retry, no pilot "
         "re-execution and no additional units.")


def require(ok: bool, reason: str) -> None:
    if not ok:
        raise ConfigurationError(reason)


def digest(raw: bytes) -> str:
    return sha256(raw).hexdigest()


def file_hash(path: Path) -> str:
    return digest(gate._regular_bytes(path))


def strict_json(raw: bytes) -> dict:
    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=gate._unique_pairs,
                           parse_constant=gate._reject_json_constant)
    except (ValueError, UnicodeError) as exc:
        raise ConfigurationError("Malformed first-six approval") from exc
    require(type(value) is dict, "First-six approval must be an object")
    return value


def selected_rows(package: foundation.VerifiedPackage) -> tuple[dict, ...]:
    """Reconstruct the deterministic, outcome-independent first six."""
    require(isinstance(package, foundation.VerifiedPackage), "Unverified final package")
    rows = package.plan["units"]
    eligible = [row for row in rows if row.get("manifest_status") == "PREPARED"
                and row.get("execution_eligible") is True
                and row.get("unit_id") != historical.PILOT["unit_id"]]
    require(len(eligible) == 3946 and len(UNIT_IDS) == len(set(UNIT_IDS)) == 6,
            "First-six selection or prepared accounting differs")
    ordered = sorted(eligible, key=lambda row: (
        row["subject_key"], row["requested_rate"], row["repetition_index"],
        row["base_seed"], row["unit_id"]))[:6]
    require(tuple(row["unit_id"] for row in ordered) == UNIT_IDS and
            ordered[-1]["manifest_sha256"] == SIXTH_MANIFEST_SHA256,
            "First six differ from frozen deterministic selection")
    for row in ordered:
        contract = foundation.unit_contract(package, row["unit_id"])
        require(contract["status"] == "RUNNABLE_CONTRACT_ONLY" and
                contract["provenance"] == row and
                row["subject_key"] in package.plan["configuration"]["final_subjects"] and
                row["unit_output"] == "raw/" + row["unit_id"] and
                package.index["manifest_sha256"].get(row["manifest_path"]) ==
                row["manifest_sha256"] and
                file_hash(Path(contract["manifest_path"])) == row["manifest_sha256"],
                "Selected unit, subject or manifest differs")
    return tuple(ordered)


def expected_bindings(package: foundation.VerifiedPackage) -> dict:
    """Compute reviewed code and frozen science identities without an approval."""
    from tools.stage5 import first_six_final_worker as successor_worker
    from tools.stage5 import first_six_final_auditor as successor_auditor
    from tools.stage5 import first_six_final_batch as controller
    from tools.stage5 import revised_final_execution_worker as original_worker
    from tools.stage5 import audit_revised_final_results as scientific_auditor
    from tools.stage5 import revised_final_output_store as output_store
    from tools.stage5 import read_recovered_final_pilot as pilot_consumer
    from tools.stage5 import publish_recovered_final_pilot as pilot_publisher

    require(sys.flags.optimize == 0 and ROOT == foundation.ROOT and
            OUTPUT == historical.OUTPUT and
            APPROVAL == ROOT / "docs/protocol-records/stage5-revised-final-first-six-execution-approval.json" and
            LEDGER == ROOT / "results/stage5/g2f600/revised-reserved-final-first-six-attempt",
            "First-six paths or Python mode differ")
    rows = selected_rows(package)
    pilot = pilot_consumer.load_verified_recovered_pilot(historical.PILOT["unit_id"])
    require(pilot["publication_state"] == "COMMITTED" and
            pilot["full_grid_primary_status"] == "INCONCLUSIVE",
            "Original published pilot is no longer verified")
    require(file_hash(historical.APPROVAL) == recovery.ORIGINAL_APPROVAL_SHA256 and
            file_hash(Path(original_worker.__file__)) == recovery.ORIGINAL_WORKER_SHA256 and
            file_hash(Path(scientific_auditor.__file__)) == recovery.CORRECTED_AUDITOR_SHA256 and
            source_identity() == foundation.DEVELOPMENT_SOURCE_IDENTITY,
            "Historical approval, protected worker, corrected auditor or science changed")
    historical_record = strict_json(gate._regular_bytes(historical.APPROVAL))
    require(historical_record["bindings"]["worker_sha256"] == recovery.ORIGINAL_WORKER_SHA256 and
            historical_record["bindings"]["independent_results_auditor_sha256"] ==
            recovery.HISTORICAL_AUDITOR_SHA256,
            "Original approval's historical code identities differ")
    subjects = {}
    for row in rows:
        key = row["subject_key"]
        binding = package.subject_bindings[key]
        record = load_evidence(Path(binding["evidence"]))
        require(record.metadata["run_id"] == row["run_id"] and
                row["evidence_sha256"] == evidence_digest(record.T),
                "Approved C baseline differs from the frozen unit")
        subjects[key] = {
            "subject_binding": binding,
            "historical_reference_identity": record.metadata["benchmark_identity"],
        }
    return {
        "scope": SCOPE, "unit_ids_in_order": list(UNIT_IDS),
        "units": [{"unit_id": row["unit_id"], "subject_key": row["subject_key"],
                   "manifest_sha256": row["manifest_sha256"],
                   "manifest_path": row["manifest_path"],
                   "canonical_output": str(OUTPUT / row["unit_output"]),
                   "unit_provenance_sha256": foundation.unit_contract(package, row["unit_id"])[
                       "unit_provenance_sha256"]} for row in rows],
        "approved_c_subjects": subjects,
        "original_pilot_execution_approval_sha256": file_hash(historical.APPROVAL),
        "published_pilot_commit_sha256": file_hash(pilot_publisher.PROVENANCE / "committed.json"),
        "scientific_source_identity": foundation.DEVELOPMENT_SOURCE_IDENTITY,
        "approved_protocol_sha256": foundation.PINNED_SHA256["protocol"],
        "experiment_plan_sha256": foundation.PINNED_SHA256["plan"],
        "package_index_sha256": foundation.PINNED_SHA256["index"],
        "original_scientific_worker_sha256": file_hash(Path(original_worker.__file__)),
        "corrected_scientific_auditor_sha256": file_hash(Path(scientific_auditor.__file__)),
        "successor_worker_sha256": file_hash(Path(successor_worker.__file__)),
        "successor_auditor_sha256": file_hash(Path(successor_auditor.__file__)),
        "batch_controller_sha256": file_hash(Path(controller.__file__)),
        "batch_authorization_sha256": file_hash(Path(__file__)),
        "output_store_sha256": file_hash(Path(output_store.__file__)),
        "runtime_dependencies": validate_runtime_environment(),
        "execution_approval_path": str(APPROVAL), "output_namespace": str(OUTPUT),
        "attempt_ledger": str(LEDGER), "conditions": list(foundation.CONDITIONS),
        "N": 30, "D": 22, "whole_unit_timeout_seconds": 900,
        "oracle_execution_timeout_seconds": 2, "c_kill_grace_seconds": 2,
        "permissions": {"create_only_scientific_execution": True,
                        "independent_result_audit": True,
                        "create_only_result_publication_after_audit": True,
                        "automatic_retry": False, "additional_units": False,
                        "pilot_reexecution": False},
    }


def approval_statement(bindings: dict) -> str:
    binding_sha = digest(json.dumps(bindings, sort_keys=True, separators=(",", ":"),
                                    allow_nan=False).encode())
    return ("I approve one sequential first-six String-ISONOISE final execution "
            "attempt under bindings SHA-256 " + binding_sha + ". The order and "
            "manifest hashes are fixed; each unit receives one create-only attempt "
            "with independent audit before publication. An unresolved failure stops "
            "the batch. No pilot re-execution, additional unit or automatic retry "
            "is authorized.")


def validate_approval(record: dict, bindings: dict) -> None:
    require(type(record) is dict and set(record) == {
        "schema_version", "status", "approved_by", "source", "statement", "bindings"} and
        record.get("schema_version") == 1 and
        record.get("status") == "APPROVED_FIRST_SIX_RESERVED_FINAL_EXECUTION_ONLY" and
        record.get("approved_by") == "researcher" and
        record.get("source") == "direct user message in this chat" and
        record.get("statement") == approval_statement(bindings) and
        record.get("bindings") == bindings,
        "Missing, stale or malformed prospective first-six execution approval")


def require_approval(package: foundation.VerifiedPackage) -> tuple[str, dict]:
    """Fail closed before any production C reference resolution or child launch."""
    bindings = expected_bindings(package)
    raw = gate._regular_bytes(APPROVAL)
    validate_approval(strict_json(raw), bindings)
    return digest(raw), bindings


def require_approved_unit(package: foundation.VerifiedPackage, unit_id: str) -> tuple[str, dict]:
    require(type(unit_id) is str and unit_id in UNIT_IDS,
            "Unit is outside the exact first-six approval allowlist")
    approval_sha, bindings = require_approval(package)
    row = selected_rows(package)[UNIT_IDS.index(unit_id)]
    require(bindings["units"][UNIT_IDS.index(unit_id)]["unit_id"] == unit_id,
            "Approved unit order differs")
    return approval_sha, row

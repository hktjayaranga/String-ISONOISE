"""Generic approved reserved-final unit adapter for the remaining campaign.

This module reuses the frozen scientific computation and corrected independent
auditor. Its production CLI is child-only; the campaign controller is the sole
parent entry point. No scoring, learner, noise or metric algorithm lives here.
"""
from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
import os
from pathlib import Path
import sys

from string_isonoise.exceptions import (
    ConfigurationError, InfeasibleNoise, MutationSpaceExhausted,
    OracleExecutionTimeout, UnsuitableValidation, UpstreamError,
)
from string_isonoise.experiment.audited_unit import worker_supervisor
from string_isonoise.experiment.runner import source_identity
from string_isonoise.grammar2fix.evidence_loader import load_evidence
from string_isonoise.io import evidence_digest
from string_isonoise.oracle.c_trusted_oracle import CProgramTrustedOracle, resolve_c_subject
from tools.stage5 import audit_revised_final_results as scientific_auditor
from tools.stage5 import remaining_final_campaign as campaign
from tools.stage5 import revised_final_execution_foundation as foundation
from tools.stage5 import revised_final_execution_worker as science
from tools.stage5 import revised_final_preparation as preparation
from tools.stage5.revised_final_output_store import FinalOutputStore, fd_path, require_handoff


TIMEOUT = 900


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _unit(package, batch_id: str, unit_id: str, approval_sha: str):
    checked_sha, bindings = campaign.require_approval(package, batch_id,
                                                       check_selection=False)
    campaign.require(checked_sha == approval_sha and
                     unit_id in bindings["unit_ids_in_order"],
                     "Generic unit is outside its exact approval")
    row = campaign._planned_row(package, unit_id)
    contract = foundation.unit_contract(package, unit_id)
    manifest_path = Path(contract["manifest_path"])
    raw = foundation._regular_bytes(manifest_path)
    campaign.require(sha256(raw).hexdigest() == row["manifest_sha256"],
                     "Generic unit frozen noise manifest changed")
    return row, contract, manifest_path, raw, bindings


def checked_reference(package, batch_id: str, unit_id: str, approval_sha: str):
    """Require the separate batch approval before resolving a real C subject."""
    row, _, _, _, bindings = _unit(package, batch_id, unit_id, approval_sha)
    campaign.require_started_unit(package, batch_id, unit_id, approval_sha)
    binding = package.subject_bindings[row["subject_key"]]
    approved = bindings["approved_c_subjects"][row["subject_key"]]
    campaign.require(binding == approved["subject_binding"],
                     "Independent C subject binding differs")
    record = load_evidence(Path(binding["evidence"]))
    campaign.require(record.metadata["run_id"] == row["run_id"] and
                     evidence_digest(record.T) == row["evidence_sha256"] and
                     record.metadata["benchmark_identity"] ==
                     approved["historical_reference_identity"],
                     "Independent C baseline identity differs")
    spec = resolve_c_subject(binding["benchmark_type"], Path(binding["benchmark"]),
                             binding["subject"], build_root=binding["c_build_root"],
                             kill_grace_seconds=2)
    live = spec.identity()
    scientific_auditor._verify_live_c_independent(
        record.metadata["benchmark_identity"], live)
    oracle = CProgramTrustedOracle(spec, timeout_seconds=2)
    candidates = scientific_auditor._source_validation_candidates(oracle)
    return row, record, oracle, live, candidates


def audit_stage(stage: Path, package, batch_id: str, unit_id: str,
                approval_sha: str, manifest_raw: bytes, expected_environment: dict) -> dict:
    row, record, oracle, live, candidates = checked_reference(
        package, batch_id, unit_id, approval_sha)
    campaign.require(live == expected_environment,
                     "Scientific and independent C identities differ")
    contract = foundation.unit_contract(package, unit_id)
    result = scientific_auditor._json(scientific_auditor._raw(stage / "result.json"))
    receipt = scientific_auditor._json(scientific_auditor._raw(stage / "receipt.json"))
    campaign.require(result.get("execution_environment") == live and
                     receipt.get("environment") == live and
                     receipt.get("noise_manifest") == contract["manifest_path"],
                     "Saved scientific C identity or manifest differs")
    if result.get("outcome") == "completed":
        return scientific_auditor.audit_unit(
            stage, row, record.T, record.context, manifest_raw,
            expected_provenance_sha256=contract["unit_provenance_sha256"],
            expected_approval_sha256=approval_sha,
            expected_environment=live, reference_oracle=oracle,
            reference_identity=live, validation_candidates=candidates,
            anchored_output=True)
    return scientific_auditor.audit_unsuccessful(
        stage, row, expected_provenance_sha256=contract["unit_provenance_sha256"],
        expected_approval_sha256=approval_sha, Tclean=record.T,
        context=record.context, reference_oracle=oracle,
        validation_candidates=candidates, anchored_output=True)


def run_unit(package, batch_id: str, unit_id: str, approval_sha: str) -> dict:
    """Run only a unit with the controller's exact active STARTED record."""
    row, contract, manifest_path, manifest_raw, _ = _unit(
        package, batch_id, unit_id, approval_sha)
    campaign.require_started_unit(package, batch_id, unit_id, approval_sha)
    with FinalOutputStore(campaign.ROOT, campaign.OUTPUT) as store:
        campaign.require(store._entry(unit_id) is None and
                         store._entry("." + unit_id + ".stage") is None,
                         "Existing result or stage blocks generic unit")
    record, _ = science._load_clean_and_context(package, row)
    binding = package.subject_bindings[row["subject_key"]]
    spec = resolve_c_subject(binding["benchmark_type"], Path(binding["benchmark"]),
                             binding["subject"], build_root=binding["c_build_root"],
                             kill_grace_seconds=2)
    live = spec.identity()
    science.verify_final_c_provenance(record.metadata["benchmark_identity"], live)
    with FinalOutputStore(campaign.ROOT, campaign.OUTPUT, create=True) as store:
        campaign.require(store._entry(unit_id) is None,
                         "Existing canonical unit blocks generic execution")
        stage_name, stage_fd = store.create_stage(unit_id)
        try:
            return _supervise_stage(store, stage_name, stage_fd, package, row,
                                    contract, manifest_path, manifest_raw,
                                    batch_id, approval_sha, live)
        finally:
            os.close(stage_fd)


def _supervise_stage(store, stage_name, stage_fd, package, row, contract,
                     manifest_path, manifest_raw, batch_id, approval_sha, live):
    unit_id = row["unit_id"]
    stage = fd_path(stage_fd)
    science.write_once(stage / "settings.json", science.canonical(row))
    started = _now()
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONOPTIMIZE="0",
               PYTHONHASHSEED=str(row["base_seed"]),
               STRING_ISONOISE_UNIT_SUPERVISOR_PID=str(os.getpid()))
    env["PYTHONPATH"] = str(campaign.ROOT / "src") + os.pathsep + \
                        str(campaign.ROOT) + os.pathsep + env.get("PYTHONPATH", "")
    command = [sys.executable, "-m", "tools.stage5.remaining_final_unit",
               "_child", batch_id, unit_id, str(store.raw_fd), str(stage_fd)]
    exit_code, expired, elapsed = science.supervise_command(
        command, stage / "worker.log", TIMEOUT, env=env, cwd=campaign.ROOT,
        pass_fds=(store.raw_fd, stage_fd))
    result_path = stage / "result.json"
    campaign.require(not (expired and result_path.exists()),
                     "Timed-out child left partial result; stage preserved")
    if expired and not result_path.exists():
        science.write_once(result_path, science.canonical({
            "schema_version": 1, "outcome": "timeout", "reason": "900-second whole-unit deadline",
            "unit_id": unit_id, "unit_provenance_sha256": contract["unit_provenance_sha256"],
            "execution_approval_sha256": approval_sha,
            "manifest_sha256": row["manifest_sha256"],
            "full_grid_primary_status": "INCONCLUSIVE", "execution_environment": live}))
    campaign.require(exit_code == 0 or expired,
                     "Child failed unexpectedly; partial stage preserved")
    campaign.require(result_path.is_file(), "Child left no terminal result")
    result = scientific_auditor._json(scientific_auditor._raw(result_path))
    campaign.require(result.get("outcome") in {
        "completed", "clean_validation_rejected", "UnsuitableValidation",
        "InfeasibleNoise", "OracleExecutionTimeout", "UpstreamError",
        "MutationSpaceExhausted", "timeout", "query_budget_mismatch"},
        "Unclassified scientific result; partial stage preserved")
    completed = _now()
    receipt = {
        "schema_version": 1, "unit_id": unit_id,
        "unit_provenance_sha256": contract["unit_provenance_sha256"],
        "execution_approval_sha256": approval_sha,
        "settings_sha256": sha256((stage / "settings.json").read_bytes()).hexdigest(),
        "noise_manifest": str(manifest_path), "noise_sha256": row["manifest_sha256"],
        "clean_evidence_sha256": row["evidence_sha256"],
        "scientific_source_identity": foundation.DEVELOPMENT_SOURCE_IDENTITY,
        "plan_sha256": foundation.PINNED_SHA256["plan"],
        "package_index_sha256": foundation.PINNED_SHA256["index"],
        "timeout_seconds": TIMEOUT, "worker_exit_code": exit_code,
        "terminal_status": result["outcome"], "started": started,
        "completed": completed, "elapsed_seconds": elapsed,
        "scientific_started": started, "scientific_completed": completed,
        "scientific_elapsed_seconds": elapsed,
        "environment": result.get("execution_environment"),
        "artifacts": {p.name: sha256(p.read_bytes()).hexdigest()
                      for p in stage.iterdir() if p.is_file() and p.name != "receipt.json"},
    }
    science.write_once(stage / "receipt.json", science.canonical(receipt))
    try:
        checked = audit_stage(stage, package, batch_id, unit_id, approval_sha,
                              manifest_raw, live)
        if result["outcome"] == "completed":
            campaign.require(checked["verdict"] == "PASS" and
                             checked["condition_count"] == 4,
                             "Independent four-condition audit did not PASS")
            science.write_once(stage / "independent-audit.json",
                               science.canonical(checked["audit_evidence"]))
        else:
            campaign.require(checked["verdict"] == "PASS" and
                             checked["scientifically_completed"] is False and
                             checked["terminal_status"] == result["outcome"],
                             "Unsuccessful outcome was not independently classified")
    except BaseException as exc:
        try:
            science.write_once(stage / "independent-audit-failure.json",
                               science.canonical({
                                   "schema_version": 1, "verdict": "FAIL", "unit_id": unit_id,
                                   "result_sha256": sha256(result_path.read_bytes()).hexdigest(),
                                   "receipt_sha256": sha256((stage / "receipt.json").read_bytes()).hexdigest(),
                                   "error_type": type(exc).__name__, "reason": str(exc),
                                   "audit_completed": _now()}))
        except BaseException:
            raise ConfigurationError("Audit and diagnostic persistence failed; stage preserved") from exc
        raise
    # Recheck the selected immutable inputs and authority before publication.
    campaign.require(campaign.file_hash(manifest_path) == row["manifest_sha256"] and
                     campaign.file_hash(foundation.PACKAGE / "experiment-plan.json") ==
                     foundation.PINNED_SHA256["plan"] and
                     campaign.file_hash(foundation.PACKAGE / "package-index.json") ==
                     foundation.PINNED_SHA256["index"] and
                     source_identity() == foundation.DEVELOPMENT_SOURCE_IDENTITY and
                     campaign.require_approval(package, batch_id,
                                               check_selection=False)[0] == approval_sha,
                     "Frozen input or batch approval changed before publication")
    campaign.require_started_unit(package, batch_id, unit_id, approval_sha)
    store.publish(stage_name, stage_fd, unit_id)
    return {"unit_id": unit_id, "outcome": result["outcome"],
            "receipt_sha256": sha256((stage / "receipt.json").read_bytes()).hexdigest(),
            "audit_verdict": checked["verdict"]}


def _child(batch_id: str, unit_id: str, raw_fd: int, stage_fd: int) -> int:
    worker_supervisor()
    plan_path = foundation.PACKAGE / "experiment-plan.json"
    index_path = foundation.PACKAGE / "package-index.json"
    plan = foundation._strict_json(foundation._pinned_bytes(
        plan_path, foundation.PINNED_SHA256["plan"]), plan_path)
    index = foundation._strict_json(foundation._pinned_bytes(
        index_path, foundation.PINNED_SHA256["index"]), index_path)
    metadata, count = foundation.gate.require_final_protocol_approval()
    campaign.require(count == 3960 and
                     index.get("plan_sha256") == foundation.PINNED_SHA256["plan"],
                     "Child frozen plan or protocol changed")
    package = foundation.VerifiedPackage(plan, index, metadata["subject_bindings"],
                                         {}, foundation.PACKAGE)
    approval_sha, _ = campaign.require_approval(package, batch_id,
                                                check_selection=False)
    row, contract, _, manifest_raw, _ = _unit(package, batch_id, unit_id, approval_sha)
    campaign.require_started_unit(package, batch_id, unit_id, approval_sha)
    stage = require_handoff(raw_fd, stage_fd, campaign.OUTPUT, unit_id)
    campaign.require(scientific_auditor._json(scientific_auditor._raw(
        stage / "settings.json")) == row, "Child settings differ from frozen unit")
    record, context = science._load_clean_and_context(package, row)
    binding = package.subject_bindings[row["subject_key"]]
    spec = resolve_c_subject(binding["benchmark_type"], Path(binding["benchmark"]),
                             binding["subject"], build_root=binding["c_build_root"],
                             kill_grace_seconds=2)
    live = spec.identity()
    science.verify_final_c_provenance(record.metadata["benchmark_identity"], live)
    candidates = preparation.validation_inputs_without_outputs(spec)
    truth = CProgramTrustedOracle(spec, timeout_seconds=2)
    try:
        output = science.execute_paired(
            row, record.T, context, candidates, truth, manifest_raw,
            unit_provenance_sha256=contract["unit_provenance_sha256"],
            approval_sha256=approval_sha)
    except science.CleanGateRejected as exc:
        result = dict(exc.evidence, reason=str(exc), execution_environment=live)
        science.write_once(stage / "validation.jsonl", exc.validation_bytes)
    except (UnsuitableValidation, InfeasibleNoise, OracleExecutionTimeout,
            UpstreamError, MutationSpaceExhausted, science.QueryBudgetMismatch) as exc:
        result = science._terminal_science_failure(
            exc, row, contract["unit_provenance_sha256"], approval_sha, live)
        if isinstance(exc, UnsuitableValidation) and hasattr(exc, "validation_bytes"):
            science.write_once(stage / "validation.jsonl", exc.validation_bytes)
    else:
        result = dict(output.result, execution_environment=live)
        for name, raw in output.artifacts.items():
            science.write_once(stage / name, raw)
    science.write_once(stage / "result.json", science.canonical(result))
    return 0


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) == 5 and argv[0] == "_child":
        return _child(argv[1], argv[2], int(argv[3]), int(argv[4]))
    raise SystemExit("Generic worker is child-only; use the approved campaign controller")


if __name__ == "__main__":
    raise SystemExit(main())

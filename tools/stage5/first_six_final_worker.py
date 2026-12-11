"""Successor six-unit worker; the original pilot worker is never repurposed.

Scientific computation, metrics, C provenance rules and the bounded supervisor
are imported from the frozen pilot implementation. This file only supplies new
per-unit authorization, child handoff, evidence orchestration and audit gating.
"""
from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

from string_isonoise.exceptions import (
    ConfigurationError, InfeasibleNoise, MutationSpaceExhausted,
    OracleExecutionTimeout, UnsuitableValidation, UpstreamError,
)
from string_isonoise.experiment.audited_unit import worker_supervisor
from string_isonoise.oracle.c_trusted_oracle import CProgramTrustedOracle, resolve_c_subject
from tools.stage5 import first_six_final_authorization as approval
from tools.stage5 import first_six_final_auditor as independent
from tools.stage5 import revised_final_execution_foundation as foundation
from tools.stage5 import revised_final_execution_worker as science
from tools.stage5 import revised_final_preparation as preparation
from tools.stage5.revised_final_output_store import FinalOutputStore, fd_path, require_handoff


TIMEOUT = 900


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _load_unit(package, unit_id):
    approval_sha, unit = approval.require_approved_unit(package, unit_id)
    contract = foundation.unit_contract(package, unit_id)
    approval.require(contract["status"] == "RUNNABLE_CONTRACT_ONLY" and
                     contract["provenance"] == unit and
                     unit["unit_output"] == "raw/" + unit_id,
                     "Prospective scientific unit is not an approved prepared unit")
    manifest_path = Path(contract["manifest_path"])
    raw = foundation._regular_bytes(manifest_path)
    approval.require(sha256(raw).hexdigest() == unit["manifest_sha256"],
                     "Prospective frozen manifest changed")
    return approval_sha, unit, contract, manifest_path, raw


def run_unit(unit_id: str) -> dict:
    """Only a durable controller STARTED record may dispatch one approved unit."""
    approval.require(type(unit_id) is str and unit_id in approval.UNIT_IDS,
                     "Prospective worker rejects units outside first six")
    package = foundation.verify_prepared_package()
    approval_sha, unit, contract, manifest_path, manifest_raw = _load_unit(package, unit_id)
    from tools.stage5 import first_six_final_batch as batch
    batch.require_started_unit(unit_id, approval_sha)
    with FinalOutputStore(approval.ROOT, approval.OUTPUT) as store:
        approval.require(store._entry(unit_id) is None and
                         store._entry("." + unit_id + ".stage") is None,
                         "Existing unit or staged evidence blocks C resolution")
    record, _ = science._load_clean_and_context(package, unit)
    binding = package.subject_bindings[unit["subject_key"]]
    # Parent resolves only after the new approval and durable attempt record.
    spec = resolve_c_subject(binding["benchmark_type"], Path(binding["benchmark"]),
                             binding["subject"], build_root=binding["c_build_root"],
                             kill_grace_seconds=2)
    live = spec.identity()
    science.verify_final_c_provenance(record.metadata["benchmark_identity"], live)
    with FinalOutputStore(approval.ROOT, approval.OUTPUT, create=True) as store:
        approval.require(store._entry(unit_id) is None,
                         "Existing canonical final unit blocks retry")
        stage_name, stage_fd = store.create_stage(unit_id)
        try:
            return _supervise_stage(store, stage_name, stage_fd, package, unit,
                                    contract, approval_sha, manifest_path,
                                    manifest_raw, live)
        finally:
            os.close(stage_fd)


def _supervise_stage(store, stage_name, stage_fd, package, unit, contract,
                     approval_sha, manifest_path, manifest_raw, live):
    unit_id = unit["unit_id"]
    stage = fd_path(stage_fd)
    science.write_once(stage / "settings.json", science.canonical(unit))
    started = _now()
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONOPTIMIZE="0",
               PYTHONHASHSEED=str(unit["base_seed"]),
               STRING_ISONOISE_UNIT_SUPERVISOR_PID=str(os.getpid()))
    env["PYTHONPATH"] = str(approval.ROOT / "src") + os.pathsep + \
                        str(approval.ROOT) + os.pathsep + env.get("PYTHONPATH", "")
    command = [sys.executable, "-m", "tools.stage5.first_six_final_worker",
               "_child", unit_id, str(store.raw_fd), str(stage_fd)]
    exit_code, expired, elapsed = science.supervise_command(
        command, stage / "worker.log", TIMEOUT, env=env, cwd=approval.ROOT,
        pass_fds=(store.raw_fd, stage_fd))
    result_path = stage / "result.json"
    approval.require(not (expired and result_path.exists()),
                     "Timed-out child left partial result; stage preserved")
    if expired and not result_path.exists():
        science.write_once(result_path, science.canonical({
            "schema_version": 1, "outcome": "timeout", "reason": "900-second whole-unit deadline",
            "unit_id": unit_id, "unit_provenance_sha256": contract["unit_provenance_sha256"],
            "execution_approval_sha256": approval_sha,
            "manifest_sha256": unit["manifest_sha256"],
            "full_grid_primary_status": "INCONCLUSIVE", "execution_environment": live}))
    approval.require(exit_code == 0 or expired,
                     "Child failed unexpectedly; partial stage preserved")
    approval.require(result_path.is_file(), "Child left no terminal result")
    result = independent.scientific._json(independent.scientific._raw(result_path))
    approval.require(result.get("outcome") in {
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
        "noise_manifest": str(manifest_path), "noise_sha256": unit["manifest_sha256"],
        "clean_evidence_sha256": unit["evidence_sha256"],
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
        checked = independent.audit_stage(stage, package, unit_id, manifest_raw,
                                          expected_environment=live)
        if result["outcome"] == "completed":
            approval.require(checked["verdict"] == "PASS" and
                             checked["condition_count"] == 4,
                             "Independent paired audit did not PASS")
            science.write_once(stage / "independent-audit.json",
                               science.canonical(checked["audit_evidence"]))
        else:
            approval.require(checked["verdict"] == "PASS" and
                             checked["scientifically_completed"] is False and
                             checked["terminal_status"] == result["outcome"],
                             "Unsuccessful scientific result was not independently classified")
    except BaseException as exc:
        # A diagnostic is additional unpublished evidence, never an audit PASS.
        try:
            science.write_once(stage / "independent-audit-failure.json",
                               science.canonical({
                                   "schema_version": 1, "verdict": "FAIL", "unit_id": unit_id,
                                   "result_sha256": sha256(result_path.read_bytes()).hexdigest(),
                                   "receipt_sha256": sha256((stage / "receipt.json").read_bytes()).hexdigest(),
                                   "error_type": type(exc).__name__, "reason": str(exc),
                                   "audit_completed": _now()}))
        except BaseException as diagnostic_error:
            raise ConfigurationError("Audit and diagnostic persistence failed; stage preserved") from exc
        raise
    fresh = foundation.verify_prepared_package()
    current_sha, current_unit, _, _, current_manifest = _load_unit(fresh, unit_id)
    approval.require(current_sha == approval_sha and current_unit == unit and
                     current_manifest == manifest_raw,
                     "Approval or frozen unit changed before publication")
    from tools.stage5 import first_six_final_batch as batch
    batch.require_started_unit(unit_id, approval_sha)
    store.publish(stage_name, stage_fd, unit_id)
    return {"unit_id": unit_id, "outcome": result["outcome"],
            "receipt_sha256": sha256((stage / "receipt.json").read_bytes()).hexdigest(),
            "audit_verdict": checked["verdict"]}


def _child(unit_id: str, raw_fd: int, stage_fd: int) -> int:
    """A supervised child accepts only inherited handles for its approved stage."""
    worker_supervisor()
    # Parent already ran the full independent preparation preflight. Match the
    # original child by rechecking pinned plan/index and subject allocation
    # without spending the 900-second scientific clock on the full package audit.
    plan_path = foundation.PACKAGE / "experiment-plan.json"
    index_path = foundation.PACKAGE / "package-index.json"
    plan = foundation._strict_json(foundation._pinned_bytes(
        plan_path, foundation.PINNED_SHA256["plan"]), plan_path)
    index = foundation._strict_json(foundation._pinned_bytes(
        index_path, foundation.PINNED_SHA256["index"]), index_path)
    metadata, count = foundation.gate.require_final_protocol_approval()
    approval.require(count == 3960 and
                     index.get("plan_sha256") == foundation.PINNED_SHA256["plan"],
                     "Child frozen plan or protocol identity changed")
    package = foundation.VerifiedPackage(plan, index, metadata["subject_bindings"],
                                         {}, foundation.PACKAGE)
    approval_sha, unit, contract, manifest_path, manifest_raw = _load_unit(package, unit_id)
    from tools.stage5 import first_six_final_batch as batch
    batch.require_started_unit(unit_id, approval_sha)
    stage = require_handoff(raw_fd, stage_fd, approval.OUTPUT, unit_id)
    approval.require(independent.scientific._json(
        independent.scientific._raw(stage / "settings.json")) == unit,
        "Child staging settings differ from frozen unit")
    record, context = science._load_clean_and_context(package, unit)
    binding = package.subject_bindings[unit["subject_key"]]
    spec = resolve_c_subject(binding["benchmark_type"], Path(binding["benchmark"]),
                             binding["subject"], build_root=binding["c_build_root"],
                             kill_grace_seconds=2)
    live = spec.identity()
    science.verify_final_c_provenance(record.metadata["benchmark_identity"], live)
    candidates = preparation.validation_inputs_without_outputs(spec)
    truth = CProgramTrustedOracle(spec, timeout_seconds=2)
    try:
        output = science.execute_paired(
            unit, record.T, context, candidates, truth, manifest_raw,
            unit_provenance_sha256=contract["unit_provenance_sha256"],
            approval_sha256=approval_sha)
    except science.CleanGateRejected as exc:
        result = dict(exc.evidence, reason=str(exc), execution_environment=live)
        science.write_once(stage / "validation.jsonl", exc.validation_bytes)
    except (UnsuitableValidation, InfeasibleNoise, OracleExecutionTimeout,
            UpstreamError, MutationSpaceExhausted, science.QueryBudgetMismatch) as exc:
        result = science._terminal_science_failure(
            exc, unit, contract["unit_provenance_sha256"], approval_sha, live)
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
    if len(argv) == 4 and argv[0] == "_child":
        return _child(argv[1], int(argv[2]), int(argv[3]))
    raise SystemExit("This module is child-only; use the approved first-six batch controller")


if __name__ == "__main__":
    raise SystemExit(main())

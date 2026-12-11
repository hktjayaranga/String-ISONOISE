"""Final-only paired scientific unit and separately gated production dispatcher.

The public synthetic interface accepts only synthetic subject keys and writes to
an isolated caller directory. The production CLI first requires a future direct
researcher execution approval; none is created by this module.
"""
from __future__ import annotations

from dataclasses import dataclass
import ctypes
from hashlib import sha256
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
from datetime import datetime, timezone

from string_isonoise.core.algorithm import string_isonoise
from string_isonoise.core.detection_oracle import build_detection_oracle
from string_isonoise.core.trusted_set import general_inputs
from string_isonoise.evaluation.clean_validation import validate_clean
from string_isonoise.evaluation.detection_metrics import precision_recall_f1, predicted_noisy_set
from string_isonoise.evaluation.query_metrics import query_metrics
from string_isonoise.evaluation.recovery_metrics import evaluate_oracle
from string_isonoise.exceptions import (
    ConfigurationError, InfeasibleNoise, MutationSpaceExhausted,
    OracleExecutionTimeout, UnsuitableValidation, UpstreamError,
)
from string_isonoise.experiment.full_relabelling import full_relabelling
from string_isonoise.experiment.no_correction import no_correction
from string_isonoise.experiment.noise_injection import apply_manifest
from string_isonoise.experiment.random_relabelling import random_relabelling
from string_isonoise.experiment.runner import fingerprint, source_identity
from string_isonoise.grammar2fix.evidence_loader import load_evidence
from string_isonoise.io import evidence_digest, evidence_rows, json_value
from string_isonoise.models import Correction, Label, LabelledTest, NoiseManifest, training_set
from string_isonoise.oracle.c_trusted_oracle import CProgramTrustedOracle, resolve_c_subject
from string_isonoise.experiment.audited_unit import worker_supervisor
from string_isonoise.randomness import derive_seed, rng_for
from tools.stage5 import revised_final_execution_authorization as authorization
from tools.stage5 import revised_final_execution_foundation as foundation
from tools.stage5 import revised_final_preparation as preparation
from tools.stage5.revised_final_output_store import FinalOutputStore, fd_path, require_handoff


CONDITIONS = foundation.CONDITIONS
TIMEOUT = 900
HISTORICAL_PLATFORM = "Linux-7.0.0-38-generic-x86_64-with-glibc2.43"
LIVE_PLATFORM = "Linux-7.0.0-42-generic-x86_64-with-glibc2.43"
HISTORICAL_WATCHDOG = {
    "watchdog_path": "/usr/bin/timeout",
    "watchdog_sha256": "f84e76ea4da1e0c4e92254bd0d7dccdabe2c8b3098e734f27997dae3ee5d8e02",
}
LIVE_WATCHDOG = {
    "watchdog_path": "/usr/bin/gnutimeout",
    "watchdog_sha256": "1ba715580334044dbd32873bddd7f8a19687cda1cf5e9f44be7266af6c048766",
}


def require(condition: bool, reason: str) -> None:
    if not condition:
        raise ConfigurationError(reason)


def canonical(value) -> bytes:
    return (json.dumps(json_value(value), sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def write_once(path: Path, raw: bytes) -> None:
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def jsonl(T) -> bytes:
    return b"".join((json.dumps(json_value(row), sort_keys=True, allow_nan=False) + "\n").encode()
                    for row in evidence_rows(T))


def manifest_snapshot(raw: bytes) -> NoiseManifest:
    """Parse exactly the bytes whose plan hash was verified, never reopen them."""
    from tools.stage5.revised_final_protocol_gate import _unique_pairs, _reject_json_constant
    try:
        row = json.loads(raw.decode(), object_pairs_hook=_unique_pairs,
                         parse_constant=_reject_json_constant)
        require(isinstance(row, dict), "Invalid frozen manifest")
        row["eligible"] = tuple(tuple(x) for x in row["eligible"])
        row["selected"] = tuple(Correction(tuple(c["input"]), Label(c["old"]),
                                           Label(c["new"])) for c in row["selected"])
        return NoiseManifest(**row)
    except (UnicodeError, ValueError, KeyError, TypeError) as exc:
        raise ConfigurationError("Malformed frozen noise manifest") from exc


def verify_final_c_provenance(saved: dict, live: dict) -> None:
    """Final execution rule; preparation's kernel exception is not a credential."""
    require(isinstance(saved, dict) and isinstance(live, dict) and
            isinstance(saved.get("execution"), dict) and
            isinstance(live.get("execution"), dict),
            "Missing final C execution identity")
    old, new = saved["execution"], live["execution"]
    ignored = {"platform", "watchdog_path", "watchdog_sha256"}
    require(old.get("platform") == HISTORICAL_PLATFORM and
            new.get("platform") == LIVE_PLATFORM and
            all(old.get(k) == v for k, v in HISTORICAL_WATCHDOG.items()) and
            all(new.get(k) == v for k, v in LIVE_WATCHDOG.items()) and
            {k: v for k, v in old.items() if k not in ignored} ==
            {k: v for k, v in new.items() if k not in ignored} and
            all(saved.get(k) == live.get(k) for k in ("sha256", "build", "family", "subject")),
            "Unapproved final C source, build, platform, watchdog or runtime difference")


def _validation_identity(candidates, Tclean, unit) -> tuple:
    candidates = tuple(candidates)
    require(len(candidates) == len(set(candidates)) and bool(candidates),
            "Validation candidate inputs are missing or duplicated")
    heldout = tuple(x for x in candidates if x not in Tclean)
    require(bool(heldout) and
            fingerprint([list(x) for x in candidates]) == unit["validation_candidate_inputs_sha256"] and
            fingerprint([list(x) for x in heldout]) == unit["heldout_validation_inputs_sha256"] and
            len(candidates) == unit["validation_candidate_count"] and
            len(heldout) == unit["heldout_validation_count"] and
            len(candidates) - len(heldout) == unit["validation_overlap_removed"],
            "Held-out validation input identity differs from frozen preparation")
    return candidates, heldout


def _unit_inputs(unit, Tclean, manifest_raw: bytes) -> NoiseManifest:
    require(unit.get("manifest_status") == "PREPARED" and unit.get("execution_eligible") is True,
            "INFEASIBLE_NOISE unit is never runnable")
    require(unit.get("N") == 30 and unit.get("D") == 22 and
            unit.get("conditions") == list(CONDITIONS) and
            unit.get("whole_unit_timeout_seconds") == TIMEOUT and
            unit.get("oracle_execution_timeout_seconds") == 2 and
            unit.get("c_kill_grace_seconds") == 2,
            "Final scientific settings differ from approved protocol")
    require(evidence_digest(Tclean) == unit["evidence_sha256"] and
            sha256(manifest_raw).hexdigest() == unit["manifest_sha256"],
            "Clean evidence or frozen noise manifest changed")
    seed = unit["base_seed"]
    require(type(seed) is int and unit["noise_seed"] ==
            derive_seed(seed, "noise", unit["evidence_sha256"], unit["requested_rate"]) and
            unit["sison_seed"] == derive_seed(seed, "sison") and
            unit["rnd_seed"] == derive_seed(seed, "random"),
            "Final unit random-stream identity differs")
    manifest = manifest_snapshot(manifest_raw)
    require(manifest.subject == unit["subject_key"] and manifest.run_id == unit["run_id"] and
            manifest.rate == unit["requested_rate"] and manifest.seed == unit["noise_seed"] and
            manifest.evidence_sha256 == unit["evidence_sha256"],
            "Frozen manifest belongs to a different unit")
    return manifest


class CleanGateRejected(Exception):
    def __init__(self, evidence: dict, validation_bytes: bytes):
        super().__init__("Frozen clean-validation suitability gate rejected this unit")
        self.evidence = evidence
        self.validation_bytes = validation_bytes


class QueryBudgetMismatch(Exception):
    pass


@dataclass(frozen=True)
class ScientificOutput:
    result: dict
    artifacts: dict[str, bytes]


def execute_paired(unit: dict, Tclean: dict, context, candidates: tuple,
                   trusted_oracle, manifest_raw: bytes, *, unit_provenance_sha256: str,
                   approval_sha256: str) -> ScientificOutput:
    """Execute the frozen primitives on one already verified clean evidence set.

    The manifest is used only for controlled injection and independent metrics.
    No injected-truth set is supplied to String-ISONOISE or RND.
    """
    require(sys.flags.optimize == 0, "Optimized Python would disable scientific assertions")
    manifest = _unit_inputs(unit, Tclean, manifest_raw)
    candidates, heldout = _validation_identity(candidates, Tclean, unit)
    validation = training_set(LabelledTest(x, trusted_oracle(x)) for x in candidates)
    try:
        gate, suite = validate_clean(Tclean, context, validation,
                                     foundation.CLEAN_ACCEPTANCE, final=True)
    except UnsuitableValidation as exc:
        exc.validation_bytes = jsonl({x: validation[x] for x in heldout})
        raise
    clean_model = build_detection_oracle(Tclean, context)
    clean_predictions = {x: clean_model(x) for x in sorted(suite)}
    base = {
        "schema_version": 1, "unit_id": unit["unit_id"],
        "unit_provenance_sha256": unit_provenance_sha256,
        "execution_approval_sha256": approval_sha256,
        "manifest_sha256": unit["manifest_sha256"],
        "clean_evidence_sha256": unit["evidence_sha256"],
        "validation_candidate_inputs_sha256": unit["validation_candidate_inputs_sha256"],
        "heldout_validation_inputs_sha256": unit["heldout_validation_inputs_sha256"],
        "clean_validation": gate,
        "clean_validation_predictions": evidence_rows(clean_predictions),
        "full_grid_primary_status": "INCONCLUSIVE",
    }
    artifacts = {"validation.jsonl": jsonl(suite)}
    if not gate["accepted"]:
        raise CleanGateRejected(dict(base, outcome="clean_validation_rejected"),
                                artifacts["validation.jsonl"])
    noisy = apply_manifest(Tclean, context, manifest)
    original_noisy = dict(noisy)
    require(set(noisy) == set(Tclean) and
            not ({c.input for c in manifest.selected} &
                 (set(Tclean) - set(general_inputs(Tclean, context)))),
            "Frozen noise modified a protected input")
    sison = string_isonoise(dict(noisy), LabelledTest(context.f, Label.FAIL),
                            22, 30, trusted_oracle, context,
                            rng_for(unit["base_seed"], "sison"))
    rnd = random_relabelling(dict(noisy), context, trusted_oracle, sison.QR,
                             rng_for(unit["base_seed"], "random"))
    require(noisy == original_noisy and Tclean[context.f] is Label.FAIL,
            "Paired-condition execution contaminated the common noisy snapshot")
    if rnd.QR != sison.QR:
        raise QueryBudgetMismatch("Actual SISON/RND new trusted-query count differs")
    suites = {"NC": no_correction(noisy), "RND": rnd.T, "SISON": sison.T,
              "FULL": full_relabelling(Tclean, noisy)}
    require(set(suites) == set(CONDITIONS) and all(set(T) == set(Tclean) for T in suites.values()),
            "Four conditions do not share one frozen input set")
    predicted = predicted_noisy_set(sison, "union_suspicious")
    truth = {c.input for c in manifest.selected}
    predictions = {}
    recovery = {}
    for name in CONDITIONS:
        T = suites[name]
        learner = build_detection_oracle(T, context)
        predictions[name] = evidence_rows({x: learner(x) for x in sorted(suite)})
        recovery[name] = evaluate_oracle(learner, suite)
        artifacts[name + ".jsonl"] = jsonl(T)
    artifacts.update({
        "trace.json": canonical(sison.trace),
        "confirmed_noise.json": canonical(sison.C),
        "verified_cache.json": canonical(evidence_rows(sison.V)),
        "random_selected.json": canonical(rnd.selected),
    })
    result = dict(base,
        outcome="completed", algorithm_status=sison.status,
        detection=precision_recall_f1(predicted, truth),
        predicted_noisy_inputs=sorted(predicted),
        query={"SISON": query_metrics(sison.QR, len(sison.C)),
               "RND": query_metrics(rnd.QR, len(rnd.C))},
        recovery=recovery, heldout_predictions=predictions,
        paired_fail_f1={
            "SISON_minus_RND": recovery["SISON"]["Fail"]["f1"] - recovery["RND"]["Fail"]["f1"],
            "SISON_minus_NC": recovery["SISON"]["Fail"]["f1"] - recovery["NC"]["Fail"]["f1"],
            "SISON_minus_FULL": recovery["SISON"]["Fail"]["f1"] - recovery["FULL"]["Fail"]["f1"],
        },
        actual_noise={"requested_rate": unit["requested_rate"],
                      "eligible_count": len(manifest.eligible),
                      "flips": manifest.number_applied,
                      "realized_eligible_rate": manifest.number_applied / len(manifest.eligible),
                      "full_training_fraction": manifest.number_applied / len(Tclean)},
        additional_grammar2fix_queries=0, full_reference_new_queries=0,
    )
    return ScientificOutput(json_value(result), artifacts)


def _terminal_science_failure(exc, unit, provenance_sha256, approval_sha256,
                              environment) -> dict:
    status = "query_budget_mismatch" if isinstance(exc, QueryBudgetMismatch) else type(exc).__name__
    result = {"schema_version": 1, "outcome": status, "reason": str(exc),
              "unit_id": unit["unit_id"], "unit_provenance_sha256": provenance_sha256,
              "execution_approval_sha256": approval_sha256,
              "manifest_sha256": unit["manifest_sha256"],
              "full_grid_primary_status": "INCONCLUSIVE",
              "execution_environment": environment}
    if isinstance(exc, OracleExecutionTimeout):
        result.update(exc.as_record())
    return result


def run_synthetic(unit: dict, Tclean: dict, context, candidates: tuple,
                  trusted_oracle, manifest_raw: bytes, output: Path) -> dict:
    """Separate test interface: synthetic key and isolated path are mandatory."""
    require(sys.flags.optimize == 0, "Optimized Python would disable scientific assertions")
    require(str(unit.get("subject_key", "")).startswith("synthetic:"),
            "Synthetic interface rejects production subject identities")
    output = Path(output).resolve(strict=False)
    require(not output.is_relative_to(authorization.ROOT / "results") and
            not output.is_relative_to(preparation.FINAL_PREPARATION),
            "Synthetic output may not use a production results namespace")
    require(not output.exists(), "Synthetic output already exists")
    output.mkdir(parents=True, exist_ok=False)
    try:
        write_once(output / "settings.json", canonical(unit))
        write_once(output / "worker.log", b"synthetic paired execution\n")
        synthetic_approval = "SYNTHETIC_ONLY_NO_PRODUCTION_AUTHORIZATION"
        try:
            science = execute_paired(unit, Tclean, context, candidates, trusted_oracle,
                                     manifest_raw, unit_provenance_sha256=fingerprint(unit),
                                     approval_sha256=synthetic_approval)
        except CleanGateRejected as exc:
            result = dict(exc.evidence, reason=str(exc))
            write_once(output / "validation.jsonl", exc.validation_bytes)
        except (UnsuitableValidation, InfeasibleNoise, OracleExecutionTimeout,
                UpstreamError, MutationSpaceExhausted, QueryBudgetMismatch) as exc:
            result = _terminal_science_failure(exc, unit, fingerprint(unit),
                                               synthetic_approval, None)
            if isinstance(exc, UnsuitableValidation) and hasattr(exc, "validation_bytes"):
                write_once(output / "validation.jsonl", exc.validation_bytes)
        else:
            result = science.result
            for name, raw in science.artifacts.items():
                write_once(output / name, raw)
        write_once(output / "result.json", canonical(result))
        receipt = {"schema_version": 1, "unit_id": unit["unit_id"],
                   "unit_provenance_sha256": fingerprint(unit),
                   "execution_approval_sha256": synthetic_approval,
                   "settings_sha256": sha256((output / "settings.json").read_bytes()).hexdigest(),
                   "noise_sha256": sha256(manifest_raw).hexdigest(),
                   "clean_evidence_sha256": unit["evidence_sha256"],
                   "scientific_source_identity": foundation.DEVELOPMENT_SOURCE_IDENTITY,
                   "noise_manifest": "SYNTHETIC_IN_MEMORY", "timeout_seconds": TIMEOUT,
                   "worker_exit_code": 0, "terminal_status": result["outcome"],
                   "started": "SYNTHETIC", "completed": "SYNTHETIC",
                   "elapsed_seconds": 0,
                   "scientific_started": "SYNTHETIC",
                   "scientific_completed": "SYNTHETIC",
                   "scientific_elapsed_seconds": 0, "environment": None,
                   "artifacts": {p.name: sha256(p.read_bytes()).hexdigest()
                                 for p in output.iterdir() if p.is_file()}}
        write_once(output / "receipt.json", canonical(receipt))
        return result
    except BaseException:
        # Preserve partial evidence. No automatic deletion or retry.
        raise


def run_production_unit(unit_id: str) -> dict:
    """Run exactly one pinned unit after the future approval and full preflight."""
    approval_sha = authorization.require_approved_unit(unit_id)
    package = foundation.verify_prepared_package()
    contract = foundation.unit_contract(package, unit_id)
    require(contract["status"] == "RUNNABLE_CONTRACT_ONLY", "Infeasible unit cannot run")
    unit = contract["provenance"]
    authorization.require_pilot_unit(unit)
    output = authorization.OUTPUT / unit["unit_output"]
    require(unit["unit_output"] == "raw/" + unit_id and
            output.parent == authorization.OUTPUT / "raw" and
            output.name == unit_id,
            "Unapproved final unit output path")
    manifest_path = Path(contract["manifest_path"])
    manifest_raw = foundation._regular_bytes(manifest_path)
    require(sha256(manifest_raw).hexdigest() == unit["manifest_sha256"],
            "Frozen final manifest changed")
    # Recheck immediately before dispatch. A manually constructed VerifiedPackage
    # cannot supply execution authorization or bypass a changed manifest.
    require(authorization.require_approved_unit(unit_id) == approval_sha,
            "Execution approval changed")
    package = foundation.verify_prepared_package()
    contract = foundation.unit_contract(package, unit_id)
    require(contract["status"] == "RUNNABLE_CONTRACT_ONLY" and
            contract["provenance"] == unit and
            sha256(foundation._regular_bytes(manifest_path)).hexdigest() == unit["manifest_sha256"],
            "Final unit changed immediately before dispatch")
    authorization.require_pilot_unit(contract["provenance"])
    record, context = _load_clean_and_context(package, unit)
    baseline = package.subject_bindings[unit["subject_key"]]
    spec = resolve_c_subject(baseline["benchmark_type"], Path(baseline["benchmark"]),
                             baseline["subject"], build_root=baseline["c_build_root"],
                             kill_grace_seconds=2)
    live = spec.identity()
    verify_final_c_provenance(record.metadata["benchmark_identity"], live)
    return _supervise_paired_unit(unit_id, unit, contract, approval_sha, record, context,
                                  manifest_path, manifest_raw, live, baseline)


def _supervise_paired_unit(unit_id, unit, contract, approval_sha, record, context,
                           manifest_path, manifest_raw, live, baseline):
    """All publication I/O is anchored to directory handles below the approved root."""
    with FinalOutputStore(authorization.ROOT, authorization.OUTPUT, create=True) as store:
        existing_fd = store.open_existing(unit_id)
        if existing_fd is not None:
            os.close(existing_fd)
            from tools.stage5.audit_revised_final_results import audit_production_unit
            return audit_production_unit(unit_id)
        stage_name, stage_fd = store.create_stage(unit_id)
        try:
            return _supervise_in_stage(store, stage_name, stage_fd, unit_id, unit, contract,
                                       approval_sha, record, context, manifest_path,
                                       manifest_raw, live, baseline)
        finally:
            os.close(stage_fd)


def _supervise_in_stage(store, stage_name, stage_fd, unit_id, unit, contract,
                        approval_sha, record, context, manifest_path, manifest_raw, live, baseline):
    """Time the scientific child only, then audit and publish outside that clock.

    The receipt's scientific_started/completed/elapsed_seconds describe the
    supervised child. Independent audit chronology is stored in its separate
    create-only sidecar; a failed audit leaves diagnostics in unpublished staging.
    """
    stage = fd_path(stage_fd)
    write_once(stage / "settings.json", canonical(unit))
    started = datetime.now(timezone.utc).isoformat()
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONOPTIMIZE="0",
               PYTHONHASHSEED=str(unit["base_seed"]),
               STRING_ISONOISE_UNIT_SUPERVISOR_PID=str(os.getpid()))
    env["PYTHONPATH"] = str(authorization.ROOT / "src") + os.pathsep + \
                        str(authorization.ROOT) + os.pathsep + env.get("PYTHONPATH", "")
    command = [sys.executable, "-m", "tools.stage5.revised_final_execution_worker",
               "_child", unit_id, str(store.raw_fd), str(stage_fd)]
    exit_code, expired, elapsed = supervise_command(command, stage / "worker.log",
                                                    TIMEOUT, env=env, cwd=authorization.ROOT,
                                                    pass_fds=(store.raw_fd, stage_fd))
    result_path = stage / "result.json"
    require(not (expired and result_path.exists()),
            "Timed-out worker left a partial result; preserve staging for explicit review")
    if expired and not result_path.exists():
        write_once(result_path, canonical({
            "schema_version": 1, "outcome": "timeout", "reason": "900-second whole-unit deadline",
            "unit_id": unit_id, "unit_provenance_sha256": contract["unit_provenance_sha256"],
            "execution_approval_sha256": approval_sha,
            "manifest_sha256": unit["manifest_sha256"],
            "full_grid_primary_status": "INCONCLUSIVE",
            "execution_environment": live}))
    require(exit_code == 0 or expired,
            "Worker failed unexpectedly; preserved partial attempt")
    require(result_path.is_file(), "Worker produced no terminal result; partial attempt preserved")
    result = json.loads(result_path.read_text())
    require(result.get("outcome") in {"completed", "clean_validation_rejected",
                                      "UnsuitableValidation", "InfeasibleNoise",
                                      "OracleExecutionTimeout", "UpstreamError",
                                      "MutationSpaceExhausted", "timeout",
                                      "query_budget_mismatch"},
            "Unclassified worker result; partial attempt preserved")
    status = result["outcome"]
    scientific_completed = datetime.now(timezone.utc).isoformat()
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
        "terminal_status": status, "started": started,
        "completed": scientific_completed,
        "elapsed_seconds": elapsed,
        "scientific_started": started,
        "scientific_completed": scientific_completed,
        "scientific_elapsed_seconds": elapsed,
        "environment": result.get("execution_environment"),
        "artifacts": {p.name: sha256(p.read_bytes()).hexdigest()
                      for p in stage.iterdir() if p.is_file() and p.name != "receipt.json"},
    }
    write_once(stage / "receipt.json", canonical(receipt))
    # Audit the staged output before any canonical result is published.
    from tools.stage5 import audit_revised_final_results as independent_results
    audit_started = datetime.now(timezone.utc)
    try:
        if status == "completed":
            truth, audit_live = independent_results.checked_reference_oracle(
                record.metadata["benchmark_identity"], baseline, unit=unit)
            audited = independent_results.audit_unit(stage, unit, record.T, context, manifest_raw,
                expected_provenance_sha256=contract["unit_provenance_sha256"],
                expected_approval_sha256=approval_sha, expected_environment=live,
                reference_oracle=truth, reference_identity=audit_live,
                anchored_output=True)
            write_once(stage / "independent-audit.json", canonical(audited["audit_evidence"]))
        else:
            truth = None
            if status in {"clean_validation_rejected", "UnsuitableValidation"}:
                truth, _ = independent_results.checked_reference_oracle(
                    record.metadata["benchmark_identity"], baseline, unit=unit)
            independent_results.audit_unsuccessful(stage, unit,
                expected_provenance_sha256=contract["unit_provenance_sha256"],
                expected_approval_sha256=approval_sha,
                Tclean=record.T, context=context, reference_oracle=truth,
                anchored_output=True)
    except BaseException as exc:
        # This is an operational diagnostic in the unpublished staging tree,
        # never a terminal scientific receipt or a substitute audit verdict.
        audit_completed = datetime.now(timezone.utc)
        write_once(stage / "independent-audit-failure.json", canonical({
            "schema_version": 1, "verdict": "FAIL", "unit_id": unit_id,
            "expected_reference_identity": live,
            "result_sha256": sha256(result_path.read_bytes()).hexdigest(),
            "receipt_sha256": sha256((stage / "receipt.json").read_bytes()).hexdigest(),
            "error_type": type(exc).__name__, "reason": str(exc),
            "audit_started": audit_started.isoformat(),
            "audit_completed": audit_completed.isoformat(),
            "audit_elapsed_seconds": (audit_completed - audit_started).total_seconds(),
        }))
        raise
    require(authorization.require_approved_unit(unit_id) == approval_sha,
            "Approval changed before publication")
    fresh = foundation.verify_prepared_package()
    require(foundation.unit_contract(fresh, unit_id)["provenance"] == unit,
            "Unit provenance changed before publication")
    store.publish(stage_name, stage_fd, unit_id)
    output = fd_path(stage_fd)
    return {"unit_id": unit_id, "outcome": status, "receipt_sha256":
            sha256((output / "receipt.json").read_bytes()).hexdigest()}


def supervise_command(command: list[str], log_path: Path, timeout: float, *, env: dict,
                      cwd: Path, pass_fds: tuple[int, ...] = ()) -> tuple[int, bool, float]:
    """One child in its own session with a hard wall-clock deadline.

    This helper has no final-data access and can be tested with disposable
    synthetic subprocesses. A cleanup failure preserves staging and raises.
    """
    require(sys.flags.optimize == 0 and 0 < timeout <= TIMEOUT,
            "Invalid whole-unit supervisor deadline")
    clock = time.monotonic()
    with Path(log_path).open("xb") as stream:
        child = subprocess.Popen(command, cwd=cwd, env=env, stdout=stream,
                                 stderr=subprocess.STDOUT, start_new_session=True,
                                 pass_fds=pass_fds)
        expired = False
        try:
            child.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            expired = True
            _terminate_tree(child)
        except BaseException:
            _terminate_tree(child)
            raise
    return child.returncode, expired, time.monotonic() - clock


def _load_clean_and_context(package, unit):
    """Read the exact Stage 4 evidence independently accepted by preparation."""
    binding = package.subject_bindings[unit["subject_key"]]
    record = load_evidence(Path(binding["evidence"]))
    require(record.metadata["run_id"] == unit["run_id"] and
            evidence_digest(record.T) == unit["evidence_sha256"] and
            source_identity() == foundation.DEVELOPMENT_SOURCE_IDENTITY,
            "Final clean baseline or scientific source differs")
    return record, record.context


def _child(unit_id: str, raw_fd: int, stage_fd: int) -> int:
    """Only the supervised production parent can enter the C execution path."""
    worker_supervisor()
    approval_sha = authorization.require_approved_unit(unit_id)
    stage = require_handoff(raw_fd, stage_fd, authorization.OUTPUT, unit_id)
    plan = foundation._strict_json(foundation._pinned_bytes(
        foundation.PACKAGE / "experiment-plan.json", foundation.PINNED_SHA256["plan"]),
        foundation.PACKAGE / "experiment-plan.json")
    index = foundation._strict_json(foundation._pinned_bytes(
        foundation.PACKAGE / "package-index.json", foundation.PINNED_SHA256["index"]),
        foundation.PACKAGE / "package-index.json")
    metadata, count = foundation.gate.require_final_protocol_approval()
    require(count == 3960 and index.get("plan_sha256") == foundation.PINNED_SHA256["plan"],
            "Final child plan identity changed")
    rows = [row for row in plan["units"] if row.get("unit_id") == unit_id]
    require(len(rows) == 1, "Final child unit identity missing or duplicated")
    unit = rows[0]
    authorization.require_pilot_unit(unit)
    require(unit.get("manifest_status") == "PREPARED" and
            unit.get("execution_eligible") is True and
            unit.get("subject_key") in metadata["final_subjects"] and
            unit.get("unit_output") == "raw/" + unit_id and
            unit.get("approved_protocol_sha256") == foundation.PINNED_SHA256["protocol"] and
            unit.get("conditions") == list(CONDITIONS) and
            unit.get("N") == 30 and unit.get("D") == 22 and
            json.loads((stage / "settings.json").read_text()) == unit,
            "Unapproved or altered final-child staging request")
    manifest_path = foundation._manifest_path(foundation.PACKAGE, unit["manifest_path"])
    require(index["manifest_sha256"].get(unit["manifest_path"]) == unit["manifest_sha256"] and
            sha256(foundation._regular_bytes(manifest_path)).hexdigest() == unit["manifest_sha256"],
            "Final child frozen manifest changed")
    package = foundation.VerifiedPackage(plan, index, metadata["subject_bindings"], {},
                                         foundation.PACKAGE)
    record, context = _load_clean_and_context(package, unit)
    saved = record.metadata["benchmark_identity"]
    baseline = package.subject_bindings[unit["subject_key"]]
    spec = resolve_c_subject(baseline["benchmark_type"], Path(baseline["benchmark"]),
                             baseline["subject"], build_root=baseline["c_build_root"],
                             kill_grace_seconds=2)
    live = spec.identity()
    verify_final_c_provenance(saved, live)
    candidates = preparation.validation_inputs_without_outputs(spec)
    HR = CProgramTrustedOracle(spec, timeout_seconds=2)
    manifest_raw = foundation._regular_bytes(manifest_path)
    try:
        science = execute_paired(unit, record.T, context, candidates, HR, manifest_raw,
                                 unit_provenance_sha256=foundation.fingerprint({
                                     "unit_id": unit_id,
                                     "plan_sha256": foundation.PINNED_SHA256["plan"],
                                     "package_index_sha256": foundation.PINNED_SHA256["index"],
                                     "preparation_approval_sha256": foundation.PINNED_SHA256["successor_approval"],
                                     "manifest_sha256": unit["manifest_sha256"]}),
                                 approval_sha256=approval_sha)
    except CleanGateRejected as exc:
        result = dict(exc.evidence, reason=str(exc), execution_environment=live)
        write_once(stage / "validation.jsonl", exc.validation_bytes)
    except (UnsuitableValidation, InfeasibleNoise, OracleExecutionTimeout,
            UpstreamError, MutationSpaceExhausted, QueryBudgetMismatch) as exc:
        result = _terminal_science_failure(exc, unit, foundation.fingerprint({
            "unit_id": unit_id,
            "plan_sha256": foundation.PINNED_SHA256["plan"],
            "package_index_sha256": foundation.PINNED_SHA256["index"],
            "preparation_approval_sha256": foundation.PINNED_SHA256["successor_approval"],
            "manifest_sha256": unit["manifest_sha256"]}),
                                           approval_sha, live)
        if isinstance(exc, UnsuitableValidation) and hasattr(exc, "validation_bytes"):
            write_once(stage / "validation.jsonl", exc.validation_bytes)
    else:
        result = dict(science.result, execution_environment=live)
        for name, raw in science.artifacts.items():
            write_once(stage / name, raw)
    write_once(stage / "result.json", canonical(result))
    return 0


def _terminate_tree(child) -> None:
    """Stop the worker and its separate-session C watchdog descendants."""
    def children_of(pid):
        try:
            raw = Path(f"/proc/{pid}/task/{pid}/children").read_text()
        except FileNotFoundError:
            return []
        result = []
        for item in raw.split():
            descendant = int(item)
            result.extend(children_of(descendant))
            result.append(descendant)
        return result

    try:
        os.killpg(child.pid, signal.SIGSTOP)
    except ProcessLookupError:
        pass
    descendants = children_of(child.pid)
    for pid in descendants:
        try:
            group = os.getpgid(pid)
            if group != os.getpgrp():
                os.killpg(group, signal.SIGKILL)
        except ProcessLookupError:
            pass
    try:
        os.killpg(child.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    child.wait(timeout=5)
    def still_running(pid):
        try:
            return Path(f"/proc/{pid}/status").read_text().split("State:", 1)[-1].strip()[:1] != "Z"
        except FileNotFoundError:
            return False
    require(not any(still_running(pid) for pid in descendants),
            "Child-process cleanup failed; preserve partial final unit")


def _rename_noreplace(source: Path, destination: Path) -> None:
    """Linux atomic create-only directory publication; never replace a result."""
    libc = ctypes.CDLL(None, use_errno=True)
    renameat2 = libc.renameat2
    renameat2.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int,
                          ctypes.c_char_p, ctypes.c_uint]
    renameat2.restype = ctypes.c_int
    if renameat2(-100, os.fsencode(source), -100, os.fsencode(destination), 1) != 0:
        errno = ctypes.get_errno()
        raise OSError(errno, os.strerror(errno), str(destination))


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) == 2 and argv[0] == "run-unit":
        print(json.dumps(run_production_unit(argv[1]), sort_keys=True))
        return 0
    if len(argv) == 4 and argv[0] == "_child":
        return _child(argv[1], int(argv[2]), int(argv[3]))
    raise SystemExit("usage: revised_final_execution_worker.py run-unit UNIT_ID")


if __name__ == "__main__":
    raise SystemExit(main())

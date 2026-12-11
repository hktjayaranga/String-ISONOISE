"""Read-only independent audit of one final-style paired result.

Replays frozen SISON and RND on saved clean/noisy evidence without calling a C
subject. The saved result flag and metrics are never accepted on their own.
"""
from __future__ import annotations

from hashlib import sha256
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import sys

from string_isonoise.core.algorithm import string_isonoise
from string_isonoise.core.detection_oracle import build_detection_oracle
from string_isonoise.core.trusted_set import general_inputs
from string_isonoise.evaluation.clean_validation import validate_clean
from string_isonoise.evaluation.detection_metrics import precision_recall_f1, predicted_noisy_set
from string_isonoise.evaluation.query_metrics import query_metrics
from string_isonoise.evaluation.recovery_metrics import evaluate_oracle
from string_isonoise.exceptions import ConfigurationError, UnsuitableValidation
from string_isonoise.experiment.full_relabelling import full_relabelling
from string_isonoise.experiment.no_correction import no_correction
from string_isonoise.experiment.noise_injection import apply_manifest
from string_isonoise.experiment.random_relabelling import random_relabelling
from string_isonoise.experiment.runner import fingerprint
from string_isonoise.io import evidence_digest, evidence_rows, json_value
from string_isonoise.models import Correction, Label, LabelledTest, NoiseManifest, canonical_id, training_set
from string_isonoise.oracle.c_trusted_oracle import CProgramTrustedOracle, c_test_files
from string_isonoise.randomness import derive_seed, rng_for
from string_isonoise.grammar2fix.evidence_loader import load_evidence
from string_isonoise.oracle.c_trusted_oracle import resolve_c_subject
from tools.stage5 import revised_final_execution_authorization as authorization
from tools.stage5 import revised_final_execution_foundation as foundation
from tools.stage5 import revised_final_protocol_gate as gate
from tools.stage5.revised_final_output_store import FinalOutputStore, fd_path


def require(ok, reason):
    if not ok:
        raise ConfigurationError(reason)


def _raw(path):
    return gate._regular_bytes(path)


def _json(raw):
    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=gate._unique_pairs,
                          parse_constant=gate._reject_json_constant)
    except (ValueError, UnicodeError) as exc:
        raise ConfigurationError("Malformed final result JSON") from exc


def _labels(raw):
    rows = [_json(line) for line in raw.splitlines() if line.strip()]
    require(all(isinstance(row, dict) and set(row) == {"id", "input", "label"} and
                isinstance(row["input"], list) and row["input"] and
                all(isinstance(s, str) for s in row["input"]) and
                row["id"] == canonical_id(tuple(row["input"])) for row in rows),
            "Invalid labelled-evidence row")
    T = training_set(LabelledTest(tuple(row["input"]), Label(row["label"])) for row in rows)
    require(len(T) == len(rows) and rows == json_value(evidence_rows(T)),
            "Duplicate or out-of-order labelled-evidence row")
    return T


def _manifest(raw):
    row = _json(raw)
    try:
        row["eligible"] = tuple(tuple(x) for x in row["eligible"])
        row["selected"] = tuple(Correction(tuple(c["input"]), Label(c["old"]),
                                           Label(c["new"])) for c in row["selected"])
        return NoiseManifest(**row)
    except (KeyError, TypeError, ValueError) as exc:
        raise ConfigurationError("Invalid saved final noise manifest") from exc


def _verify_live_c_independent(saved: dict, live: dict) -> None:
    require(isinstance(saved, dict) and isinstance(live, dict) and
            isinstance(saved.get("execution"), dict) and
            isinstance(live.get("execution"), dict),
            "Missing independent final C identity")
    old, new = saved["execution"], live["execution"]
    old_watchdog = {"watchdog_path": "/usr/bin/timeout",
                    "watchdog_sha256": "f84e76ea4da1e0c4e92254bd0d7dccdabe2c8b3098e734f27997dae3ee5d8e02"}
    new_watchdog = {"watchdog_path": "/usr/bin/gnutimeout",
                    "watchdog_sha256": "1ba715580334044dbd32873bddd7f8a19687cda1cf5e9f44be7266af6c048766"}
    ignored = {"platform", "watchdog_path", "watchdog_sha256"}
    require(old.get("platform") == "Linux-7.0.0-38-generic-x86_64-with-glibc2.43" and
            new.get("platform") == "Linux-7.0.0-42-generic-x86_64-with-glibc2.43" and
            all(old.get(k) == v for k, v in old_watchdog.items()) and
            all(new.get(k) == v for k, v in new_watchdog.items()) and
            {k: v for k, v in old.items() if k not in ignored} ==
            {k: v for k, v in new.items() if k not in ignored} and
            all(saved.get(k) == live.get(k) for k in ("sha256", "build", "family", "subject")),
            "Independent final C source, build, platform or watchdog identity differs")


def checked_reference_oracle(saved_identity: dict, binding: dict, *, unit: dict | None = None):
    """Resolve the bound live C subject independently of the scientific worker."""
    authorization.require_approved_unit(unit.get("unit_id") if isinstance(unit, dict) else None)
    authorization.require_pilot_unit(unit)
    metadata, count = foundation.gate.require_final_protocol_approval()
    require(count == 3960 and
            binding == metadata["subject_bindings"][authorization.PILOT["subject_key"]],
            "Reference C binding is outside the approved pilot")
    spec = resolve_c_subject(binding["benchmark_type"], Path(binding["benchmark"]),
                             binding["subject"], build_root=binding["c_build_root"],
                             kill_grace_seconds=2)
    live = spec.identity()
    _verify_live_c_independent(saved_identity, live)
    return CProgramTrustedOracle(spec, timeout_seconds=2), live


def _source_validation_candidates(reference_oracle):
    """Read the verified C subject's test inputs in the preparation file order."""
    require(isinstance(reference_oracle, CProgramTrustedOracle),
            "Independent C validation input source is unavailable")
    return tuple(dict.fromkeys((path.read_text(encoding="utf-8").rstrip("\n"),)
                               for path, _ in c_test_files(reference_oracle.spec)))


def _verified_heldout_truth(validation: dict, unit: dict, Tclean: dict,
                            reference_oracle, candidates) -> dict:
    """Reconstruct frozen input order before independently querying true labels."""
    require(callable(reference_oracle), "Independent held-out truth verification is unavailable")
    if candidates is None:
        candidates = _source_validation_candidates(reference_oracle)
    candidates = tuple(candidates)
    require(bool(candidates) and len(candidates) == len(set(candidates)) and
            len(candidates) == unit["validation_candidate_count"] and
            fingerprint([list(x) for x in candidates]) ==
            unit["validation_candidate_inputs_sha256"],
            "Validation candidate sequence differs from frozen preparation")
    heldout = tuple(x for x in candidates if x not in Tclean)
    require(bool(heldout) and len(heldout) == unit["heldout_validation_count"] and
            len(candidates) - len(heldout) == unit["validation_overlap_removed"] and
            fingerprint([list(x) for x in heldout]) ==
            unit["heldout_validation_inputs_sha256"] and
            len(validation) == len(heldout) and set(validation) == set(heldout) and
            set(validation).isdisjoint(Tclean),
            "Held-out validation suite differs")
    truth = {}
    for input_value in heldout:
        answer = reference_oracle(input_value)
        require(isinstance(answer, Label), "Independent C reference returned no valid label")
        truth[input_value] = answer
    require(truth == validation,
            "Saved held-out label differs from independently verified C truth")
    return truth


def audit_unit(output: Path, unit: dict, Tclean: dict, context, manifest_raw: bytes,
               *, expected_provenance_sha256: str, expected_approval_sha256: str,
               expected_environment: dict | None = None, reference_oracle=None,
               reference_identity: dict | None = None,
               validation_candidates=None,
               require_audit_evidence: bool = False,
               anchored_output: bool = False) -> dict:
    """Verify bytes, receipt, scientific outputs, and independent replay."""
    require(sys.flags.optimize == 0, "Optimized Python disables scientific verification")
    output = Path(output)
    require(output.is_dir() and (anchored_output or not output.is_symlink()),
            "Missing final unit directory")
    require(reference_oracle is not None and callable(reference_oracle) and
            isinstance(reference_identity, dict),
            "Independent held-out truth verification is unavailable")
    audit_started = datetime.now(timezone.utc)
    actual = {p.name: sha256(_raw(p)).hexdigest() for p in output.iterdir()
              if p.is_file() and p.name not in {"receipt.json", "independent-audit.json"}}
    require(not any(p.is_symlink() or p.is_dir() for p in output.iterdir()),
            "Unexpected final result artifact")
    receipt = _json(_raw(output / "receipt.json"))
    require(receipt.get("artifacts") == actual and
            receipt.get("unit_id") == unit["unit_id"] and
            receipt.get("unit_provenance_sha256") == expected_provenance_sha256 and
            receipt.get("execution_approval_sha256") == expected_approval_sha256 and
            receipt.get("noise_sha256") == sha256(manifest_raw).hexdigest() and
            receipt.get("clean_evidence_sha256") == evidence_digest(Tclean) and
            receipt.get("scientific_source_identity") == foundation.DEVELOPMENT_SOURCE_IDENTITY and
            receipt.get("timeout_seconds") == 900 and
            receipt.get("worker_exit_code") == 0 and
            receipt.get("terminal_status") == "completed" and
            receipt.get("settings_sha256") == actual.get("settings.json") and
            type(receipt.get("elapsed_seconds")) in (int, float) and
            0 <= receipt["elapsed_seconds"] < 900 and
            receipt.get("scientific_started") == receipt.get("started") and
            receipt.get("scientific_completed") == receipt.get("completed") and
            receipt.get("scientific_elapsed_seconds") == receipt.get("elapsed_seconds"),
            "Final terminal receipt or artifact inventory differs")
    expected_files = (set(foundation.REQUIRED_TERMINAL_ARTIFACTS) - {"receipt.json"}) | \
                     set(foundation.REQUIRED_COMPLETED_ARTIFACTS)
    require(set(actual) == expected_files and
            set(p.name for p in output.iterdir()) <= expected_files | {"receipt.json", "independent-audit.json"},
            "Incomplete or unexpected completed artifact set")
    settings = _json(_raw(output / "settings.json"))
    result = _json(_raw(output / "result.json"))
    require(settings == unit and result.get("outcome") == "completed" and
            result.get("unit_id") == unit["unit_id"] and
            result.get("unit_provenance_sha256") == expected_provenance_sha256 and
            result.get("execution_approval_sha256") == expected_approval_sha256 and
            result.get("manifest_sha256") == unit["manifest_sha256"] and
            result.get("clean_evidence_sha256") == evidence_digest(Tclean) and
            result.get("full_grid_primary_status") == "INCONCLUSIVE" and
            result.get("algorithm_status") == "completed" and
            result.get("additional_grammar2fix_queries") == 0 and
            result.get("full_reference_new_queries") == 0 and
            receipt.get("environment") == result.get("execution_environment") and
            (expected_environment is None or result.get("execution_environment") == expected_environment) and
            unit.get("manifest_status") == "PREPARED" and unit.get("execution_eligible") is True and
            unit.get("N") == 30 and unit.get("D") == 22 and
            unit.get("conditions") == list(foundation.CONDITIONS),
            "Final result identity or scientific status differs")
    if expected_approval_sha256 != "SYNTHETIC_ONLY_NO_PRODUCTION_AUTHORIZATION":
        require(receipt.get("plan_sha256") == foundation.PINNED_SHA256["plan"] and
                receipt.get("package_index_sha256") == foundation.PINNED_SHA256["index"],
                "Final receipt lacks original preparation identities")
        try:
            start = datetime.fromisoformat(receipt["started"])
            end = datetime.fromisoformat(receipt["completed"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ConfigurationError("Missing final-unit clock evidence") from exc
        require(start.tzinfo is not None and end.tzinfo is not None and end >= start,
                "Invalid final-unit completion chronology")
    require(unit["manifest_sha256"] == sha256(manifest_raw).hexdigest(),
            "Frozen noise manifest hash differs")
    manifest = _manifest(manifest_raw)
    require(manifest.subject == unit["subject_key"] and manifest.run_id == unit["run_id"] and
            manifest.seed == unit["noise_seed"] and manifest.rate == unit["requested_rate"] and
            manifest.evidence_sha256 == evidence_digest(Tclean) and
            unit["noise_seed"] == derive_seed(unit["base_seed"], "noise",
                                               evidence_digest(Tclean), unit["requested_rate"]) and
            unit["sison_seed"] == derive_seed(unit["base_seed"], "sison") and
            unit["rnd_seed"] == derive_seed(unit["base_seed"], "random"),
            "Frozen noise or random-stream identity differs")
    validation = _labels(_raw(output / "validation.jsonl"))
    require(result.get("heldout_validation_inputs_sha256") ==
            unit["heldout_validation_inputs_sha256"],
            "Held-out validation suite differs")
    verified_truth = _verified_heldout_truth(validation, unit, Tclean, reference_oracle,
                                            validation_candidates)
    gate_result, heldout = validate_clean(Tclean, context, verified_truth,
                                           foundation.CLEAN_ACCEPTANCE, final=True)
    gate_result["overlap_removed"] = unit["validation_overlap_removed"]
    require(gate_result["accepted"] and gate_result == result.get("clean_validation"),
            "Clean-validation suitability evidence differs")
    clean_model = build_detection_oracle(Tclean, context)
    require(json_value(evidence_rows({x: clean_model(x) for x in sorted(heldout)})) ==
            result.get("clean_validation_predictions"),
            "Clean-validation learner predictions differ")
    noisy = apply_manifest(Tclean, context, manifest)
    require(not ({c.input for c in manifest.selected} &
                 (set(Tclean) - set(general_inputs(Tclean, context)))),
            "Protected training input was flipped")
    truth_oracle = lambda x: Tclean[x]
    replay = string_isonoise(dict(noisy), LabelledTest(context.f, Label.FAIL),
                              22, 30, truth_oracle, context,
                              rng_for(unit["base_seed"], "sison"))
    random = random_relabelling(dict(noisy), context, truth_oracle, replay.QR,
                                 rng_for(unit["base_seed"], "random"))
    require(random.QR == replay.QR, "SISON/RND actual query counts differ")
    suites = {"NC": no_correction(noisy), "RND": random.T,
              "SISON": replay.T, "FULL": full_relabelling(Tclean, noisy)}
    require(all(_labels(_raw(output / (name + ".jsonl"))) == suites[name]
                for name in foundation.CONDITIONS),
            "Condition training evidence differs from independent replay")
    require(_json(_raw(output / "trace.json")) == json_value(replay.trace) and
            _json(_raw(output / "confirmed_noise.json")) == json_value(replay.C) and
            _json(_raw(output / "verified_cache.json")) == json_value(evidence_rows(replay.V)) and
            _json(_raw(output / "random_selected.json")) == json_value(random.selected),
            "SISON/RND trace or query evidence differs from independent replay")
    predicted = predicted_noisy_set(replay, "union_suspicious")
    require(result.get("detection") == precision_recall_f1(
                predicted, {c.input for c in manifest.selected}) and
            result.get("predicted_noisy_inputs") == json_value(sorted(predicted)) and
            result.get("query") == {
                "SISON": query_metrics(replay.QR, len(replay.C)),
                "RND": query_metrics(random.QR, len(random.C))},
            "Detection or trusted-query reconstruction differs")
    recovery = {}
    predictions = {}
    for name in foundation.CONDITIONS:
        learner = build_detection_oracle(suites[name], context)
        recovery[name] = evaluate_oracle(learner, heldout)
        predictions[name] = json_value(evidence_rows({x: learner(x) for x in sorted(heldout)}))
    require(result.get("recovery") == recovery and
            result.get("heldout_predictions") == predictions and
            result.get("paired_fail_f1") == {
                "SISON_minus_RND": recovery["SISON"]["Fail"]["f1"] - recovery["RND"]["Fail"]["f1"],
                "SISON_minus_NC": recovery["SISON"]["Fail"]["f1"] - recovery["NC"]["Fail"]["f1"],
                "SISON_minus_FULL": recovery["SISON"]["Fail"]["f1"] - recovery["FULL"]["Fail"]["f1"],
            } and result.get("actual_noise") == {
                "requested_rate": unit["requested_rate"],
                "eligible_count": len(manifest.eligible),
                "flips": manifest.number_applied,
                "realized_eligible_rate": manifest.number_applied / len(manifest.eligible),
                "full_training_fraction": manifest.number_applied / len(Tclean),
            }, "Recovery or paired-condition reconstruction differs")
    audit_completed = datetime.now(timezone.utc)
    evidence = {
        "schema_version": 1, "verdict": "PASS", "unit_id": unit["unit_id"],
        "reference_identity": reference_identity,
        "heldout_inputs_sha256": unit["heldout_validation_inputs_sha256"],
        "verified_labels": json_value(evidence_rows(verified_truth)),
        "result_sha256": actual["result.json"],
        "receipt_sha256": sha256(_raw(output / "receipt.json")).hexdigest(),
        "audit_started": audit_started.isoformat(),
        "audit_completed": audit_completed.isoformat(),
        "audit_elapsed_seconds": (audit_completed - audit_started).total_seconds(),
    }
    sidecar = output / "independent-audit.json"
    if require_audit_evidence:
        require(sidecar.is_file() and not sidecar.is_symlink(),
                "Missing independently verified audit evidence")
    if sidecar.exists() or sidecar.is_symlink():
        saved = _json(_raw(sidecar))
        require(isinstance(saved, dict) and set(saved) == set(evidence) and
                all(saved[k] == evidence[k] for k in evidence
                    if k not in {"audit_started", "audit_completed", "audit_elapsed_seconds"}),
                "Independent audit evidence differs")
        try:
            start = datetime.fromisoformat(saved["audit_started"])
            end = datetime.fromisoformat(saved["audit_completed"])
        except (TypeError, ValueError) as exc:
            raise ConfigurationError("Invalid independent audit chronology") from exc
        elapsed = saved["audit_elapsed_seconds"]
        # ISO timestamps retain microseconds; the serialized float may differ
        # from their subtraction by at most one microsecond of representation.
        require(start.tzinfo is not None and end.tzinfo is not None and end >= start and
                (expected_approval_sha256 == "SYNTHETIC_ONLY_NO_PRODUCTION_AUTHORIZATION" or
                 start >= datetime.fromisoformat(receipt["scientific_completed"])) and
                type(elapsed) in (int, float) and math.isfinite(elapsed) and
                elapsed >= 0 and abs(elapsed - (end - start).total_seconds()) <= 1e-6,
                "Invalid independent audit timing")
    return {"verdict": "PASS", "unit_id": unit["unit_id"],
            "condition_count": 4, "full_grid_primary_status": "INCONCLUSIVE",
            "audit_evidence": evidence}


def audit_production_unit(unit_id: str) -> dict:
    """Production read-only audit requires the same future execution approval."""
    approval = authorization.require_approved_unit(unit_id)
    package = foundation.verify_prepared_package()
    contract = foundation.unit_contract(package, unit_id)
    require(contract["status"] == "RUNNABLE_CONTRACT_ONLY", "Non-runnable final unit")
    unit = contract["provenance"]
    authorization.require_pilot_unit(unit)
    require(unit["unit_output"] == "raw/" + unit_id and
            isinstance(unit_id, str), "Unapproved output path")
    with FinalOutputStore(authorization.ROOT, authorization.OUTPUT) as store:
        fd = store.open_existing(unit_id)
        require(fd is not None, "No completed final result exists")
        try:
            return _audit_existing_unit(fd_path(fd), unit, contract, package, approval)
        finally:
            os.close(fd)


def _audit_existing_unit(output, unit, contract, package, approval):
    authorization.require_approved_unit(unit.get("unit_id") if isinstance(unit, dict) else None)
    authorization.require_pilot_unit(unit)
    manifest_path = Path(contract["manifest_path"])
    manifest_raw = _raw(manifest_path)
    require(sha256(manifest_raw).hexdigest() == unit["manifest_sha256"],
            "Final manifest changed before results audit")
    binding = package.subject_bindings[unit["subject_key"]]
    record = load_evidence(Path(binding["evidence"]))
    require(record.metadata["run_id"] == unit["run_id"] and
            evidence_digest(record.T) == unit["evidence_sha256"],
            "Final baseline changed before results audit")
    truth, live = checked_reference_oracle(record.metadata["benchmark_identity"], binding,
                                           unit=unit)
    candidates = _source_validation_candidates(truth)
    result = _json(_raw(output / "result.json"))
    receipt = _json(_raw(output / "receipt.json"))
    require(result.get("execution_environment") == live and
            receipt.get("environment") == live and
            receipt.get("noise_manifest") == str(manifest_path),
            "Final result runtime or manifest provenance differs")
    if result.get("outcome") == "completed":
        return audit_unit(output, unit, record.T, record.context, manifest_raw,
                          expected_provenance_sha256=contract["unit_provenance_sha256"],
                          expected_approval_sha256=approval,
                          expected_environment=live, reference_oracle=truth,
                          reference_identity=live, validation_candidates=candidates,
                          require_audit_evidence=True,
                          anchored_output=True)
    return audit_unsuccessful(output, unit,
                              expected_provenance_sha256=contract["unit_provenance_sha256"],
                              expected_approval_sha256=approval,
                              Tclean=record.T, context=record.context,
                              reference_oracle=truth, validation_candidates=candidates,
                              anchored_output=True)


def audit_unsuccessful(output: Path, unit: dict, *, expected_provenance_sha256: str,
                       expected_approval_sha256: str, Tclean=None, context=None,
                       reference_oracle=None, validation_candidates=None,
                       anchored_output: bool = False) -> dict:
    """A terminal failure is accounted for; it never supplies paired metrics."""
    require(sys.flags.optimize == 0, "Optimized Python disables scientific verification")
    output = Path(output)
    require(output.is_dir() and (anchored_output or not output.is_symlink()),
            "Missing terminal unit output")
    require(not any(p.is_symlink() or p.is_dir() for p in output.iterdir()),
            "Unexpected terminal artifact type")
    actual = {p.name: sha256(_raw(p)).hexdigest() for p in output.iterdir()
              if p.is_file() and p.name != "receipt.json"}
    require({"settings.json", "worker.log", "result.json"} <= set(actual),
            "Incomplete terminal failure artifact set")
    receipt = _json(_raw(output / "receipt.json"))
    result = _json(_raw(output / "result.json"))
    settings = _json(_raw(output / "settings.json"))
    allowed = {"clean_validation_rejected", "UnsuitableValidation", "InfeasibleNoise",
               "OracleExecutionTimeout", "UpstreamError", "MutationSpaceExhausted",
               "timeout", "query_budget_mismatch"}
    require(settings == unit and receipt.get("artifacts") == actual and
            receipt.get("settings_sha256") == actual["settings.json"] and
            receipt.get("unit_id") == result.get("unit_id") == unit["unit_id"] and
            receipt.get("unit_provenance_sha256") == result.get("unit_provenance_sha256") ==
            expected_provenance_sha256 and
            receipt.get("execution_approval_sha256") == result.get("execution_approval_sha256") ==
            expected_approval_sha256 and
            receipt.get("noise_sha256") == result.get("manifest_sha256") ==
            unit["manifest_sha256"] and
            receipt.get("clean_evidence_sha256") == unit["evidence_sha256"] and
            receipt.get("scientific_source_identity") == foundation.DEVELOPMENT_SOURCE_IDENTITY and
            receipt.get("timeout_seconds") == 900 and
            receipt.get("terminal_status") == result.get("outcome") and
            result.get("outcome") in allowed and
            isinstance(result.get("reason"), str) and bool(result["reason"]) and
            result.get("full_grid_primary_status") == "INCONCLUSIVE" and
            receipt.get("environment") == result.get("execution_environment") and
            not {"detection", "recovery", "paired_fail_f1", "query"} & set(result),
            "Unsuccessful unit was presented as a scientific completion")
    if expected_approval_sha256 != "SYNTHETIC_ONLY_NO_PRODUCTION_AUTHORIZATION":
        require(receipt.get("plan_sha256") == foundation.PINNED_SHA256["plan"] and
                receipt.get("package_index_sha256") == foundation.PINNED_SHA256["index"] and
                type(receipt.get("elapsed_seconds")) in (int, float) and
                0 <= receipt["elapsed_seconds"] and
                receipt.get("noise_manifest") == str(foundation.PACKAGE / unit["manifest_path"]),
                "Terminal failure receipt lacks frozen preparation binding")
        require(receipt.get("scientific_started") == receipt.get("started") and
                receipt.get("scientific_completed") == receipt.get("completed") and
                receipt.get("scientific_elapsed_seconds") == receipt.get("elapsed_seconds"),
                "Terminal failure scientific timing differs")
    if result["outcome"] in {"clean_validation_rejected", "UnsuitableValidation"}:
        require("validation.jsonl" in actual and Tclean is not None and context is not None,
                "Clean-validation failure lacks its held-out label evidence")
        validation = _labels(_raw(output / "validation.jsonl"))
        verified_truth = _verified_heldout_truth(validation, unit, Tclean, reference_oracle,
                                                validation_candidates)
        if result["outcome"] == "clean_validation_rejected":
            gate_result, suite = validate_clean(Tclean, context, verified_truth,
                foundation.CLEAN_ACCEPTANCE, final=True)
            gate_result["overlap_removed"] = unit["validation_overlap_removed"]
            clean_model = build_detection_oracle(Tclean, context)
            clean_predictions = {x: clean_model(x) for x in sorted(suite)}
            require(not gate_result["accepted"] and
                    gate_result == result.get("clean_validation") and
                    result.get("clean_validation_predictions") ==
                    json_value(evidence_rows(clean_predictions)) and
                    result.get("validation_candidate_inputs_sha256") ==
                    unit["validation_candidate_inputs_sha256"] and
                    result.get("heldout_validation_inputs_sha256") ==
                    unit["heldout_validation_inputs_sha256"] and
                    result["reason"] ==
                    "Frozen clean-validation suitability gate rejected this unit",
                    "Clean-validation rejection is not independently reproducible")
        else:
            try:
                validate_clean(Tclean, context, verified_truth,
                    foundation.CLEAN_ACCEPTANCE, final=True)
            except UnsuitableValidation as exc:
                require(result["reason"] == str(exc),
                        "Claimed unsuitable validation reason differs")
            else:
                raise ConfigurationError("Claimed unsuitable validation actually passes")
    return {"verdict": "PASS", "unit_id": unit["unit_id"],
            "terminal_status": result["outcome"],
            "scientifically_completed": False,
            "full_grid_primary_status": "INCONCLUSIVE"}

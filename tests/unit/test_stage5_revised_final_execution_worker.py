"""Isolated synthetic final-style units; never use reserved-final subjects."""
from hashlib import sha256
from copy import deepcopy
from dataclasses import replace
from datetime import datetime, timedelta
import json
from pathlib import Path
import os
import subprocess
import sys
from types import SimpleNamespace
import time

import pytest

from string_isonoise.core.context import Grammar2FixContext
from string_isonoise.exceptions import ConfigurationError
from string_isonoise.exceptions import OracleExecutionTimeout
from string_isonoise.experiment.noise_injection import plan_noise
from string_isonoise.experiment.noise_injection import apply_manifest
from string_isonoise.experiment.runner import fingerprint
from string_isonoise.io import evidence_digest
from string_isonoise.models import Correction, Label, canonical_id
from string_isonoise.randomness import derive_seed
from string_isonoise.randomness import rng_for
from tools.stage5 import audit_revised_final_results as audit
from tools.stage5 import revised_final_execution_authorization as auth
from tools.stage5 import revised_final_execution_worker as worker
from tools.stage5 import revised_final_preparation as preparation
from tools.stage5.revised_final_output_store import APPROVED_RELATIVE_OUTPUT, FinalOutputStore


@pytest.fixture
def case():
    F, P = Label.FAIL, Label.PASS
    T = {("bad",): F, ("bad1",): F, ("bad2",): F,
         ("good",): P, ("good1",): P, ("good2",): P}
    V = {("bad3",): F, ("bad4",): F, ("good3",): P, ("good4",): P}
    context = Grammar2FixContext.from_input(("bad",), "bad")
    seed, rate = 101, 0.20
    digest = evidence_digest(T)
    manifest = plan_noise(T, context, subject="synthetic:one", run_id="synthetic-run",
                          rate=rate, seed=derive_seed(seed, "noise", digest, rate))
    raw = preparation.canonical_bytes(manifest)
    candidates = tuple(V)
    unit = {
        "unit_id": "synthetic-" + "a" * 64,
        "subject_key": "synthetic:one", "run_id": "synthetic-run",
        "manifest_status": "PREPARED", "execution_eligible": True,
        "manifest_sha256": sha256(raw).hexdigest(),
        "evidence_sha256": digest, "requested_rate": rate,
        "repetition_index": 1, "base_seed": seed,
        "noise_seed": manifest.seed,
        "sison_seed": derive_seed(seed, "sison"),
        "rnd_seed": derive_seed(seed, "random"),
        "N": 30, "D": 22,
        "conditions": ["NC", "RND", "SISON", "FULL"],
        "whole_unit_timeout_seconds": 900,
        "oracle_execution_timeout_seconds": 2,
        "c_kill_grace_seconds": 2,
        "validation_candidate_inputs_sha256": fingerprint([list(x) for x in candidates]),
        "heldout_validation_inputs_sha256": fingerprint([list(x) for x in candidates]),
        "validation_candidate_count": len(candidates),
        "heldout_validation_count": len(candidates),
        "validation_overlap_removed": 0,
    }
    return unit, T, context, candidates, {**T, **V}.__getitem__, raw


def test_four_paired_conditions_and_independent_audit(case, tmp_path):
    unit, T, context, candidates, oracle, raw = case
    output = tmp_path / "unit"
    result = worker.run_synthetic(unit, T, context, candidates, oracle, raw, output)
    assert result["outcome"] == "completed"
    assert set(result["recovery"]) == {"NC", "RND", "SISON", "FULL"}
    assert result["query"]["SISON"]["trusted_relabelling_queries"] == \
           result["query"]["RND"]["trusted_relabelling_queries"]
    assert result["query"]["SISON"]["trusted_relabelling_queries"] > 0
    assert result["full_grid_primary_status"] == "INCONCLUSIVE"
    assert audit.audit_unit(output, unit, T, context, raw,
                         validation_candidates=candidates,
                            expected_provenance_sha256=fingerprint(unit),
                            expected_approval_sha256="SYNTHETIC_ONLY_NO_PRODUCTION_AUTHORIZATION",
                            reference_oracle=oracle,
                            reference_identity={"synthetic": True})["verdict"] == "PASS"
    with pytest.raises(ConfigurationError, match="already exists"):
        worker.run_synthetic(unit, T, context, candidates, oracle, raw, output)


def test_independent_truth_rejects_self_consistent_forged_validation(case, tmp_path):
    unit, T, context, candidates, true_oracle, raw = case
    wrong = {("bad3",): Label.PASS, ("good3",): Label.FAIL}
    def forged_oracle(x):
        return wrong.get(x, true_oracle(x))
    output = tmp_path / "forged-validation"
    result = worker.run_synthetic(unit, T, context, candidates, forged_oracle, raw, output)
    assert result["outcome"] == "completed"  # Worker and receipt agree with wrong labels.
    with pytest.raises(ConfigurationError, match="independently verified C truth"):
        audit.audit_unit(output, unit, T, context, raw,
                         validation_candidates=candidates,
                         expected_provenance_sha256=fingerprint(unit),
                         expected_approval_sha256="SYNTHETIC_ONLY_NO_PRODUCTION_AUTHORIZATION",
                         reference_oracle=true_oracle,
                         reference_identity={"synthetic": True})


def test_independent_truth_is_required_and_audit_sidecar_is_verifiable(case, tmp_path):
    unit, T, context, candidates, oracle, raw = case
    output = tmp_path / "truth"
    worker.run_synthetic(unit, T, context, candidates, oracle, raw, output)
    with pytest.raises(ConfigurationError, match="truth verification is unavailable"):
        audit.audit_unit(output, unit, T, context, raw,
                         validation_candidates=candidates,
                         expected_provenance_sha256=fingerprint(unit),
                         expected_approval_sha256="SYNTHETIC_ONLY_NO_PRODUCTION_AUTHORIZATION")
    checked = []
    def independently_checked(x):
        checked.append(x)
        return oracle(x)
    result = audit.audit_unit(output, unit, T, context, raw,
                         validation_candidates=candidates,
                              expected_provenance_sha256=fingerprint(unit),
                              expected_approval_sha256="SYNTHETIC_ONLY_NO_PRODUCTION_AUTHORIZATION",
                              reference_oracle=independently_checked,
                              reference_identity={"synthetic": True})
    assert set(checked) == set(candidates)
    sidecar = output / "independent-audit.json"
    sidecar.write_bytes(worker.canonical(result["audit_evidence"]))
    assert audit.audit_unit(output, unit, T, context, raw,
                         validation_candidates=candidates,
                            expected_provenance_sha256=fingerprint(unit),
                            expected_approval_sha256="SYNTHETIC_ONLY_NO_PRODUCTION_AUTHORIZATION",
                            reference_oracle=oracle, reference_identity={"synthetic": True},
                            require_audit_evidence=True)["verdict"] == "PASS"
    changed = json.loads(sidecar.read_bytes())
    changed["verified_labels"][0]["label"] = "Pass" if changed["verified_labels"][0]["label"] == "Fail" else "Fail"
    sidecar.write_bytes(worker.canonical(changed))
    with pytest.raises(ConfigurationError, match="audit evidence differs"):
        audit.audit_unit(output, unit, T, context, raw,
                         validation_candidates=candidates,
                         expected_provenance_sha256=fingerprint(unit),
                         expected_approval_sha256="SYNTHETIC_ONLY_NO_PRODUCTION_AUTHORIZATION",
                         reference_oracle=oracle, reference_identity={"synthetic": True},
                         require_audit_evidence=True)


@pytest.fixture
def completed_with_audit_sidecar(case, tmp_path):
    unit, T, context, candidates, oracle, raw = case
    output = tmp_path / "completed-with-sidecar"
    worker.run_synthetic(unit, T, context, candidates, oracle, raw, output)
    kwargs = dict(expected_provenance_sha256=fingerprint(unit),
                  expected_approval_sha256="SYNTHETIC_ONLY_NO_PRODUCTION_AUTHORIZATION",
                  reference_oracle=oracle, reference_identity={"synthetic": True},
                  validation_candidates=candidates, require_audit_evidence=True)
    checked = audit.audit_unit(output, unit, T, context, raw,
                               **dict(kwargs, require_audit_evidence=False))
    sidecar = output / "independent-audit.json"
    sidecar.write_bytes(worker.canonical(checked["audit_evidence"]))
    return output, sidecar, unit, T, context, raw, kwargs


@pytest.mark.parametrize("tamper", [
    "huge", "negative", "missing_duration", "nan", "infinity", "boolean",
    "reversed", "missing_timestamp", "naive_timestamp", "malformed_timestamp",
    "scientific_and_timing",
])
def test_independent_audit_sidecar_timing_tampering_rejected(
        completed_with_audit_sidecar, tamper):
    output, sidecar, unit, T, context, raw, kwargs = completed_with_audit_sidecar
    assert audit.audit_unit(output, unit, T, context, raw, **kwargs)["verdict"] == "PASS"
    saved = json.loads(sidecar.read_bytes())
    if tamper == "huge":
        saved["audit_elapsed_seconds"] = 99999.0
    elif tamper == "negative":
        saved["audit_elapsed_seconds"] = -1.0
    elif tamper == "missing_duration":
        del saved["audit_elapsed_seconds"]
    elif tamper == "nan":
        saved["audit_elapsed_seconds"] = float("nan")
    elif tamper == "infinity":
        saved["audit_elapsed_seconds"] = float("inf")
    elif tamper == "boolean":
        saved["audit_elapsed_seconds"] = True
    elif tamper == "reversed":
        start = datetime.fromisoformat(saved["audit_started"])
        saved["audit_completed"] = (start - timedelta(seconds=1)).isoformat()
    elif tamper == "missing_timestamp":
        del saved["audit_started"]
    elif tamper == "naive_timestamp":
        saved["audit_started"] = datetime.now().replace(tzinfo=None).isoformat()
    elif tamper == "malformed_timestamp":
        saved["audit_completed"] = "not-a-timestamp"
    else:
        saved["verified_labels"][0]["label"] = "Pass" if \
            saved["verified_labels"][0]["label"] == "Fail" else "Fail"
        saved["audit_elapsed_seconds"] = 99999.0
    sidecar.write_bytes(json.dumps(saved, sort_keys=True, allow_nan=True).encode())
    with pytest.raises(ConfigurationError):
        audit.audit_unit(output, unit, T, context, raw, **kwargs)


def test_independent_audit_duration_does_not_replace_scientific_elapsed(
        completed_with_audit_sidecar):
    output, sidecar, unit, T, context, raw, kwargs = completed_with_audit_sidecar
    receipt = json.loads((output / "receipt.json").read_bytes())
    saved = json.loads(sidecar.read_bytes())
    assert receipt["scientific_elapsed_seconds"] == receipt["elapsed_seconds"]
    assert saved["audit_elapsed_seconds"] == (
        datetime.fromisoformat(saved["audit_completed"]) -
        datetime.fromisoformat(saved["audit_started"])).total_seconds()
    assert audit.audit_unit(output, unit, T, context, raw, **kwargs)["verdict"] == "PASS"


@pytest.mark.parametrize("failure", ["timeout", "crash", "invalid"])
def test_independent_truth_failure_blocks_audit(case, tmp_path, failure):
    unit, T, context, candidates, oracle, raw = case
    output = tmp_path / failure
    worker.run_synthetic(unit, T, context, candidates, oracle, raw, output)
    def reference(_):
        if failure == "timeout":
            raise OracleExecutionTimeout("synthetic", "golden", ("bad3",), 2)
        if failure == "crash":
            raise RuntimeError("synthetic reference crashed")
        return None
    with pytest.raises((OracleExecutionTimeout, RuntimeError, ConfigurationError)):
        audit.audit_unit(output, unit, T, context, raw,
                         validation_candidates=candidates,
                         expected_provenance_sha256=fingerprint(unit),
                         expected_approval_sha256="SYNTHETIC_ONLY_NO_PRODUCTION_AUTHORIZATION",
                         reference_oracle=reference,
                         reference_identity={"synthetic": True})


@pytest.mark.parametrize("change", ["missing", "duplicate", "extra", "changed"])
def test_heldout_suite_tampering_rejected_even_with_rehashed_receipt(case, tmp_path, change):
    unit, T, context, candidates, oracle, raw = case
    output = tmp_path / change
    worker.run_synthetic(unit, T, context, candidates, oracle, raw, output)
    path = output / "validation.jsonl"
    rows = [json.loads(line) for line in path.read_bytes().splitlines()]
    if change == "missing":
        rows.pop()
    elif change == "duplicate":
        rows.append(deepcopy(rows[0]))
    elif change == "extra":
        added = deepcopy(rows[-1])
        added["input"] = ["unapproved"]
        added["id"] = json.loads(worker.jsonl({("unapproved",): Label.PASS}).splitlines()[0])["id"]
        rows.append(added)
    else:
        rows[0]["input"] = ["substituted"]
        rows[0]["id"] = json.loads(worker.jsonl({("substituted",): Label.FAIL}).splitlines()[0])["id"]
    path.write_bytes(b"".join((json.dumps(row, sort_keys=True) + "\n").encode() for row in rows))
    receipt_path = output / "receipt.json"
    receipt = json.loads(receipt_path.read_bytes())
    receipt["artifacts"]["validation.jsonl"] = sha256(path.read_bytes()).hexdigest()
    receipt_path.write_bytes(worker.canonical(receipt))
    with pytest.raises(Exception):
        audit.audit_unit(output, unit, T, context, raw,
                         validation_candidates=candidates,
                         expected_provenance_sha256=fingerprint(unit),
                         expected_approval_sha256="SYNTHETIC_ONLY_NO_PRODUCTION_AUTHORIZATION",
                         reference_oracle=oracle, reference_identity={"synthetic": True})


def test_real_c_truth_helper_requires_future_approval_before_subject_access(monkeypatch):
    monkeypatch.setattr(audit.authorization, "require_approval",
                        lambda: (_ for _ in ()).throw(ConfigurationError("missing final approval")))
    monkeypatch.setattr(audit, "resolve_c_subject",
                        lambda *a, **k: pytest.fail("reserved-final subject accessed"))
    with pytest.raises(ConfigurationError, match="missing final approval"):
        audit.checked_reference_oracle({}, {})


def test_child_uses_bounded_identity_checks_without_full_preparation_audit(case, tmp_path, monkeypatch):
    unit, T, context, candidates, oracle, raw = case
    unit = dict(unit, manifest_path="noise-manifests/synthetic.json",
                unit_output="raw/" + unit["unit_id"],
                approved_protocol_sha256=worker.foundation.PINNED_SHA256["protocol"])
    stage = tmp_path / "stage"
    stage.mkdir()
    (stage / "settings.json").write_bytes(worker.canonical(unit))
    plan = {"units": [unit]}
    index = {"plan_sha256": worker.foundation.PINNED_SHA256["plan"],
             "manifest_sha256": {unit["manifest_path"]: unit["manifest_sha256"]}}
    parsed = iter((plan, index))
    record = SimpleNamespace(T=T, context=context, metadata={"benchmark_identity": {}})
    checks = []
    monkeypatch.setattr(worker, "worker_supervisor", lambda: checks.append("supervisor"))
    monkeypatch.setattr(worker.authorization, "require_approved_unit", lambda _: "SYNTHETIC")
    monkeypatch.setattr(worker.authorization, "require_pilot_unit", lambda _: None)
    monkeypatch.setattr(worker, "require_handoff", lambda *a: stage)
    monkeypatch.setattr(worker.foundation, "_pinned_bytes", lambda *a: b"{}")
    monkeypatch.setattr(worker.foundation, "_strict_json", lambda *a: next(parsed))
    monkeypatch.setattr(worker.foundation.gate, "require_final_protocol_approval",
                        lambda: ({"final_subjects": [unit["subject_key"]],
                                  "subject_bindings": {unit["subject_key"]: {
                                      "benchmark_type": "synthetic", "benchmark": str(tmp_path),
                                      "subject": "synthetic", "c_build_root": str(tmp_path)}}}, 3960))
    monkeypatch.setattr(worker.foundation, "_regular_bytes", lambda *a: raw)
    monkeypatch.setattr(worker.foundation, "verify_prepared_package",
                        lambda: pytest.fail("full preparation audit inside scientific child"))
    monkeypatch.setattr(worker, "_load_clean_and_context", lambda *a: (record, context))
    monkeypatch.setattr(worker, "resolve_c_subject",
                        lambda *a, **k: SimpleNamespace(identity=lambda: {"synthetic": True}))
    monkeypatch.setattr(worker, "verify_final_c_provenance",
                        lambda *a: checks.append("C provenance"))
    monkeypatch.setattr(worker.preparation, "validation_inputs_without_outputs",
                        lambda *a: candidates)
    monkeypatch.setattr(worker, "CProgramTrustedOracle", lambda *a, **k: oracle)
    assert worker._child(unit["unit_id"], 10, 11) == 0
    assert checks == ["supervisor", "C provenance"]
    assert json.loads((stage / "result.json").read_bytes())["outcome"] == "completed"


def test_parent_full_preparation_audit_precedes_scientific_supervision(case, tmp_path, monkeypatch):
    unit, T, context, candidates, oracle, raw = case
    unit = dict(unit, unit_output="raw/" + unit["unit_id"])
    package = SimpleNamespace(subject_bindings={unit["subject_key"]: {
        "benchmark_type": "synthetic", "benchmark": str(tmp_path),
        "subject": "synthetic", "c_build_root": str(tmp_path)}})
    contract = {"status": "RUNNABLE_CONTRACT_ONLY", "provenance": unit,
                "manifest_path": str(tmp_path / "synthetic-manifest.json"),
                "unit_provenance_sha256": fingerprint(unit)}
    record = SimpleNamespace(T=T, context=context, metadata={"benchmark_identity": {}})
    order = []
    monkeypatch.setattr(worker.authorization, "require_approved_unit", lambda _: "SYNTHETIC")
    monkeypatch.setattr(worker.authorization, "require_pilot_unit", lambda _: None)
    def full_preflight():
        order.append("full preparation audit")
        return package
    monkeypatch.setattr(worker.foundation, "verify_prepared_package", full_preflight)
    monkeypatch.setattr(worker.foundation, "unit_contract", lambda *a: contract)
    monkeypatch.setattr(worker.foundation, "_regular_bytes", lambda *a: raw)
    monkeypatch.setattr(worker, "_load_clean_and_context", lambda *a: (record, context))
    monkeypatch.setattr(worker, "resolve_c_subject",
                        lambda *a, **k: SimpleNamespace(identity=lambda: {"synthetic": True}))
    monkeypatch.setattr(worker, "verify_final_c_provenance", lambda *a: None)
    def supervise(*args):
        order.append("scientific supervisor")
        return {"synthetic": True}
    monkeypatch.setattr(worker, "_supervise_paired_unit", supervise)
    assert worker.run_production_unit(unit["unit_id"]) == {"synthetic": True}
    assert order == ["full preparation audit", "full preparation audit", "scientific supervisor"]


def _staged_supervision_case(case, tmp_path, monkeypatch, science_oracle=None):
    unit, T, context, candidates, oracle, raw = case
    monkeypatch.setattr(audit, "_source_validation_candidates", lambda _: candidates)
    scientific = tmp_path / "synthetic-science"
    worker.run_synthetic(unit, T, context, candidates,
                         science_oracle if science_oracle is not None else oracle,
                         raw, scientific)
    events = []
    def supervised(_command, log_path, timeout, **_kwargs):
        assert timeout == 900
        events.append("scientific child")
        worker.write_once(log_path, b"synthetic child log\n")
        for path in scientific.iterdir():
            if path.name not in {"settings.json", "worker.log", "receipt.json"}:
                worker.write_once(log_path.parent / path.name, path.read_bytes())
        return 0, False, 0.012
    monkeypatch.setattr(worker, "supervise_command", supervised)
    monkeypatch.setattr(worker.authorization, "require_approved_unit", lambda _: "SYNTHETIC")
    package = SimpleNamespace(subject_bindings={})
    monkeypatch.setattr(worker.foundation, "verify_prepared_package", lambda: package)
    monkeypatch.setattr(worker.foundation, "unit_contract",
                        lambda *_: {"provenance": unit})
    contract = {"unit_provenance_sha256": fingerprint(unit)}
    record = SimpleNamespace(T=T, metadata={"benchmark_identity": {"synthetic": True}})
    output = tmp_path / APPROVED_RELATIVE_OUTPUT
    return unit, record, context, oracle, raw, contract, output, events


def test_independent_audit_occurs_after_scientific_clock(case, tmp_path, monkeypatch):
    unit, record, context, oracle, raw, contract, output, events = \
        _staged_supervision_case(case, tmp_path, monkeypatch)
    live = {"synthetic": True}
    monkeypatch.setattr(audit, "checked_reference_oracle",
                        lambda *_, **__: (oracle, live))
    def independently_audited(*_args, **_kwargs):
        events.append("independent audit")
        time.sleep(0.03)
        return {"audit_evidence": {"schema_version": 1, "verdict": "PASS",
                                   "unit_id": unit["unit_id"]}}
    monkeypatch.setattr(audit, "audit_unit", independently_audited)
    with FinalOutputStore(tmp_path, output, create=True) as store:
        stage_name, stage_fd = store.create_stage(unit["unit_id"])
        try:
            worker._supervise_in_stage(store, stage_name, stage_fd, unit["unit_id"],
                unit, contract, "SYNTHETIC", record, context, tmp_path / "manifest.json",
                raw, live, {})
        finally:
            os.close(stage_fd)
    receipt = json.loads((output / "raw" / unit["unit_id"] / "receipt.json").read_bytes())
    assert events == ["scientific child", "independent audit"]
    assert receipt["scientific_elapsed_seconds"] == receipt["elapsed_seconds"] == 0.012
    assert (output / "raw" / unit["unit_id"] / "independent-audit.json").is_file()


def test_independent_truth_failure_preserves_unpublished_diagnostic(case, tmp_path, monkeypatch):
    unit, record, context, _oracle, raw, contract, output, events = \
        _staged_supervision_case(case, tmp_path, monkeypatch)
    live = {"synthetic": True}
    def failed_reference(*_args, **_kwargs):
        events.append("independent audit")
        raise OracleExecutionTimeout("synthetic", "golden", ("bad3",), 2)
    monkeypatch.setattr(audit, "checked_reference_oracle", failed_reference)
    with FinalOutputStore(tmp_path, output, create=True) as store:
        stage_name, stage_fd = store.create_stage(unit["unit_id"])
        try:
            with pytest.raises(OracleExecutionTimeout):
                worker._supervise_in_stage(store, stage_name, stage_fd, unit["unit_id"],
                    unit, contract, "SYNTHETIC", record, context,
                    tmp_path / "manifest.json", raw, live, {})
        finally:
            os.close(stage_fd)
    stage = output / "raw" / stage_name
    diagnostic = json.loads((stage / "independent-audit-failure.json").read_bytes())
    assert events == ["scientific child", "independent audit"]
    assert diagnostic["verdict"] == "FAIL"
    assert diagnostic["error_type"] == "OracleExecutionTimeout"
    assert diagnostic["result_sha256"] == sha256((stage / "result.json").read_bytes()).hexdigest()
    assert diagnostic["receipt_sha256"] == sha256((stage / "receipt.json").read_bytes()).hexdigest()
    assert diagnostic["audit_elapsed_seconds"] >= 0
    assert not (output / "raw" / unit["unit_id"]).exists()


def test_parent_rejects_forged_unsuccessful_validation_before_publication(
        case, tmp_path, monkeypatch):
    unit, record, context, oracle, raw, contract, output, events = \
        _staged_supervision_case(case, tmp_path, monkeypatch,
                                 science_oracle=lambda x: Label.PASS)
    assert json.loads((tmp_path / "synthetic-science" / "result.json").read_bytes())[
        "outcome"] == "UnsuitableValidation"
    monkeypatch.setattr(audit, "checked_reference_oracle",
                        lambda *_, **__: (oracle, {"synthetic": True}))
    with FinalOutputStore(tmp_path, output, create=True) as store:
        stage_name, stage_fd = store.create_stage(unit["unit_id"])
        try:
            with pytest.raises(ConfigurationError, match="independently verified C truth"):
                worker._supervise_in_stage(store, stage_name, stage_fd, unit["unit_id"],
                    unit, contract, "SYNTHETIC_ONLY_NO_PRODUCTION_AUTHORIZATION",
                    record, context,
                    tmp_path / "manifest.json", raw, {"synthetic": True}, {})
        finally:
            os.close(stage_fd)
    assert (output / "raw" / stage_name / "independent-audit-failure.json").is_file()
    assert not (output / "raw" / unit["unit_id"]).exists()
    assert events == ["scientific child"]


def test_training_overlap_is_removed_from_bound_validation_suite(case, tmp_path):
    unit, T, context, candidates, oracle, raw = case
    candidates = (("bad1",),) + candidates
    unit["validation_candidate_inputs_sha256"] = fingerprint([list(x) for x in candidates])
    unit["validation_candidate_count"] = len(candidates)
    unit["validation_overlap_removed"] = 1
    output = tmp_path / "with-overlap"
    result = worker.run_synthetic(unit, T, context, candidates, oracle, raw, output)
    assert result["outcome"] == "completed"
    assert result["clean_validation"]["overlap_removed"] == 1
    assert b'"bad1"' not in (output / "validation.jsonl").read_bytes()
    assert audit.audit_unit(output, unit, T, context, raw,
                         validation_candidates=candidates,
                            expected_provenance_sha256=fingerprint(unit),
                            expected_approval_sha256="SYNTHETIC_ONLY_NO_PRODUCTION_AUTHORIZATION",
                            reference_oracle=oracle,
                            reference_identity={"synthetic": True})["verdict"] == "PASS"


@pytest.fixture
def unsorted_completed(case, tmp_path):
    unit, T, context, _, oracle, raw = case
    candidates = (("good4",), ("bad1",), ("bad3",), ("good3",), ("bad4",))
    heldout = tuple(x for x in candidates if x not in T)
    unit["validation_candidate_inputs_sha256"] = fingerprint([list(x) for x in candidates])
    unit["heldout_validation_inputs_sha256"] = fingerprint([list(x) for x in heldout])
    unit["validation_candidate_count"] = len(candidates)
    unit["heldout_validation_count"] = len(heldout)
    unit["validation_overlap_removed"] = 1
    output = tmp_path / "unsorted-completed"
    assert worker.run_synthetic(unit, T, context, candidates, oracle, raw,
                                output)["outcome"] == "completed"
    return output, unit, T, context, candidates, oracle, raw


def _audit_unsorted_completed(item, **overrides):
    output, unit, T, context, candidates, oracle, raw = item
    kwargs = dict(expected_provenance_sha256=fingerprint(unit),
                  expected_approval_sha256="SYNTHETIC_ONLY_NO_PRODUCTION_AUTHORIZATION",
                  validation_candidates=candidates, reference_oracle=oracle,
                  reference_identity={"synthetic": True})
    kwargs.update(overrides)
    return audit.audit_unit(output, unit, T, context, raw, **kwargs)


def test_unsorted_source_order_and_sorted_saved_evidence_pass(unsorted_completed):
    output, unit, T, _, candidates, _, _ = unsorted_completed
    heldout = tuple(x for x in candidates if x not in T)
    saved = tuple(tuple(row["input"]) for row in
                  map(json.loads, (output / "validation.jsonl").read_text().splitlines()))
    assert heldout != saved and saved == tuple(sorted(saved))
    assert set(saved) == set(heldout) and len(saved) == len(set(saved)) == 4
    assert fingerprint([list(x) for x in candidates]) == unit["validation_candidate_inputs_sha256"]
    assert fingerprint([list(x) for x in heldout]) == unit["heldout_validation_inputs_sha256"]
    assert _audit_unsorted_completed(unsorted_completed)["verdict"] == "PASS"


@pytest.mark.parametrize("change", ["order", "missing_source", "extra_source",
                                     "missing_saved", "extra_saved", "duplicate_saved",
                                     "changed_saved", "wrong_label", "receipt_hash"])
def test_unsorted_source_and_saved_tampering_rejected(unsorted_completed, change):
    output, _, _, _, candidates, oracle, _ = unsorted_completed
    if change in {"order", "missing_source", "extra_source"}:
        altered = (tuple(reversed(candidates)) if change == "order" else
                   candidates[:-1] if change == "missing_source" else
                   candidates + (("extra",),))
        with pytest.raises(ConfigurationError):
            _audit_unsorted_completed(unsorted_completed, validation_candidates=altered)
        return
    if change == "receipt_hash":
        (output / "trace.json").write_bytes(b"forged")
    else:
        rows = [json.loads(line) for line in (output / "validation.jsonl").read_text().splitlines()]
        if change == "missing_saved":
            rows.pop()
        elif change == "extra_saved":
            rows.append({"id": canonical_id(("extra",)), "input": ["extra"], "label": "Pass"})
        elif change == "duplicate_saved":
            rows.append(deepcopy(rows[0]))
        elif change == "changed_saved":
            rows[0].update(id=canonical_id(("extra",)), input=["extra"])
        else:
            rows[0]["label"] = "Pass" if rows[0]["label"] == "Fail" else "Fail"
        _rewrite_validation_and_receipt(output, rows)
    with pytest.raises(ConfigurationError):
        _audit_unsorted_completed(unsorted_completed, reference_oracle=oracle)


def test_unsorted_clean_gate_failure_is_independently_reconstructed(case, tmp_path):
    unit, T, context, _, oracle, raw = case
    candidates = (("good4",), ("bad3",), ("good3",), ("bad4",))
    unit["validation_candidate_inputs_sha256"] = fingerprint([list(x) for x in candidates])
    unit["heldout_validation_inputs_sha256"] = unit["validation_candidate_inputs_sha256"]
    failed = lambda x: oracle(x).flipped() if x in candidates else oracle(x)
    output = tmp_path / "unsorted-failure"
    assert worker.run_synthetic(unit, T, context, candidates, failed, raw,
                                output)["outcome"] == "clean_validation_rejected"
    kwargs = dict(expected_provenance_sha256=fingerprint(unit),
                  expected_approval_sha256="SYNTHETIC_ONLY_NO_PRODUCTION_AUTHORIZATION",
                  Tclean=T, context=context, reference_oracle=failed,
                  validation_candidates=candidates)
    assert audit.audit_unsuccessful(output, unit, **kwargs)["verdict"] == "PASS"
    with pytest.raises(ConfigurationError, match="candidate sequence"):
        audit.audit_unsuccessful(output, unit,
                                 **dict(kwargs, validation_candidates=tuple(reversed(candidates))))


def test_sison_receives_only_noisy_snapshot_and_rnd_uses_actual_budget(case, monkeypatch):
    unit, T, context, candidates, oracle, raw = case
    selected_manifest = worker.manifest_snapshot(raw)
    expected_noisy = apply_manifest(T, context, selected_manifest)
    original_sison = worker.string_isonoise
    original_rnd = worker.random_relabelling
    observed = {}
    def sison_spy(Targ, tf, D, N, HR, ctx, rng):
        assert Targ == expected_noisy and Targ is not T
        assert D == 22 and N == 30
        assert rng.getstate() == rng_for(unit["base_seed"], "sison").getstate()
        result = original_sison(Targ, tf, D, N, HR, ctx, rng)
        observed["actual_queries"] = result.QR
        return result
    def rnd_spy(Targ, ctx, HR, budget, rng):
        assert Targ == expected_noisy and Targ is not expected_noisy
        assert budget == observed["actual_queries"]
        assert rng.getstate() == rng_for(unit["base_seed"], "random").getstate()
        return original_rnd(Targ, ctx, HR, budget, rng)
    monkeypatch.setattr(worker, "string_isonoise", sison_spy)
    monkeypatch.setattr(worker, "random_relabelling", rnd_spy)
    result = worker.execute_paired(unit, T, context, candidates, oracle, raw,
                                   unit_provenance_sha256=fingerprint(unit),
                                   approval_sha256="SYNTHETIC")
    assert result.result["outcome"] == "completed" and observed["actual_queries"] > 0


@pytest.mark.parametrize("change", [
    lambda u: u.update(N=31), lambda u: u.update(D=23),
    lambda u: u.update(conditions=["NC", "SISON"]),
    lambda u: u.update(noise_seed=0),
    lambda u: u.update(sison_seed=0),
    lambda u: u.update(rnd_seed=0),
    lambda u: u.update(manifest_status="INFEASIBLE_NOISE", execution_eligible=False),
    lambda u: u.update(manifest_sha256="0" * 64),
    lambda u: u.update(validation_candidate_inputs_sha256="0" * 64),
])
def test_changed_unit_contract_rejected(case, tmp_path, change):
    unit, T, context, candidates, oracle, raw = case
    change(unit)
    with pytest.raises(ConfigurationError):
        worker.run_synthetic(unit, T, context, candidates, oracle, raw, tmp_path / "unit")


def test_missing_validation_class_rejected_before_noise(case, monkeypatch):
    unit, T, context, candidates, oracle, raw = case
    monkeypatch.setattr(worker, "apply_manifest",
                        lambda *a, **k: pytest.fail("noise applied before clean gate"))
    with pytest.raises(Exception, match="Held-out validation suite"):
        worker.execute_paired(unit, T, context, candidates,
                              lambda x: Label.PASS, raw,
                              unit_provenance_sha256=fingerprint(unit),
                              approval_sha256="SYNTHETIC")


def test_one_class_validation_is_terminal_without_paired_metrics(case, tmp_path):
    unit, T, context, candidates, _, raw = case
    output = tmp_path / "one-class"
    reference = lambda x: Label.PASS
    result = worker.run_synthetic(unit, T, context, candidates,
                                  reference, raw, output)
    assert result["outcome"] == "UnsuitableValidation"
    assert "recovery" not in result and "detection" not in result
    assert not (output / "NC.jsonl").exists()
    assert audit.audit_unsuccessful(output, unit, validation_candidates=candidates,
              expected_provenance_sha256=fingerprint(unit),
              expected_approval_sha256="SYNTHETIC_ONLY_NO_PRODUCTION_AUTHORIZATION",
              Tclean=T, context=context, reference_oracle=reference)["verdict"] == "PASS"


def test_below_threshold_clean_gate_is_terminal(case, tmp_path):
    unit, T, context, candidates, oracle, raw = case
    def wrong(x):
        return oracle(x).flipped() if x in candidates else oracle(x)
    output = tmp_path / "low-f1"
    result = worker.run_synthetic(unit, T, context, candidates, wrong, raw, output)
    assert result["outcome"] == "clean_validation_rejected"
    assert result["clean_validation"]["accepted"] is False
    assert set(result["clean_validation"]["reasons"]) == {
        "Pass_f1_below_frozen_minimum", "Fail_f1_below_frozen_minimum"}
    assert not (output / "NC.jsonl").exists()
    assert audit.audit_unsuccessful(output, unit, validation_candidates=candidates,
              expected_provenance_sha256=fingerprint(unit),
              expected_approval_sha256="SYNTHETIC_ONLY_NO_PRODUCTION_AUTHORIZATION",
              Tclean=T, context=context, reference_oracle=wrong)["verdict"] == "PASS"


def _unsuccessful_audit(output, unit, T, context, reference_oracle):
    candidates = (("bad3",), ("bad4",), ("good3",), ("good4",))
    return audit.audit_unsuccessful(
        output, unit, validation_candidates=candidates,
        expected_provenance_sha256=fingerprint(unit),
        expected_approval_sha256="SYNTHETIC_ONLY_NO_PRODUCTION_AUTHORIZATION",
        Tclean=T, context=context, reference_oracle=reference_oracle)


@pytest.mark.parametrize("forgery", ["one_class", "low_f1"])
def test_forged_unsuccessful_validation_rejected_by_reference_truth(
        case, tmp_path, forgery):
    unit, T, context, candidates, true_oracle, raw = case
    if forgery == "one_class":
        saved_oracle = lambda x: Label.PASS
        expected_status = "UnsuitableValidation"
    else:
        saved_oracle = lambda x: true_oracle(x).flipped() if x in candidates else true_oracle(x)
        expected_status = "clean_validation_rejected"
    output = tmp_path / forgery
    result = worker.run_synthetic(unit, T, context, candidates, saved_oracle, raw, output)
    assert result["outcome"] == expected_status
    # All saved labels, gate metrics, result bytes, and receipt hashes agree.
    assert _unsuccessful_audit(output, unit, T, context, saved_oracle)["verdict"] == "PASS"
    with pytest.raises(ConfigurationError, match="independently verified C truth"):
        _unsuccessful_audit(output, unit, T, context, true_oracle)


@pytest.mark.parametrize("field", ["metric", "reason", "prediction"])
def test_unsuccessful_clean_gate_claims_reconstructed_independently(case, tmp_path, field):
    unit, T, context, candidates, oracle, raw = case
    wrong = lambda x: oracle(x).flipped() if x in candidates else oracle(x)
    output = tmp_path / field
    assert worker.run_synthetic(unit, T, context, candidates, wrong, raw,
                                output)["outcome"] == "clean_validation_rejected"
    result_path = output / "result.json"
    result = json.loads(result_path.read_bytes())
    if field == "metric":
        result["clean_validation"]["accepted"] = True
    elif field == "reason":
        result["reason"] = "forged reason"
    else:
        result["clean_validation_predictions"] = []
    result_path.write_bytes(worker.canonical(result))
    receipt_path = output / "receipt.json"
    receipt = json.loads(receipt_path.read_bytes())
    receipt["artifacts"]["result.json"] = sha256(result_path.read_bytes()).hexdigest()
    receipt_path.write_bytes(worker.canonical(receipt))
    with pytest.raises(ConfigurationError, match="not independently reproducible"):
        _unsuccessful_audit(output, unit, T, context, wrong)


def _rewrite_validation_and_receipt(output, rows):
    path = output / "validation.jsonl"
    path.write_bytes(b"".join((json.dumps(row, sort_keys=True) + "\n").encode()
                              for row in rows))
    receipt_path = output / "receipt.json"
    receipt = json.loads(receipt_path.read_bytes())
    receipt["artifacts"]["validation.jsonl"] = sha256(path.read_bytes()).hexdigest()
    receipt_path.write_bytes(worker.canonical(receipt))


@pytest.mark.parametrize("change", ["changed_label", "missing", "duplicate", "extra"])
def test_unsuccessful_validation_suite_tampering_rejected_with_rehashed_receipt(
        case, tmp_path, change):
    unit, T, context, candidates, _, raw = case
    reference = lambda x: Label.PASS
    output = tmp_path / change
    assert worker.run_synthetic(unit, T, context, candidates, reference, raw,
                                output)["outcome"] == "UnsuitableValidation"
    rows = [json.loads(line) for line in (output / "validation.jsonl").read_bytes().splitlines()]
    if change == "changed_label":
        rows[0]["label"] = "Fail"
    elif change == "missing":
        rows.pop()
    elif change == "duplicate":
        rows.append(deepcopy(rows[0]))
    else:
        rows.append({"id": canonical_id(("extra",)),
                     "input": ["extra"], "label": "Pass"})
    _rewrite_validation_and_receipt(output, rows)
    with pytest.raises(ConfigurationError):
        _unsuccessful_audit(output, unit, T, context, reference)


def test_claimed_clean_failure_rejected_if_verified_gate_accepts(case, tmp_path):
    unit, T, context, candidates, oracle, raw = case
    output = tmp_path / "forged-failure"
    assert worker.run_synthetic(unit, T, context, candidates, oracle, raw,
                                output)["outcome"] == "completed"
    result_path = output / "result.json"
    result = json.loads(result_path.read_bytes())
    for field in ("detection", "recovery", "paired_fail_f1", "query"):
        result.pop(field, None)
    result.update(outcome="clean_validation_rejected", reason="forged clean gate")
    result_path.write_bytes(worker.canonical(result))
    receipt_path = output / "receipt.json"
    receipt = json.loads(receipt_path.read_bytes())
    receipt["terminal_status"] = result["outcome"]
    receipt["artifacts"]["result.json"] = sha256(result_path.read_bytes()).hexdigest()
    receipt_path.write_bytes(worker.canonical(receipt))
    with pytest.raises(ConfigurationError, match="not independently reproducible"):
        _unsuccessful_audit(output, unit, T, context, oracle)


@pytest.mark.parametrize("failure", ["missing", "timeout", "crash", "invalid"])
def test_unsuccessful_validation_requires_working_independent_reference(
        case, tmp_path, failure):
    unit, T, context, candidates, _, raw = case
    output = tmp_path / failure
    worker.run_synthetic(unit, T, context, candidates,
                         lambda x: Label.PASS, raw, output)
    def reference(_):
        if failure == "timeout":
            raise OracleExecutionTimeout("synthetic", "golden", ("bad3",), 2)
        if failure == "crash":
            raise RuntimeError("synthetic oracle crash")
        return None
    with pytest.raises((ConfigurationError, OracleExecutionTimeout, RuntimeError)):
        _unsuccessful_audit(output, unit, T, context,
                            None if failure == "missing" else reference)


def test_unsuccessful_production_audit_checks_reference_identity_first(monkeypatch):
    monkeypatch.setattr(audit.authorization, "require_approved_unit", lambda _: "SYNTHETIC")
    monkeypatch.setattr(audit.authorization, "require_pilot_unit", lambda _: None)
    binding = {"benchmark_type": "c", "benchmark": "synthetic", "subject": "one",
               "c_build_root": "synthetic"}
    monkeypatch.setattr(audit.foundation.gate, "require_final_protocol_approval",
                        lambda: ({"subject_bindings": {auth.PILOT["subject_key"]: binding}}, 3960))
    monkeypatch.setattr(audit, "resolve_c_subject", lambda *a, **k:
                        SimpleNamespace(identity=lambda: {"execution": {"platform": "wrong"}}))
    monkeypatch.setattr(audit, "CProgramTrustedOracle", lambda *a, **k:
                        pytest.fail("C oracle created for wrong subject"))
    with pytest.raises(ConfigurationError, match="identity differs"):
        audit.checked_reference_oracle({"execution": {}}, binding, unit=auth.PILOT)


def test_clean_one_class_prediction_collapse_is_rejected(case, tmp_path):
    unit, T, context, candidates, original_oracle, _ = case
    collapsed_T = {x: Label.FAIL for x in T}
    digest = evidence_digest(collapsed_T)
    seed = derive_seed(unit["base_seed"], "noise", digest, unit["requested_rate"])
    manifest = plan_noise(collapsed_T, context, subject=unit["subject_key"],
                          run_id=unit["run_id"], rate=unit["requested_rate"], seed=seed)
    raw = preparation.canonical_bytes(manifest)
    unit.update(evidence_sha256=digest, noise_seed=seed,
                manifest_sha256=sha256(raw).hexdigest())
    result = worker.run_synthetic(unit, collapsed_T, context, candidates,
                                  original_oracle, raw, tmp_path / "collapsed")
    assert result["outcome"] == "clean_validation_rejected"
    assert result["clean_validation"]["metrics"]["one_class_collapse"] is True
    assert "one_class_collapse" in result["clean_validation"]["reasons"]


def test_oracle_timeout_is_classified_without_metrics(case, tmp_path):
    unit, T, context, candidates, _, raw = case
    output = tmp_path / "oracle-timeout"
    def timeout(_):
        raise OracleExecutionTimeout("synthetic", "golden", ("bad3",), 2)
    result = worker.run_synthetic(unit, T, context, candidates, timeout, raw, output)
    assert result["outcome"] == "OracleExecutionTimeout"
    assert result["timeout_seconds"] == 2
    assert "recovery" not in result
    assert audit.audit_unsuccessful(output, unit, validation_candidates=candidates,
              expected_provenance_sha256=fingerprint(unit),
              expected_approval_sha256="SYNTHETIC_ONLY_NO_PRODUCTION_AUTHORIZATION")["verdict"] == "PASS"


def test_actual_query_mismatch_is_terminal(case, monkeypatch, tmp_path):
    unit, T, context, candidates, oracle, raw = case
    original = worker.random_relabelling
    def fewer(*args, **kwargs):
        result = original(*args, **kwargs)
        result.QR -= 1
        return result
    monkeypatch.setattr(worker, "random_relabelling", fewer)
    output = tmp_path / "query-mismatch"
    result = worker.run_synthetic(unit, T, context, candidates, oracle, raw, output)
    assert result["outcome"] == "query_budget_mismatch"
    assert "query" not in result and "recovery" not in result
    assert audit.audit_unsuccessful(output, unit, validation_candidates=candidates,
              expected_provenance_sha256=fingerprint(unit),
              expected_approval_sha256="SYNTHETIC_ONLY_NO_PRODUCTION_AUTHORIZATION")["verdict"] == "PASS"


def test_changed_receipt_or_metric_rejected(case, tmp_path):
    unit, T, context, candidates, oracle, raw = case
    output = tmp_path / "unit"
    worker.run_synthetic(unit, T, context, candidates, oracle, raw, output)
    receipt = output / "receipt.json"
    original = receipt.read_bytes()
    receipt.write_bytes(original.replace(b'"completed"', b'"forged"'))
    with pytest.raises(ConfigurationError):
        audit.audit_unit(output, unit, T, context, raw,
                         validation_candidates=candidates,
                         expected_provenance_sha256=fingerprint(unit),
                         expected_approval_sha256="SYNTHETIC_ONLY_NO_PRODUCTION_AUTHORIZATION",
                         reference_oracle=oracle, reference_identity={"synthetic": True})
    receipt.write_bytes(original)
    result = output / "result.json"
    result.write_bytes(result.read_bytes().replace(b'"f1": 1.0', b'"f1": 0.0', 1))
    with pytest.raises(ConfigurationError):
        audit.audit_unit(output, unit, T, context, raw,
                         validation_candidates=candidates,
                         expected_provenance_sha256=fingerprint(unit),
                         expected_approval_sha256="SYNTHETIC_ONLY_NO_PRODUCTION_AUTHORIZATION",
                         reference_oracle=oracle, reference_identity={"synthetic": True})


def test_forged_metric_with_matching_receipt_hash_rejected_by_science(case, tmp_path):
    unit, T, context, candidates, oracle, raw = case
    output = tmp_path / "unit"
    worker.run_synthetic(unit, T, context, candidates, oracle, raw, output)
    result_path = output / "result.json"
    result = json.loads(result_path.read_bytes())
    result["recovery"]["SISON"]["Fail"]["f1"] = -0.5
    result_path.write_bytes(worker.canonical(result))
    receipt_path = output / "receipt.json"
    receipt = json.loads(receipt_path.read_bytes())
    receipt["artifacts"]["result.json"] = sha256(result_path.read_bytes()).hexdigest()
    receipt_path.write_bytes(worker.canonical(receipt))
    with pytest.raises(ConfigurationError, match="Recovery"):
        audit.audit_unit(output, unit, T, context, raw,
                         validation_candidates=candidates,
                         expected_provenance_sha256=fingerprint(unit),
                         expected_approval_sha256="SYNTHETIC_ONLY_NO_PRODUCTION_AUTHORIZATION",
                         reference_oracle=oracle, reference_identity={"synthetic": True})


def test_forged_query_metric_with_matching_receipt_hash_rejected(case, tmp_path):
    unit, T, context, candidates, oracle, raw = case
    output = tmp_path / "unit"
    worker.run_synthetic(unit, T, context, candidates, oracle, raw, output)
    result_path = output / "result.json"
    result = json.loads(result_path.read_bytes())
    result["query"]["RND"]["trusted_relabelling_queries"] += 1
    result_path.write_bytes(worker.canonical(result))
    receipt_path = output / "receipt.json"
    receipt = json.loads(receipt_path.read_bytes())
    receipt["artifacts"]["result.json"] = sha256(result_path.read_bytes()).hexdigest()
    receipt_path.write_bytes(worker.canonical(receipt))
    with pytest.raises(ConfigurationError, match="trusted-query"):
        audit.audit_unit(output, unit, T, context, raw,
                         validation_candidates=candidates,
                         expected_provenance_sha256=fingerprint(unit),
                         expected_approval_sha256="SYNTHETIC_ONLY_NO_PRODUCTION_AUTHORIZATION",
                         reference_oracle=oracle, reference_identity={"synthetic": True})


def test_missing_or_changed_scientific_artifact_rejected(case, tmp_path):
    unit, T, context, candidates, oracle, raw = case
    output = tmp_path / "unit"
    worker.run_synthetic(unit, T, context, candidates, oracle, raw, output)
    (output / "SISON.jsonl").unlink()
    with pytest.raises(ConfigurationError):
        audit.audit_unit(output, unit, T, context, raw,
                         validation_candidates=candidates,
                         expected_provenance_sha256=fingerprint(unit),
                         expected_approval_sha256="SYNTHETIC_ONLY_NO_PRODUCTION_AUTHORIZATION",
                         reference_oracle=oracle, reference_identity={"synthetic": True})


def test_changed_frozen_manifest_rejected(case, tmp_path):
    unit, T, context, candidates, oracle, raw = case
    with pytest.raises(ConfigurationError, match="manifest"):
        worker.run_synthetic(unit, T, context, candidates, oracle,
                             raw + b" ", tmp_path / "unit")


def test_changed_clean_training_identity_rejected(case, tmp_path):
    unit, T, context, candidates, oracle, raw = case
    T[("good2",)] = Label.FAIL
    with pytest.raises(ConfigurationError, match="Clean evidence"):
        worker.run_synthetic(unit, T, context, candidates, oracle,
                             raw, tmp_path / "unit")


def test_manifest_cannot_flip_protected_initial_f(case, tmp_path):
    unit, T, context, candidates, oracle, raw = case
    original = worker.manifest_snapshot(raw)
    forged = replace(original, selected=(Correction(context.f, Label.FAIL, Label.PASS),))
    raw = preparation.canonical_bytes(forged)
    unit["manifest_sha256"] = sha256(raw).hexdigest()
    result = worker.run_synthetic(unit, T, context, candidates, oracle,
                                  raw, tmp_path / "protected")
    assert result["outcome"] == "InfeasibleNoise"
    assert "recovery" not in result and "detection" not in result


def test_unexpected_interruption_preserves_partial_and_blocks_retry(case, tmp_path):
    unit, T, context, candidates, _, raw = case
    output = tmp_path / "partial"
    def broken(_):
        raise RuntimeError("synthetic interrupted oracle")
    with pytest.raises(RuntimeError, match="interrupted"):
        worker.run_synthetic(unit, T, context, candidates, broken, raw, output)
    assert output.is_dir() and (output / "settings.json").is_file()
    assert not (output / "receipt.json").exists()
    with pytest.raises(ConfigurationError, match="already exists"):
        worker.run_synthetic(unit, T, context, candidates, broken, raw, output)


def test_synthetic_replay_is_byte_identical(case, tmp_path):
    unit, T, context, candidates, oracle, raw = case
    left, right = tmp_path / "left", tmp_path / "right"
    worker.run_synthetic(unit, T, context, candidates, oracle, raw, left)
    worker.run_synthetic(unit, T, context, candidates, oracle, raw, right)
    assert {p.name: p.read_bytes() for p in left.iterdir()} == \
           {p.name: p.read_bytes() for p in right.iterdir()}


def test_clean_gate_runs_before_noise_application(case, monkeypatch):
    unit, T, context, candidates, oracle, raw = case
    events = []
    original_gate, original_apply = worker.validate_clean, worker.apply_manifest
    def gate_spy(*args, **kwargs):
        events.append("clean")
        return original_gate(*args, **kwargs)
    def noise_spy(*args, **kwargs):
        events.append("noise")
        return original_apply(*args, **kwargs)
    monkeypatch.setattr(worker, "validate_clean", gate_spy)
    monkeypatch.setattr(worker, "apply_manifest", noise_spy)
    worker.execute_paired(unit, T, context, candidates, oracle, raw,
                          unit_provenance_sha256=fingerprint(unit),
                          approval_sha256="SYNTHETIC")
    assert events == ["clean", "noise"]


def test_supervisor_enforces_deadline_and_reaps_child(tmp_path):
    script = "import time; time.sleep(30)"
    start = __import__("time").monotonic()
    exit_code, expired, elapsed = worker.supervise_command(
        [sys.executable, "-c", script], tmp_path / "worker.log", .05,
        env=os.environ.copy(), cwd=tmp_path)
    assert expired and exit_code != 0 and elapsed < 5
    assert __import__("time").monotonic() - start < 5


def test_supervisor_kills_separate_session_descendant(tmp_path):
    script = ("import subprocess,sys,time; "
              "p=subprocess.Popen([sys.executable,'-c','import time; time.sleep(30)'],"
              "start_new_session=True); print(p.pid,flush=True); time.sleep(30)")
    _, expired, _ = worker.supervise_command(
        [sys.executable, "-c", script], tmp_path / "worker.log", .25,
        env=os.environ.copy(), cwd=tmp_path)
    assert expired
    pid = int((tmp_path / "worker.log").read_text().strip())
    status = Path(f"/proc/{pid}/status")
    assert not status.exists() or "State:\tZ" in status.read_text()


def test_atomic_create_only_directory_publication(tmp_path):
    stage, output = tmp_path / "stage", tmp_path / "output"
    stage.mkdir()
    (stage / "evidence").write_text("original")
    worker._rename_noreplace(stage, output)
    assert (output / "evidence").read_text() == "original"
    again = tmp_path / "again"
    again.mkdir()
    with pytest.raises(FileExistsError):
        worker._rename_noreplace(again, output)
    assert (output / "evidence").read_text() == "original"


def test_future_approval_schema_binds_exact_code_and_evidence():
    bindings = auth.current_bindings()
    record = {"schema_version": 1,
              "status": "APPROVED_REVISED_STAGE5_RESERVED_FINAL_EXECUTION_ONLY",
              "approved_by": "researcher", "source": "direct user message in this chat",
              "statement": auth.approval_statement(bindings), "scope": auth.SCOPE,
              "bindings": bindings}
    auth.validate_approval(record, bindings)
    assert auth.PILOT["unit_id"] in record["statement"]
    assert auth.PILOT["subject_key"] in record["statement"]
    assert "repetition 1, base seed 101" in record["statement"]
    assert "13 INFEASIBLE_NOISE" in record["statement"]
    for mutation in (lambda r: r.update(scope="preparation-only"),
                     lambda r: r.update(approved_by="assistant"),
                     lambda r: r["bindings"].update(worker_sha256="0" * 64),
                     lambda r: r["bindings"].update(independent_results_auditor_sha256="0" * 64),
                     lambda r: r["bindings"]["approved_pilot"].update(unit_id="0" * 64),
                     lambda r: r["bindings"].pop("approved_pilot"),
                     lambda r: r.update(statement="forged approval statement")):
        changed = json.loads(json.dumps(record))
        mutation(changed)
        with pytest.raises(ConfigurationError):
            auth.validate_approval(changed, bindings)


def test_preselected_pilot_matches_pinned_metadata_rule():
    row = auth.approved_pilot_row()
    assert {key: row[key] for key in auth.PILOT} == auth.PILOT
    assert len(auth.PILOT["unit_id"]) == 64
    assert auth.current_bindings()["approved_pilot"] == auth.PILOT


@pytest.mark.parametrize("change", [
    {"unit_id": "0" * 64}, {"unit_id": "*"}, {"subject_key": "codeflaws:other"},
    {"requested_rate": 0.1}, {"repetition_index": 2}, {"base_seed": 202},
    {"manifest_status": "INFEASIBLE_NOISE"}, {"execution_eligible": False},
    {"execution_eligible": 1}, {"N": 10}, {"D": 7}, {"N": 30.0},
    {"base_seed": 101.0},
])
def test_pilot_identity_rejects_substitution_and_malformed_fields(change):
    changed = dict(auth.PILOT, **change)
    with pytest.raises(ConfigurationError, match="approved final pilot"):
        auth.require_pilot_unit(changed)


def test_exact_unit_gate_rejects_other_and_infeasible_ids(monkeypatch):
    monkeypatch.setattr(auth, "require_approval", lambda: "SYNTHETIC_APPROVAL_ONLY")
    assert auth.require_approved_unit(auth.PILOT["unit_id"]) == "SYNTHETIC_APPROVAL_ONLY"
    plan = json.loads((worker.foundation.PACKAGE / "experiment-plan.json").read_bytes())
    infeasible = next(row for row in plan["units"]
                      if row["manifest_status"] == "INFEASIBLE_NOISE")
    for other in (None, "0" * 64, "*" * 64, infeasible["unit_id"]):
        with pytest.raises(ConfigurationError, match="outside the single-unit"):
            auth.require_approved_unit(other)


def test_parent_rejects_other_unit_before_subject_or_output_access(monkeypatch):
    monkeypatch.setattr(auth, "require_approval", lambda: "SYNTHETIC_APPROVAL_ONLY")
    monkeypatch.setattr(worker.foundation, "verify_prepared_package",
                        lambda: pytest.fail("preflight reached for unapproved unit"))
    monkeypatch.setattr(worker, "resolve_c_subject",
                        lambda *a, **k: pytest.fail("C subject reached"))
    monkeypatch.setattr(worker, "FinalOutputStore",
                        lambda *a, **k: pytest.fail("output store reached"))
    with pytest.raises(ConfigurationError, match="outside the single-unit"):
        worker.run_production_unit("0" * 64)


def test_child_rejects_other_unit_before_handoff_or_subject(monkeypatch):
    monkeypatch.setattr(worker, "worker_supervisor", lambda: None)
    monkeypatch.setattr(auth, "require_approval", lambda: "SYNTHETIC_APPROVAL_ONLY")
    monkeypatch.setattr(worker, "require_handoff",
                        lambda *a, **k: pytest.fail("handoff reached"))
    monkeypatch.setattr(worker, "resolve_c_subject",
                        lambda *a, **k: pytest.fail("C subject reached"))
    with pytest.raises(ConfigurationError, match="outside the single-unit"):
        worker._child("0" * 64, 10, 11)


def test_child_rejects_pilot_id_with_substituted_plan_row(tmp_path, monkeypatch):
    wrong_row = dict(auth.PILOT, subject_key="codeflaws:substituted")
    stage = tmp_path / "stage"
    stage.mkdir()
    monkeypatch.setattr(worker, "worker_supervisor", lambda: None)
    monkeypatch.setattr(auth, "require_approved_unit", lambda _: "SYNTHETIC_APPROVAL_ONLY")
    monkeypatch.setattr(worker, "require_handoff", lambda *a: stage)
    parsed = iter(({"units": [wrong_row]},
                   {"plan_sha256": worker.foundation.PINNED_SHA256["plan"]}))
    monkeypatch.setattr(worker.foundation, "_pinned_bytes", lambda *a: b"{}")
    monkeypatch.setattr(worker.foundation, "_strict_json", lambda *a: next(parsed))
    monkeypatch.setattr(worker.foundation.gate, "require_final_protocol_approval",
                        lambda: ({"final_subjects": [auth.PILOT["subject_key"]]}, 3960))
    monkeypatch.setattr(worker, "resolve_c_subject",
                        lambda *a, **k: pytest.fail("C subject reached"))
    with pytest.raises(ConfigurationError, match="approved final pilot"):
        worker._child(auth.PILOT["unit_id"], 10, 11)


def test_child_rejects_tampered_staged_settings(tmp_path, monkeypatch):
    pilot_id = auth.PILOT["unit_id"]
    row = dict(auth.PILOT, unit_output="raw/" + pilot_id,
               approved_protocol_sha256=worker.foundation.PINNED_SHA256["protocol"],
               conditions=list(worker.CONDITIONS))
    stage = tmp_path / "stage"
    stage.mkdir()
    (stage / "settings.json").write_bytes(worker.canonical(dict(row, base_seed=202)))
    monkeypatch.setattr(worker, "worker_supervisor", lambda: None)
    monkeypatch.setattr(auth, "require_approved_unit", lambda _: "SYNTHETIC_APPROVAL_ONLY")
    monkeypatch.setattr(worker, "require_handoff", lambda *a: stage)
    parsed = iter(({"units": [row]},
                   {"plan_sha256": worker.foundation.PINNED_SHA256["plan"]}))
    monkeypatch.setattr(worker.foundation, "_pinned_bytes", lambda *a: b"{}")
    monkeypatch.setattr(worker.foundation, "_strict_json", lambda *a: next(parsed))
    monkeypatch.setattr(worker.foundation.gate, "require_final_protocol_approval",
                        lambda: ({"final_subjects": [auth.PILOT["subject_key"]]}, 3960))
    monkeypatch.setattr(worker, "resolve_c_subject",
                        lambda *a, **k: pytest.fail("C subject reached"))
    with pytest.raises(ConfigurationError, match="altered final-child staging"):
        worker._child(pilot_id, 10, 11)


def test_results_auditor_rejects_other_unit_before_subject_access(monkeypatch):
    monkeypatch.setattr(auth, "require_approval", lambda: "SYNTHETIC_APPROVAL_ONLY")
    monkeypatch.setattr(audit.foundation, "verify_prepared_package",
                        lambda: pytest.fail("preflight reached for unapproved unit"))
    monkeypatch.setattr(audit, "resolve_c_subject",
                        lambda *a, **k: pytest.fail("C subject reached"))
    with pytest.raises(ConfigurationError, match="outside the single-unit"):
        audit.audit_production_unit("0" * 64)


def test_reference_helper_rejects_wrong_subject_binding_before_c(monkeypatch):
    monkeypatch.setattr(auth, "require_approval", lambda: "SYNTHETIC_APPROVAL_ONLY")
    pilot_binding = {"subject": "pilot"}
    monkeypatch.setattr(audit.foundation.gate, "require_final_protocol_approval",
                        lambda: ({"subject_bindings": {
                            auth.PILOT["subject_key"]: pilot_binding}}, 3960))
    monkeypatch.setattr(audit, "resolve_c_subject",
                        lambda *a, **k: pytest.fail("C subject reached"))
    with pytest.raises(ConfigurationError, match="outside the approved pilot"):
        audit.checked_reference_oracle({}, {"subject": "other"}, unit=auth.PILOT)


def test_alternate_cli_paths_cannot_bypass_single_unit_gate(monkeypatch):
    monkeypatch.setattr(auth, "require_approval", lambda: "SYNTHETIC_APPROVAL_ONLY")
    monkeypatch.setattr(worker, "worker_supervisor", lambda: None)
    monkeypatch.setattr(worker, "require_handoff",
                        lambda *a, **k: pytest.fail("handoff reached"))
    with pytest.raises(ConfigurationError, match="outside the single-unit"):
        worker.main(["run-unit", "0" * 64])
    with pytest.raises(ConfigurationError, match="outside the single-unit"):
        worker.main(["_child", "0" * 64, "10", "11"])


def test_stale_code_binding_rejected_even_with_matching_stale_statement():
    current = auth.current_bindings()
    for field in ("worker_sha256", "independent_results_auditor_sha256",
                  "execution_authorization_code_sha256", "phase3a_foundation_sha256",
                  "output_store_sha256"):
        stale = deepcopy(current)
        stale[field] = "0" * 64
        record = {"schema_version": 1,
                  "status": "APPROVED_REVISED_STAGE5_RESERVED_FINAL_EXECUTION_ONLY",
                  "approved_by": "researcher", "source": "direct user message in this chat",
                  "statement": auth.approval_statement(stale), "scope": auth.SCOPE,
                  "bindings": stale}
        with pytest.raises(ConfigurationError):
            auth.validate_approval(record, current)


def test_final_execution_c_provenance_checks_exact_platform_pair_and_other_fields():
    old = {"family": "Codeflaws", "subject": "synthetic",
           "sha256": {"source.c": "same"}, "build": {"binary": "same"},
           "execution": {"platform": worker.HISTORICAL_PLATFORM,
                         **worker.HISTORICAL_WATCHDOG,
                         "watchdog_kill_grace_seconds": 2,
                         "echo_sha256": "same"}}
    live = deepcopy(old)
    live["execution"].update(worker.LIVE_WATCHDOG)
    live["execution"]["platform"] = worker.LIVE_PLATFORM
    worker.verify_final_c_provenance(old, live)
    audit._verify_live_c_independent(old, live)
    for key, value in (("platform", "Linux-7.0.0-43-generic-x86_64-with-glibc2.43"),
                       ("watchdog_sha256", "0" * 64),
                       ("echo_sha256", "changed"),
                       ("watchdog_kill_grace_seconds", 1)):
        changed = deepcopy(live)
        changed["execution"][key] = value
        with pytest.raises(ConfigurationError):
            worker.verify_final_c_provenance(old, changed)
        with pytest.raises(ConfigurationError):
            audit._verify_live_c_independent(old, changed)
    altered = deepcopy(live)
    altered["sha256"]["source.c"] = "changed"
    with pytest.raises(ConfigurationError):
        worker.verify_final_c_provenance(old, altered)
    with pytest.raises(ConfigurationError):
        audit._verify_live_c_independent(old, altered)


@pytest.mark.parametrize("mode", ["-O", "-OO", "env-optimize"])
def test_optimized_python_rejected_before_approval_or_evidence(mode):
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1",
               PYTHONPATH="src:.")
    if mode == "env-optimize":
        env["PYTHONOPTIMIZE"] = "1"
    command = [sys.executable]
    if mode.startswith("-"):
        command.append(mode)
    command.extend(["-c", "from tools.stage5.revised_final_execution_authorization "
                    "import require_approval; require_approval()"])
    completed = subprocess.run(command, cwd=auth.ROOT, env=env, capture_output=True,
                               text=True, timeout=10)
    assert completed.returncode != 0
    assert "Optimized Python" in completed.stderr


def test_production_launch_fails_before_any_preflight_or_oracle(monkeypatch):
    monkeypatch.setattr(auth, "require_approval",
                        lambda: (_ for _ in ()).throw(ConfigurationError("missing approval")))
    monkeypatch.setattr(worker.foundation, "verify_prepared_package",
                        lambda: pytest.fail("production preflight after missing approval"))
    monkeypatch.setattr(worker, "CProgramTrustedOracle",
                        lambda *a, **k: pytest.fail("C subject executed"))
    with pytest.raises(ConfigurationError, match="missing approval"):
        worker.run_production_unit("synthetic-id")

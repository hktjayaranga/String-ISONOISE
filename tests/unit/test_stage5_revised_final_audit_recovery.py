"""Disposable audit-recovery tests; no reserved-final subject is resolved."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from string_isonoise.core.context import Grammar2FixContext
from string_isonoise.exceptions import ConfigurationError, OracleExecutionTimeout, UpstreamError
from string_isonoise.experiment.noise_injection import plan_noise
from string_isonoise.experiment.runner import fingerprint
from string_isonoise.io import evidence_digest
from string_isonoise.models import Label
from string_isonoise.randomness import derive_seed
from tools.stage5 import audit_revised_final_results as audit
from tools.stage5 import recover_revised_final_pilot_audit as recovery
from tools.stage5 import revised_final_execution_worker as worker
from tools.stage5 import revised_final_preparation as preparation


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


@pytest.fixture
def synthetic_stage(tmp_path):
    F, P = Label.FAIL, Label.PASS
    T = {("bad",): F, ("bad1",): F, ("bad2",): F,
         ("good",): P, ("good1",): P, ("good2",): P}
    V = {("bad3",): F, ("bad4",): F, ("good3",): P, ("good4",): P}
    context = Grammar2FixContext.from_input(("bad",), "bad")
    candidates = (("good4",), ("bad1",), ("bad3",), ("good3",), ("bad4",))
    heldout = tuple(x for x in candidates if x not in T)
    oracle = {**T, **V}.__getitem__
    seed, rate = 101, 0.20
    manifest = plan_noise(T, context, subject="synthetic:one", run_id="synthetic-run",
                          rate=rate, seed=derive_seed(seed, "noise", evidence_digest(T), rate))
    raw = preparation.canonical_bytes(manifest)
    unit = {
        "unit_id": "synthetic-" + "a" * 64,
        "subject_key": "synthetic:one", "run_id": "synthetic-run",
        "manifest_status": "PREPARED", "execution_eligible": True,
        "manifest_sha256": sha256(raw).hexdigest(),
        "evidence_sha256": evidence_digest(T), "requested_rate": rate,
        "repetition_index": 1, "base_seed": seed, "noise_seed": manifest.seed,
        "sison_seed": derive_seed(seed, "sison"),
        "rnd_seed": derive_seed(seed, "random"),
        "N": 30, "D": 22, "conditions": ["NC", "RND", "SISON", "FULL"],
        "whole_unit_timeout_seconds": 900,
        "oracle_execution_timeout_seconds": 2, "c_kill_grace_seconds": 2,
        "validation_candidate_inputs_sha256": fingerprint([list(x) for x in candidates]),
        "heldout_validation_inputs_sha256": fingerprint([list(x) for x in heldout]),
        "validation_candidate_count": len(candidates),
        "heldout_validation_count": len(heldout),
        "validation_overlap_removed": 1,
    }
    stage = tmp_path / "synthetic.stage"
    assert worker.run_synthetic(unit, T, context, candidates, oracle, raw,
                                stage)["outcome"] == "completed"
    receipt_hash = sha256((stage / "receipt.json").read_bytes()).hexdigest()
    result_hash = sha256((stage / "result.json").read_bytes()).hexdigest()
    (stage / "independent-audit-failure.json").write_bytes(_canonical({
        "schema_version": 1, "verdict": "FAIL", "unit_id": unit["unit_id"],
        "receipt_sha256": receipt_hash, "result_sha256": result_hash,
        "reason": "Held-out validation suite differs",
    }))
    expected = {p.name: sha256(p.read_bytes()).hexdigest() for p in stage.iterdir()}
    assert len(expected) == 14
    return stage, expected, unit, T, context, candidates, oracle, raw


def _audit_snapshot(item, snapshot, **overrides):
    _, _, unit, T, context, candidates, oracle, raw = item
    kwargs = dict(expected_provenance_sha256=fingerprint(unit),
                  expected_approval_sha256="SYNTHETIC_ONLY_NO_PRODUCTION_AUTHORIZATION",
                  reference_oracle=oracle, reference_identity={"synthetic": True},
                  validation_candidates=candidates)
    kwargs.update(overrides)
    return audit.audit_unit(snapshot, unit, T, context, raw, **kwargs)


def test_exact_stage_and_private_snapshot_replay(synthetic_stage):
    stage, expected, unit, T, _, candidates, _, _ = synthetic_stage
    before = {p.name: p.read_bytes() for p in stage.iterdir()}
    data, identity = recovery.verify_original_stage_at(stage, expected, unit_id=unit["unit_id"])
    assert identity and data == before
    with recovery.private_audit_snapshot(data) as snapshot:
        assert {p.name for p in snapshot.iterdir()} == recovery.AUDIT_FILES
        assert {p.name: p.read_bytes() for p in snapshot.iterdir()} == {
            k: before[k] for k in recovery.AUDIT_FILES}
        saved = tuple(tuple(row["input"]) for row in
                      map(json.loads, (snapshot / "validation.jsonl").read_text().splitlines()))
        heldout = tuple(x for x in candidates if x not in T)
        assert saved == tuple(sorted(saved)) and saved != heldout
        assert set(saved) == set(heldout)
        assert _audit_snapshot(synthetic_stage, snapshot)["verdict"] == "PASS"
    assert {p.name: p.read_bytes() for p in stage.iterdir()} == before


@pytest.mark.parametrize("name", ["trace.json", "receipt.json", "independent-audit-failure.json"])
def test_modified_original_file_rejected(synthetic_stage, name):
    stage, expected, unit, *_ = synthetic_stage
    (stage / name).write_bytes((stage / name).read_bytes() + b"forged")
    with pytest.raises(ConfigurationError):
        recovery.verify_original_stage_at(stage, expected, unit_id=unit["unit_id"])


@pytest.mark.parametrize("change", ["missing", "extra", "renamed", "symlink", "redirected_stage"])
def test_stage_membership_and_redirects_rejected(synthetic_stage, tmp_path, change):
    stage, expected, unit, *_ = synthetic_stage
    if change == "missing":
        (stage / "trace.json").unlink()
    elif change == "extra":
        (stage / "forged").write_bytes(b"extra")
    elif change == "renamed":
        (stage / "trace.json").rename(stage / "other.json")
    elif change == "symlink":
        (stage / "trace.json").unlink()
        (stage / "trace.json").symlink_to(stage / "result.json")
    else:
        redirected = tmp_path / "redirected"
        stage.rename(redirected)
        stage.symlink_to(redirected, target_is_directory=True)
    with pytest.raises(ConfigurationError):
        recovery.verify_original_stage_at(stage, expected, unit_id=unit["unit_id"])


@pytest.mark.parametrize("change", ["missing_entry", "extra_entry", "wrong_hash", "duplicate_json"])
def test_forged_inventory_rejected(synthetic_stage, change):
    stage, expected, unit, *_ = synthetic_stage
    altered = dict(expected)
    if change == "missing_entry":
        altered.pop("trace.json")
    elif change == "extra_entry":
        altered["extra.json"] = "0" * 64
    elif change == "wrong_hash":
        altered["trace.json"] = "0" * 64
    else:
        with pytest.raises(ConfigurationError):
            recovery.strict_json(b'{"a":1,"a":2}')
        return
    with pytest.raises(ConfigurationError):
        recovery.verify_original_stage_at(stage, altered, unit_id=unit["unit_id"])


@pytest.mark.parametrize("change", ["replace", "same_bytes_new_inode", "extra", "missing", "symlink"])
def test_snapshot_substitution_rejected(synthetic_stage, change):
    stage, expected, unit, *_ = synthetic_stage
    data, _ = recovery.verify_original_stage_at(stage, expected, unit_id=unit["unit_id"])
    before = {p.name: p.read_bytes() for p in stage.iterdir()}
    with pytest.raises(ConfigurationError):
        with recovery.private_audit_snapshot(data) as snapshot:
            snapshot.chmod(0o700)
            target = snapshot / "trace.json"
            target.chmod(0o600)
            if change == "replace":
                target.write_bytes(b"forged")
            elif change == "same_bytes_new_inode":
                original = target.read_bytes()
                target.unlink()
                target.write_bytes(original)
            elif change == "extra":
                (snapshot / "extra").write_bytes(b"forged")
            elif change == "missing":
                target.unlink()
            else:
                target.unlink()
                target.symlink_to(snapshot / "result.json")
    assert {p.name: p.read_bytes() for p in stage.iterdir()} == before


@pytest.mark.parametrize("change", ["order", "label", "metric", "query", "missing_truth"])
def test_reused_auditor_rejects_synthetic_forgery(synthetic_stage, change):
    stage, expected, unit, *_ = synthetic_stage
    data, _ = recovery.verify_original_stage_at(stage, expected, unit_id=unit["unit_id"])
    with recovery.private_audit_snapshot(data) as snapshot:
        if change == "order":
            with pytest.raises(ConfigurationError, match="candidate sequence"):
                _audit_snapshot(synthetic_stage, snapshot,
                                validation_candidates=tuple(reversed(synthetic_stage[5])))
            return
        if change == "missing_truth":
            with pytest.raises(ConfigurationError, match="truth verification"):
                _audit_snapshot(synthetic_stage, snapshot, reference_oracle=None)
            return
        if change == "label":
            real = synthetic_stage[6]
            oracle = lambda x: real(x).flipped() if x == ("good4",) else real(x)
            with pytest.raises(ConfigurationError, match="independently verified C truth"):
                _audit_snapshot(synthetic_stage, snapshot, reference_oracle=oracle)
            return
        target = snapshot / "result.json"
        target.chmod(0o600)
        result = json.loads(target.read_bytes())
        if change == "metric":
            result["paired_fail_f1"]["SISON_minus_RND"] = 999
        else:
            result["query"]["SISON"]["trusted_relabelling_queries"] = 999
        target.write_bytes(_canonical(result))
        with pytest.raises(ConfigurationError):
            _audit_snapshot(synthetic_stage, snapshot)
        target.write_bytes(data["result.json"])


def test_recovery_authorization_is_separate_and_exact(synthetic_stage, monkeypatch, tmp_path):
    bindings = {"pilot_unit_id": recovery.UNIT_ID, "permissions": {
        "scientific_child_reexecution": False, "canonical_publication": False}}
    record = {"schema_version": 1,
              "status": "APPROVED_ORIGINAL_PILOT_INDEPENDENT_AUDIT_ONLY",
              "approved_by": "researcher", "source": "direct user message in this chat",
              "statement": recovery.approval_statement(bindings), "bindings": bindings}
    recovery.validate_recovery_approval(record, bindings)
    for forged in ({**record, "status": "APPROVED_REVISED_STAGE5_RESERVED_FINAL_EXECUTION_ONLY"},
                   {**record, "bindings": {**bindings, "pilot_unit_id": "other"}},
                   {**record, "statement": "forged"}):
        with pytest.raises(ConfigurationError):
            recovery.validate_recovery_approval(forged, bindings)
    absent = tmp_path / "absent-approval.json"
    monkeypatch.setattr(recovery, "RECOVERY_APPROVAL", absent)
    with pytest.raises(ConfigurationError):
        recovery.require_recovery_approval(bindings)
    with pytest.raises(ConfigurationError, match="confined to one pilot"):
        recovery.recover_pilot_audit("another-unit")


def test_direct_reference_resolver_rejects_before_c_access(monkeypatch, tmp_path):
    attempted = []
    monkeypatch.setattr(recovery, "RECOVERY_APPROVAL", tmp_path / "absent.json")
    monkeypatch.setattr(recovery, "resolve_c_subject", lambda *a, **k: attempted.append(True))
    with pytest.raises(ConfigurationError):
        recovery._recovery_reference({}, {}, {}, dict(recovery.execution.PILOT),
                                     {}, "not-an-approval")
    assert attempted == []


def test_no_child_or_canonical_publication_interface():
    source = Path(recovery.__file__).read_text()
    assert "subprocess" not in source
    assert "revised_final_execution_worker" not in source
    assert "FinalOutputStore" not in source
    assert "canonical_publication\": False" in source
    assert recovery.AUDIT_OUTPUT != recovery.execution.OUTPUT / "raw" / recovery.UNIT_ID


@pytest.fixture
def integrated_recovery(tmp_path, monkeypatch):
    """All files and the synthetic truth source live under pytest's temporary root."""
    F, P = Label.FAIL, Label.PASS
    T = {("bad",): F, ("bad1",): F, ("bad2",): F,
         ("good",): P, ("good1",): P, ("good2",): P}
    V = {("bad3",): F, ("bad4",): F, ("good3",): P, ("good4",): P}
    truth = {**T, **V}.__getitem__
    context = Grammar2FixContext.from_input(("bad",), "bad")
    source = tmp_path / "synthetic-input-source"
    source.mkdir()
    values = ("good4", "bad1", "bad3", "good3", "bad4")
    for index, value in enumerate(values, 1):
        (source / f"input-{index:02d}").write_text(value + "\n")
    candidates = tuple((p.read_text().rstrip("\n"),) for p in sorted(source.iterdir()))
    heldout = tuple(x for x in candidates if x not in T)
    rate, seed = 0.05, 101
    manifest = plan_noise(T, context, subject=recovery.execution.PILOT["subject_key"],
                          run_id="synthetic-recovery-run", rate=rate,
                          seed=derive_seed(seed, "noise", evidence_digest(T), rate))
    manifest_raw = preparation.canonical_bytes(manifest)
    unit = dict(recovery.execution.PILOT,
                run_id="synthetic-recovery-run", manifest_sha256=sha256(manifest_raw).hexdigest(),
                evidence_sha256=evidence_digest(T), noise_seed=manifest.seed,
                sison_seed=derive_seed(seed, "sison"), rnd_seed=derive_seed(seed, "random"),
                conditions=["NC", "RND", "SISON", "FULL"],
                whole_unit_timeout_seconds=900, oracle_execution_timeout_seconds=2,
                c_kill_grace_seconds=2,
                validation_candidate_inputs_sha256=fingerprint([list(x) for x in candidates]),
                heldout_validation_inputs_sha256=fingerprint([list(x) for x in heldout]),
                validation_candidate_count=len(candidates), heldout_validation_count=len(heldout),
                validation_overlap_removed=1)
    provenance = fingerprint(unit)
    science = worker.execute_paired(unit, T, context, candidates, truth, manifest_raw,
                                    unit_provenance_sha256=provenance,
                                    approval_sha256=recovery.ORIGINAL_APPROVAL_SHA256)
    assert science.result["outcome"] == "completed"
    stage = tmp_path / "original-synthetic.stage"
    stage.mkdir()
    (stage / "settings.json").write_bytes(worker.canonical(unit))
    (stage / "worker.log").write_bytes(b"synthetic in-process evidence\n")
    environment = {"synthetic_reference": True}
    (stage / "result.json").write_bytes(worker.canonical(
        dict(science.result, execution_environment=environment)))
    for name, raw in science.artifacts.items():
        (stage / name).write_bytes(raw)
    artifacts = {p.name: recovery.digest(p.read_bytes()) for p in stage.iterdir()}
    start = "2026-01-01T00:00:00+00:00"
    completed = "2026-01-01T00:00:33+00:00"
    receipt = {
        "schema_version": 1, "unit_id": recovery.UNIT_ID,
        "unit_provenance_sha256": provenance,
        "execution_approval_sha256": recovery.ORIGINAL_APPROVAL_SHA256,
        "settings_sha256": artifacts["settings.json"],
        "noise_sha256": unit["manifest_sha256"],
        "clean_evidence_sha256": unit["evidence_sha256"],
        "scientific_source_identity": recovery.foundation.DEVELOPMENT_SOURCE_IDENTITY,
        "noise_manifest": str(tmp_path / "synthetic-manifest.json"),
        "plan_sha256": recovery.foundation.PINNED_SHA256["plan"],
        "package_index_sha256": recovery.foundation.PINNED_SHA256["index"],
        "timeout_seconds": 900, "worker_exit_code": 0,
        "terminal_status": "completed", "environment": environment,
        "started": start, "completed": completed, "elapsed_seconds": 33.0,
        "scientific_started": start, "scientific_completed": completed,
        "scientific_elapsed_seconds": 33.0, "artifacts": artifacts,
    }
    (stage / "receipt.json").write_bytes(worker.canonical(receipt))
    (stage / "independent-audit-failure.json").write_bytes(worker.canonical({
        "schema_version": 1, "verdict": "FAIL", "unit_id": recovery.UNIT_ID,
        "reason": "Held-out validation suite differs", "error_type": "ConfigurationError",
        "expected_reference_identity": environment,
        "receipt_sha256": recovery.digest((stage / "receipt.json").read_bytes()),
        "result_sha256": artifacts["result.json"],
    }))
    expected = {p.name: recovery.digest(p.read_bytes()) for p in stage.iterdir()}
    assert len(expected) == 14
    original = {p.name: p.read_bytes() for p in stage.iterdir()}
    binding = {"benchmark_type": "SYNTHETIC_ONLY", "subject": "synthetic-only",
               "benchmark": str(tmp_path), "c_build_root": str(tmp_path / "build"),
               "evidence": str(tmp_path / "synthetic-evidence")}
    package = SimpleNamespace(subject_bindings={unit["subject_key"]: binding})
    record = SimpleNamespace(T=T, context=context, metadata={
        "run_id": unit["run_id"], "benchmark_identity": environment})
    contract = {"provenance": unit, "unit_provenance_sha256": provenance}
    audit_output = tmp_path / "audit-only" / "audit.json"
    attempt_dir = tmp_path / "audit-only" / "attempts" / recovery.UNIT_ID
    approval_path = tmp_path / "synthetic-audit-only-approval.json"
    monkeypatch.setattr(recovery, "ORIGINAL_FILES", expected)
    monkeypatch.setattr(recovery, "PILOT_MANIFEST_SHA256", unit["manifest_sha256"])
    monkeypatch.setattr(recovery, "STAGE", stage)
    monkeypatch.setattr(recovery, "AUDIT_OUTPUT", audit_output)
    monkeypatch.setattr(recovery, "ATTEMPT_DIR", attempt_dir)
    monkeypatch.setattr(recovery, "START_RECORD", attempt_dir / "start.json")
    monkeypatch.setattr(recovery, "TERMINAL_RECORD", attempt_dir / "terminal.json")
    monkeypatch.setattr(recovery, "RECOVERY_APPROVAL", approval_path)

    calls = []
    def stage_recheck():
        return recovery.verify_original_stage_at(stage, expected, unit_id=recovery.UNIT_ID)

    def synthetic_reference(binding_arg, baseline, original_identity, checked_unit,
                            bindings, approval_sha):
        assert binding_arg == binding and checked_unit == unit
        assert recovery.require_recovery_approval(bindings) == approval_sha
        assert recovery.START_RECORD.is_file()  # Durable STARTED precedes truth use.
        calls.append("reference")
        return truth, environment

    def synthetic_source(_oracle):
        calls.append("candidate_source")
        return tuple((p.read_text().rstrip("\n"),) for p in sorted(source.iterdir()))

    def verified_inputs():
        assert recovery.START_RECORD.is_file()  # Full preflight follows durable STARTED.
        data, identity = stage_recheck()  # Real generic 14-file verifier.
        return {"original_data": data, "stage_identity": identity,
                "package": package, "contract": contract, "record": record,
                "binding": binding, "manifest_raw": manifest_raw,
                "recheck_stage": stage_recheck,
                "reference_resolver": synthetic_reference,
                "candidate_source": synthetic_source}

    def preauthorization_inputs():
        data, identity = stage_recheck()
        return {"original_data": data, "stage_identity": identity,
                "package": package, "recheck_stage": stage_recheck}

    monkeypatch.setattr(recovery, "_preauthorization_inputs", preauthorization_inputs)
    monkeypatch.setattr(recovery, "_verified_recovery_inputs", verified_inputs)
    monkeypatch.setattr(recovery, "resolve_c_subject",
                        lambda *a, **k: pytest.fail("real C resolution reached"))
    data, _ = stage_recheck()
    bindings = recovery.expected_recovery_bindings(data, package)
    approval = {"schema_version": 1,
                "status": "APPROVED_ORIGINAL_PILOT_INDEPENDENT_AUDIT_ONLY",
                "approved_by": "researcher", "source": "direct user message in this chat",
                "statement": recovery.approval_statement(bindings),
                "bindings": bindings}
    approval_path.write_bytes(worker.canonical(approval))
    return SimpleNamespace(stage=stage, expected=expected, original=original,
                           unit=unit, candidates=candidates, truth=truth,
                           approval_path=approval_path, audit_output=audit_output,
                           attempt_dir=attempt_dir, calls=calls,
                           package=package, record=record, manifest_raw=manifest_raw)


def test_complete_synthetic_recovery_entry_point_pass(integrated_recovery):
    case = integrated_recovery
    result = recovery.recover_pilot_audit(recovery.UNIT_ID)
    assert result["verdict"] == "PASS"
    assert result["independent_audit"]["verdict"] == "PASS"
    assert result["independent_audit"]["condition_count"] == 4
    assert case.calls == ["reference", "candidate_source"]
    saved = json.loads((case.stage / "result.json").read_bytes())
    assert saved["query"]["SISON"]["trusted_relabelling_queries"] == \
           saved["query"]["RND"]["trusted_relabelling_queries"]
    assert set(saved["recovery"]) == {"NC", "RND", "SISON", "FULL"}
    assert "detection" in saved and "paired_fail_f1" in saved
    assert json.loads(case.audit_output.read_bytes())["verdict"] == "PASS"
    start = json.loads((case.attempt_dir / "start.json").read_bytes())
    terminal = json.loads((case.attempt_dir / "terminal.json").read_bytes())
    assert start["state"] == "STARTED" and terminal["state"] == "PASS"
    assert terminal["attempt_id"] == start["attempt_id"]
    assert terminal["details"]["audit_output_sha256"] == recovery.digest(case.audit_output.read_bytes())
    assert {p.name: p.read_bytes() for p in case.stage.iterdir()} == case.original
    assert not (case.stage.parent / recovery.UNIT_ID).exists()


def _substitute_reference(monkeypatch, transform):
    original_loader = recovery._verified_recovery_inputs
    def changed_inputs():
        inputs = original_loader()
        original_resolver = inputs["reference_resolver"]
        def resolver(*args):
            oracle, identity = original_resolver(*args)
            return transform(oracle), identity
        inputs["reference_resolver"] = resolver
        return inputs
    monkeypatch.setattr(recovery, "_verified_recovery_inputs", changed_inputs)


@pytest.mark.parametrize("failure", ["wrong_truth", "timeout", "oracle_crash"])
def test_authorized_truth_failure_has_terminal_fail(integrated_recovery, monkeypatch, failure):
    case = integrated_recovery
    def transform(oracle):
        if failure == "wrong_truth":
            return lambda x: oracle(x).flipped() if x == ("good4",) else oracle(x)
        if failure == "timeout":
            def timed_out(x):
                raise OracleExecutionTimeout("synthetic", "golden", x, 2)
            return timed_out
        def crashed(_x):
            raise UpstreamError("synthetic reference crash")
        return crashed
    _substitute_reference(monkeypatch, transform)
    with pytest.raises((ConfigurationError, OracleExecutionTimeout, UpstreamError)):
        recovery.recover_pilot_audit(recovery.UNIT_ID)
    terminal = json.loads((case.attempt_dir / "terminal.json").read_bytes())
    assert terminal["state"] == "FAIL"
    assert terminal["details"]["category"] == (
        "C_REFERENCE_TIMEOUT" if failure == "timeout" else
        "SCIENTIFIC_OR_PROVENANCE_MISMATCH" if failure == "wrong_truth" else
        "C_REFERENCE_OR_INFRASTRUCTURE")
    assert (case.attempt_dir / "start.json").is_file()
    assert not case.audit_output.exists()
    assert {p.name: p.read_bytes() for p in case.stage.iterdir()} == case.original
    with pytest.raises(ConfigurationError, match="already started"):
        recovery.recover_pilot_audit(recovery.UNIT_ID)


def test_synthetic_scientific_replay_failure_is_recorded(integrated_recovery, monkeypatch):
    case = integrated_recovery
    original_audit = recovery.auditor.audit_unit
    def corrupt_metric(snapshot, *args, **kwargs):
        result_file = snapshot / "result.json"
        receipt_file = snapshot / "receipt.json"
        result_file.chmod(0o600)
        receipt_file.chmod(0o600)
        result = json.loads(result_file.read_bytes())
        result["paired_fail_f1"]["SISON_minus_RND"] = 999
        result_file.write_bytes(worker.canonical(result))
        receipt = json.loads(receipt_file.read_bytes())
        receipt["artifacts"]["result.json"] = recovery.digest(result_file.read_bytes())
        receipt_file.write_bytes(worker.canonical(receipt))
        return original_audit(snapshot, *args, **kwargs)
    monkeypatch.setattr(recovery.auditor, "audit_unit", corrupt_metric)
    with pytest.raises(recovery.RecoveryIntegrityError) as raised:
        recovery.recover_pilot_audit(recovery.UNIT_ID)
    assert isinstance(raised.value.primary, ConfigurationError)
    assert "Recovery or paired-condition reconstruction differs" in str(raised.value.primary)
    terminal = json.loads((case.attempt_dir / "terminal.json").read_bytes())
    assert terminal["state"] == "FAIL"
    assert terminal["details"]["category"] == "SNAPSHOT_INTEGRITY_OR_CLEANUP"
    assert terminal["details"]["underlying_audit_error"]["exception_type"] == "ConfigurationError"
    assert not case.audit_output.exists()
    assert {p.name: p.read_bytes() for p in case.stage.iterdir()} == case.original


@pytest.mark.parametrize("name", ["trace.json", "receipt.json", "independent-audit-failure.json"])
def test_original_synthetic_tampering_blocks_start(integrated_recovery, name):
    case = integrated_recovery
    (case.stage / name).write_bytes((case.stage / name).read_bytes() + b"forged")
    with pytest.raises(ConfigurationError):
        recovery.recover_pilot_audit(recovery.UNIT_ID)
    assert not (case.attempt_dir / "start.json").exists()
    assert case.calls == []


def test_stale_synthetic_approval_blocks_start(integrated_recovery):
    case = integrated_recovery
    approval = json.loads(case.approval_path.read_bytes())
    approval["bindings"]["recovery_wrapper_sha256"] = "0" * 64
    case.approval_path.write_bytes(worker.canonical(approval))
    with pytest.raises(ConfigurationError):
        recovery.recover_pilot_audit(recovery.UNIT_ID)
    assert not (case.attempt_dir / "start.json").exists()
    assert case.calls == []


def test_missing_synthetic_approval_blocks_start(integrated_recovery):
    case = integrated_recovery
    case.approval_path.unlink()
    with pytest.raises(ConfigurationError):
        recovery.recover_pilot_audit(recovery.UNIT_ID)
    assert not (case.attempt_dir / "start.json").exists()
    assert case.calls == []


def test_full_preflight_failure_after_start_is_recorded(integrated_recovery, monkeypatch):
    case = integrated_recovery
    def failed_preflight():
        assert recovery.START_RECORD.is_file()
        raise ConfigurationError("synthetic prepared-package mismatch")
    monkeypatch.setattr(recovery, "_verified_recovery_inputs", failed_preflight)
    with pytest.raises(ConfigurationError, match="prepared-package mismatch"):
        recovery.recover_pilot_audit(recovery.UNIT_ID)
    assert json.loads((case.attempt_dir / "terminal.json").read_bytes())["state"] == "FAIL"
    assert case.calls == []


def test_existing_pass_record_blocks_a_second_attempt(integrated_recovery):
    case = integrated_recovery
    recovery.recover_pilot_audit(recovery.UNIT_ID)
    start_bytes = (case.attempt_dir / "start.json").read_bytes()
    terminal_bytes = (case.attempt_dir / "terminal.json").read_bytes()
    with pytest.raises(ConfigurationError, match="already started"):
        recovery.recover_pilot_audit(recovery.UNIT_ID)
    assert case.calls == ["reference", "candidate_source"]
    assert (case.attempt_dir / "start.json").read_bytes() == start_bytes
    assert (case.attempt_dir / "terminal.json").read_bytes() == terminal_bytes


@pytest.mark.parametrize("forge", ["start", "terminal_only", "replace_start"])
def test_forged_or_replaced_attempt_record_never_reopens_gate(integrated_recovery, forge):
    case = integrated_recovery
    case.attempt_dir.mkdir(parents=True)
    if forge == "terminal_only":
        (case.attempt_dir / "terminal.json").write_bytes(b'{"state":"PASS"}')
    elif forge == "start":
        (case.attempt_dir / "start.json").write_bytes(b'{"state":"STARTED"}')
    else:
        recovery.recover_pilot_audit(recovery.UNIT_ID)
        start = case.attempt_dir / "start.json"
        start.chmod(0o600)
        start.write_bytes(b'{"state":"FORGED"}')
    calls_before = list(case.calls)
    with pytest.raises(ConfigurationError, match="already started"):
        recovery.recover_pilot_audit(recovery.UNIT_ID)
    assert case.calls == calls_before


def test_pending_interruption_blocks_a_second_attempt(integrated_recovery, monkeypatch):
    case = integrated_recovery
    original_loader = recovery._verified_recovery_inputs
    def interrupted_inputs():
        inputs = original_loader()
        original_resolver = inputs["reference_resolver"]
        def resolver(*args):
            original_resolver(*args)
            raise KeyboardInterrupt("synthetic interrupted audit")
        inputs["reference_resolver"] = resolver
        return inputs
    monkeypatch.setattr(recovery, "_verified_recovery_inputs", interrupted_inputs)
    with pytest.raises(KeyboardInterrupt):
        recovery.recover_pilot_audit(recovery.UNIT_ID)
    assert (case.attempt_dir / "start.json").is_file()
    assert not (case.attempt_dir / "terminal.json").exists()
    with pytest.raises(ConfigurationError, match="already started"):
        recovery.recover_pilot_audit(recovery.UNIT_ID)
    assert case.calls == ["reference"]


def test_original_stage_change_during_audit_produces_fail(integrated_recovery, monkeypatch):
    case = integrated_recovery
    original_loader = recovery._verified_recovery_inputs
    def changing_inputs():
        inputs = original_loader()
        original_resolver = inputs["reference_resolver"]
        def resolver(*args):
            resolved = original_resolver(*args)
            (case.stage / "trace.json").write_bytes(b"synthetic concurrent alteration")
            return resolved
        inputs["reference_resolver"] = resolver
        return inputs
    monkeypatch.setattr(recovery, "_verified_recovery_inputs", changing_inputs)
    with pytest.raises(ConfigurationError):
        recovery.recover_pilot_audit(recovery.UNIT_ID)
    terminal = json.loads((case.attempt_dir / "terminal.json").read_bytes())
    assert terminal["state"] == "FAIL"
    assert terminal["details"]["category"] == "ORIGINAL_STAGE_INTEGRITY"
    assert not case.audit_output.exists()


def test_reference_failure_and_stage_integrity_failure_are_both_recorded(
        integrated_recovery, monkeypatch):
    case = integrated_recovery
    original_loader = recovery._verified_recovery_inputs
    def failing_inputs():
        inputs = original_loader()
        original_resolver = inputs["reference_resolver"]
        def resolver(*args):
            original_resolver(*args)
            (case.stage / "trace.json").write_bytes(b"synthetic altered stage")
            raise UpstreamError("synthetic primary reference failure")
        inputs["reference_resolver"] = resolver
        return inputs
    monkeypatch.setattr(recovery, "_verified_recovery_inputs", failing_inputs)
    with pytest.raises(UpstreamError, match="primary reference failure"):
        recovery.recover_pilot_audit(recovery.UNIT_ID)
    terminal = json.loads((case.attempt_dir / "terminal.json").read_bytes())
    assert terminal["state"] == "FAIL"
    assert terminal["details"]["category"] == "ORIGINAL_STAGE_INTEGRITY"
    assert terminal["details"]["primary"]["exception_type"] == "UpstreamError"
    assert terminal["details"]["original_stage_integrity"] is not None


def test_snapshot_tamper_after_scientific_pass_produces_fail(integrated_recovery, monkeypatch):
    case = integrated_recovery
    original_audit = recovery.auditor.audit_unit
    def tamper_after_pass(snapshot, *args, **kwargs):
        finding = original_audit(snapshot, *args, **kwargs)
        trace = snapshot / "trace.json"
        trace.chmod(0o600)
        trace.write_bytes(b"synthetic post-replay tamper")
        return finding
    monkeypatch.setattr(recovery.auditor, "audit_unit", tamper_after_pass)
    with pytest.raises(recovery.RecoveryIntegrityError):
        recovery.recover_pilot_audit(recovery.UNIT_ID)
    terminal = json.loads((case.attempt_dir / "terminal.json").read_bytes())
    assert terminal["state"] == "FAIL"
    assert terminal["details"]["category"] == "SNAPSHOT_INTEGRITY_OR_CLEANUP"
    assert not case.audit_output.exists()
    assert {p.name: p.read_bytes() for p in case.stage.iterdir()} == case.original


@pytest.mark.parametrize("target", ["audit_output", "terminal_fail", "start"])
def test_persistence_failures_do_not_claim_pass(integrated_recovery, monkeypatch, target):
    case = integrated_recovery
    if target == "audit_output":
        monkeypatch.setattr(recovery, "_write_recovery_audit",
                            lambda *a: (_ for _ in ()).throw(OSError("synthetic output failure")))
    elif target == "terminal_fail":
        _substitute_reference(monkeypatch,
                              lambda oracle: lambda _x: (_ for _ in ()).throw(
                                  UpstreamError("synthetic reference failure")))
        original_terminal = recovery._terminal_attempt
        def failed_terminal(*args, **kwargs):
            if args[3] == "FAIL":
                raise OSError("synthetic terminal persistence failure")
            return original_terminal(*args, **kwargs)
        monkeypatch.setattr(recovery, "_terminal_attempt", failed_terminal)
    else:
        original_create = recovery._create_only_record
        def failed_start(path, value):
            if path.name == "start.json":
                raise OSError("synthetic start persistence failure")
            return original_create(path, value)
        monkeypatch.setattr(recovery, "_create_only_record", failed_start)
    with pytest.raises((OSError, UpstreamError)):
        recovery.recover_pilot_audit(recovery.UNIT_ID)
    if target == "start":
        assert not (case.attempt_dir / "start.json").exists()
        assert case.calls == []
    else:
        assert (case.attempt_dir / "start.json").is_file()
        if target == "audit_output":
            assert json.loads((case.attempt_dir / "terminal.json").read_bytes())["state"] == "FAIL"
        else:
            assert not (case.attempt_dir / "terminal.json").exists()
        with pytest.raises(ConfigurationError, match="already started"):
            recovery.recover_pilot_audit(recovery.UNIT_ID)
    assert not case.audit_output.exists()
    assert {p.name: p.read_bytes() for p in case.stage.iterdir()} == case.original


def test_terminal_pass_persistence_failure_remains_pending(integrated_recovery, monkeypatch):
    case = integrated_recovery
    original_terminal = recovery._terminal_attempt
    def failed_pass(*args, **kwargs):
        if args[3] == "PASS":
            raise OSError("synthetic terminal PASS persistence failure")
        return original_terminal(*args, **kwargs)
    monkeypatch.setattr(recovery, "_terminal_attempt", failed_pass)
    with pytest.raises(OSError, match="terminal PASS persistence"):
        recovery.recover_pilot_audit(recovery.UNIT_ID)
    assert (case.attempt_dir / "start.json").is_file()
    assert not (case.attempt_dir / "terminal.json").exists()
    assert json.loads(case.audit_output.read_bytes())["verdict"] == "PASS"
    with pytest.raises(ConfigurationError, match="already started"):
        recovery.recover_pilot_audit(recovery.UNIT_ID)
    assert {p.name: p.read_bytes() for p in case.stage.iterdir()} == case.original

"""Disposable first-six controller and successor-auditor tests; no real C access."""
from __future__ import annotations

from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from string_isonoise.exceptions import ConfigurationError
from string_isonoise.experiment.runner import fingerprint
from tools.stage5 import audit_revised_final_results as science_audit
from tools.stage5 import first_six_final_auditor as successor_audit
from tools.stage5 import first_six_final_authorization as auth
from tools.stage5 import first_six_final_batch as batch
from tools.stage5 import first_six_final_worker as successor_worker
from tools.stage5 import revised_final_execution_foundation as foundation
from tools.stage5 import revised_final_execution_worker as science_worker
from tools.stage5 import revised_final_preparation as preparation
from tools.stage5.revised_final_output_store import APPROVED_RELATIVE_OUTPUT

from test_stage5_revised_final_execution_worker import case as synthetic_science


@pytest.fixture(scope="module")
def package():
    return foundation.verify_prepared_package()


def test_exact_selection_and_frozen_manifest_hashes(package):
    rows = auth.selected_rows(package)
    assert tuple(row["unit_id"] for row in rows) == auth.UNIT_IDS
    assert rows[-1]["manifest_sha256"] == auth.SIXTH_MANIFEST_SHA256
    assert all(row["manifest_status"] == "PREPARED" and row["execution_eligible"]
               and row["unit_id"] != auth.historical.PILOT["unit_id"] for row in rows)
    assert len([u for u in package.plan["units"] if u["manifest_status"] == "INFEASIBLE_NOISE"]) == 13


@pytest.mark.parametrize("change", ["manifest", "subject", "status", "unit"])
def test_changed_frozen_selection_rejected(package, change):
    plan = deepcopy(package.plan)
    row = next(row for row in plan["units"] if row["unit_id"] == auth.UNIT_IDS[0])
    if change == "manifest":
        row["manifest_sha256"] = "0" * 64
    elif change == "subject":
        row["subject_key"] = next(subject for subject in
                                  package.plan["configuration"]["final_subjects"]
                                  if subject != row["subject_key"])
    elif change == "status":
        row["manifest_status"] = "INFEASIBLE_NOISE"
    else:
        row["unit_id"] = "9" * 64
    changed = foundation.VerifiedPackage(plan, package.index, package.subject_bindings,
                                         package.audit, package.root)
    with pytest.raises((ConfigurationError, KeyError)):
        auth.selected_rows(changed)


@pytest.mark.parametrize("change", ["missing", "altered"])
def test_missing_or_altered_frozen_manifest_rejected(package, monkeypatch, change):
    first = next(row for row in package.plan["units"]
                 if row["unit_id"] == auth.UNIT_IDS[0])
    target = foundation._manifest_path(package.root, first["manifest_path"])
    original = foundation._regular_bytes
    def changed(path):
        if Path(path) == target:
            if change == "missing":
                raise FileNotFoundError("synthetic missing manifest")
            return b"synthetically altered manifest\n"
        return original(path)
    monkeypatch.setattr(foundation, "_regular_bytes", changed)
    with pytest.raises((ConfigurationError, FileNotFoundError)):
        auth.selected_rows(package)


def test_historical_pilot_and_other_subject_cannot_enter_allowlist(package, monkeypatch):
    called = []
    monkeypatch.setattr(successor_audit, "resolve_c_subject",
                        lambda *a, **k: called.append("C"))
    for unit_id in (auth.historical.PILOT["unit_id"], "f" * 64):
        with pytest.raises(ConfigurationError):
            auth.require_approved_unit(package, unit_id)
        with pytest.raises(ConfigurationError):
            successor_audit.checked_reference(package, unit_id)
    assert called == []


def test_real_prospective_approval_is_missing_before_c_access(package, monkeypatch):
    assert not auth.APPROVAL.exists()
    bindings = auth.expected_bindings(package)
    assert bindings["unit_ids_in_order"] == list(auth.UNIT_IDS)
    assert bindings["units"][-1]["manifest_sha256"] == auth.SIXTH_MANIFEST_SHA256
    assert bindings["permissions"]["pilot_reexecution"] is False
    assert bindings["permissions"]["automatic_retry"] is False
    assert len(bindings["approved_c_subjects"]) == 1
    monkeypatch.setattr(successor_audit, "resolve_c_subject",
                        lambda *a, **k: pytest.fail("C subject resolved without approval"))
    with pytest.raises((ConfigurationError, FileNotFoundError)):
        successor_audit.checked_reference(package, auth.UNIT_IDS[0])


def test_separate_approval_schema_rejects_old_and_stale_records():
    bindings = {"unit_ids_in_order": list(auth.UNIT_IDS), "scope": auth.SCOPE}
    record = {"schema_version": 1,
              "status": "APPROVED_FIRST_SIX_RESERVED_FINAL_EXECUTION_ONLY",
              "approved_by": "researcher", "source": "direct user message in this chat",
              "statement": auth.approval_statement(bindings), "bindings": bindings}
    auth.validate_approval(record, bindings)
    for changed in ({**record, "status": "APPROVED_REVISED_STAGE5_RESERVED_FINAL_EXECUTION_ONLY"},
                    {**record, "bindings": {**bindings, "unit_ids_in_order": list(reversed(auth.UNIT_IDS))}},
                    {**record, "statement": "stale"}):
        with pytest.raises(ConfigurationError):
            auth.validate_approval(changed, bindings)


@pytest.fixture
def synthetic_batch(tmp_path, monkeypatch, synthetic_science):
    root = tmp_path / "repository"
    output = root / APPROVED_RELATIVE_OUTPUT
    (output / "raw").mkdir(parents=True)
    ledger = root / "results/stage5/g2f600/revised-reserved-final-first-six-attempt"
    monkeypatch.setattr(auth, "ROOT", root)
    monkeypatch.setattr(auth, "OUTPUT", output)
    monkeypatch.setattr(auth, "LEDGER", ledger)
    monkeypatch.setattr(foundation, "verify_prepared_package", lambda: object())
    monkeypatch.setattr(auth, "require_approval", lambda _package: (
        "SYNTHETIC_ONLY_NO_PRODUCTION_AUTHORIZATION", {"synthetic": True}))
    calls = []
    unit, training, context, candidates, oracle, manifest_raw = synthetic_science
    candidates = tuple(reversed(candidates))  # deliberately not canonical input order
    def runner(unit_id):
        calls.append(unit_id)
        synthetic = dict(unit, unit_id=unit_id,
                         validation_candidate_inputs_sha256=fingerprint([list(x) for x in candidates]),
                         heldout_validation_inputs_sha256=fingerprint([list(x) for x in candidates]))
        destination = output / "raw" / unit_id
        result = science_worker.run_synthetic(synthetic, training, context, candidates,
                                              oracle, manifest_raw, destination)
        checked = science_audit.audit_unit(
            destination, synthetic, training, context, manifest_raw,
            expected_provenance_sha256=fingerprint(synthetic),
            expected_approval_sha256="SYNTHETIC_ONLY_NO_PRODUCTION_AUTHORIZATION",
            reference_oracle=oracle, reference_identity={"synthetic": True},
            validation_candidates=candidates)
        science_worker.write_once(destination / "independent-audit.json",
                                  science_worker.canonical(checked["audit_evidence"]))
        assert set(result["recovery"]) == {"NC", "RND", "SISON", "FULL"}
        assert result["query"]["SISON"]["trusted_relabelling_queries"] == \
               result["query"]["RND"]["trusted_relabelling_queries"]
        return {"unit_id": unit_id, "outcome": result["outcome"],
                "receipt_sha256": sha256((destination / "receipt.json").read_bytes()).hexdigest(),
                "audit_verdict": checked["verdict"]}
    monkeypatch.setattr(successor_worker, "run_unit", runner)
    return root, output, ledger, calls


def test_six_synthetic_units_execute_and_audit_sequentially(synthetic_batch):
    _, output, ledger, calls = synthetic_batch
    result = batch.run_batch()
    assert result == {"state": "PASS", "completed": list(auth.UNIT_IDS), "unattempted": []}
    assert calls == list(auth.UNIT_IDS)
    assert json.loads((ledger / "terminal.json").read_bytes())["state"] == "PASS"
    assert all(json.loads((ledger / (uid + ".terminal.json")).read_bytes())["state"] == "PASS"
               and (output / "raw" / uid / "independent-audit.json").is_file()
               for uid in auth.UNIT_IDS)
    with pytest.raises(ConfigurationError):
        batch.run_batch()  # A successful batch still cannot retry.
    assert calls == list(auth.UNIT_IDS)


@pytest.mark.parametrize("existing", ["canonical", "stage"])
def test_existing_evidence_blocks_before_attempt(synthetic_batch, existing):
    _, output, ledger, calls = synthetic_batch
    uid = auth.UNIT_IDS[0]
    name = uid if existing == "canonical" else "." + uid + ".stage"
    (output / "raw" / name).mkdir()
    with pytest.raises(ConfigurationError):
        batch.run_batch()
    assert not ledger.exists() and not calls


def test_interrupted_unit_is_recorded_and_never_retried(synthetic_batch, monkeypatch):
    _, output, ledger, calls = synthetic_batch
    def interrupted(uid):
        calls.append(uid)
        (output / "raw" / ("." + uid + ".stage")).mkdir()
        raise RuntimeError("synthetic interruption")
    monkeypatch.setattr(successor_worker, "run_unit", interrupted)
    with pytest.raises(RuntimeError, match="synthetic interruption"):
        batch.run_batch()
    assert calls == [auth.UNIT_IDS[0]]
    assert json.loads((ledger / (auth.UNIT_IDS[0] + ".terminal.json")).read_bytes())["state"] == "FAIL"
    assert not (ledger / (auth.UNIT_IDS[1] + ".start.json")).exists()
    with pytest.raises(ConfigurationError):
        batch.run_batch()
    assert calls == [auth.UNIT_IDS[0]]


def test_pending_terminal_write_failure_blocks_retry(synthetic_batch, monkeypatch):
    _, _, ledger, calls = synthetic_batch
    original = batch._create_record
    def fail_terminal(directory, name, record):
        if name == auth.UNIT_IDS[0] + ".terminal.json":
            raise OSError("synthetic durable terminal failure")
        return original(directory, name, record)
    monkeypatch.setattr(batch, "_create_record", fail_terminal)
    with pytest.raises(OSError, match="terminal failure"):
        batch.run_batch()
    assert calls == [auth.UNIT_IDS[0]]
    assert (ledger / (auth.UNIT_IDS[0] + ".start.json")).is_file()
    assert not (ledger / (auth.UNIT_IDS[0] + ".terminal.json")).exists()
    with pytest.raises(ConfigurationError):
        batch.run_batch()


def test_prior_canonical_artifact_tampering_blocks_next_unit(synthetic_batch, monkeypatch):
    _, output, ledger, calls = synthetic_batch
    original = successor_worker.run_unit
    def alter_after_first(uid):
        result = original(uid)
        if uid == auth.UNIT_IDS[0]:
            (output / "raw" / uid / "NC.jsonl").write_bytes(b"forged\n")
        return result
    monkeypatch.setattr(successor_worker, "run_unit", alter_after_first)
    with pytest.raises(ConfigurationError):
        batch.run_batch()
    assert calls == [auth.UNIT_IDS[0]]
    assert json.loads((ledger / (auth.UNIT_IDS[0] + ".terminal.json")).read_bytes())["state"] == "FAIL"
    assert not (ledger / (auth.UNIT_IDS[1] + ".start.json")).exists()


def test_failed_audit_stops_before_publication(synthetic_batch, monkeypatch):
    _, output, ledger, calls = synthetic_batch
    def failed_audit(uid):
        calls.append(uid)
        (output / "raw" / ("." + uid + ".stage")).mkdir()
        raise ConfigurationError("independent audit rejected synthetic evidence")
    monkeypatch.setattr(successor_worker, "run_unit", failed_audit)
    with pytest.raises(ConfigurationError, match="audit rejected"):
        batch.run_batch()
    assert not (output / "raw" / auth.UNIT_IDS[0]).exists()
    assert not (ledger / (auth.UNIT_IDS[1] + ".start.json")).exists()
    assert calls == [auth.UNIT_IDS[0]]


def test_audited_unsuccessful_unit_stops_and_accounts_for_unattempted(
        synthetic_batch, monkeypatch):
    _, output, ledger, calls = synthetic_batch
    def unsuccessful(uid):
        calls.append(uid)
        destination = output / "raw" / uid
        destination.mkdir()
        (destination / "settings.json").write_bytes(b"{}\n")
        (destination / "worker.log").write_bytes(b"synthetic clean gate rejection\n")
        (destination / "result.json").write_bytes(json.dumps({
            "unit_id": uid, "outcome": "clean_validation_rejected",
            "execution_approval_sha256": "SYNTHETIC_ONLY_NO_PRODUCTION_AUTHORIZATION"}).encode())
        artifacts = {p.name: sha256(p.read_bytes()).hexdigest()
                     for p in destination.iterdir()}
        (destination / "receipt.json").write_bytes(json.dumps({
            "unit_id": uid, "terminal_status": "clean_validation_rejected",
            "execution_approval_sha256": "SYNTHETIC_ONLY_NO_PRODUCTION_AUTHORIZATION",
            "artifacts": artifacts}).encode())
        return {"unit_id": uid, "outcome": "clean_validation_rejected",
                "receipt_sha256": sha256((destination / "receipt.json").read_bytes()).hexdigest(),
                "audit_verdict": "PASS"}
    monkeypatch.setattr(successor_worker, "run_unit", unsuccessful)
    result = batch.run_batch()
    assert result["state"] == "STOPPED" and result["stopped_at"] == auth.UNIT_IDS[0]
    assert result["completed"] == [] and result["unattempted"] == list(auth.UNIT_IDS[1:])
    assert json.loads((ledger / (auth.UNIT_IDS[0] + ".terminal.json")).read_bytes())["state"] == \
           "UNSUCCESSFUL"
    assert calls == [auth.UNIT_IDS[0]]


def test_no_execution_from_production_cli_without_approval(monkeypatch):
    monkeypatch.setattr(successor_worker, "resolve_c_subject",
                        lambda *a, **k: pytest.fail("real C resolution reached"))
    with pytest.raises(SystemExit):
        successor_worker.main(["run-unit", auth.UNIT_IDS[0]])


def test_successor_child_reuses_frozen_four_condition_science(
        tmp_path, synthetic_science, monkeypatch):
    unit, training, context, _, oracle, manifest_raw = synthetic_science
    candidates = (("good4",), ("bad4",), ("good3",), ("bad3",))
    unit = dict(unit, unit_id=auth.UNIT_IDS[0],
                unit_output="raw/" + auth.UNIT_IDS[0],
                manifest_path="noise-manifests/synthetic.json",
                validation_candidate_inputs_sha256=fingerprint([list(x) for x in candidates]),
                heldout_validation_inputs_sha256=fingerprint([list(x) for x in candidates]))
    stage = tmp_path / "synthetic-stage"
    stage.mkdir()
    science_worker.write_once(stage / "settings.json", science_worker.canonical(unit))
    plan = {"units": [unit]}
    index = {"plan_sha256": foundation.PINNED_SHA256["plan"],
             "manifest_sha256": {unit["manifest_path"]: unit["manifest_sha256"]}}
    parsed = iter((plan, index))
    record = SimpleNamespace(T=training, context=context,
                             metadata={"benchmark_identity": {"synthetic": True}})
    monkeypatch.setattr(successor_worker, "worker_supervisor", lambda: None)
    monkeypatch.setattr(foundation, "_pinned_bytes", lambda *a: b"{}")
    monkeypatch.setattr(foundation, "_strict_json", lambda *a: next(parsed))
    monkeypatch.setattr(foundation.gate, "require_final_protocol_approval",
                        lambda: ({"subject_bindings": {unit["subject_key"]: {
                            "benchmark_type": "synthetic", "benchmark": str(tmp_path),
                            "subject": "synthetic", "c_build_root": str(tmp_path)}}}, 3960))
    monkeypatch.setattr(auth, "require_approved_unit", lambda _package, _id:
                        ("SYNTHETIC_ONLY_NO_PRODUCTION_AUTHORIZATION", unit))
    monkeypatch.setattr(batch, "require_started_unit", lambda *_: None)
    monkeypatch.setattr(foundation, "unit_contract", lambda _package, _id: {
        "status": "RUNNABLE_CONTRACT_ONLY", "provenance": unit,
        "unit_provenance_sha256": fingerprint(unit),
        "manifest_path": str(stage / "synthetic-manifest.json")})
    (stage / "synthetic-manifest.json").write_bytes(manifest_raw)
    monkeypatch.setattr(successor_worker, "require_handoff", lambda *_: stage)
    monkeypatch.setattr(science_worker, "_load_clean_and_context",
                        lambda *_: (record, context))
    monkeypatch.setattr(successor_worker, "resolve_c_subject",
                        lambda *a, **k: SimpleNamespace(identity=lambda: {"synthetic": True}))
    monkeypatch.setattr(science_worker, "verify_final_c_provenance", lambda *_: None)
    monkeypatch.setattr(preparation, "validation_inputs_without_outputs",
                        lambda *_: candidates)
    monkeypatch.setattr(successor_worker, "CProgramTrustedOracle", lambda *a, **k: oracle)
    assert successor_worker._child(unit["unit_id"], 10, 11) == 0
    result = json.loads((stage / "result.json").read_bytes())
    assert result["outcome"] == "completed"
    assert set(result["recovery"]) == {"NC", "RND", "SISON", "FULL"}
    assert result["query"]["SISON"]["trusted_relabelling_queries"] == \
           result["query"]["RND"]["trusted_relabelling_queries"]


def test_successor_audit_replays_unsorted_synthetic_child(
        tmp_path, synthetic_science, monkeypatch):
    unit, training, context, _, oracle, manifest_raw = synthetic_science
    candidates = (("good4",), ("bad4",), ("good3",), ("bad3",))
    unit = dict(unit, unit_id=auth.UNIT_IDS[0],
                validation_candidate_inputs_sha256=fingerprint([list(x) for x in candidates]),
                heldout_validation_inputs_sha256=fingerprint([list(x) for x in candidates]))
    stage = tmp_path / "synthetic-audit"
    science_worker.run_synthetic(unit, training, context, candidates, oracle,
                                 manifest_raw, stage)
    live = {"synthetic_reference": True}
    result = json.loads((stage / "result.json").read_bytes())
    result["execution_environment"] = live
    (stage / "result.json").write_bytes(science_worker.canonical(result))
    receipt = json.loads((stage / "receipt.json").read_bytes())
    receipt["environment"] = live
    receipt["artifacts"]["result.json"] = sha256(
        (stage / "result.json").read_bytes()).hexdigest()
    (stage / "receipt.json").write_bytes(science_worker.canonical(receipt))
    contract = {"provenance": unit,
                "unit_provenance_sha256": fingerprint(unit),
                "manifest_path": "SYNTHETIC_IN_MEMORY"}
    monkeypatch.setattr(foundation, "unit_contract", lambda _package, _id: contract)
    monkeypatch.setattr(successor_audit, "checked_reference", lambda _package, _id: (
        "SYNTHETIC_ONLY_NO_PRODUCTION_AUTHORIZATION", unit,
        SimpleNamespace(T=training, context=context), oracle, live, candidates))
    finding = successor_audit.audit_stage(stage, object(), unit["unit_id"],
                                          manifest_raw, expected_environment=live)
    assert finding["verdict"] == "PASS" and finding["condition_count"] == 4
    assert len(finding["audit_evidence"]["verified_labels"]) == len(candidates)
    # Saved serialization is sorted; the approved candidate sequence is not.
    saved = [json.loads(line)["input"] for line in
             (stage / "validation.jsonl").read_bytes().splitlines()]
    assert saved != [list(x) for x in candidates]
    rows = [json.loads(line) for line in (stage / "validation.jsonl").read_bytes().splitlines()]
    rows[0]["label"] = "Pass" if rows[0]["label"] == "Fail" else "Fail"
    (stage / "validation.jsonl").write_bytes(b"".join((json.dumps(row, sort_keys=True) + "\n").encode()
                                                for row in rows))
    receipt = json.loads((stage / "receipt.json").read_bytes())
    receipt["artifacts"]["validation.jsonl"] = sha256(
        (stage / "validation.jsonl").read_bytes()).hexdigest()
    (stage / "receipt.json").write_bytes(science_worker.canonical(receipt))
    with pytest.raises(ConfigurationError):
        successor_audit.audit_stage(stage, object(), unit["unit_id"],
                                    manifest_raw, expected_environment=live)
    with pytest.raises(ConfigurationError):
        successor_audit.audit_stage(stage, object(), unit["unit_id"],
                                    manifest_raw, expected_environment={"forged": True})


def test_successor_parent_child_audit_and_create_only_publication(
        tmp_path, synthetic_science, monkeypatch):
    unit, training, context, _, oracle, manifest_raw = synthetic_science
    uid = auth.UNIT_IDS[0]
    candidates = (("good4",), ("bad4",), ("good3",), ("bad3",))
    unit = dict(unit, unit_id=uid, unit_output="raw/" + uid,
                manifest_path="noise-manifests/synthetic.json",
                validation_candidate_inputs_sha256=fingerprint([list(x) for x in candidates]),
                heldout_validation_inputs_sha256=fingerprint([list(x) for x in candidates]))
    root = tmp_path / "synthetic-repository"
    output = root / APPROVED_RELATIVE_OUTPUT
    (output / "raw").mkdir(parents=True)
    manifest = tmp_path / "synthetic-manifest.json"
    manifest.write_bytes(manifest_raw)
    binding = {"benchmark_type": "synthetic", "benchmark": str(tmp_path),
               "subject": "synthetic", "c_build_root": str(tmp_path)}
    package = foundation.VerifiedPackage({"units": [unit]}, {},
                                         {unit["subject_key"]: binding}, {}, tmp_path)
    contract = {"status": "RUNNABLE_CONTRACT_ONLY", "provenance": unit,
                "unit_provenance_sha256": fingerprint(unit),
                "manifest_path": str(manifest)}
    record = SimpleNamespace(T=training, context=context,
                             metadata={"benchmark_identity": {"synthetic_reference": True}})
    live = {"synthetic_reference": True}
    monkeypatch.setattr(auth, "ROOT", root)
    monkeypatch.setattr(auth, "OUTPUT", output)
    monkeypatch.setattr(foundation, "verify_prepared_package", lambda: package)
    monkeypatch.setattr(foundation, "unit_contract", lambda _package, _id: contract)
    monkeypatch.setattr(auth, "require_approved_unit", lambda _package, _id:
                        ("SYNTHETIC_ONLY_NO_PRODUCTION_AUTHORIZATION", unit))
    monkeypatch.setattr(batch, "require_started_unit", lambda *_: None)
    monkeypatch.setattr(science_worker, "_load_clean_and_context",
                        lambda *_: (record, context))
    monkeypatch.setattr(successor_worker, "resolve_c_subject",
                        lambda *a, **k: SimpleNamespace(identity=lambda: live))
    monkeypatch.setattr(science_worker, "verify_final_c_provenance", lambda *_: None)
    monkeypatch.setattr(successor_worker, "worker_supervisor", lambda: None)
    monkeypatch.setattr(preparation, "validation_inputs_without_outputs",
                        lambda *_: candidates)
    monkeypatch.setattr(successor_worker, "CProgramTrustedOracle", lambda *a, **k: oracle)
    monkeypatch.setattr(foundation, "_pinned_bytes", lambda *a: b"{}")
    parsed = iter(({"units": [unit]}, {"plan_sha256": foundation.PINNED_SHA256["plan"]}))
    monkeypatch.setattr(foundation, "_strict_json", lambda *a: next(parsed))
    monkeypatch.setattr(foundation.gate, "require_final_protocol_approval",
                        lambda: ({"subject_bindings": {unit["subject_key"]: binding}}, 3960))
    monkeypatch.setattr(successor_audit, "checked_reference", lambda _package, _id: (
        "SYNTHETIC_ONLY_NO_PRODUCTION_AUTHORIZATION", unit, record,
        oracle, live, candidates))
    def supervised(command, log_path, timeout, *, env, cwd, pass_fds):
        assert timeout == 900 and command[3] == "_child" and command[4] == uid
        science_worker.write_once(log_path, b"synthetic bounded child\n")
        assert successor_worker._child(command[4], int(command[5]), int(command[6])) == 0
        return 0, False, 0.01
    monkeypatch.setattr(science_worker, "supervise_command", supervised)

    result = successor_worker.run_unit(uid)
    canonical = output / "raw" / uid
    assert result["outcome"] == "completed" and result["audit_verdict"] == "PASS"
    assert canonical.is_dir() and (canonical / "independent-audit.json").is_file()
    assert not (output / "raw" / ("." + uid + ".stage")).exists()
    assert json.loads((canonical / "receipt.json").read_bytes())["artifacts"]["result.json"] == \
           sha256((canonical / "result.json").read_bytes()).hexdigest()
    with pytest.raises(ConfigurationError, match="Existing unit"):
        successor_worker.run_unit(uid)

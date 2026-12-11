"""Synthetic, nonexecuting checks for the remaining-final campaign path."""
from __future__ import annotations

from hashlib import sha256
import json
import os
from pathlib import Path
from types import SimpleNamespace
from copy import deepcopy

import pytest

from string_isonoise.exceptions import ConfigurationError
from string_isonoise.experiment.runner import fingerprint
from tools.stage5 import audit_revised_final_results as audit
from tools.stage5 import first_six_final_authorization as six
from tools.stage5 import first_six_final_batch as six_batch
from tools.stage5 import remaining_final_campaign as campaign
from tools.stage5 import remaining_final_unit as worker
from tools.stage5 import revised_final_execution_foundation as foundation
from tools.stage5 import revised_final_execution_worker as science
from tools.stage5.revised_final_output_store import APPROVED_RELATIVE_OUTPUT
from string_isonoise.grammar2fix.evidence_loader import load_evidence

from test_stage5_revised_final_execution_worker import case as synthetic_science


@pytest.fixture(scope="module")
def frozen():
    package = foundation.verify_prepared_package()
    snapshot = campaign.progress(package)
    return package, snapshot


def test_initial_seven_and_exact_remaining_population(frozen):
    package, snapshot = frozen
    assert campaign.verify_initial_seven()["completed_units"] == 7
    assert snapshot["completed"] == 7
    assert snapshot["unattempted_prepared"] == 3940
    assert snapshot["infeasible"] == 13
    assert not snapshot["blocked"]
    assert len(package.plan["units"]) == 3960


def test_cross_subject_selection_is_frozen_and_outcome_independent(frozen):
    package, snapshot = frozen
    rows = campaign.select_rows(package, snapshot, "cross_subject_v1", 12)
    assert len(rows) == len({r["unit_id"] for r in rows}) == 12
    assert {r["requested_rate"] for r in rows} == {0.05, 0.10, 0.20}
    assert len({r["subject_key"] for r in rows}) == 4
    assert {r["subject_key"].split(":", 1)[0] for r in rows} == {"codeflaws", "introclass"}
    assert {r["unit_id"] for r in rows}.isdisjoint({campaign.recovery.UNIT_ID, *six.UNIT_IDS})
    assert all(r["manifest_status"] == "PREPARED" and r["execution_eligible"]
               and campaign.file_hash(package.root / r["manifest_path"]) ==
               r["manifest_sha256"] for r in rows)
    assert rows == campaign.select_rows(package, snapshot, "cross_subject_v1", 12)
    bindings = campaign.expected_bindings(package, "cross_subject_v1", 12, snapshot)
    assert bindings["unit_ids_in_order"] == [r["unit_id"] for r in rows]
    assert len(bindings["approved_c_subjects"]) == 4
    assert bindings["permissions"]["automatic_retry"] is False
    assert bindings["whole_unit_timeout_seconds"] == 900
    assert bindings["oracle_timeout_seconds"] == 2
    assert bindings["c_kill_grace_seconds"] == 2


def test_next_plan_selection_skips_attempted_and_infeasible(frozen):
    package, snapshot = frozen
    first = campaign.select_rows(package, snapshot, "next_plan_v1", 3)
    later = dict(snapshot, attempted_ids=[first[0]["unit_id"]])
    next_rows = campaign.select_rows(package, later, "next_plan_v1", 3)
    assert first[0]["unit_id"] not in {r["unit_id"] for r in next_rows}
    assert all(r["manifest_status"] == "PREPARED" for r in next_rows)
    with pytest.raises(ConfigurationError):
        campaign.select_rows(package, dict(snapshot, blocked=True), "next_plan_v1", 3)


def test_changed_or_missing_manifest_and_wrong_unit_rejected(frozen, monkeypatch):
    package, snapshot = frozen
    row = campaign.select_rows(package, snapshot, "next_plan_v1", 1)[0]
    with pytest.raises(ConfigurationError):
        campaign._planned_row(package, campaign.recovery.UNIT_ID)
    with pytest.raises(ConfigurationError):
        campaign._planned_row(package, "f" * 64)
    infeasible = next(r for r in package.plan["units"]
                      if r["manifest_status"] == "INFEASIBLE_NOISE")
    with pytest.raises(ConfigurationError):
        campaign._planned_row(package, infeasible["unit_id"])
    with pytest.raises(ConfigurationError):
        campaign._static_bindings(package, "next_plan_v1", (row, row), "0" * 64)
    original = campaign.file_hash
    monkeypatch.setattr(campaign, "file_hash", lambda p: "0" * 64
                        if Path(p) == package.root / row["manifest_path"] else original(p))
    with pytest.raises(ConfigurationError, match="manifest"):
        campaign._planned_row(package, row["unit_id"])


def test_missing_batch_approval_blocks_c_resolution(frozen, monkeypatch):
    package, snapshot = frozen
    row = campaign.select_rows(package, snapshot, "next_plan_v1", 1)[0]
    bid = campaign._batch_id("next_plan_v1", (row,))
    monkeypatch.setattr(worker, "resolve_c_subject", lambda *a, **k:
                        pytest.fail("C subject accessed before approval"))
    with pytest.raises((FileNotFoundError, ConfigurationError)):
        worker.checked_reference(package, bid, row["unit_id"], "0" * 64)


@pytest.fixture(scope="module")
def cross_bindings(frozen):
    package, snapshot = frozen
    return campaign.expected_bindings(package, "cross_subject_v1", 12, snapshot)


@pytest.mark.parametrize("index", range(12))
def test_each_frozen_subject_and_rate_has_independent_c_binding(
        frozen, cross_bindings, monkeypatch, index):
    package, _ = frozen
    selected = cross_bindings["units"][index]
    uid = selected["unit_id"]
    binding = package.subject_bindings[selected["subject_key"]]
    saved = load_evidence(Path(binding["evidence"]))
    live = deepcopy(saved.metadata["benchmark_identity"])
    live["execution"].update(platform=science.LIVE_PLATFORM, **science.LIVE_WATCHDOG)
    spec = SimpleNamespace(identity=lambda: live)
    resolved = []
    def synthetic_resolve(family, benchmark, subject, *, build_root, kill_grace_seconds):
        resolved.append((family, str(benchmark), subject, build_root, kill_grace_seconds))
        assert family == binding["benchmark_type"]
        assert str(benchmark) == binding["benchmark"]
        assert subject == binding["subject"] and build_root == binding["c_build_root"]
        assert kill_grace_seconds == 2
        return spec
    monkeypatch.setattr(campaign, "require_approval", lambda *_a, **_k:
                        ("SYNTHETIC_APPROVAL", cross_bindings))
    monkeypatch.setattr(campaign, "require_started_unit", lambda *_a: selected)
    monkeypatch.setattr(worker, "resolve_c_subject", synthetic_resolve)
    monkeypatch.setattr(worker, "CProgramTrustedOracle", lambda got_spec, timeout_seconds:
                        SimpleNamespace(spec=got_spec, timeout_seconds=timeout_seconds))
    monkeypatch.setattr(audit, "_source_validation_candidates", lambda oracle:
                        (("z",), ("a",)) if oracle.timeout_seconds == 2 else ())
    got_row, got_record, oracle, got_live, candidates = worker.checked_reference(
        package, cross_bindings["batch_id"], uid, "SYNTHETIC_APPROVAL")
    assert got_row["subject_key"] == selected["subject_key"]
    assert got_record.metadata["benchmark_identity"] == saved.metadata["benchmark_identity"]
    assert got_live == live and candidates == (("z",), ("a",))
    assert oracle.timeout_seconds == 2 and len(resolved) == 1


def test_wrong_c_subject_binding_rejected_before_resolution(frozen, cross_bindings,
                                                              monkeypatch):
    package, _ = frozen
    selected = cross_bindings["units"][0]
    bindings = deepcopy(package.subject_bindings)
    bindings[selected["subject_key"]] = dict(bindings[selected["subject_key"]],
                                               subject="synthetic wrong subject")
    changed = foundation.VerifiedPackage(package.plan, package.index, bindings,
                                         package.audit, package.root)
    monkeypatch.setattr(campaign, "require_approval", lambda *_a, **_k:
                        ("SYNTHETIC_APPROVAL", cross_bindings))
    monkeypatch.setattr(campaign, "require_started_unit", lambda *_a: selected)
    monkeypatch.setattr(worker, "resolve_c_subject", lambda *a, **k:
                        pytest.fail("Wrong C subject reached resolution"))
    with pytest.raises(ConfigurationError, match="binding differs"):
        worker.checked_reference(changed, cross_bindings["batch_id"],
                                 selected["unit_id"], "SYNTHETIC_APPROVAL")


@pytest.mark.parametrize("wrong_order", [False, True])
def test_generic_adapter_replays_unsorted_synthetic_science(
        tmp_path, monkeypatch, synthetic_science, wrong_order):
    unit, training, context, candidates, oracle, manifest_raw = synthetic_science
    candidates = tuple(reversed(candidates))
    unit = dict(unit,
                validation_candidate_inputs_sha256=fingerprint([list(x) for x in candidates]),
                heldout_validation_inputs_sha256=fingerprint([list(x) for x in candidates]))
    stage = tmp_path / "synthetic-stage"
    result = science.run_synthetic(unit, training, context, candidates,
                                   oracle, manifest_raw, stage)
    assert result["outcome"] == "completed"
    live = {"synthetic": True}
    saved_result = json.loads((stage / "result.json").read_bytes())
    saved_result["execution_environment"] = live
    (stage / "result.json").write_bytes(science.canonical(saved_result))
    receipt = json.loads((stage / "receipt.json").read_bytes())
    receipt["environment"] = live
    receipt["artifacts"]["result.json"] = sha256((stage / "result.json").read_bytes()).hexdigest()
    (stage / "receipt.json").write_bytes(science.canonical(receipt))
    synthetic_record = SimpleNamespace(T=training, context=context)
    supplied = tuple(sorted(candidates)) if wrong_order else candidates
    monkeypatch.setattr(worker, "checked_reference", lambda *_a:
                        (unit, synthetic_record, oracle, live, supplied))
    monkeypatch.setattr(foundation, "unit_contract", lambda *_a:
                        {"manifest_path": "SYNTHETIC_IN_MEMORY",
                         "unit_provenance_sha256": fingerprint(unit)})
    if wrong_order:
        with pytest.raises(ConfigurationError, match="candidate sequence"):
            worker.audit_stage(stage, object(), "synthetic-batch", unit["unit_id"],
                               "SYNTHETIC_ONLY_NO_PRODUCTION_AUTHORIZATION", manifest_raw, live)
    else:
        checked = worker.audit_stage(stage, object(), "synthetic-batch", unit["unit_id"],
                                     "SYNTHETIC_ONLY_NO_PRODUCTION_AUTHORIZATION", manifest_raw, live)
        assert checked["verdict"] == "PASS" and checked["condition_count"] == 4
        assert result["query"]["SISON"]["trusted_relabelling_queries"] == \
               result["query"]["RND"]["trusted_relabelling_queries"]


@pytest.fixture
def disposable_batch(tmp_path, monkeypatch, frozen, synthetic_science):
    package, snapshot = frozen
    rows = campaign.select_rows(package, snapshot, "cross_subject_v1", 12)
    ids = [rows[0]["unit_id"], rows[6]["unit_id"]]  # Codeflaws then IntroClass.
    bid = "a" * 64
    root = tmp_path / "repo"
    output = root / APPROVED_RELATIVE_OUTPUT
    (output / "raw").mkdir(parents=True)
    for prior_uid in (campaign.recovery.UNIT_ID, *six.UNIT_IDS):
        (output / "raw" / prior_uid).mkdir()
    (output / "raw" / ("." + campaign.recovery.UNIT_ID + ".stage")).mkdir()
    ledger = root / "results/stage5/g2f600/revised-reserved-final-campaign-attempts"
    monkeypatch.setattr(campaign, "ROOT", root)
    monkeypatch.setattr(campaign, "OUTPUT", output)
    monkeypatch.setattr(campaign, "ATTEMPTS", ledger)
    monkeypatch.setattr(six, "OUTPUT", output)
    monkeypatch.setattr(foundation, "verify_prepared_package", lambda: package)
    monkeypatch.setattr(campaign, "verify_initial_seven", lambda: {"completed_units": 7})
    approval_sha = "SYNTHETIC_ONLY_NO_PRODUCTION_AUTHORIZATION"
    bindings = {"batch_id": bid, "unit_ids_in_order": ids,
                "prior_progress_sha256": snapshot["progress_sha256"]}
    monkeypatch.setattr(campaign, "require_approval", lambda *_a, **_k:
                        (approval_sha, bindings))
    calls = []
    unit, training, context, candidates, oracle, manifest_raw = synthetic_science
    candidates = tuple(reversed(candidates))

    def synthetic_run(_package, got_bid, uid, got_approval):
        assert got_bid == bid and got_approval == approval_sha
        assert campaign.require_started_unit(package, bid, uid, approval_sha)
        calls.append(uid)
        synthetic = dict(unit, unit_id=uid,
                         validation_candidate_inputs_sha256=fingerprint([list(x) for x in candidates]),
                         heldout_validation_inputs_sha256=fingerprint([list(x) for x in candidates]))
        target = output / "raw" / uid
        result = science.run_synthetic(synthetic, training, context, candidates,
                                       oracle, manifest_raw, target)
        checked = audit.audit_unit(
            target, synthetic, training, context, manifest_raw,
            validation_candidates=candidates, reference_oracle=oracle,
            reference_identity={"synthetic": True},
            expected_provenance_sha256=fingerprint(synthetic),
            expected_approval_sha256=approval_sha)
        science.write_once(target / "independent-audit.json",
                           science.canonical(checked["audit_evidence"]))
        assert set(result["recovery"]) == {"NC", "RND", "SISON", "FULL"}
        assert result["query"]["SISON"]["trusted_relabelling_queries"] == \
               result["query"]["RND"]["trusted_relabelling_queries"]
        return {"unit_id": uid, "outcome": result["outcome"],
                "receipt_sha256": sha256((target / "receipt.json").read_bytes()).hexdigest(),
                "audit_verdict": checked["verdict"]}

    monkeypatch.setattr(worker, "run_unit", synthetic_run)
    return package, bid, ids, output, ledger, calls


def test_cross_family_synthetic_science_and_sequential_ledger(disposable_batch):
    package, bid, ids, output, ledger, calls = disposable_batch
    assert campaign.run_batch(bid) == {"state": "PASS", "completed": ids, "unattempted": []}
    assert calls == ids
    assert json.loads((ledger / bid / "terminal.json").read_bytes())["state"] == "PASS"
    assert all((output / "raw" / uid / "independent-audit.json").is_file() for uid in ids)
    status = campaign.progress(package)
    assert status["completed"] == 9 and status["unattempted_prepared"] == 3938
    assert status["infeasible"] == 13 and status["batches"][0]["state"] == "PASS"
    later = campaign.select_rows(package, status, "next_plan_v1", 5)
    assert {r["unit_id"] for r in later}.isdisjoint(ids)
    with pytest.raises(ConfigurationError):
        campaign.run_batch(bid)
    assert calls == ids
    (output / "raw" / ids[0] / "NC.jsonl").write_bytes(b"forged\n")
    with pytest.raises(ConfigurationError):
        campaign.progress(package)  # A prior PASS cannot hide changed evidence.


def test_existing_output_or_stage_blocks_before_attempt(disposable_batch):
    _, bid, ids, output, ledger, calls = disposable_batch
    (output / "raw" / ("." + ids[0] + ".stage")).mkdir()
    with pytest.raises(ConfigurationError):
        campaign.run_batch(bid)
    assert not ledger.exists() and not calls


def test_interruption_stops_and_blocks_retry(disposable_batch, monkeypatch):
    package, bid, ids, output, ledger, calls = disposable_batch
    def interrupted(_package, _bid, uid, _sha):
        calls.append(uid)
        (output / "raw" / ("." + uid + ".stage")).mkdir()
        raise RuntimeError("synthetic child interruption")
    monkeypatch.setattr(worker, "run_unit", interrupted)
    with pytest.raises(RuntimeError, match="interruption"):
        campaign.run_batch(bid)
    assert calls == ids[:1]
    assert json.loads((ledger / bid / (ids[0] + ".terminal.json")).read_bytes())["state"] == "FAIL"
    assert not (ledger / bid / (ids[1] + ".start.json")).exists()
    with pytest.raises(ConfigurationError):
        campaign.run_batch(bid)


def test_synthetic_timeout_stops_batch(disposable_batch, monkeypatch):
    _, bid, ids, output, ledger, calls = disposable_batch
    def timed_out(_package, _bid, uid, _sha):
        calls.append(uid)
        (output / "raw" / ("." + uid + ".stage")).mkdir()
        raise TimeoutError("synthetic 900-second whole-unit timeout")
    monkeypatch.setattr(worker, "run_unit", timed_out)
    with pytest.raises(TimeoutError, match="900-second"):
        campaign.run_batch(bid)
    assert calls == ids[:1]
    assert json.loads((ledger / bid / (ids[0] + ".terminal.json")).read_bytes())["state"] == "FAIL"
    assert not (ledger / bid / (ids[1] + ".start.json")).exists()


def test_audit_rejection_prevents_publication_and_next_unit(disposable_batch, monkeypatch):
    _, bid, ids, output, ledger, calls = disposable_batch
    def rejected(_package, _bid, uid, _sha):
        calls.append(uid)
        (output / "raw" / ("." + uid + ".stage")).mkdir()
        raise ConfigurationError("synthetic independent audit FAIL")
    monkeypatch.setattr(worker, "run_unit", rejected)
    with pytest.raises(ConfigurationError, match="audit FAIL"):
        campaign.run_batch(bid)
    assert calls == ids[:1] and not (output / "raw" / ids[0]).exists()
    assert not (ledger / bid / (ids[1] + ".start.json")).exists()


def test_terminal_write_failure_remains_pending(disposable_batch, monkeypatch):
    _, bid, ids, _, ledger, calls = disposable_batch
    original = campaign._create_record
    def fail_terminal(directory, name, record):
        if name == ids[0] + ".terminal.json":
            raise OSError("synthetic persistence failure")
        return original(directory, name, record)
    monkeypatch.setattr(campaign, "_create_record", fail_terminal)
    with pytest.raises(OSError, match="persistence failure"):
        campaign.run_batch(bid)
    assert calls == ids[:1]
    assert (ledger / bid / (ids[0] + ".start.json")).is_file()
    assert not (ledger / bid / (ids[0] + ".terminal.json")).exists()
    assert campaign.progress()["blocked"] is True
    with pytest.raises(ConfigurationError):
        campaign.run_batch(bid)


def test_crash_between_directory_and_start_is_pending(disposable_batch):
    _, bid, _, _, ledger, calls = disposable_batch
    (ledger / bid).mkdir(parents=True)
    snapshot = campaign.progress()
    assert snapshot["blocked"] is True and snapshot["batches"][0]["state"] == "PENDING_UNSTARTED"
    assert calls == []
    with pytest.raises(ConfigurationError):
        campaign.run_batch(bid)


def test_concurrent_batch_lock_blocks_before_any_unit(disposable_batch):
    _, bid, _, _, ledger, calls = disposable_batch
    ledger.mkdir(parents=True)
    fd = os.open(ledger, os.O_RDONLY | os.O_DIRECTORY)
    try:
        campaign.fcntl.flock(fd, campaign.fcntl.LOCK_EX | campaign.fcntl.LOCK_NB)
        with pytest.raises(ConfigurationError, match="Another prospective final batch"):
            campaign.run_batch(bid)
    finally:
        os.close(fd)
    assert not (ledger / bid).exists() and not calls

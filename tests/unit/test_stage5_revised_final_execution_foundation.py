"""Synthetic-only tests; never dispatch a reserved-final subject."""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from random import Random

import pytest

from string_isonoise.exceptions import ConfigurationError
from string_isonoise.core.algorithm import string_isonoise
from string_isonoise.core.context import Grammar2FixContext
from string_isonoise.core.disagreement import calculate_string_disagreement
from string_isonoise.models import Label, LabelledTest
from tools.stage5 import revised_final_execution_foundation as foundation
from tools.stage5 import revised_final_preparation as preparation


@pytest.fixture
def synthetic_package(tmp_path):
    manifests = tmp_path / "noise-manifests"
    manifests.mkdir()
    subject = "codeflaws:synthetic-only"
    rows = []
    manifest_index = {}
    for rate, name in ((0.05, "a"), (0.10, "b"), (0.20, "c")):
        unit_id = name * 64
        relative = f"noise-manifests/{unit_id}.json"
        feasible = rate != 0.20
        raw = b'{}\n'
        if feasible:
            (tmp_path / relative).write_bytes(raw)
            manifest_index[relative] = sha256(raw).hexdigest()
        rows.append({
            "unit_id": unit_id, "subject_key": subject, "requested_rate": rate,
            "repetition_index": 1, "base_seed": 101, "run_id": "synthetic-run",
            "N": 30, "D": 22, "conditions": list(foundation.CONDITIONS),
            "approved_protocol_sha256": foundation.PINNED_SHA256["protocol"],
            "whole_unit_timeout_seconds": 900, "oracle_execution_timeout_seconds": 2,
            "c_kill_grace_seconds": 2,
            "historical_watchdog_sha256": preparation.HISTORICAL_WATCHDOG["watchdog_sha256"],
            "live_watchdog_sha256": preparation.LIVE_WATCHDOG["watchdog_sha256"],
            "validation_candidate_inputs_sha256": "1" * 64,
            "heldout_validation_inputs_sha256": "2" * 64,
            "manifest_path": relative,
            "manifest_sha256": sha256(raw).hexdigest() if feasible else None,
            "manifest_status": "PREPARED" if feasible else "INFEASIBLE_NOISE",
            "execution_eligible": feasible,
            "unit_output": f"raw/{unit_id}" if feasible else None,
            "infeasible_reason": None if feasible else "synthetic infeasible flip",
        })
    plan = {"planned_units": 3, "configuration": {
        "N": 30, "D": 22, "conditions": list(foundation.CONDITIONS),
        "final_subjects": [subject], "noise_rates": [0.05, 0.10, 0.20],
        "seeds": [101], "repetitions": 1, "planned_units": 3,
        "whole_unit_timeout_seconds": 900, "oracle_execution_timeout_seconds": 2,
        "c_kill_grace_seconds": 2}, "units": rows}
    index = {"execution_authorized": False, "planned_units": 3,
             "plan_sha256": foundation.PINNED_SHA256["plan"],
             "preparation_approval_sha256": foundation.PINNED_SHA256["successor_approval"],
             "preparation_code_sha256": foundation.PINNED_SHA256["preparation_code"],
             "manifest_sha256": manifest_index}
    audit = {"verdict": "PASS", "planned_units": 3, "prepared_manifests": 2,
             "infeasible_units": 1, "execution_authorized": False,
             "package_index_sha256": foundation.PINNED_SHA256["index"]}
    bindings = {subject: {"evidence": str(tmp_path / "synthetic-baseline")}}
    return tmp_path, plan, index, audit, bindings


def check(package):
    root, plan, index, audit, bindings = package
    foundation._check_package_snapshot(
        plan, index, audit, root, bindings, [plan["configuration"]["final_subjects"][0]],
        expected_subjects=1,
        expected_seeds=(101,), expected_units=3, expected_prepared=2,
        expected_infeasible=1,
    )


def snapshot(package):
    root, plan, index, audit, bindings = package
    return foundation.VerifiedPackage(plan, index, bindings, audit, root)


def test_runnable_and_infeasible_contracts_are_distinct(synthetic_package):
    check(synthetic_package)
    plan = synthetic_package[1]
    runnable = foundation.unit_contract(snapshot(synthetic_package), plan["units"][0]["unit_id"])
    again = foundation.unit_contract(snapshot(synthetic_package), plan["units"][0]["unit_id"])
    infeasible = foundation.unit_contract(snapshot(synthetic_package), plan["units"][2]["unit_id"])
    assert runnable["status"] == "RUNNABLE_CONTRACT_ONLY"
    assert runnable["execution_authorized"] is False
    assert runnable["unit_provenance_sha256"] == again["unit_provenance_sha256"]
    assert runnable["manifest_path"] is not None
    assert runnable["terminal_receipt_contract"]["timeout_seconds"] == 900
    assert runnable["terminal_receipt_contract"]["noise_sha256"] == plan["units"][0]["manifest_sha256"]
    assert runnable["terminal_receipt_contract"]["required_if_completed"] == list(
        foundation.REQUIRED_COMPLETED_ARTIFACTS)
    assert infeasible["status"] == "INFEASIBLE_NOISE_NOT_RUNNABLE"
    assert infeasible["execution_authorized"] is False
    assert infeasible["unit_output_relative"] is None
    assert infeasible["manifest_path"] is None
    assert infeasible["terminal_receipt_contract"] is None
    assert infeasible["infeasible_reason"] == "synthetic infeasible flip"
    assert "metrics" not in infeasible
    assert runnable["full_grid_primary_status"] == infeasible["full_grid_primary_status"] == "INCONCLUSIVE"


def test_approved_cohort_accepts_extra_nonfinal_allocation_bindings(synthetic_package):
    root, plan, index, audit, bindings = synthetic_package
    subject = plan["configuration"]["final_subjects"][0]
    for n in range(1, 44):
        additional = f"codeflaws:synthetic-final-{n}"
        plan["configuration"]["final_subjects"].append(additional)
        bindings[additional] = {"evidence": "synthetic-baseline"}
        for original in plan["units"][:3]:
            row = deepcopy(original)
            row["subject_key"] = additional
            row["unit_id"] = sha256(f"{additional}:{original['requested_rate']}".encode()).hexdigest()
            row["manifest_path"] = f"noise-manifests/{row['unit_id']}.json"
            row["manifest_status"] = "PREPARED"
            row["execution_eligible"] = True
            row["unit_output"] = f"raw/{row['unit_id']}"
            row["infeasible_reason"] = None
            raw = b'{}\n'
            (root / row["manifest_path"]).write_bytes(raw)
            row["manifest_sha256"] = sha256(raw).hexdigest()
            index["manifest_sha256"][row["manifest_path"]] = row["manifest_sha256"]
            plan["units"].append(row)
    assert len(plan["configuration"]["final_subjects"]) == 44
    assert len(plan["units"]) == 132
    plan["configuration"]["planned_units"] = plan["planned_units"] = 132
    index["planned_units"] = audit["planned_units"] = 132
    audit["prepared_manifests"] = 131
    approved = list(plan["configuration"]["final_subjects"])

    def verify():
        foundation._check_package_snapshot(plan, index, audit, root, bindings, approved,
                                           expected_subjects=44, expected_seeds=(101,),
                                           expected_units=132, expected_prepared=131,
                                           expected_infeasible=1)

    verify()
    for n in range(44, 245):
        bindings[f"codeflaws:synthetic-nonfinal-{n}"] = {"evidence": "synthetic"}
    assert len(bindings) == 245
    verify()
    saved = bindings.pop(subject)
    with pytest.raises(ConfigurationError):
        verify()
    bindings[subject] = saved
    plan["configuration"]["final_subjects"][0] = "codeflaws:synthetic-unapproved"
    with pytest.raises(ConfigurationError):
        verify()
    plan["configuration"]["final_subjects"][0] = approved[0]
    plan["configuration"]["final_subjects"][0] = approved[1]
    with pytest.raises(ConfigurationError):
        verify()
    plan["configuration"]["final_subjects"][0] = approved[0]
    approved[0] = "codeflaws:synthetic-changed-approval"
    with pytest.raises(ConfigurationError):
        verify()
    approved[0] = subject
    audit["prepared_manifests"] = 130
    with pytest.raises(ConfigurationError):
        verify()


@pytest.mark.parametrize("change", [
    lambda p: p[1]["units"][0].update(N=31),
    lambda p: p[1]["units"][0].update(D=23),
    lambda p: p[1]["units"][0].update(base_seed=202),
    lambda p: p[1]["units"][0].update(conditions=["NC", "SISON"]),
    lambda p: p[1]["units"][0].update(approved_protocol_sha256="0" * 64),
    lambda p: p[1]["configuration"].update(seeds=[202]),
    lambda p: p[1]["configuration"].update(repetitions=30),
    lambda p: p[2].update(preparation_approval_sha256="0" * 64),
    lambda p: p[2].update(plan_sha256="0" * 64),
    lambda p: p[2].update(execution_authorized=True),
    lambda p: p[3].update(verdict="FAIL"),
    lambda p: p[3].update(package_index_sha256="0" * 64),
    lambda p: p[1]["units"][0].update(live_watchdog_sha256="0" * 64),
    lambda p: p[1]["units"][2].update(manifest_status="PREPARED"),
    lambda p: p[1]["units"][2].update(execution_eligible=True),
])
def test_changed_scientific_or_approval_contract_rejected(synthetic_package, change):
    change(synthetic_package)
    with pytest.raises(ConfigurationError):
        check(synthetic_package)


def test_missing_or_changed_feasible_manifest_rejected(synthetic_package):
    root, plan, *_ = synthetic_package
    path = root / plan["units"][0]["manifest_path"]
    path.write_bytes(b'changed\n')
    with pytest.raises(ConfigurationError):
        check(synthetic_package)
    path.unlink()
    with pytest.raises(ConfigurationError):
        check(synthetic_package)


def test_infeasible_manifest_cannot_become_runnable(synthetic_package):
    root, plan, *_ = synthetic_package
    (root / plan["units"][2]["manifest_path"]).write_bytes(b'{}\n')
    with pytest.raises(ConfigurationError):
        check(synthetic_package)


def test_unit_contract_rechecks_manifest(synthetic_package):
    check(synthetic_package)
    root, plan, *_ = synthetic_package
    (root / plan["units"][0]["manifest_path"]).write_bytes(b'changed\n')
    with pytest.raises(ConfigurationError):
        foundation.unit_contract(snapshot(synthetic_package), plan["units"][0]["unit_id"])


def test_unknown_unit_and_symlink_manifest_rejected(synthetic_package):
    root, plan, *_ = synthetic_package
    with pytest.raises(ConfigurationError, match="Unknown"):
        foundation.unit_contract(snapshot(synthetic_package), "not-a-planned-unit")
    path = root / plan["units"][0]["manifest_path"]
    path.unlink()
    path.symlink_to(root / plan["units"][1]["manifest_path"])
    with pytest.raises(ConfigurationError):
        check(synthetic_package)


def test_pinned_file_rejects_changed_approval_plan_or_index(tmp_path):
    for name in ("approval.json", "experiment-plan.json", "package-index.json"):
        path = tmp_path / name
        path.write_bytes(b'original\n')
        expected = sha256(path.read_bytes()).hexdigest()
        assert foundation._pinned_bytes(path, expected) == b'original\n'
        path.write_bytes(b'changed\n')
        with pytest.raises(ConfigurationError):
            foundation._pinned_bytes(path, expected)


def test_kernel_and_watchdog_changes_rejected_by_frozen_preparation_verifier():
    saved = {"execution": {**preparation.HISTORICAL_WATCHDOG,
                           "platform": preparation.HISTORICAL_PLATFORM,
                           "stdin": "same"}, "sha256": {"C": "same"},
             "build": {"binary": "same"}, "family": "Codeflaws", "subject": "synthetic"}
    live = deepcopy(saved)
    live["execution"].update(preparation.LIVE_WATCHDOG)
    live["execution"]["platform"] = preparation.LIVE_PLATFORM
    preparation.verify_c_provenance(saved, live)
    for field, value in (("platform", "Linux-7.0.0-43-generic-x86_64-with-glibc2.43"),
                         ("watchdog_sha256", "0" * 64), ("stdin", "changed")):
        altered = deepcopy(live)
        altered["execution"][field] = value
        with pytest.raises(ConfigurationError):
            preparation.verify_c_provenance(saved, altered)


def test_clean_gate_and_paired_budget_are_pre_noise_contracts(synthetic_package):
    check(synthetic_package)
    contract = foundation.unit_contract(snapshot(synthetic_package),
                                        synthetic_package[1]["units"][0]["unit_id"])
    assert contract["clean_validation"]["stage"] == "before_noise_injection"
    assert contract["clean_validation"]["both_classes_required"] is True
    assert contract["clean_validation"]["one_class_collapse_rejected"] is True
    assert contract["clean_validation"]["criteria"] == {
        "policy": "per_class_min_f1", "min_f1": {"Pass": 0.5, "Fail": 0.5}}
    assert contract["paired_evaluation"]["conditions"] == ["NC", "RND", "SISON", "FULL"]
    assert contract["paired_evaluation"]["rnd_new_trusted_queries_equal_actual_sison_new_trusted_queries"] is True
    assert contract["paired_evaluation"]["one_shared_heldout_suite"] is True
    assert contract["paired_evaluation"]["detection_set"] == "union_suspicious"
    assert contract["c_provenance"]["historical_platform"] == preparation.HISTORICAL_PLATFORM
    assert contract["c_provenance"]["live_platform"] == preparation.LIVE_PLATFORM
    assert "fmin" in contract["protected_inputs"]


def test_execution_authorization_is_unconditionally_denied(monkeypatch):
    import subprocess
    monkeypatch.setattr(subprocess, "Popen", lambda *a, **k: pytest.fail("worker launched"))
    with pytest.raises(ConfigurationError, match="not implemented or authorized"):
        foundation.require_final_execution_authorization()
    assert foundation.final_execution_authorization_specification()["current_status"] == "NOT_AUTHORIZED"


def test_optimized_python_mode_rejected_before_preflight(monkeypatch):
    monkeypatch.setattr(foundation, "_pinned_code_and_approval",
                        lambda: pytest.fail("evidence read in optimized mode"))
    monkeypatch.setattr(foundation.sys, "flags", type("Flags", (), {"optimize": 1})())
    with pytest.raises(ConfigurationError, match="Optimized Python"):
        foundation.verify_prepared_package()


def test_missing_authorization_stops_before_independent_audit(monkeypatch):
    monkeypatch.setattr(foundation, "_pinned_code_and_approval",
                        lambda: (_ for _ in ()).throw(ConfigurationError("missing approval")))
    monkeypatch.setattr(foundation.independent, "audit_approved_package",
                        lambda: pytest.fail("independent audit started"))
    with pytest.raises(ConfigurationError, match="missing approval"):
        foundation.verify_prepared_package()


def test_unseen_mutation_does_not_become_unrecorded_trusted_query():
    """Frozen disagreement may evaluate a novel string; HR remains on clean T keys."""
    context = Grammar2FixContext.from_input(("bad",), "bad")
    clean = {("bad",): Label.FAIL, ("good",): Label.PASS}
    novel = ("previously-unseen",)
    mutated = []
    queried = []

    def learner(_training, _context):
        return lambda _input: Label.FAIL

    def mutator(_target, _excluded, _context, _rng):
        mutated.append(novel)
        return novel

    def disagreement(target, oracle, training, count, ctx, rng, *, learner):
        return calculate_string_disagreement(target, oracle, training, count, ctx, rng,
                                             learner=learner, mutator=mutator)

    def trusted(input_value):
        queried.append(input_value)
        return clean[input_value]

    result = string_isonoise(dict(clean), LabelledTest(context.f, Label.FAIL),
                             0, 1, trusted, context, Random(101),
                             learner=learner, disagreement=disagreement)
    assert mutated == [novel]
    assert queried == [("good",)]
    assert result.QR == 1
    assert novel not in clean and novel not in result.V

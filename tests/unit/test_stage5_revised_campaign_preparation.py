"""Preparation and launch-gate tests; no benchmark or real unit is executed."""
from copy import deepcopy
from pathlib import Path

import pytest

from string_isonoise.configuration import load_config
from string_isonoise.exceptions import ConfigurationError
from string_isonoise.io import read_json, write_json
from string_isonoise.stage4.common import digest
from string_isonoise.stage5 import noise_policy
from tools.stage5 import revised_timeout_900 as revised
from tools.stage5 import prepare_revised_campaign as preparation
from tools.stage5 import audit_revised_preparation as independent
from tools.stage5 import launch_revised_campaign as launcher
from tools.stage5.preflight_noise_rates import build_report


@pytest.fixture(scope="module")
def source_baseline():
    return build_report(include_inventory=False)


@pytest.fixture(scope="module")
def package(tmp_path_factory, source_baseline):
    base = tmp_path_factory.mktemp("stage5_revised_preparation") / "revised"
    monkeypatch = pytest.MonkeyPatch()
    policy = revised.load_policy()
    config = load_config(revised.HISTORICAL_CONFIG)
    subjects = load_config(revised.HISTORICAL_SUBJECTS)
    monkeypatch.setattr(revised, "REVISED_OUTPUT", base)
    monkeypatch.setattr(revised, "load_policy", lambda *_args: policy)
    original_effective = revised.effective_config
    monkeypatch.setattr(revised, "effective_config", lambda cfg, pol: {
        **original_effective(cfg, pol), "output": str(base)})
    monkeypatch.setattr(preparation, "verified_source_inputs",
                        lambda: (policy, subjects, config, deepcopy(source_baseline)))
    # The validator repair intentionally stales the real P2 source binding;
    # these synthetic preparation checks exercise the package and launch gates.
    monkeypatch.setattr(preparation, "audit_p2_approval", lambda: {"verdict": "PASS"})
    monkeypatch.setattr(independent, "audit_p2_approval", lambda: {"verdict": "PASS"})
    monkeypatch.setattr(revised, "require_p2_approval", lambda: {})
    monkeypatch.setattr(noise_policy, "APPROVAL", base.parent / "absent-combined-approval.json")
    try:
        preparation.prepare()
        yield base
    finally:
        monkeypatch.undo()


def test_complete_preparation_and_independent_audit_without_execution(package, monkeypatch):
    monkeypatch.setattr(revised, "run_revised_unit",
                        lambda *_args: pytest.fail("preparation executed an experimental unit"))
    frozen = read_json(package / preparation.FREEZE_NAME)
    assert (frozen["planned_units"], frozen["unique_noise_assignments"]) == (2700, 108)
    report = independent.audit()
    assert report["verdict"] == "PASS"
    assert report["rate_classifications"] == {
        "THREE_DISTINCT_REALIZED_LEVELS": 7, "ONE_REALIZED_LEVEL": 5}
    assert not (package / "raw").exists()
    assert not noise_policy.APPROVAL.exists()
    plan = read_json(package / "experiment-plan.json")["units"]
    assert len({u["unit_output"] for u in plan}) == 2700
    assert len({u["noise_manifests"] for u in plan}) == 1
    assert {u["oracle_execution_timeout_seconds"] for u in plan
            if u["benchmark_type"] == "QuixBugs"} == {None}
    assert {u["oracle_execution_timeout_seconds"] for u in plan
            if u["benchmark_type"] != "QuixBugs"} == {2}
    assert {u["whole_unit_timeout_seconds"] for u in plan} == {900}
    with pytest.raises(FileExistsError):
        preparation.prepare()


@pytest.mark.parametrize("tamper", ["source", "manifest", "missing_manifest", "wrong_timeout",
                                   "missing_unit", "extra_unit", "reserved_subject", "preflight",
                                   "freeze", "forged_receipt"])
def test_independent_audit_rejects_tampered_package(package, tamper):
    saved = {name: (package / name).read_bytes() for name in (
        "experiment-plan.json", "noise-preflight.json", "noise-rate-preflight.json",
        preparation.FREEZE_NAME)}
    changed_manifest = None
    changed_manifest_bytes = None
    created_receipt = None
    try:
        if tamper in {"source", "wrong_timeout", "missing_unit", "extra_unit", "reserved_subject"}:
            plan = read_json(package / "experiment-plan.json")
            if tamper == "source": plan["units"][0]["source_sha256"] = "forged"
            if tamper == "wrong_timeout":
                first = plan["units"][0]
                first["oracle_execution_timeout_seconds"] = (
                    2 if first["oracle_execution_timeout_seconds"] is None else None)
            if tamper == "missing_unit": plan["units"].pop()
            if tamper == "extra_unit": plan["units"].append(deepcopy(plan["units"][0]))
            if tamper == "reserved_subject": plan["units"][0]["subject_key"] = "reserved:fixture"
            write_json(package / "experiment-plan.json", plan)
        if tamper in {"manifest", "missing_manifest"}:
            changed_manifest = next((package / "noise-manifests").iterdir())
            changed_manifest_bytes = changed_manifest.read_bytes()
            if tamper == "manifest": changed_manifest.write_text("{}")
            else: changed_manifest.unlink()
        if tamper == "preflight":
            report = read_json(package / "noise-rate-preflight.json")
            report["records"][0]["actual_flips"] = 999
            write_json(package / "noise-rate-preflight.json", report)
        if tamper == "freeze":
            freeze = read_json(package / preparation.FREEZE_NAME)
            freeze["bindings"]["timeout_policy"] = "forged"
            write_json(package / preparation.FREEZE_NAME, freeze)
        if tamper == "forged_receipt":
            output = Path(read_json(package / "experiment-plan.json")["units"][0]["unit_output"])
            created_receipt = output / "receipt.json"
            write_json(created_receipt, {"outcome": "completed"})
        with pytest.raises((ValueError, ConfigurationError, KeyError, AssertionError)):
            independent.audit()
    finally:
        for name, content in saved.items():
            (package / name).write_bytes(content)
        if changed_manifest is not None:
            changed_manifest.write_bytes(changed_manifest_bytes)
        if created_receipt is not None:
            created_receipt.unlink()
            created_receipt.parent.rmdir()
            (package / "raw").rmdir()


def test_future_launcher_checks_combined_approval_before_first_unit(package, monkeypatch):
    monkeypatch.setattr(revised, "run_revised_unit",
                        lambda *_args: pytest.fail("unauthorized unit execution"))
    with pytest.raises(ConfigurationError, match="no revised protocol approval record"):
        launcher.launch()
    assert not (package / ".campaign.lock").exists()
    assert not (package / "raw").exists()


def test_future_launcher_dispatches_only_after_both_synthetic_gates(tmp_path, monkeypatch):
    units = [dict(unit_output=str(tmp_path / "raw" / str(i)), seed=i) for i in (1, 2)]
    write_json(tmp_path / "experiment-plan.json", {"units": units})
    write_json(tmp_path / preparation.FREEZE_NAME, {"synthetic": True})
    approval = tmp_path / "synthetic-combined-approval.json"
    write_json(approval, {"preparation_freeze_sha256": digest(tmp_path / preparation.FREEZE_NAME)})
    monkeypatch.setattr(revised, "REVISED_OUTPUT", tmp_path)
    monkeypatch.setattr(revised, "load_policy", lambda: {"timeout_seconds": 900})
    monkeypatch.setattr(noise_policy, "APPROVAL", approval)
    events = []
    monkeypatch.setattr(noise_policy, "require_approved_preflight",
                        lambda: events.append("synthetic approval gate"))
    monkeypatch.setattr(launcher, "audit",
                        lambda **kw: events.append("synthetic package audit"))
    monkeypatch.setattr(revised, "run_revised_unit",
                        lambda settings, policy: events.append((settings["seed"], policy["timeout_seconds"])))
    launcher.launch()
    assert events == ["synthetic approval gate", "synthetic package audit",
                      "synthetic approval gate", "synthetic package audit", (1, 900), (2, 900)]


@pytest.mark.parametrize("binding", ["missing", "wrong"])
def test_future_launcher_rejects_unbound_freeze(tmp_path, monkeypatch, binding):
    write_json(tmp_path / preparation.FREEZE_NAME, {"synthetic": True})
    approval = tmp_path / "synthetic-combined-approval.json"
    write_json(approval, {} if binding == "missing" else {"preparation_freeze_sha256": "forged"})
    monkeypatch.setattr(revised, "REVISED_OUTPUT", tmp_path)
    monkeypatch.setattr(noise_policy, "APPROVAL", approval)
    monkeypatch.setattr(noise_policy, "require_approved_preflight", lambda: None)
    monkeypatch.setattr(launcher, "audit", lambda **kw: pytest.fail("unbound package audited"))
    monkeypatch.setattr(revised, "run_revised_unit", lambda *_args: pytest.fail("unit executed"))
    with pytest.raises(ConfigurationError, match="does not bind"):
        launcher.launch()
    assert not (tmp_path / ".campaign.lock").exists()


def test_stale_approval_and_preparation_tool_identity_fail_closed(package, monkeypatch):
    freeze = read_json(package / preparation.FREEZE_NAME)
    assert freeze["bindings"]["campaign_launcher_code"] == digest(preparation.TOOL_PATHS["campaign_launcher_code"])
    monkeypatch.setattr(independent, "source_identity", lambda: "changed-source")
    with pytest.raises(ValueError, match="unit differs|preparation freeze"):
        independent.audit()

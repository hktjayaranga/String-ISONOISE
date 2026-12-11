"""Synthetic timeout wiring checks; no benchmark experimental unit is executed."""
import json
from pathlib import Path

import pytest

from string_isonoise.configuration import load_config
from string_isonoise.exceptions import ConfigurationError
from string_isonoise.experiment import audited_unit, runner
from string_isonoise.io import read_json
from string_isonoise.stage4.common import digest
from tools.stage5 import revised_timeout_900 as revised
from tools.stage5.audit_revised_timeout_900 import scientific_auditor


def test_timeout_policy_preserves_historical_science_and_new_identity(tmp_path, monkeypatch):
    policy = revised.load_policy()
    old = load_config(revised.HISTORICAL_CONFIG)
    effective = revised.effective_config(old, policy)
    assert old["timeout_seconds"] == 600 and effective["timeout_seconds"] == 900
    assert effective["oracle_execution_timeout_seconds"] == 2
    assert effective["execution_identity"] == revised.IDENTITY
    assert {k: v for k, v in effective.items() if k not in ("timeout_seconds", "output", "execution_identity")} == \
           {k: v for k, v in old.items() if k not in ("timeout_seconds", "output")}
    assert effective["ND_candidates"] == old["ND_candidates"]

    # Synthetic subject and evidence path. Planning reads metadata only.
    subjects = load_config(Path(__file__).resolve().parents[2] / "config/subjects.yaml")
    subject = "is_valid_parenthesization"
    subjects.update(pilot_subjects=[subject], runs={subject: [{"evidence": str(tmp_path)}]})
    monkeypatch.setattr(runner, "benchmark_path", lambda _: tmp_path)
    old_settings = next(runner._units(subjects, old, "pilot", [(10, 0)]))
    # Keep this synthetic planner preview independent of a prepared campaign.
    synthetic_output = tmp_path / "revised"
    original_effective = revised.effective_config
    monkeypatch.setattr(revised, "REVISED_OUTPUT", synthetic_output)
    monkeypatch.setattr(revised, "load_policy", lambda *_args: policy)
    monkeypatch.setattr(revised, "effective_config", lambda cfg, pol: {
        **original_effective(cfg, pol), "output": str(synthetic_output)})
    new_settings = next(revised.planned_units(subjects, old, policy, [(10, 0)], synthetic_test_only=True))
    assert old_settings["unit_output"] != new_settings["unit_output"]
    assert Path(old_settings["unit_output"]).name != Path(new_settings["unit_output"]).name
    assert new_settings["whole_unit_timeout_seconds"] == 900
    assert new_settings["execution_identity"] == revised.IDENTITY
    assert new_settings["oracle_execution_timeout_seconds"] is None
    assert new_settings["protocol_version"] == policy["protocol_version"]
    assert new_settings["N"] == old_settings["N"] and new_settings["D"] == old_settings["D"]
    assert new_settings["seed"] == old_settings["seed"] and new_settings["rate"] == old_settings["rate"]
    assert new_settings["source_sha256"] == old_settings["source_sha256"]
    assert "B" not in new_settings


def test_timeout_policy_references_development_allocation_only():
    policy = revised.load_policy()
    subjects = load_config(revised.HISTORICAL_SUBJECTS)
    accepted = read_json(revised.ROOT / "results/stage5/g2f600/corpus-report/clean-accepted-subjects.json")
    development = {r["benchmark"] + ":" + r["subject_id"] for r in accepted["subjects"]
                   if r["allocation"] == "development"}
    reserved = {r["benchmark"] + ":" + r["subject_id"] for r in accepted["subjects"]
                if r["allocation"] == "reserved_final"}
    assert set(subjects["pilot_subjects"]) == development and len(development) == 12
    assert set(subjects["final_subjects"]) == reserved and len(reserved) == 44
    assert not development & reserved and policy["subjects"] == "config/subjects_stage5_g2f600_pilot.yaml"
    assert set(revised.load_subject_overrides(subjects)) == {
        key for key in development if subjects["subject_bindings"][key]["benchmark_type"] == "QuixBugs"
    }


def synthetic_settings(tmp_path, monkeypatch):
    policy = revised.load_policy()
    monkeypatch.setattr(revised, "REVISED_OUTPUT", tmp_path / "revised")
    monkeypatch.setattr(revised, "load_policy", lambda: policy)
    subjects = load_config(revised.HISTORICAL_SUBJECTS)
    key = next(key for key in subjects["pilot_subjects"]
               if subjects["subject_bindings"][key]["benchmark_type"] == "Codeflaws")
    identity = dict(audited_unit=True, benchmark_type="Codeflaws", c_kill_grace_seconds=2,
        oracle_execution_timeout_seconds=2, whole_unit_timeout_seconds=900,
        subject_key=key, subject=subjects["subject_bindings"][key]["subject"],
        execution_identity=revised.IDENTITY, protocol_version=policy["protocol_version"],
        timeout_policy_sha256=digest(revised.POLICY_PATH),
        subject_timeout_overrides_sha256=digest(revised.REVISED_SUBJECT_OVERRIDES),
        seed=101, source_sha256=runner.source_identity())
    return {**identity, "unit_output": str(revised.REVISED_OUTPUT / "raw" / runner.fingerprint(identity))}, policy


def test_revised_supervisor_receipt_and_resume_guard(tmp_path, monkeypatch):
    # Isolate the existing timeout/receipt checks from synthetic P3 authorization.
    monkeypatch.setattr("string_isonoise.stage5.noise_policy.require_approved_preflight", lambda *a: {})
    settings, policy = synthetic_settings(tmp_path, monkeypatch)
    assert revised.check_revised_settings(settings, policy) == Path(settings["unit_output"])
    waits = []

    class SyntheticWorker:
        returncode = 0

        def wait(self, timeout):
            waits.append(timeout)
            target = Path(settings["unit_output"])
            (target / "result.json").write_text(json.dumps(dict(settings=settings,
                configuration_sha256=runner.fingerprint(settings), outcome="completed")))

    monkeypatch.setattr(audited_unit.subprocess, "Popen", lambda *a, **k: SyntheticWorker())
    assert revised.run_revised_unit(settings, policy)["outcome"] == "completed"
    assert waits == [900]
    receipt_path = Path(settings["unit_output"]) / "receipt.json"
    assert read_json(receipt_path)["timeout_seconds"] == 900
    assert revised.verify_revised_unit(settings, policy)["outcome"] == "completed"

    # A valid terminal receipt is reused only with the matching timeout and identity.
    monkeypatch.setattr(audited_unit.subprocess, "Popen", lambda *a, **k: pytest.fail("worker restarted"))
    assert revised.run_revised_unit(settings, policy)["outcome"] == "completed"
    receipt = read_json(receipt_path)
    receipt["timeout_seconds"] = 600
    receipt_path.write_text(json.dumps(receipt))
    with pytest.raises(ConfigurationError, match="changed"):
        revised.verify_revised_unit(settings, policy)
    with pytest.raises(ConfigurationError, match="changed"):
        revised.run_revised_unit(settings, policy)

    wrong = {**settings, "whole_unit_timeout_seconds": 600}
    with pytest.raises(ConfigurationError, match="revised 900-second"):
        revised.run_revised_unit(wrong, policy)
    changed_source = {**settings, "source_sha256": "changed"}
    with pytest.raises(ConfigurationError, match="Scientific source identity changed"):
        revised.run_revised_unit(changed_source, policy)


def test_independent_audit_adapter_checks_900_receipt(tmp_path, monkeypatch):
    settings, policy = synthetic_settings(tmp_path, monkeypatch)
    called = []
    monkeypatch.setattr("tools.stage5.audit_revised_timeout_900.verify_revised_unit",
                        lambda u, p: called.append((u, p)) or {"outcome": "completed"})
    audit = scientific_auditor(policy)
    assert audit.verify(settings["unit_output"], settings, 600) == {"outcome": "completed"}
    assert called == [(settings, policy)]
    with pytest.raises(ConfigurationError, match="mismatched unit"):
        audit.verify(str(tmp_path / "wrong"), settings, 600)


def test_revised_scientific_audit_restores_real_protocol_for_receipt(tmp_path, monkeypatch):
    settings, policy = synthetic_settings(tmp_path, monkeypatch)
    settings["protocol_version"] = policy["protocol_version"]
    observed = []
    monkeypatch.setattr("tools.stage5.audit_revised_timeout_900.verify_revised_unit",
                        lambda u, p: observed.append(u) or {"outcome":"completed"})
    audit = scientific_auditor(policy, protocol_version=settings["protocol_version"])
    compatible = {**settings, "protocol_version":"uncapped-query-matched-v1"}
    assert audit.verify(settings["unit_output"], compatible, 600)["outcome"] == "completed"
    assert observed == [settings]
    with pytest.raises(ConfigurationError, match="compatibility settings"):
        audit.verify(settings["unit_output"], settings, 600)

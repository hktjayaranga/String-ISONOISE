"""Scoped P1 approval integrity; never executes a benchmark or pilot unit."""
from copy import deepcopy

import pytest

from string_isonoise.exceptions import ConfigurationError
from string_isonoise.io import read_json, write_json
from string_isonoise.stage5 import noise_policy as p3
from tools.stage5 import revised_selection as p1
from tools.stage5.audit_revised_selection import audit_p1_approval
from tools.stage5 import revised_timeout_900


def test_real_scoped_p1_approval_passes_both_validators():
    record = read_json(p1.P1_APPROVAL)
    p1.validate_p1_approval(record)
    result = audit_p1_approval()
    assert result["verdict"] == "PASS"
    assert result["policy_sha256"] == record["bindings"]["policy"]
    assert (result["development_subjects"], result["reserved_final_subjects"],
            result["configurations"], result["planned_units"]) == (12, 44, 25, 2700)
    assert p1.require_p1_approval()["p1_approval_sha256"] == result["approval_sha256"]


@pytest.mark.parametrize("change", ["status", "scope", "version", "statement",
                                    "policy_hash", "document_hash", "config_hash", "extra_scope",
                                    "different_statement"])
def test_forged_or_stale_record_fails_both_validators(tmp_path, change):
    record = deepcopy(read_json(p1.P1_APPROVAL))
    if change == "status": record["status"] = "PENDING_RESEARCHER_APPROVAL"
    if change == "scope": record["scopes"] = ["P1.1"]
    if change == "version": record["policy_version"] = "invented-v2"
    if change == "statement": record["statement"] = ""
    if change == "different_statement": record["statement"] = "I approve a different selection rule."
    if change == "policy_hash": record["bindings"]["policy"] = "forged"
    if change == "document_hash": record["bindings"]["policy_document"] = "forged"
    if change == "config_hash": record["bindings"]["experiment_config"] = "forged"
    if change == "extra_scope": record["scopes"].append("benchmark_timeout_900")
    with pytest.raises(ValueError):
        p1.validate_p1_approval(record)
    path = tmp_path / "altered-approval.json"
    write_json(path, record)
    with pytest.raises(AssertionError):
        audit_p1_approval(path)


def test_missing_scoped_approval_is_distinct_from_combined_gate(tmp_path, monkeypatch):
    missing = tmp_path / "missing-p1.json"
    monkeypatch.setattr(p1, "P1_APPROVAL", missing)
    with pytest.raises(ConfigurationError, match="PENDING_P1_RESEARCHER_APPROVAL"):
        p1.require_p1_approval()
    with pytest.raises(AssertionError, match="record is missing"):
        audit_p1_approval(missing)
    with pytest.raises(ConfigurationError, match="PENDING_P1_RESEARCHER_APPROVAL"):
        p3.require_approved_preflight()


def test_official_selector_rejects_forged_scoped_approval(tmp_path, monkeypatch):
    record = deepcopy(read_json(p1.P1_APPROVAL))
    record["bindings"]["policy"] = "forged"
    forged = tmp_path / "forged-p1.json"
    write_json(forged, record)
    monkeypatch.setattr(p1, "P1_APPROVAL", forged)
    with pytest.raises(ConfigurationError, match="Invalid or stale scoped Problem 1 approval"):
        p1.select_official()


@pytest.mark.parametrize("substitution", ["minimum_completed_fraction: 0.85",
                                          "minimum_common_fraction: 0.85",
                                          "near_tie_absolute_f1: 0.02",
                                          "status: proposed_pending_researcher_approval",
                                          "version: invented-v2"])
def test_changed_scientific_policy_rejected_even_with_rehashed_record(tmp_path, monkeypatch, substitution):
    original = p1.POLICY_PATH.read_text()
    key = substitution.split(":", 1)[0]
    line = next(row for row in original.splitlines() if row.startswith(key + ":"))
    changed = tmp_path / "changed-policy.yaml"
    changed.write_text(original.replace(line, substitution, 1))
    monkeypatch.setattr(p1, "POLICY_PATH", changed)
    record = deepcopy(read_json(p1.P1_APPROVAL))
    record["bindings"]["policy"] = p1.digest(changed)
    with pytest.raises(ValueError):
        p1.load_policy(changed)
    with pytest.raises(ValueError):
        p1.validate_p1_approval(record)


def test_p1_approval_preserves_p3_and_does_not_open_launch_gate(tmp_path, monkeypatch):
    p3.validate_p3_approval(read_json(p3.P3_APPROVAL))
    assert p3.load_policy()["status"] == "APPROVED_RESEARCHER"
    assert revised_timeout_900.load_policy()["status"] == "approved_researcher"
    monkeypatch.setattr(p3, "APPROVAL", tmp_path / "absent-combined-approval.json")
    monkeypatch.setattr(revised_timeout_900, "require_p2_approval",
                        lambda: {"p2_approval_sha256": "synthetic-current-approval"})
    assert not p3.APPROVAL.exists()
    assert not (revised_timeout_900.REVISED_OUTPUT / "raw").exists()
    with pytest.raises(ConfigurationError, match="no revised protocol approval record"):
        p3.require_approved_preflight()

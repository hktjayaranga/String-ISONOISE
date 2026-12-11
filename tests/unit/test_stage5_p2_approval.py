"""Scoped P2 approval integrity; no real benchmark or pilot execution."""
from copy import deepcopy

import pytest

from string_isonoise.exceptions import ConfigurationError
from string_isonoise.io import read_json, write_json
from string_isonoise.stage5 import noise_policy
from tools.stage5 import revised_timeout_900 as p2
from tools.stage5.audit_revised_timeout_900 import audit_p2_approval
from tools.stage5.audit_revised_selection import audit_p1_approval


def test_scoped_timeout_approval_passes_both_validators_and_preserves_p1_p3():
    record = read_json(p2.P2_APPROVAL)
    p2.validate_p2_approval(record)
    result = audit_p2_approval()
    assert result["verdict"] == result["problem1_approval"] == result["problem3_approval"] == "PASS"
    assert result["approval_sha256"] == p2.require_p2_approval()["p2_approval_sha256"]
    assert result["policy_sha256"] == record["bindings"]["policy"]
    assert result["source_identity"] == record["bindings"]["source_identity"]
    assert audit_p1_approval()["verdict"] == "PASS"
    noise_policy.validate_p3_approval(read_json(noise_policy.P3_APPROVAL))


def test_source_rebinding_preserves_both_prior_decisions_and_scope(tmp_path, monkeypatch):
    original = read_json(p2.P2_ORIGINAL_APPROVAL)
    prior = read_json(p2.P2_PRIOR_APPROVAL)
    active = read_json(p2.P2_APPROVAL)
    assert p2.digest(p2.P2_ORIGINAL_APPROVAL) == p2.P2_ORIGINAL_APPROVAL_SHA256
    assert p2.digest(p2.P2_PRIOR_APPROVAL) == p2.P2_PRIOR_APPROVAL_SHA256
    assert original["bindings"]["source_identity"] == \
        "c6dd5cd6d7a23f93d7bca6554ea7791775b10a9159e54a18307ec42057f36140"
    assert prior["statement"] == "Yes — I recommend approving this scoped P2 source-binding update."
    assert prior["bindings"]["source_identity"] == \
        "04e930f78f77dc21c3732fd6e80240441e9188bd9a0aa2cf67ecebb0878bea58"
    assert active["statement"] == (
        "Preserve the existing genuine P2 approval history and record my authorization to "
        "reconcile the final implementation with the previously approved "
        "historical-uutils/live-GNU P2 provenance clarification.")
    assert active["bindings"]["source_identity"] == p2.P2_REBOUND_SOURCE_IDENTITY
    assert {key for key in active["bindings"]
            if active["bindings"][key] != prior["bindings"][key]} == {
                "planner_code", "scientific_adapter_code", "policy_document", "source_identity"}
    assert {key: value for key, value in active.items() if key not in {"statement", "bindings"}} == {
        key: value for key, value in prior.items() if key not in {"statement", "bindings"}}
    with pytest.raises(ValueError, match="scope, version, or statement"):
        p2.validate_p2_approval(original)
    with pytest.raises(ValueError, match="scope, version, or statement"):
        p2.validate_p2_approval(prior)
    with pytest.raises(AssertionError, match="approval scope, version, or statement"):
        audit_p2_approval(p2.P2_ORIGINAL_APPROVAL)
    with pytest.raises(AssertionError, match="approval scope, version, or statement"):
        audit_p2_approval(p2.P2_PRIOR_APPROVAL)

    missing = tmp_path / "missing-original.json"
    monkeypatch.setattr(p2, "P2_ORIGINAL_APPROVAL", missing)
    with pytest.raises(ValueError, match="Original Problem 2 approval provenance"):
        p2.validate_p2_approval(active)
    write_json(missing, {"tampered": True})
    with pytest.raises(ValueError, match="Original Problem 2 approval provenance"):
        p2.validate_p2_approval(active)
    monkeypatch.setattr(p2, "P2_ORIGINAL_APPROVAL", p2.ROOT / "docs/protocol-records/stage5-problem2-timeout-approval-original-c6dd5cd6.json")
    monkeypatch.setattr(p2, "P2_PRIOR_APPROVAL", missing)
    with pytest.raises(ValueError, match="Prior Problem 2 approval provenance"):
        p2.validate_p2_approval(active)


@pytest.mark.parametrize("change", ["status", "scope", "version", "statement", "different_statement",
                                    "policy_hash", "document_hash", "overlay_hash", "allocation_hash",
                                    "planner_hash", "adapter_hash", "source_identity", "extra_scope"])
def test_forged_or_stale_timeout_record_fails_both_validators(tmp_path, change):
    record = deepcopy(read_json(p2.P2_APPROVAL))
    if change == "status": record["status"] = "PENDING_RESEARCHER_APPROVAL"
    if change == "scope": record["scopes"] = ["P2.1"]
    if change == "version": record["policy_version"] = "invented-v3"
    if change == "statement": record["statement"] = ""
    if change == "different_statement": record["statement"] = "I approve an unbounded pilot."
    if change == "extra_scope": record["scopes"].append("combined_stage5_launch")
    if change in {"policy_hash", "document_hash", "overlay_hash", "allocation_hash",
                  "planner_hash", "adapter_hash", "source_identity"}:
        key = {"policy_hash": "policy", "document_hash": "policy_document",
               "overlay_hash": "subject_overrides", "allocation_hash": "development_allocation",
               "planner_hash": "planner_code", "adapter_hash": "scientific_adapter_code",
               "source_identity": "source_identity"}[change]
        record["bindings"][key] = "forged"
    with pytest.raises(ValueError):
        p2.validate_p2_approval(record)
    changed = tmp_path / "changed-p2.json"
    write_json(changed, record)
    with pytest.raises(AssertionError):
        audit_p2_approval(changed)


def test_missing_timeout_approval_is_distinct_and_blocks_revised_gate(tmp_path, monkeypatch):
    missing = tmp_path / "missing-p2.json"
    monkeypatch.setattr(p2, "P2_APPROVAL", missing)
    with pytest.raises(ConfigurationError, match="PENDING_P2_RESEARCHER_APPROVAL"):
        p2.require_p2_approval()
    with pytest.raises(AssertionError, match="record is missing"):
        audit_p2_approval(missing)
    with pytest.raises(ConfigurationError, match="PENDING_P2_RESEARCHER_APPROVAL"):
        noise_policy.require_approved_preflight()


def test_revised_gate_rejects_forged_timeout_approval(tmp_path, monkeypatch):
    record = deepcopy(read_json(p2.P2_APPROVAL))
    record["bindings"]["source_identity"] = "forged"
    forged = tmp_path / "forged-p2.json"
    write_json(forged, record)
    monkeypatch.setattr(p2, "P2_APPROVAL", forged)
    with pytest.raises(ConfigurationError, match="Invalid or stale scoped Problem 2 approval"):
        noise_policy.require_approved_preflight()


@pytest.mark.parametrize("substitution", [
    "status: benchmark_timeout_pending_protocol_approval",
    "timeout_seconds: 901",
    "  QuixBugs: 2",
    "  IntroClass: null",
    "  Codeflaws: null",
    "c_kill_grace_seconds: 3",
    "protocol_version: invented-v3",
])
def test_changed_timeout_terms_rejected_even_with_rehashed_record(tmp_path, monkeypatch, substitution):
    original = p2.POLICY_PATH.read_text()
    prefix = substitution.split(":", 1)[0]
    old_line = next(line for line in original.splitlines() if line.startswith(prefix + ":"))
    changed = tmp_path / "changed-timeout.yaml"
    changed.write_text(original.replace(old_line, substitution, 1))
    monkeypatch.setattr(p2, "POLICY_PATH", changed)
    record = deepcopy(read_json(p2.P2_APPROVAL))
    record["bindings"]["policy"] = p2.digest(changed)
    with pytest.raises(ConfigurationError):
        p2.load_policy(changed)
    with pytest.raises(ConfigurationError):
        p2.validate_p2_approval(record)
    path = tmp_path / "rehashed-record.json"
    write_json(path, record)
    with pytest.raises(AssertionError, match="timeout terms"):
        audit_p2_approval(path, changed)


def test_scoped_approval_does_not_authorize_pilot_or_create_revised_package(tmp_path, monkeypatch):
    monkeypatch.setattr(p2, "require_p2_approval",
                        lambda: {"p2_approval_sha256": "synthetic-current-approval"})
    monkeypatch.setattr(noise_policy, "APPROVAL", tmp_path / "absent-combined-approval.json")
    assert p2.require_p2_approval()
    assert not noise_policy.APPROVAL.exists()
    assert not (p2.REVISED_OUTPUT / "raw").exists()
    with pytest.raises(ConfigurationError, match="no revised protocol approval record"):
        noise_policy.require_approved_preflight()

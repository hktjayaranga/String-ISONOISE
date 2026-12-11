"""Disposable evidence tests for the separately authorized pilot publisher."""
from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path

import pytest

from string_isonoise.exceptions import ConfigurationError
from tools.stage5 import audit_revised_final_results as auditor
from tools.stage5 import publish_recovered_final_pilot as publisher
from tools.stage5 import recover_revised_final_pilot_audit as recovery

# The fixture runs the actual recovery orchestrator and corrected scientific
# auditor with synthetic truth. It never resolves a production C subject.
from test_stage5_revised_final_audit_recovery import integrated_recovery


@pytest.fixture
def publication_case(integrated_recovery, tmp_path, monkeypatch):
    case = integrated_recovery
    recovery.recover_pilot_audit(recovery.UNIT_ID)
    output = tmp_path / "results/stage5/g2f600/revised-reserved-final-execution"
    (output / "raw").mkdir(parents=True)
    manifest = tmp_path / "synthetic-manifest.json"
    manifest.write_bytes(case.manifest_raw)
    provenance = tmp_path / "publication" / recovery.UNIT_ID
    approval = tmp_path / "publication-approval.json"
    paths = {"root": tmp_path, "output": output, "stage": case.stage,
             "canonical": output / "raw" / recovery.UNIT_ID,
             "provenance": provenance, "approval": approval,
             "manifest": manifest,
             "recovery_approval": case.approval_path,
             "recovery_start": case.attempt_dir / "start.json",
             "recovery_terminal": case.attempt_dir / "terminal.json",
             "recovery_audit": case.audit_output}
    start = json.loads(paths["recovery_start"].read_bytes())
    monkeypatch.setattr(publisher, "_production_inputs", lambda: paths)
    monkeypatch.setattr(publisher, "ORIGINAL_FILES", dict(case.expected))
    monkeypatch.setattr(publisher, "ORIGINAL_RECEIPT_SHA256", case.expected["receipt.json"])
    monkeypatch.setattr(publisher, "RECOVERY_APPROVAL_SHA256",
                        recovery.digest(case.approval_path.read_bytes()))
    monkeypatch.setattr(publisher, "START_SHA256",
                        recovery.digest(paths["recovery_start"].read_bytes()))
    monkeypatch.setattr(publisher, "TERMINAL_SHA256",
                        recovery.digest(paths["recovery_terminal"].read_bytes()))
    monkeypatch.setattr(publisher, "RECOVERY_AUDIT_SHA256",
                        recovery.digest(case.audit_output.read_bytes()))
    monkeypatch.setattr(publisher, "ATTEMPT_ID", start["attempt_id"])
    chain = publisher._verify_chain(paths)
    bindings = publisher.expected_publication_bindings(paths, chain)
    approval_record = {"schema_version": 1,
                       "status": "APPROVED_SINGLE_RECOVERED_PILOT_CANONICAL_PUBLICATION",
                       "approved_by": "researcher", "source": "direct user message in this chat",
                       "statement": publisher.approval_statement(bindings),
                       "bindings": bindings}
    approval.write_bytes(recovery._record_bytes(approval_record))
    return case, paths, bindings


def _unchanged(case):
    assert {p.name: p.read_bytes() for p in case.stage.iterdir()} == case.original


def test_complete_synthetic_publication_and_sidecar(publication_case):
    case, paths, bindings = publication_case
    outcome = publisher.publish_pilot(recovery.UNIT_ID)
    assert outcome["state"] == "COMMITTED"
    assert set(p.name for p in paths["canonical"].iterdir()) == set(recovery.AUDIT_FILES) | {
        "independent-audit.json"}
    assert all((paths["canonical"] / name).read_bytes() == case.original[name]
               for name in recovery.AUDIT_FILES)
    envelope = json.loads(case.audit_output.read_bytes())
    assert json.loads((paths["canonical"] / "independent-audit.json").read_bytes()) == \
        envelope["independent_audit"]["audit_evidence"]
    finding = auditor.audit_unit(
        paths["canonical"], case.unit, case.record.T, case.record.context,
        case.manifest_raw,
        expected_provenance_sha256=json.loads(case.original["receipt.json"])["unit_provenance_sha256"],
        expected_approval_sha256=recovery.ORIGINAL_APPROVAL_SHA256,
        expected_environment={"synthetic_reference": True},
        reference_oracle=case.truth, reference_identity={"synthetic_reference": True},
        validation_candidates=case.candidates, require_audit_evidence=True)
    assert finding["verdict"] == "PASS" and finding["condition_count"] == 4
    assert json.loads((paths["provenance"] / "start.json").read_bytes())["state"] == "STARTED"
    assert json.loads((paths["provenance"] / "prepared.json").read_bytes())["state"] == "PREPARED"
    assert publisher.verify_published_pilot(recovery.UNIT_ID)["state"] == "COMMITTED"
    assert bindings["canonical_independent_audit_sha256"] == sha256(
        (paths["canonical"] / "independent-audit.json").read_bytes()).hexdigest()
    _unchanged(case)
    with pytest.raises((ConfigurationError, FileExistsError)):
        publisher.publish_pilot(recovery.UNIT_ID)


@pytest.mark.parametrize("target,mutation", [
    ("recovery_terminal", "missing"),
    ("recovery_terminal", "fail"),
    ("recovery_terminal", "pending"),
    ("recovery_terminal", "attempt"),
    ("recovery_terminal", "audit_hash"),
    ("recovery_start", "attempt"),
    ("recovery_audit", "receipt_hash"),
    ("recovery_audit", "verdict"),
    ("recovery_approval", "missing"),
    ("stage_receipt", "alter"),
    ("stage_artifact", "alter"),
    ("stage_diagnostic", "alter"),
])
def test_corrupt_chain_rejected_before_publication(publication_case, target, mutation):
    case, paths, _ = publication_case
    if target == "recovery_terminal" and mutation == "missing":
        paths[target].unlink()
    elif target == "recovery_approval" and mutation == "missing":
        paths[target].unlink()
    elif target.startswith("stage_"):
        name = {"stage_receipt": "receipt.json", "stage_artifact": "result.json",
                "stage_diagnostic": "independent-audit-failure.json"}[target]
        (case.stage / name).write_bytes(b"forged\n")
    else:
        record = json.loads(paths[target].read_bytes())
        if mutation == "fail":
            record["state"] = "FAIL"
        elif mutation == "pending":
            record["state"] = "STARTED"
        elif mutation == "attempt":
            record["attempt_id"] = "wrong"
        elif mutation == "audit_hash":
            record["details"]["audit_output_sha256"] = "0" * 64
        elif mutation == "receipt_hash":
            record["independent_audit"]["audit_evidence"]["receipt_sha256"] = "0" * 64
        elif mutation == "verdict":
            record["verdict"] = "FAIL"
        # Recovery records are mode 0400 and create-only. Replace a disposable
        # synthetic file to model a malicious or corrupt evidence substitution.
        paths[target].unlink()
        paths[target].write_bytes(recovery._record_bytes(record))
    with pytest.raises((ConfigurationError, FileNotFoundError)):
        publisher.publish_pilot(recovery.UNIT_ID)
    assert not paths["canonical"].exists()
    assert not paths["provenance"].exists()


def test_missing_and_stale_separate_approval(publication_case):
    case, paths, _ = publication_case
    paths["approval"].unlink()
    with pytest.raises((ConfigurationError, FileNotFoundError)):
        publisher.publish_pilot(recovery.UNIT_ID)
    assert not paths["provenance"].exists()
    paths["approval"].write_bytes(recovery._record_bytes({"status": "stale"}))
    with pytest.raises(ConfigurationError):
        publisher.publish_pilot(recovery.UNIT_ID)
    assert not paths["canonical"].exists()
    _unchanged(case)


def test_existing_canonical_is_never_overwritten(publication_case):
    case, paths, _ = publication_case
    paths["canonical"].mkdir()
    sentinel = paths["canonical"] / "sentinel"
    sentinel.write_bytes(b"keep me")
    with pytest.raises(ConfigurationError):
        publisher.publish_pilot(recovery.UNIT_ID)
    assert sentinel.read_bytes() == b"keep me"
    assert not paths["provenance"].exists()
    _unchanged(case)


def test_interrupted_attempt_and_missing_commit_fail_closed(publication_case, monkeypatch):
    case, paths, _ = publication_case
    def interrupt(*_args):
        raise RuntimeError("synthetic interruption before atomic rename")
    monkeypatch.setattr(publisher.output_store.FinalOutputStore, "publish", interrupt)
    with pytest.raises(RuntimeError, match="synthetic interruption"):
        publisher.publish_pilot(recovery.UNIT_ID)
    assert not paths["canonical"].exists()
    assert (paths["provenance"] / "start.json").exists()
    assert (paths["provenance"] / "prepared.json").exists()
    assert not (paths["provenance"] / "committed.json").exists()
    with pytest.raises(ConfigurationError):
        publisher.publish_pilot(recovery.UNIT_ID)
    with pytest.raises((ConfigurationError, FileNotFoundError)):
        publisher.verify_published_pilot(recovery.UNIT_ID)
    _unchanged(case)


def test_crash_after_canonical_rename_is_not_committed(publication_case, monkeypatch):
    case, paths, _ = publication_case
    real_create = publisher._create_record
    def interrupt_commit(directory, name, value):
        if name == "committed.json":
            raise RuntimeError("synthetic power loss before commit")
        return real_create(directory, name, value)
    monkeypatch.setattr(publisher, "_create_record", interrupt_commit)
    with pytest.raises(RuntimeError, match="synthetic power loss"):
        publisher.publish_pilot(recovery.UNIT_ID)
    assert paths["canonical"].is_dir()
    assert (paths["provenance"] / "prepared.json").is_file()
    assert not (paths["provenance"] / "committed.json").exists()
    with pytest.raises((ConfigurationError, FileNotFoundError)):
        publisher.verify_published_pilot(recovery.UNIT_ID)
    with pytest.raises(ConfigurationError):
        publisher.publish_pilot(recovery.UNIT_ID)
    _unchanged(case)


def test_failed_start_persistence_blocks_retry(publication_case, monkeypatch):
    case, paths, _ = publication_case
    real_create = publisher._create_record
    def fail_start(directory, name, value):
        if name == "start.json":
            raise RuntimeError("synthetic persistence failure")
        return real_create(directory, name, value)
    monkeypatch.setattr(publisher, "_create_record", fail_start)
    with pytest.raises(RuntimeError, match="synthetic persistence failure"):
        publisher.publish_pilot(recovery.UNIT_ID)
    assert paths["provenance"].is_dir()
    assert not paths["canonical"].exists()
    with pytest.raises(ConfigurationError):
        publisher.publish_pilot(recovery.UNIT_ID)
    _unchanged(case)


def test_canonical_substitution_and_extra_file_fail_consumer_gate(publication_case):
    case, paths, _ = publication_case
    publisher.publish_pilot(recovery.UNIT_ID)
    extra = paths["canonical"] / "unapproved.json"
    extra.write_bytes(b"{}\n")
    with pytest.raises(ConfigurationError):
        publisher.verify_published_pilot(recovery.UNIT_ID)
    extra.unlink()
    sidecar = paths["canonical"] / "independent-audit.json"
    sidecar.unlink()
    sidecar.write_bytes(b"{}\n")
    with pytest.raises(ConfigurationError):
        publisher.verify_published_pilot(recovery.UNIT_ID)
    _unchanged(case)


def test_redirected_original_stage_rejected(publication_case):
    case, paths, _ = publication_case
    relocated = case.stage.with_name("relocated-synthetic-stage")
    case.stage.rename(relocated)
    case.stage.symlink_to(relocated, target_is_directory=True)
    with pytest.raises(ConfigurationError):
        publisher.publish_pilot(recovery.UNIT_ID)
    assert not paths["canonical"].exists()
    assert not paths["provenance"].exists()


def test_missing_or_forged_provenance_fails_closed(publication_case):
    case, paths, _ = publication_case
    publisher.publish_pilot(recovery.UNIT_ID)
    committed = paths["provenance"] / "committed.json"
    original = committed.read_bytes()
    committed.unlink()
    with pytest.raises((ConfigurationError, FileNotFoundError)):
        publisher.verify_published_pilot(recovery.UNIT_ID)
    committed.write_bytes(original.replace(b'"COMMITTED"', b'"FORGED"'))
    with pytest.raises(ConfigurationError):
        publisher.verify_published_pilot(recovery.UNIT_ID)
    _unchanged(case)


def test_other_unit_and_no_execution_imports(publication_case):
    case, paths, _ = publication_case
    with pytest.raises(ConfigurationError):
        publisher.publish_pilot("other-unit")
    source = Path(publisher.__file__).read_text()
    assert "resolve_c_subject" not in source
    assert "CProgramTrustedOracle" not in source
    assert "revised_final_execution_worker" not in source
    assert not paths["canonical"].exists()
    _unchanged(case)

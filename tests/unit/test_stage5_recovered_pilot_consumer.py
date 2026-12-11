"""Synthetic, disposable tests of the official recovered-pilot consumer."""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil

import pytest

from string_isonoise.exceptions import ConfigurationError
from tools.stage5 import publish_recovered_final_pilot as publisher
from tools.stage5 import read_recovered_final_pilot as consumer
from tools.stage5 import recover_revised_final_pilot_audit as recovery
from tools.stage5 import revised_final_output_store as output_store

from test_stage5_recovered_pilot_publication import publication_case
from test_stage5_revised_final_audit_recovery import integrated_recovery


def _replace(path: Path, raw: bytes) -> None:
    """Substitute only a disposable synthetic file, including mode-0400 records."""
    path.unlink()
    path.write_bytes(raw)


def _published(publication_case):
    case, paths, _ = publication_case
    publisher.publish_pilot(recovery.UNIT_ID)
    return case, paths


def test_committed_synthetic_pilot_is_officially_consumable(publication_case):
    case, paths = _published(publication_case)
    saved = consumer.load_verified_recovered_pilot(recovery.UNIT_ID)
    result = json.loads(case.original["result.json"])
    assert saved["classification"] == "VERIFIED_PUBLISHED_RECOVERED_PILOT"
    assert saved["publication_state"] == "COMMITTED"
    assert saved["original_prepublication_audit"] == "FAILED"
    assert saved["separately_authorized_recovery_audit"] == "PASS"
    assert saved["full_grid_primary_status"] == "INCONCLUSIVE"
    assert saved["scientific_result"] == result
    assert set(saved["scientific_result"]["recovery"]) == {"NC", "RND", "SISON", "FULL"}
    assert saved["independent_audit"]["verdict"] == "PASS"
    assert saved["publication_provenance"]["state"] == "COMMITTED"
    assert saved["provenance_sha256"]["recovery_terminal_pass"] == publisher.TERMINAL_SHA256
    assert {p.name: p.read_bytes() for p in case.stage.iterdir()} == case.original
    assert set(saved["canonical_files_sha256"]) == {p.name for p in paths["canonical"].iterdir()}


@pytest.mark.parametrize("remaining", ["started", "prepared", "no_terminal"])
def test_visible_canonical_without_complete_commit_is_rejected(publication_case, remaining):
    case, paths = _published(publication_case)
    provenance = paths["provenance"]
    (provenance / "committed.json").unlink()
    if remaining == "started":
        (provenance / "prepared.json").unlink()
    elif remaining == "no_terminal":
        (provenance / "start.json").unlink()
    assert paths["canonical"].is_dir()
    with pytest.raises((ConfigurationError, FileNotFoundError)):
        consumer.load_verified_recovered_pilot(recovery.UNIT_ID)
    assert {p.name: p.read_bytes() for p in case.stage.iterdir()} == case.original


def test_actual_interruption_after_rename_is_rejected(publication_case, monkeypatch):
    case, paths, _ = publication_case
    create_record = publisher._create_record
    def interrupt_commit(directory, name, value):
        if name == "committed.json":
            raise RuntimeError("synthetic interruption after canonical rename")
        return create_record(directory, name, value)
    monkeypatch.setattr(publisher, "_create_record", interrupt_commit)
    with pytest.raises(RuntimeError, match="interruption after canonical rename"):
        publisher.publish_pilot(recovery.UNIT_ID)
    assert paths["canonical"].is_dir()
    assert (paths["provenance"] / "prepared.json").is_file()
    assert not (paths["provenance"] / "committed.json").exists()
    with pytest.raises((ConfigurationError, FileNotFoundError)):
        consumer.load_verified_recovered_pilot(recovery.UNIT_ID)
    assert {p.name: p.read_bytes() for p in case.stage.iterdir()} == case.original


@pytest.mark.parametrize("state", ["missing", "FAIL", "STARTED"])
def test_recovery_audit_pass_cannot_replace_terminal_pass(publication_case, state):
    _, paths = _published(publication_case)
    terminal = paths["recovery_terminal"]
    saved = json.loads(terminal.read_bytes())
    terminal.unlink()
    if state != "missing":
        saved["state"] = state
        terminal.write_bytes(recovery._record_bytes(saved))
    assert json.loads(paths["recovery_audit"].read_bytes())["verdict"] == "PASS"
    with pytest.raises((ConfigurationError, FileNotFoundError)):
        consumer.load_verified_recovered_pilot(recovery.UNIT_ID)


def test_forged_publication_commit_is_rejected(publication_case):
    _, paths = _published(publication_case)
    commit = paths["provenance"] / "committed.json"
    saved = json.loads(commit.read_bytes())
    saved["prepared_sha256"] = "0" * 64
    _replace(commit, recovery._record_bytes(saved))
    with pytest.raises(ConfigurationError):
        consumer.load_verified_recovered_pilot(recovery.UNIT_ID)


@pytest.mark.parametrize("name", ["result.json", "independent-audit.json"])
def test_changed_canonical_evidence_is_rejected(publication_case, name):
    _, paths = _published(publication_case)
    _replace(paths["canonical"] / name, b"{}\n")
    with pytest.raises(ConfigurationError):
        consumer.load_verified_recovered_pilot(recovery.UNIT_ID)


@pytest.mark.parametrize("change", ["missing", "extra"])
def test_changed_canonical_membership_is_rejected(publication_case, change):
    _, paths = _published(publication_case)
    if change == "missing":
        (paths["canonical"] / "NC.jsonl").unlink()
    else:
        (paths["canonical"] / "extra.json").write_bytes(b"{}\n")
    with pytest.raises(ConfigurationError):
        consumer.load_verified_recovered_pilot(recovery.UNIT_ID)


@pytest.mark.parametrize("target", ["stage", "publication_approval", "recovery_approval"])
def test_changed_source_or_approval_is_rejected(publication_case, target):
    _, paths = _published(publication_case)
    path = (paths["stage"] / "result.json") if target == "stage" else paths[
        "approval" if target == "publication_approval" else "recovery_approval"]
    _replace(path, b"{}\n")
    with pytest.raises((ConfigurationError, FileNotFoundError)):
        consumer.load_verified_recovered_pilot(recovery.UNIT_ID)


def test_wrong_unit_is_rejected_before_file_access(publication_case, monkeypatch):
    def forbidden(_unit):
        pytest.fail("publication verifier reached for an unapproved unit")
    monkeypatch.setattr(publisher, "verify_published_pilot", forbidden)
    with pytest.raises(ConfigurationError):
        consumer.load_verified_recovered_pilot("another-unit")


@pytest.mark.parametrize("replacement", ["symlink", "new_directory"])
def test_redirected_or_replaced_canonical_directory_is_rejected(publication_case, replacement):
    _, paths = _published(publication_case)
    original = paths["canonical"].with_name("displaced-synthetic-canonical")
    paths["canonical"].rename(original)
    if replacement == "symlink":
        paths["canonical"].symlink_to(original, target_is_directory=True)
    else:
        shutil.copytree(original, paths["canonical"])
    with pytest.raises(ConfigurationError):
        consumer.load_verified_recovered_pilot(recovery.UNIT_ID)


def test_low_level_directory_fd_is_not_official_publication(publication_case):
    _, paths = _published(publication_case)
    (paths["provenance"] / "committed.json").unlink()
    with output_store.FinalOutputStore(paths["root"], paths["output"]) as store:
        fd = store.open_existing(recovery.UNIT_ID)
        try:
            assert isinstance(fd, int)  # Existence only, no verified-result object.
        finally:
            os.close(fd)
    with pytest.raises((ConfigurationError, FileNotFoundError)):
        consumer.load_verified_recovered_pilot(recovery.UNIT_ID)


def test_post_gate_file_replacement_is_detected(publication_case, monkeypatch):
    _, paths = _published(publication_case)
    original_gate = publisher.verify_published_pilot
    calls = 0
    def change_after_first_gate(unit_id):
        nonlocal calls
        result = original_gate(unit_id)
        calls += 1
        if calls == 1:
            _replace(paths["canonical"] / "result.json", b"{}\n")
        return result
    monkeypatch.setattr(publisher, "verify_published_pilot", change_after_first_gate)
    with pytest.raises(ConfigurationError):
        consumer.load_verified_recovered_pilot(recovery.UNIT_ID)


def test_replacement_after_second_gate_is_detected_by_final_read(publication_case, monkeypatch):
    _, paths = _published(publication_case)
    original_gate = publisher.verify_published_pilot
    calls = 0
    def change_after_second_gate(unit_id):
        nonlocal calls
        result = original_gate(unit_id)
        calls += 1
        if calls == 2:
            _replace(paths["canonical"] / "settings.json", b"{}\n")
        return result
    monkeypatch.setattr(publisher, "verify_published_pilot", change_after_second_gate)
    with pytest.raises(ConfigurationError):
        consumer.load_verified_recovered_pilot(recovery.UNIT_ID)


def test_consumer_has_no_execution_or_publication_entry_point():
    source = Path(consumer.__file__).read_text()
    assert "resolve_c_subject" not in source
    assert "CProgramTrustedOracle" not in source
    assert "revised_final_execution_worker" not in source
    assert "publish_pilot(" not in source
    assert "load_verified_recovered_pilot" in source

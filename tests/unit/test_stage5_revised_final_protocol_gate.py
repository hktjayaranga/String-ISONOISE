"""Metadata-only tests for the reserved-final protocol gate; no final subjects run."""

from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from string_isonoise.configuration import load_config
from string_isonoise.exceptions import ConfigurationError
from tools.stage5 import revised_final_protocol_gate as gate


@pytest.fixture(scope="module")
def metadata():
    return load_config(gate.SUBJECTS)


@pytest.fixture
def proposal(metadata):
    return gate.approved_configuration(metadata["final_subjects"])


def test_pinned_protocol_approval_and_metadata(metadata, proposal):
    for path, expected in ((gate.PROTOCOL, gate.PROTOCOL_SHA256),
                           (gate.APPROVAL, gate.APPROVAL_SHA256),
                           (gate.DEVELOPMENT_FREEZE, gate.DEVELOPMENT_FREEZE_SHA256),
                           (gate.DEVELOPMENT_APPROVAL, gate.DEVELOPMENT_APPROVAL_SHA256),
                           (gate.SUBJECTS, gate.SUBJECTS_SHA256)):
        assert gate._file_sha256(path) == expected
    approval = gate._regular_json(gate.APPROVAL)
    gate.validate_approval_record(approval)
    assert hashlib.sha256(approval["statement"].encode()).hexdigest() == gate.APPROVAL_STATEMENT_SHA256
    assert gate.validate_subject_metadata(metadata) == metadata["final_subjects"]
    assert gate._load_verified_subjects(
        gate._verified_bytes(gate.SUBJECTS, gate.SUBJECTS_SHA256)) == metadata
    assert gate.validate_proposed_configuration(proposal, metadata) == 3960
    assert len(proposal["seeds"]) == proposal["repetitions"] == 30
    assert proposal["seeds"] == [101 * i for i in range(1, 31)]


def test_gate_reuses_development_freeze_validator(monkeypatch):
    calls = []

    def validated():
        calls.append("validated")
        return {"verdict": "PASS", "sha256": gate.DEVELOPMENT_FREEZE_SHA256,
                "parameters": {"N": 30, "D": 22}}

    monkeypatch.setattr(gate.development_freeze, "validate_completed_freeze", validated)
    result = gate.check_preparation()
    assert calls == ["validated"]
    assert result["planned_unit_keys_checked"] == 3960
    assert result["final_execution_adapter"] == "NOT_IMPLEMENTED"
    assert result["reserved_final_execution"] == "NOT_AUTHORIZED"
    assert result["final_specific_code_identity"] == "NOT_BOUND"


def _validated_development_freeze():
    return {"verdict": "PASS", "sha256": gate.DEVELOPMENT_FREEZE_SHA256,
            "parameters": {"N": 30, "D": 22}}


def test_approval_is_parsed_from_the_hashed_snapshot(monkeypatch):
    """A later path read must not replace the approval bytes already checked."""
    original_read_text = Path.read_text
    changed = json.loads(gate.APPROVAL.read_text())
    changed["status"] = "APPROVED_FINAL_EXECUTION"
    later_bytes = json.dumps(changed)
    later_reads = []

    def changed_after_hash(path, *args, **kwargs):
        if path == gate.APPROVAL:
            later_reads.append(path)
            return later_bytes
        return original_read_text(path, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", changed_after_hash)
    monkeypatch.setattr(gate.development_freeze, "validate_completed_freeze",
                        _validated_development_freeze)
    assert gate.require_final_protocol_approval()[1] == 3960
    assert later_reads == []


def test_subjects_are_parsed_from_the_hashed_snapshot(monkeypatch):
    """The allocation parser must use the approved bytes, not a later path read."""
    original_read_text = Path.read_text
    later_reads = []

    def changed_after_hash(path, *args, **kwargs):
        if path == gate.SUBJECTS:
            later_reads.append(path)
            return "benchmark_type: Mixed\nfinal_subjects: []\n"
        return original_read_text(path, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", changed_after_hash)
    monkeypatch.setattr(gate.development_freeze, "validate_completed_freeze",
                        _validated_development_freeze)
    assert gate.require_final_protocol_approval()[1] == 3960
    assert later_reads == []


@pytest.mark.parametrize("target", ["APPROVAL", "SUBJECTS"])
def test_gate_rejects_changed_approval_or_allocation_bytes(tmp_path, monkeypatch, target):
    """Check the production gate, not only its hash helper, with altered evidence."""
    monkeypatch.setattr(gate, "ROOT", tmp_path)
    for name, relative in (("PROTOCOL", gate.PROTOCOL_REL), ("APPROVAL", gate.APPROVAL_REL),
                           ("DEVELOPMENT_FREEZE", gate.DEVELOPMENT_FREEZE_REL),
                           ("DEVELOPMENT_APPROVAL", gate.DEVELOPMENT_APPROVAL_REL),
                           ("SUBJECTS", gate.SUBJECTS_REL)):
        original = getattr(gate, name)
        copied = tmp_path / relative
        copied.parent.mkdir(parents=True, exist_ok=True)
        copied.write_bytes(original.read_bytes())
        monkeypatch.setattr(gate, name, copied)
    changed = getattr(gate, target)
    changed.write_bytes(changed.read_bytes() + b"\n")
    monkeypatch.setattr(gate.development_freeze, "validate_completed_freeze",
                        lambda: pytest.fail("development validation ran after changed evidence"))
    with pytest.raises(ConfigurationError, match="identity changed"):
        gate.check_preparation()


@pytest.mark.parametrize("target", ["protocol", "approval", "freeze", "freeze_approval", "subjects"])
def test_modified_or_missing_pinned_evidence_rejected(tmp_path, target):
    path, expected = {
        "protocol": (gate.PROTOCOL, gate.PROTOCOL_SHA256),
        "approval": (gate.APPROVAL, gate.APPROVAL_SHA256),
        "freeze": (gate.DEVELOPMENT_FREEZE, gate.DEVELOPMENT_FREEZE_SHA256),
        "freeze_approval": (gate.DEVELOPMENT_APPROVAL, gate.DEVELOPMENT_APPROVAL_SHA256),
        "subjects": (gate.SUBJECTS, gate.SUBJECTS_SHA256),
    }[target]
    changed = tmp_path / path.name
    changed.write_bytes(path.read_bytes() + b"\n")
    with pytest.raises(ConfigurationError, match="identity changed"):
        gate._require_hash(changed, expected)
    with pytest.raises(ConfigurationError, match="Missing or unsafe"):
        gate._require_hash(tmp_path / "absent.json", expected)


def test_unsafe_symlink_and_duplicate_json_keys_rejected(tmp_path):
    linked = tmp_path / "linked.json"
    linked.symlink_to(gate.APPROVAL)
    with pytest.raises(ConfigurationError, match="Missing or unsafe"):
        gate._regular_json(linked)
    duplicated = tmp_path / "duplicated.json"
    duplicated.write_text('{"source":"a","source":"b"}')
    with pytest.raises(ConfigurationError, match="Duplicate JSON key"):
        gate._regular_json(duplicated)
    nonfinite = tmp_path / "nonfinite.json"
    nonfinite.write_text('{"value": NaN}')
    with pytest.raises(ConfigurationError, match="Nonfinite JSON value"):
        gate._regular_json(nonfinite)


@pytest.mark.parametrize("change", [
    lambda r: r.pop("source"),
    lambda r: r.update(source="inferred from prior work"),
    lambda r: r.update(approved_by="software agent"),
    lambda r: r.update(statement="I approve everything"),
    lambda r: r.update(status="APPROVED_FINAL_EXECUTION"),
    lambda r: r["scopes"].append("reserved_final_execution"),
    lambda r: r["bindings"].update(approved_protocol_sha256="0" * 64),
    lambda r: r["bindings"].update(development_parameter_freeze_sha256="0" * 64),
    lambda r: r["bindings"].update(development_parameters={"N": 20, "D": 15}),
    lambda r: r.update(launch_authorized=True),
])
def test_missing_malformed_or_expanded_approval_rejected(change):
    record = gate._regular_json(gate.APPROVAL)
    change(record)
    with pytest.raises(ConfigurationError):
        gate.validate_approval_record(record)


@pytest.mark.parametrize("result", [
    None,
    {"verdict": "FAIL", "sha256": gate.DEVELOPMENT_FREEZE_SHA256,
     "parameters": {"N": 30, "D": 22}},
    {"verdict": "PASS", "sha256": "0" * 64,
     "parameters": {"N": 30, "D": 22}},
    {"verdict": "PASS", "sha256": gate.DEVELOPMENT_FREEZE_SHA256,
     "parameters": {"N": 10, "D": 7}},
])
def test_invalid_development_freeze_validator_result_fails_closed(monkeypatch, result):
    monkeypatch.setattr(gate.development_freeze, "validate_completed_freeze",
                        lambda: result)
    with pytest.raises(ConfigurationError, match="did not validate"):
        gate.require_final_protocol_approval()


def test_changed_scientific_source_identity_rejected(monkeypatch):
    monkeypatch.setattr(gate, "source_identity", lambda: "0" * 64)
    monkeypatch.setattr(gate.development_freeze, "validate_completed_freeze",
                        lambda: pytest.fail("freeze validator ran after source changed"))
    with pytest.raises(ConfigurationError, match="source identity changed"):
        gate.require_final_protocol_approval()


def _replace_both_baseline_paths(metadata):
    subject = metadata["final_subjects"][0]
    metadata["runs"][subject][0]["evidence"] = "other-baseline"
    metadata["subject_bindings"][subject]["evidence"] = "other-baseline"


@pytest.mark.parametrize("change", [
    lambda m: m["final_subjects"].pop(),
    lambda m: m["final_subjects"].__setitem__(0, m["final_subjects"][1]),
    lambda m: m["final_subjects"].__setitem__(0, "codeflaws:substituted"),
    lambda m: m["final_subjects"].__setitem__(0, m["pilot_subjects"][0]),
    lambda m: m["runs"].__setitem__(m["final_subjects"][0], []),
    lambda m: m["runs"][m["final_subjects"][0]].append(deepcopy(m["runs"][m["final_subjects"][0]][0])),
    lambda m: m["runs"][m["final_subjects"][0]][0].update(evidence="other-baseline"),
    _replace_both_baseline_paths,
    lambda m: m["subject_bindings"][m["final_subjects"][0]].update(benchmark_type="IntroClass"),
    lambda m: m["subject_bindings"][m["final_subjects"][0]].update(c_kill_grace_seconds=3),
])
def test_wrong_subject_allocation_or_bound_baseline_rejected(metadata, change):
    changed = deepcopy(metadata)
    change(changed)
    with pytest.raises(ConfigurationError):
        gate.validate_subject_metadata(changed)


@pytest.mark.parametrize("change", [
    lambda c: c.update(N=31),
    lambda c: c.update(D=21),
    lambda c: c["final_subjects"].pop(),
    lambda c: c["final_subjects"].__setitem__(0, c["final_subjects"][1]),
    lambda c: c["final_subjects"].__setitem__(0, "other-subject"),
    lambda c: c["seeds"].pop(),
    lambda c: c["seeds"].__setitem__(1, c["seeds"][0]),
    lambda c: c["seeds"].reverse(),
    lambda c: c["seeds"].__setitem__(0, 102),
    lambda c: c.update(repetitions=31),
    lambda c: c.update(planned_units=118800),
    lambda c: c["noise_rates"].__setitem__(0, 0.30),
    lambda c: c.update(whole_unit_timeout_seconds=600),
    lambda c: c.update(oracle_execution_timeout_seconds=3),
    lambda c: c.update(c_kill_grace_seconds=3),
    lambda c: c.update(conditions=["NC", "RND", "SISON"]),
    lambda c: c.update(approved_protocol_sha256="0" * 64),
    lambda c: c.update(protocol_approval_sha256="0" * 64),
    lambda c: c.update(development_parameter_freeze_sha256="0" * 64),
    lambda c: c.update(development_scientific_source_identity="0" * 64),
    lambda c: c.update(launch_authorized=True),
    lambda c: c.update(N=True),
])
def test_wrong_proposed_configuration_rejected(metadata, proposal, change):
    change(proposal)
    with pytest.raises(ConfigurationError):
        gate.validate_proposed_configuration(proposal, metadata)


def test_missing_authorization_fails_before_configuration_check(monkeypatch):
    monkeypatch.setattr(gate, "APPROVAL", gate.ROOT / "docs/protocol-records/nonexistent-approval.json")
    monkeypatch.setattr(gate.development_freeze, "validate_completed_freeze",
                        lambda: pytest.fail("freeze validator ran with missing approval"))
    with pytest.raises(ConfigurationError):
        gate.check_preparation()


def test_unimplemented_final_runner_never_launches(monkeypatch, capsys):
    monkeypatch.setattr(gate, "check_preparation",
                        lambda config=None: {"status": "PROTOCOL_VALIDATED_CONFIGURATION_READY",
                                             "reserved_final_execution": "NOT_AUTHORIZED"})
    monkeypatch.setattr(subprocess, "Popen", lambda *a, **k: pytest.fail("worker launched"))
    monkeypatch.setattr(os, "system", lambda *a, **k: pytest.fail("command launched"))
    assert gate.main(["run-final"]) == 2
    row = json.loads(capsys.readouterr().out)
    assert row["status"] == "NOT_IMPLEMENTED"
    assert row["reserved_final_execution"] == "NOT_AUTHORIZED"


def test_unapproved_action_fails_closed(monkeypatch, capsys):
    monkeypatch.setattr(gate, "check_preparation",
                        lambda config=None: (_ for _ in ()).throw(ConfigurationError("approval missing")))
    assert gate.main(["run-final"]) == 2
    assert json.loads(capsys.readouterr().out)["status"] == "NOT_AUTHORIZED"


@pytest.mark.parametrize("flag", ["-O", "-OO"])
def test_optimized_python_rejected_before_freeze_validation(flag):
    command = [sys.executable, flag, "-c", "from tools.stage5.revised_final_protocol_gate "
               "import require_final_protocol_approval; require_final_protocol_approval()"]
    result = subprocess.run(command, cwd=gate.ROOT,
                            env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONPATH": "src:."},
                            capture_output=True, text=True, check=False)
    assert result.returncode != 0
    assert "Optimized Python is not approved" in result.stderr

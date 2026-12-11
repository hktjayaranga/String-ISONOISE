"""Read-only saved-evidence and synthetic publication checks for the revised freeze."""

from copy import deepcopy
import json
import os
import subprocess
import sys

import pytest

from string_isonoise.configuration import load_config
from string_isonoise.exceptions import ConfigurationError
from string_isonoise.stage4.common import digest
from tools.stage5 import postrun_analysis as postrun
from tools.stage5 import postrun_selection_optimized as optimized
from tools.stage5 import revised_development_parameter_freeze as freeze
from tools.stage5 import revised_selection


@pytest.fixture(scope="module")
def saved():
    return (json.loads(freeze.REPORT.read_text()), json.loads(freeze.AUDIT.read_text()),
            json.loads(freeze.PLAN.read_text()), load_config(freeze.SUBJECTS),
            load_config(freeze.POLICY))


def test_saved_development_decision_and_cautions_without_reconstruction(saved):
    assert freeze.verify_decision_evidence(*saved) == freeze.CAUTIONS
    report = saved[0]
    selected = next(r for r in report["matched_ranking"] if (r["N"], r["D"]) == (30, 22))
    assert selected["balanced_detection"]["f1"] == freeze.SELECTED_F1
    assert selected["balanced_actual_trusted_queries"] == freeze.SELECTED_QUERIES
    assert digest(freeze.REPORT) == freeze.EXPECTED["selection_report_sha256"]
    assert digest(freeze.AUDIT) == freeze.EXPECTED["scientific_audit_sha256"]


@pytest.mark.parametrize("change", [
    lambda r: r.update(selected_candidate={"N": 10, "D": 7}),
    lambda r: r.update(status="INCONCLUSIVE"),
    lambda r: r["matched_ranking"][0]["balanced_detection"].update(f1=0.0),
    lambda r: r["matched_ranking"][0].update(balanced_actual_trusted_queries=0.0),
    lambda r: r.update(near_ties=[]),
    lambda r: r.update(common_case_count=107),
])
def test_altered_selection_report_rejected(saved, change):
    data = deepcopy(saved)
    change(data[0])
    with pytest.raises(ConfigurationError):
        freeze.verify_decision_evidence(*data)


@pytest.mark.parametrize("change", [
    lambda a: a["rows"][0]["detection"].update(f1=0.0),
    lambda a: a["rows"][0]["query"]["SISON"].update(trusted_relabelling_queries=999),
    lambda a: a["rows"][0].update(subject="reserved-final:unknown"),
    lambda a: (next(r for r in a["rows"] if (r["N"], r["D"]) == (30, 22))
               ["recovery"]["SISON"].update(one_class_collapse=True)),
    lambda a: next(r for r in a["rows"] if (r["N"], r["D"]) == (30, 22)
                   and r["subject"].startswith("introclass:checksum/")).update(realized_eligible_rate=0.9),
])
def test_altered_scientific_audit_rejected(saved, change):
    data = deepcopy(saved)
    change(data[1])
    with pytest.raises(ConfigurationError):
        freeze.verify_decision_evidence(*data)


def _prior():
    return {
        "scientific_source_identity": freeze.EXPECTED["scientific_source_identity"],
        "scientific_audit_sha256": freeze.EXPECTED["scientific_audit_sha256"],
        "selection_evidence_freeze_sha256": freeze.EXPECTED["selection_evidence_freeze_sha256"],
        "selection_policy_sha256": freeze.EXPECTED["selection_policy_sha256"],
        "optimized_code_sha256": freeze.EXPECTED["optimized_code_sha256"],
        "preparation_freeze_sha256": "0ad9776569eca72788c585708409f6b01720fd680f735c52674e93a0a4eb1ba0",
        "plan_sha256": "b767fa1b690e0b73b4ad06967c102e21f687877822425e38e09460b07d02cb7b",
        "receipt_index_sha256": "8bc7eb7911efd67734243f3fc1fb4b8b2477edd90c6aa20cc066fd96df359af3",
        "p1_approval_sha256": "edbe17e6edb820c7d78f9d37de2dd24f62b584ff1a0c186efe944b64d634ad58",
        "p2_approval_sha256": "f180752652f128e4a89f77d90ec964f8cfe9f3df3fa53e496372c58042e54b7a",
        "p3_approval_sha256": "5965b4db4fc3b0e2c14108228cd2e16b7c427703be14e43d806ca0894b0a2328",
        "combined_approval_sha256": "02e70520523deb0d5e073a23388939d4ce68d622a82c539502f76760074b8809",
        "analysis_approval_sha256": "e8545eb0cb3b97933ed38f0ba981545b3f2a48d749e6d3c20cb4e75d92b4770f",
        "selection_binding_approval_sha256": "595ba35f72e3e15f6470bede715912c7e79996c453aac211ce56e36656f65910",
        "existing_report_approval_sha256": "b2a024a723e72e5eeb7d6d8a1040d4a04f2b3fe54736680e81f704cc0a40e839",
    }


@pytest.mark.parametrize("target", ["REPORT", "AUDIT", "POLICY", "SELECTION_FREEZE", "APPROVAL"])
def test_changed_bound_evidence_rejected_before_approval(monkeypatch, tmp_path, target):
    monkeypatch.setattr(optimized, "require_approval", _prior)
    path = tmp_path / "changed.json"
    path.write_text("{}\n")
    if target == "SELECTION_FREEZE":
        monkeypatch.setattr(postrun, target, path)
    elif target == "APPROVAL":
        monkeypatch.setattr(optimized, target, path)
    else:
        monkeypatch.setattr(freeze, target, path)
    with pytest.raises(ConfigurationError, match="evidence changed"):
        freeze.current_bindings()


def test_wrong_researcher_approval_location_rejected_before_binding(monkeypatch, tmp_path):
    monkeypatch.setattr(freeze, "APPROVAL", tmp_path / "alternative-approval.json")
    monkeypatch.setattr(optimized, "require_approval",
                        lambda: pytest.fail("production binding ran with wrong approval path"))
    with pytest.raises(ConfigurationError, match="reviewed contract"):
        freeze.current_bindings()


def _approval(bindings):
    return {
        "schema_version": 1,
        "status": "APPROVED_REVISED_STAGE5_DEVELOPMENT_PARAMETER_FREEZE_ONLY",
        "approved_by": "researcher",
        "source": "direct user message in this chat",
        "statement": freeze.approval_statement(bindings),
        "scopes": ["create_one_revised_stage5_development_parameter_freeze"],
        "bindings": deepcopy(bindings),
    }


def _synthetic_publication(monkeypatch, tmp_path):
    contract = {**freeze.CONTRACT, "output": "development-parameter-freeze.json",
                "approval": "researcher-approval.json"}
    monkeypatch.setattr(freeze, "ROOT", tmp_path)
    monkeypatch.setattr(freeze, "BASE", tmp_path)
    monkeypatch.setattr(freeze, "CONTRACT", contract)
    monkeypatch.setattr(freeze, "OUTPUT", tmp_path / contract["output"])
    monkeypatch.setattr(freeze, "APPROVAL", tmp_path / contract["approval"])
    bindings = {**_prior(),
                "development_freeze_writer_sha256": "a" * 64,
                "development_freeze_contract_sha256": freeze.contract_sha256(),
                "development_freeze_output": contract["output"],
                "selection_report_sha256": freeze.EXPECTED["selection_report_sha256"],
                "optimized_approval_sha256": freeze.EXPECTED["optimized_approval_sha256"],
                "selected_candidate": freeze.SELECTED,
                "balanced_detection_f1": freeze.SELECTED_F1,
                "balanced_actual_trusted_queries": freeze.SELECTED_QUERIES,
                "cautions": freeze.CAUTIONS}
    monkeypatch.setattr(freeze, "current_bindings", lambda: deepcopy(bindings))
    return bindings


def test_missing_approval_fails_before_publication(monkeypatch, tmp_path):
    _synthetic_publication(monkeypatch, tmp_path)
    with pytest.raises(ConfigurationError, match="Missing or unsafe frozen evidence"):
        freeze.create_development_freeze()
    assert not freeze.OUTPUT.exists()


@pytest.mark.parametrize("mutation", [
    lambda a: a.update(statement="not the researcher statement"),
    lambda a: a["bindings"].update(selection_report_sha256="0" * 64),
    lambda a: a["bindings"].update(development_freeze_writer_sha256="0" * 64),
    lambda a: a["bindings"].update(development_freeze_contract_sha256="0" * 64),
    lambda a: a["bindings"].update(p1_approval_sha256="0" * 64),
    lambda a: a["bindings"].update(analysis_approval_sha256="0" * 64),
    lambda a: a["bindings"].update(optimized_approval_sha256="0" * 64),
    lambda a: a["scopes"].append("reserved_final"),
    lambda a: a.update(status="APPROVED_HISTORICAL_PARAMETER_FREEZE"),
])
def test_altered_researcher_approval_rejected(monkeypatch, tmp_path, mutation):
    bindings = _synthetic_publication(monkeypatch, tmp_path)
    record = _approval(bindings)
    mutation(record)
    freeze.APPROVAL.write_text(json.dumps(record))
    with pytest.raises(ConfigurationError, match="mismatched development parameter-freeze approval"):
        freeze.create_development_freeze()
    assert not freeze.OUTPUT.exists()


def test_synthetic_create_only_and_read_only_validator(monkeypatch, tmp_path):
    bindings = _synthetic_publication(monkeypatch, tmp_path)
    freeze.APPROVAL.write_text(json.dumps(_approval(bindings)))
    protected = {p: digest(p) for p in (freeze.REPORT, freeze.AUDIT, postrun.SELECTION_FREEZE)}
    record = freeze.create_development_freeze()
    assert record["parameters"] == {"N": 30, "D": 22}
    assert set(record) == set(freeze.FIELDS)
    assert record["cautions"] == freeze.CAUTIONS
    assert record["researcher_approval_sha256"] == digest(freeze.APPROVAL)
    assert freeze.validate_completed_freeze()["verdict"] == "PASS"
    assert not list(tmp_path.glob(".development-parameter-freeze-staging-*"))
    initial = digest(freeze.OUTPUT)
    with pytest.raises(FileExistsError):
        freeze.create_development_freeze()
    assert digest(freeze.OUTPUT) == initial
    assert protected == {p: digest(p) for p in protected}


def test_standalone_validator_rejects_changed_or_staged_freeze(monkeypatch, tmp_path):
    bindings = _synthetic_publication(monkeypatch, tmp_path)
    freeze.APPROVAL.write_text(json.dumps(_approval(bindings)))
    freeze.create_development_freeze()
    staging = tmp_path / ".development-parameter-freeze-staging-interrupted"
    staging.write_text("interrupted\n")
    with pytest.raises(ConfigurationError, match="staging evidence"):
        freeze.validate_completed_freeze()
    staging.unlink()
    altered = json.loads(freeze.OUTPUT.read_text())
    altered["parameters"] = {"N": 10, "D": 7}
    freeze.OUTPUT.write_text(json.dumps(altered))
    with pytest.raises(ConfigurationError, match="differs from approved evidence"):
        freeze.validate_completed_freeze()


@pytest.mark.parametrize("failure", [OSError("link failed"), KeyboardInterrupt()])
def test_failed_publication_keeps_staging_and_no_official_freeze(monkeypatch, tmp_path, failure):
    bindings = _synthetic_publication(monkeypatch, tmp_path)
    freeze.APPROVAL.write_text(json.dumps(_approval(bindings)))
    monkeypatch.setattr(freeze.os, "link", lambda *_: (_ for _ in ()).throw(failure))
    with pytest.raises(type(failure)):
        freeze.create_development_freeze()
    assert not freeze.OUTPUT.exists()
    assert len(list(tmp_path.glob(".development-parameter-freeze-staging-*"))) == 1
    with pytest.raises(ConfigurationError, match="staging evidence"):
        freeze.create_development_freeze()


def test_no_selector_auditor_or_experiment_worker_called(monkeypatch, tmp_path):
    bindings = _synthetic_publication(monkeypatch, tmp_path)
    freeze.APPROVAL.write_text(json.dumps(_approval(bindings)))
    monkeypatch.setattr(revised_selection, "select_official",
                        lambda: pytest.fail("selection calculation launched"))
    monkeypatch.setattr(postrun, "audit_postrun_official",
                        lambda *_: pytest.fail("independent reconstruction launched"))
    monkeypatch.setattr(subprocess, "Popen", lambda *_a, **_k: pytest.fail("worker launched"))
    assert freeze.create_development_freeze()["parameters"] == freeze.SELECTED


@pytest.mark.parametrize("flag", ["-O", "-OO"])
def test_optimized_python_rejected_before_output(flag, tmp_path):
    command = ("from tools.stage5 import revised_development_parameter_freeze as f; "
               "f.current_bindings()")
    prior = (freeze.OUTPUT.exists(), digest(freeze.OUTPUT) if freeze.OUTPUT.is_file() else None)
    run = subprocess.run([sys.executable, flag, "-c", command],
                         capture_output=True, text=True,
                         env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
    assert run.returncode != 0
    assert "requires Python assertions" in run.stderr
    assert (freeze.OUTPUT.exists(), digest(freeze.OUTPUT) if freeze.OUTPUT.is_file() else None) == prior

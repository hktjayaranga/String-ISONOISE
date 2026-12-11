"""Synthetic tests for the additive, authorization-gated report writer."""

from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from string_isonoise.exceptions import ConfigurationError
from string_isonoise.stage4.common import digest
from tools.stage5 import postrun_analysis as postrun
from tools.stage5 import postrun_selection_report as writer
from tools.stage5 import revised_selection
from tools.stage5.audit_revised_selection import audit_selection


def _synthetic_selection():
    units, rows = [], []
    for n, d, f1, queries in ((10, 0, .8, 4), (20, 15, .795, 2)):
        for subject in ("quixbugs:dev0", "quixbugs:dev1"):
            for rate in (.05, .1, .2):
                for seed in (101, 202, 303):
                    unit = {"N": n, "D": d, "subject_key": subject,
                            "rate": rate, "seed": seed, "benchmark_type": "QuixBugs"}
                    row = {"N": n, "D": d, "subject": subject, "rate": rate,
                           "seed": seed, "benchmark": "QuixBugs", "outcome": "completed",
                           "noise_sha256": f"noise-{subject}-{rate}-{seed}",
                           "detection": {"precision": f1, "recall": f1, "f1": f1},
                           "query": {"SISON": {"trusted_relabelling_queries": queries}},
                           "runtime_seconds": 1.0}
                    units.append(unit)
                    rows.append(row)
    report = revised_selection.select(units, rows, synthetic_test_only=True,
                                      provenance={"postrun": {"synthetic": True}})
    summary = audit_selection(units, rows, report, revised_selection.load_policy(),
                              synthetic_test_only=True)
    assert summary["verdict"] == "PASS"
    assert report["selected_candidate"] == {"N": 20, "D": 15}
    return units, rows, report, summary


def _approval(bindings):
    return {"schema_version": 1,
            "status": "APPROVED_STAGE5_POSTRUN_SELECTION_REPORT_ONLY",
            "approved_by": "researcher", "source": "direct user message in this chat",
            "statement": writer.approval_statement(bindings),
            "scopes": ["create_one_verified_revised_development_selection_report"],
        "bindings": deepcopy(bindings)}


def test_contract_and_original_report_schema_are_unchanged():
    units, rows, report, summary = _synthetic_selection()
    assert summary["status"] == report["status"]
    assert report["near_ties"] == [{"N": 10, "D": 0}, {"N": 20, "D": 15}]
    assert len(report["matched_ranking"]) == 2
    assert report["matched_ranking"][0]["balanced_actual_trusted_queries"] == 4
    assert report["matched_ranking"][1]["balanced_actual_trusted_queries"] == 2
    assert report["provenance"] == {"postrun": {"synthetic": True}}
    assert writer.CONTRACT["output"].endswith("/selection-report.json")
    assert set(report) == set(writer.REPORT_FIELDS)
    assert len(writer.contract_sha256()) == 64
    assert len(units) == len(rows) == 36


def test_actual_protected_hashes_and_current_binding_without_selection(monkeypatch):
    frozen = json.loads(postrun.SELECTION_FREEZE.read_text())["postrun"]
    monkeypatch.setattr(postrun, "require_selection_binding", lambda: frozen)
    bindings = writer.current_bindings()
    assert bindings["writer_code_sha256"] == digest(Path(writer.__file__))
    assert bindings["postrun_code_sha256"] == writer.EXPECTED["postrun_code_sha256"]
    assert bindings["scientific_audit_sha256"] == writer.EXPECTED["scientific_audit_sha256"]
    assert bindings["selection_evidence_freeze_sha256"] == writer.EXPECTED["selection_evidence_freeze_sha256"]
    assert bindings["receipt_index_sha256"] == postrun.ORIGINAL_SHA256["receipt_index"]
    assert bindings["selection_policy_sha256"] == digest(revised_selection.POLICY_PATH)
    assert bindings["report_contract_sha256"] == writer.contract_sha256()


def test_wrong_output_identity_rejected_before_authorization(monkeypatch, tmp_path):
    monkeypatch.setattr(writer, "REPORT", tmp_path / "unapproved-report.json")
    monkeypatch.setattr(postrun, "require_selection_binding",
                        lambda: pytest.fail("authorization ran with wrong output"))
    with pytest.raises(ConfigurationError, match="output differs"):
        writer.current_bindings()


@pytest.mark.parametrize("change", [
    lambda r: r.update(statement="unapproved"),
    lambda r: r["bindings"].update(writer_code_sha256="0" * 64),
    lambda r: r["bindings"].update(report_contract_sha256="0" * 64),
    lambda r: r["bindings"].update(scientific_audit_sha256="0" * 64),
    lambda r: r["bindings"].update(selection_evidence_freeze_sha256="0" * 64),
    lambda r: r["bindings"].update(postrun_code_sha256="0" * 64),
    lambda r: r["scopes"].append("reserved_final"),
    lambda r: r.update(status="APPROVED_REVISED_STAGE5_PROTOCOL"),
])
def test_approval_rejects_altered_record(change):
    bindings = {"writer_code_sha256": "a" * 64,
                "report_contract_sha256": "b" * 64,
                "selection_evidence_freeze_sha256": "c" * 64,
                "scientific_audit_sha256": "d" * 64}
    record = _approval(bindings)
    writer.validate_approval(record, bindings)
    change(record)
    with pytest.raises(ConfigurationError, match="selection-report approval"):
        writer.validate_approval(record, bindings)


def test_missing_approval_rejects_before_calculation(monkeypatch, tmp_path):
    monkeypatch.setattr(writer, "current_bindings", lambda: {"synthetic": True})
    monkeypatch.setattr(writer, "APPROVAL", tmp_path / "missing.json")
    monkeypatch.setattr(writer, "REPORT", tmp_path / "selection-report.json")
    monkeypatch.setattr(postrun, "select_postrun_official",
                        lambda: pytest.fail("selection ran without writer approval"))
    with pytest.raises(ConfigurationError, match="PENDING_POSTRUN_SELECTION_REPORT"):
        writer.create_selection_report()
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("name", ["scientific_audit_sha256", "selection_evidence_freeze_sha256",
                                   "postrun_code_sha256", "selection_binding_approval_sha256",
                                   "analysis_approval_sha256"])
def test_altered_protected_identity_rejected(monkeypatch, tmp_path, name):
    frozen = json.loads(postrun.SELECTION_FREEZE.read_text())["postrun"]
    monkeypatch.setattr(postrun, "require_selection_binding", lambda: frozen)
    path = tmp_path / name
    path.write_text("altered\n")
    target = {"scientific_audit_sha256": "AUDIT",
              "selection_evidence_freeze_sha256": "SELECTION_FREEZE",
              "postrun_code_sha256": "__file__",
              "selection_binding_approval_sha256": "SELECTION_APPROVAL",
              "analysis_approval_sha256": "ANALYSIS_APPROVAL"}[name]
    monkeypatch.setattr(postrun, target, path)
    with pytest.raises(ConfigurationError, match="Protected selection evidence"):
        writer.current_bindings()


def test_wrong_protocol_and_unauthorized_subject_rejected(monkeypatch, tmp_path):
    frozen = json.loads(postrun.SELECTION_FREEZE.read_text())["postrun"]
    monkeypatch.setattr(postrun, "require_selection_binding", lambda: frozen)
    monkeypatch.setattr(postrun, "REVISED_PROTOCOL", "uncapped-query-matched-v1")
    with pytest.raises(ConfigurationError, match="Wrong revised selection protocol"):
        writer.current_bindings()
    monkeypatch.setattr(postrun, "REVISED_PROTOCOL", "uncapped-query-matched-benchmark-timeout-v2")
    monkeypatch.setattr(writer, "ROOT", tmp_path)
    monkeypatch.setattr(writer, "CONTRACT", {**writer.CONTRACT, "output": "selection-report.json"})
    monkeypatch.setattr(writer, "REPORT", tmp_path / "selection-report.json")
    bindings = writer.current_bindings()
    approval = tmp_path / "approval.json"
    approval.write_text(json.dumps(_approval(bindings)))
    monkeypatch.setattr(writer, "APPROVAL", approval)
    monkeypatch.setattr(postrun, "select_postrun_official",
                        lambda: (_ for _ in ()).throw(ValueError("Reserved-final or unknown subject in plan")))
    with pytest.raises(ValueError, match="Reserved-final"):
        writer.create_selection_report()
    assert not writer.REPORT.exists()


def _synthetic_writer_fixture(monkeypatch, tmp_path):
    units, rows, report, summary = _synthetic_selection()
    bindings = {"writer_code_sha256": "a" * 64,
                "report_contract_sha256": "b" * 64,
                "selection_evidence_freeze_sha256": "c" * 64,
                "scientific_audit_sha256": "d" * 64}
    approval = tmp_path / "approval.json"
    approval.write_text(json.dumps(_approval(bindings)))
    monkeypatch.setattr(writer, "current_bindings", lambda: bindings)
    monkeypatch.setattr(writer, "APPROVAL", approval)
    monkeypatch.setattr(writer, "ROOT", tmp_path)
    monkeypatch.setattr(writer, "CONTRACT", {**writer.CONTRACT, "output": "selection-report.json"})
    monkeypatch.setattr(writer, "REPORT", tmp_path / "selection-report.json")
    monkeypatch.setattr(postrun, "select_postrun_official", lambda: deepcopy(report))

    def independent(candidate):
        assert candidate == report
        checked = audit_selection(units, rows, candidate, revised_selection.load_policy(),
                                  synthetic_test_only=True)
        return {**checked, "planned": 2700, "configurations": 25}

    monkeypatch.setattr(postrun, "audit_postrun_official", independent)
    return report, summary


def test_create_only_report_after_independent_audit(monkeypatch, tmp_path):
    original, summary = _synthetic_writer_fixture(monkeypatch, tmp_path)
    protected = {"audit": digest(postrun.AUDIT),
                 "freeze": digest(postrun.SELECTION_FREEZE),
                 "plan": digest(postrun.ORIGINAL_PATHS["plan"])}
    report = writer.create_selection_report()
    assert report == original
    assert json.loads(writer.REPORT.read_text()) == original
    assert summary["verdict"] == "PASS"
    assert not list(tmp_path.glob(".selection-report-staging-*"))
    before = digest(writer.REPORT)
    with pytest.raises(FileExistsError):
        writer.create_selection_report()
    assert digest(writer.REPORT) == before
    assert protected == {"audit": digest(postrun.AUDIT),
                         "freeze": digest(postrun.SELECTION_FREEZE),
                         "plan": digest(postrun.ORIGINAL_PATHS["plan"])}


def test_synthetic_selection_does_not_start_worker(monkeypatch, tmp_path):
    _synthetic_writer_fixture(monkeypatch, tmp_path)
    monkeypatch.setattr(subprocess, "Popen",
                        lambda *_args, **_kwargs: pytest.fail("experiment worker launched"))
    assert writer.create_selection_report()["selected_candidate"] == {"N": 20, "D": 15}


def test_wrong_report_schema_rejected_before_audit_or_publication(monkeypatch, tmp_path):
    report, _ = _synthetic_writer_fixture(monkeypatch, tmp_path)
    malformed = deepcopy(report)
    malformed["unapproved_field"] = True
    monkeypatch.setattr(postrun, "select_postrun_official", lambda: malformed)
    monkeypatch.setattr(postrun, "audit_postrun_official",
                        lambda _: pytest.fail("auditor accepted wrong schema"))
    with pytest.raises(ConfigurationError, match="invalid report"):
        writer.create_selection_report()
    assert not writer.REPORT.exists()


def test_failed_calculation_and_failed_independent_audit_publish_nothing(monkeypatch, tmp_path):
    _synthetic_writer_fixture(monkeypatch, tmp_path)
    monkeypatch.setattr(postrun, "select_postrun_official",
                        lambda: (_ for _ in ()).throw(RuntimeError("synthetic calculation failure")))
    with pytest.raises(RuntimeError, match="synthetic calculation failure"):
        writer.create_selection_report()
    assert not writer.REPORT.exists()
    monkeypatch.setattr(postrun, "select_postrun_official", lambda: _synthetic_selection()[2])
    monkeypatch.setattr(postrun, "audit_postrun_official",
                        lambda _: (_ for _ in ()).throw(AssertionError("synthetic metric mismatch")))
    with pytest.raises(AssertionError, match="synthetic metric mismatch"):
        writer.create_selection_report()
    assert not writer.REPORT.exists()


def test_changed_approval_during_calculation_rejected(monkeypatch, tmp_path):
    report, _ = _synthetic_writer_fixture(monkeypatch, tmp_path)

    def calculation():
        altered = json.loads(writer.APPROVAL.read_text())
        altered["statement"] = "authorization withdrawn"
        writer.APPROVAL.write_text(json.dumps(altered))
        return deepcopy(report)

    monkeypatch.setattr(postrun, "select_postrun_official", calculation)
    with pytest.raises(ConfigurationError, match="selection-report approval"):
        writer.create_selection_report()
    assert not writer.REPORT.exists()


def test_independent_audit_must_return_full_grid_pass(monkeypatch, tmp_path):
    _synthetic_writer_fixture(monkeypatch, tmp_path)
    monkeypatch.setattr(postrun, "audit_postrun_official",
                        lambda _: {"verdict": "PASS", "planned": 36,
                                   "configurations": 2,
                                   "status": "CANDIDATE_FOR_RESEARCHER_REVIEW"})
    with pytest.raises(ConfigurationError, match="Independent selection audit"):
        writer.create_selection_report()
    assert not writer.REPORT.exists()


def test_interrupted_publication_retains_staging_without_report(monkeypatch, tmp_path):
    _synthetic_writer_fixture(monkeypatch, tmp_path)
    monkeypatch.setattr(writer.os, "link", lambda *_: (_ for _ in ()).throw(KeyboardInterrupt()))
    with pytest.raises(KeyboardInterrupt):
        writer.create_selection_report()
    assert not writer.REPORT.exists()
    staging = list(tmp_path.glob(".selection-report-staging-*"))
    assert len(staging) == 1
    with pytest.raises(ConfigurationError, match="staging evidence"):
        writer.create_selection_report()


@pytest.mark.parametrize(("flags", "optimize_env"), [
    (["-O"], None), (["-OO"], None), ([], "1"),
])
def test_optimized_python_rejected_before_approval_or_artifact(tmp_path, flags, optimize_env):
    script = """
import sys
from pathlib import Path
from string_isonoise.exceptions import ConfigurationError
from tools.stage5 import postrun_selection_report as writer
writer.REPORT = Path(sys.argv[1]) / 'selection-report.json'
writer.APPROVAL = Path(sys.argv[1]) / 'approval.json'
try:
    writer.create_selection_report()
except ConfigurationError as exc:
    if 'requires Python assertions' not in str(exc):
        raise SystemExit(str(exc))
else:
    raise SystemExit('optimized selection was accepted')
if list(writer.REPORT.parent.iterdir()):
    raise SystemExit('optimized selection wrote evidence')
"""
    env = os.environ.copy()
    env.pop("PYTHONOPTIMIZE", None)
    if optimize_env:
        env["PYTHONOPTIMIZE"] = optimize_env
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONPATH"] = os.pathsep.join((str(postrun.ROOT / "src"), str(postrun.ROOT)))
    process = subprocess.run([sys.executable, *flags, "-c", script, str(tmp_path)],
                             env=env, cwd=postrun.ROOT, capture_output=True, text=True)
    assert process.returncode == 0, process.stderr or process.stdout
    assert list(tmp_path.iterdir()) == []


def test_no_real_report_or_new_approval_created():
    assert not writer.REPORT.exists()
    assert not writer.APPROVAL.exists()
    assert digest(postrun.AUDIT) == writer.EXPECTED["scientific_audit_sha256"]
    assert digest(postrun.SELECTION_FREEZE) == writer.EXPECTED["selection_evidence_freeze_sha256"]

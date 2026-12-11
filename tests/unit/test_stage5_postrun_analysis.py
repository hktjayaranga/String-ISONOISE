"""Postrun compatibility and authorization tests; never execute a Stage 5 unit."""

from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import pytest

from string_isonoise.exceptions import ConfigurationError
from string_isonoise.experiment.audited_unit import verify as verify_receipt
from string_isonoise.stage4.common import digest
from tools.stage5 import audit_revised_timeout_900 as original_adapter
from tools.stage5 import postrun_analysis as postrun
from tools.stage5 import revised_selection, revised_timeout_900


def _analysis_record(bindings):
    return {"schema_version": 1,
            "status": "APPROVED_STAGE5_POSTRUN_SCIENTIFIC_ANALYSIS_ONLY",
            "approved_by": "researcher", "source": "direct user message in this chat",
            "statement": postrun.analysis_statement(bindings),
            "scopes": ["reconstruct_revised_development_units",
                       "create_scientific_audit_after_complete_verification"],
            "bindings": bindings}


def _selection_record(bindings):
    return {"schema_version": 1,
            "status": "APPROVED_STAGE5_POSTRUN_SELECTION_EVIDENCE_BINDING",
            "approved_by": "researcher", "source": "direct user message in this chat",
            "statement": postrun.selection_statement(bindings),
            "scopes": ["bind_verified_postrun_scientific_evidence_only"],
            "bindings": bindings}


def _saved_unit(*, c_subject):
    plan = json.loads(postrun.ORIGINAL_PATHS["plan"].read_text())
    return next(unit for unit in plan["units"]
                if (unit["benchmark_type"] != "QuixBugs") == c_subject)


def test_original_campaign_anchors():
    bindings = postrun.current_analysis_bindings()
    assert bindings["receipt_index_sha256"] == postrun.ORIGINAL_SHA256["receipt_index"]
    assert bindings["original_adapter_sha256"] == postrun.ORIGINAL_SHA256["original_adapter"]
    assert bindings["combined_approval_sha256"] == postrun.ORIGINAL_SHA256["combined_approval"]


def test_analysis_approval_requires_exact_statement_scope_and_hashes():
    bindings = postrun.current_analysis_bindings()
    record = _analysis_record(bindings)
    postrun.validate_analysis_approval(record, bindings)
    changes = [
        lambda r: r.update(statement="I reject this package."),
        lambda r: r["scopes"].append("run_experiment"),
        lambda r: r["bindings"].update(postrun_code_sha256="0" * 64),
        lambda r: r["bindings"].update(preparation_freeze_sha256="0" * 64),
        lambda r: r.update(status="APPROVED_REVISED_STAGE5_PROTOCOL"),
    ]
    for change in changes:
        altered = deepcopy(record)
        change(altered)
        with pytest.raises(ConfigurationError, match="postrun analysis approval"):
            postrun.validate_analysis_approval(altered, bindings)


def test_missing_approval_fails_closed_without_writing(monkeypatch, tmp_path):
    monkeypatch.setattr(postrun.noise_policy, "require_approved_preflight", lambda: {"verdict": "PASS"})
    monkeypatch.setattr(postrun, "audit_preparation", lambda **kwargs: {"verdict": "PASS"})
    monkeypatch.setattr(postrun, "current_analysis_bindings", lambda: {"synthetic": "bindings"})
    monkeypatch.setattr(postrun, "ANALYSIS_APPROVAL", tmp_path / "absent.json")
    monkeypatch.setattr(postrun, "AUDIT", tmp_path / "absent-audit.json")
    with pytest.raises(ConfigurationError, match="PENDING_POSTRUN_ANALYSIS"):
        postrun.create_scientific_audit()
    assert list(tmp_path.iterdir()) == []


def test_original_production_gate_failure_is_not_bypassed(monkeypatch):
    def reject():
        raise ConfigurationError("original combined authorization failed")

    monkeypatch.setattr(postrun.noise_policy, "require_approved_preflight", reject)
    monkeypatch.setattr(postrun, "audit_preparation", lambda **kwargs: pytest.fail("preparation proceeded"))
    with pytest.raises(ConfigurationError, match="original combined authorization failed"):
        postrun.require_analysis_approval()


def test_changed_original_source_is_not_rebound(monkeypatch):
    monkeypatch.setattr(postrun, "source_identity", lambda: "0" * 64)
    with pytest.raises(ConfigurationError, match="Scientific source identity changed"):
        postrun.current_analysis_bindings()


@pytest.mark.parametrize(("flags", "optimize_env"), [
    (["-O"], None), (["-OO"], None), ([], "1"),
], ids=["python-O", "python-OO", "PYTHONOPTIMIZE-1"])
def test_optimized_python_rejects_all_scientific_entry_points_before_writing(tmp_path, flags, optimize_env):
    script = """
import sys
from pathlib import Path
from string_isonoise.exceptions import ConfigurationError
from tools.stage5 import postrun_analysis as postrun

postrun.AUDIT = Path(sys.argv[1]) / 'scientific-audit.json'
def unexpected_gate():
    raise RuntimeError('authorization gate reached before optimization check')
postrun.require_analysis_approval = unexpected_gate
postrun.require_selection_binding = unexpected_gate
calls = (
    postrun.create_scientific_audit,
    postrun.load_postrun_official_evidence,
    lambda: postrun.corrected_scientific_auditor(protocol_version=postrun.REVISED_PROTOCOL),
    postrun.select_postrun_official,
    lambda: postrun.audit_postrun_official({}),
)
for call in calls:
    try:
        call()
    except ConfigurationError as error:
        if 'requires Python assertions' not in str(error):
            raise SystemExit(f'wrong rejection: {error}')
    else:
        raise SystemExit('optimized scientific entry point was accepted')
if list(postrun.AUDIT.parent.iterdir()):
    raise SystemExit('optimized run wrote an audit artifact')
print('five optimized entry points rejected before authorization')
"""
    environment = os.environ.copy()
    environment.pop("PYTHONOPTIMIZE", None)
    if optimize_env is not None:
        environment["PYTHONOPTIMIZE"] = optimize_env
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    environment["PYTHONPATH"] = os.pathsep.join((str(postrun.ROOT / "src"), str(postrun.ROOT)))
    process = subprocess.run(
        [sys.executable, *flags, "-c", script, str(tmp_path)],
        cwd=postrun.ROOT, env=environment, capture_output=True, text=True, check=False,
    )
    assert process.returncode == 0, process.stderr or process.stdout
    assert process.stdout.strip() == "five optimized entry points rejected before authorization"
    assert list(tmp_path.iterdir()) == []


def test_compatibility_restores_only_loader_tag_and_rejects_wrong_protocol(monkeypatch):
    monkeypatch.setattr(postrun, "require_analysis_approval", lambda: {"synthetic": "approved"})
    seen = []
    auditor = SimpleNamespace(load_training=lambda settings: seen.append(settings) or "training")
    monkeypatch.setattr(postrun, "_ORIGINAL_FACTORY", lambda **kwargs: auditor)
    monkeypatch.setattr(revised_timeout_900, "check_revised_settings", lambda settings, policy: seen.append(settings))
    monkeypatch.setattr(postrun.noise_policy, "require_approved_preflight", lambda settings: seen.append(settings))
    corrected = postrun.corrected_scientific_auditor(protocol_version=postrun.REVISED_PROTOCOL)
    compatibility = {"protocol_version": postrun.LEGACY_PROTOCOL, "source_sha256": "synthetic"}
    assert corrected.load_training(compatibility) == "training"
    assert compatibility["protocol_version"] == postrun.LEGACY_PROTOCOL
    assert len(seen) == 3 and all(item["protocol_version"] == postrun.REVISED_PROTOCOL for item in seen)
    with pytest.raises(ConfigurationError, match="compatibility settings"):
        corrected.load_training({"protocol_version": postrun.REVISED_PROTOCOL})
    with pytest.raises(ConfigurationError, match="revised development protocol"):
        postrun.corrected_scientific_auditor(protocol_version=postrun.LEGACY_PROTOCOL)


@pytest.mark.parametrize("c_subject", [True, False])
def test_saved_revised_unit_reconstructs_without_worker_or_artifact_writes(monkeypatch, c_subject):
    unit = _saved_unit(c_subject=c_subject)
    output = Path(unit["unit_output"])
    protected = {name: digest(output / name) for name in
                 ("receipt.json", "result.json", "trace.json")}
    monkeypatch.setattr(postrun, "require_analysis_approval", lambda: {"synthetic": "test-only"})
    original_popen = subprocess.Popen

    def reject_worker(*args, **kwargs):
        # platform.platform() may query the CPU name through this read-only command.
        if args and args[0] == ["uname", "-p"]:
            return original_popen(*args, **kwargs)
        pytest.fail("experiment worker launched")

    monkeypatch.setattr(subprocess, "Popen", reject_worker)
    auditor = postrun.corrected_scientific_auditor(protocol_version=postrun.REVISED_PROTOCOL)
    row = auditor.audit_unit(unit, {}, {}, {})
    result = json.loads((output / "result.json").read_text())
    assert row["outcome"] == "completed"
    assert row["detection"] == result["detection"]
    assert row["query"] == result["query"]
    assert row["recovery"] == result["recovery"]
    assert protected == {name: digest(output / name) for name in protected}


@pytest.mark.parametrize("metric", ["query", "recovery"])
def test_in_memory_recorded_metric_disagreement_is_rejected(monkeypatch, metric):
    unit = _saved_unit(c_subject=False)
    output = Path(unit["unit_output"])
    protected = {name: digest(output / name) for name in
                 ("receipt.json", "result.json", "trace.json")}
    monkeypatch.setattr(postrun, "require_analysis_approval", lambda: {"synthetic": "test-only"})
    auditor = postrun.corrected_scientific_auditor(protocol_version=postrun.REVISED_PROTOCOL)
    original_verify = auditor.verify

    def altered_result(*args):
        result = deepcopy(original_verify(*args))
        if metric == "query":
            result["query"]["SISON"]["trusted_relabelling_queries"] += 1
        else:
            accuracy = result["recovery"]["NC"]["accuracy"]
            result["recovery"]["NC"]["accuracy"] = 0.0 if accuracy != 0.0 else 1.0
        return result

    auditor.verify = altered_result
    with pytest.raises(AssertionError):
        auditor.audit_unit(unit, {}, {}, {})
    assert protected == {name: digest(output / name) for name in protected}


@pytest.mark.parametrize("change", [
    {"protocol_version": "uncapped-query-matched-v1"},
    {"protocol_version": "unapproved-protocol"},
    {"source_sha256": "0" * 64},
    {"whole_unit_timeout_seconds": 600},
    {"unit_output": "/tmp/unapproved-stage5-output"},
    {"oracle_execution_timeout_seconds": 3},
])
def test_saved_c_rejects_wrong_frozen_identity(monkeypatch, change):
    monkeypatch.setattr(postrun, "require_analysis_approval", lambda: {"synthetic": "test-only"})
    unit = {**_saved_unit(c_subject=True), **change}
    auditor = postrun.corrected_scientific_auditor(protocol_version=postrun.REVISED_PROTOCOL)
    with pytest.raises((ConfigurationError, AssertionError)):
        auditor.audit_unit(unit, {}, {}, {})


def test_original_receipt_rejects_wrong_deadline_and_historical_adapter_is_unchanged():
    unit = _saved_unit(c_subject=True)
    with pytest.raises(ConfigurationError, match="timeout changed"):
        verify_receipt(Path(unit["unit_output"]), unit, 600)
    assert original_adapter.scientific_auditor is postrun._ORIGINAL_FACTORY
    assert digest(postrun.ORIGINAL_PATHS["original_adapter"]) == postrun.ORIGINAL_SHA256["original_adapter"]
    assert digest(postrun.ORIGINAL_PATHS["historical_auditor"]) == postrun.ORIGINAL_SHA256["historical_auditor"]


def test_historical_campaign_unit_cannot_enter_postrun_auditor(monkeypatch):
    historical_plan = postrun.ROOT / "results/stage5/g2f600/uncapped-pilot-preparation/experiment-plan.json"
    historical = next(unit for unit in json.loads(historical_plan.read_text())["units"]
                      if unit["benchmark_type"] != "QuixBugs")
    monkeypatch.setattr(postrun, "require_analysis_approval", lambda: {"synthetic": "test-only"})
    auditor = postrun.corrected_scientific_auditor(protocol_version=postrun.REVISED_PROTOCOL)
    with pytest.raises(ConfigurationError, match="Wrong revised scientific protocol"):
        auditor.audit_unit(historical, {}, {}, {})


def test_scoped_factory_restores_after_success_and_exception(monkeypatch):
    monkeypatch.setattr(postrun, "require_selection_binding", lambda: {"synthetic": "bound"})
    original = original_adapter.scientific_auditor

    def fake_loader():
        assert original_adapter.scientific_auditor is postrun.corrected_scientific_auditor
        return [], [], {}, set(), {"mode": "test"}

    monkeypatch.setattr(revised_selection, "load_official_evidence", fake_loader)
    assert postrun.load_postrun_official_evidence()[-1] == {
        "mode": "test", "postrun": {"synthetic": "bound"}}
    assert original_adapter.scientific_auditor is original

    def failing_loader():
        assert original_adapter.scientific_auditor is postrun.corrected_scientific_auditor
        raise RuntimeError("synthetic audit failure")

    monkeypatch.setattr(revised_selection, "load_official_evidence", failing_loader)
    with pytest.raises(RuntimeError, match="synthetic audit failure"):
        postrun.load_postrun_official_evidence()
    assert original_adapter.scientific_auditor is original


def test_selection_binding_requires_second_exact_researcher_decision(monkeypatch, tmp_path):
    authorization = {"analysis_approval_sha256": "a" * 64,
                     "postrun_code_sha256": "b" * 64,
                     "receipt_index_sha256": "c" * 64}
    bindings = {"analysis_approval_sha256": authorization["analysis_approval_sha256"],
                "postrun_code_sha256": authorization["postrun_code_sha256"],
                "scientific_audit_sha256": "d" * 64,
                "receipt_index_sha256": authorization["receipt_index_sha256"],
                "preparation_freeze_sha256": postrun.ORIGINAL_SHA256["preparation_freeze"],
                "plan_sha256": postrun.ORIGINAL_SHA256["plan"],
                "scientific_source_identity": postrun.SOURCE_SHA256}
    monkeypatch.setattr(postrun, "require_analysis_approval", lambda: authorization)
    monkeypatch.setattr(postrun, "selection_bindings", lambda _: bindings)
    approval = tmp_path / "selection-approval.json"
    freeze = tmp_path / "selection-evidence-freeze.json"
    monkeypatch.setattr(postrun, "SELECTION_APPROVAL", approval)
    monkeypatch.setattr(postrun, "SELECTION_FREEZE", freeze)
    source = tmp_path / "source.json"
    source.write_text("{}\n")
    monkeypatch.setattr(postrun, "original_selection_sources", lambda: {"audit": source})
    with pytest.raises(ConfigurationError, match="PENDING_POSTRUN_SELECTION_BINDING"):
        postrun.require_selection_binding()
    approval.write_text(json.dumps(_selection_record(bindings)))
    expected = {"status": "APPROVED_SELECTION_EVIDENCE_BINDING",
                "protocol_version": postrun.REVISED_PROTOCOL,
                "source_sha256": postrun.SOURCE_SHA256,
                "sha256": {"audit": digest(source)},
                "postrun": {**bindings, "selection_approval_sha256": digest(approval)}}
    freeze.write_text(json.dumps(expected))
    assert postrun.require_selection_binding() == expected["postrun"]
    altered = deepcopy(expected)
    altered["postrun"]["postrun_code_sha256"] = "0" * 64
    freeze.write_text(json.dumps(altered))
    with pytest.raises(ConfigurationError, match="freeze differs"):
        postrun.require_selection_binding()
    freeze.write_text(json.dumps(expected))
    changed_approval = _selection_record(bindings)
    changed_approval["statement"] = "I reject this binding."
    approval.write_text(json.dumps(changed_approval))
    with pytest.raises(ConfigurationError, match="selection-evidence approval"):
        postrun.require_selection_binding()


def test_scientific_audit_binding_requires_complete_provenance(monkeypatch, tmp_path):
    audit_path = tmp_path / "synthetic-scientific-audit.json"
    monkeypatch.setattr(postrun, "AUDIT", audit_path)
    authorization = {"analysis_approval_sha256": "a" * 64,
                     "postrun_code_sha256": "b" * 64,
                     "receipt_index_sha256": "c" * 64}
    units = json.loads(postrun.ORIGINAL_PATHS["plan"].read_text())["units"]
    audit = {"verdict": "PASS", "planned": 2700, "checked": 2700,
             "noise_instances": 108, "outcomes": {"completed": 2700},
             "rows": [{"N": u["N"], "D": u["D"], "subject": u["subject_key"],
                       "rate": u["rate"], "seed": u["seed"], "outcome": "completed"}
                      for u in units],
             "postrun_analysis_approval_sha256": authorization["analysis_approval_sha256"],
             "postrun_analysis_code_sha256": authorization["postrun_code_sha256"],
             "receipt_index_sha256": authorization["receipt_index_sha256"],
             "source_sha256": postrun.SOURCE_SHA256,
             "auditor_sha256": postrun.ORIGINAL_SHA256["historical_auditor"]}
    audit_path.write_text(json.dumps(audit))
    assert postrun.selection_bindings(authorization)["scientific_audit_sha256"] == digest(audit_path)
    audit["postrun_analysis_code_sha256"] = "0" * 64
    audit_path.write_text(json.dumps(audit))
    with pytest.raises(ConfigurationError, match="provenance differs"):
        postrun.selection_bindings(authorization)
    audit["postrun_analysis_code_sha256"] = authorization["postrun_code_sha256"]
    audit["rows"].pop()
    audit_path.write_text(json.dumps(audit))
    with pytest.raises(ConfigurationError, match="not complete"):
        postrun.selection_bindings(authorization)
    audit["rows"].append(deepcopy(audit["rows"][0]))
    audit_path.write_text(json.dumps(audit))
    with pytest.raises(ConfigurationError, match="row identities differ"):
        postrun.selection_bindings(authorization)


def test_no_existing_scientific_audit_can_be_overwritten(monkeypatch, tmp_path):
    audit = tmp_path / "scientific-audit.json"
    audit.write_text("original evidence\n")
    monkeypatch.setattr(postrun, "AUDIT", audit)
    monkeypatch.setattr(postrun, "require_analysis_approval", lambda: {"test": "approved"})
    with pytest.raises(FileExistsError):
        postrun.create_scientific_audit()
    assert audit.read_text() == "original evidence\n"

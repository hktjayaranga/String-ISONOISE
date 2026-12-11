"""Synthetic and saved-unit checks for the additive pass-local selection cache."""

from copy import deepcopy
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import threading

import pytest

from string_isonoise.exceptions import ConfigurationError
from string_isonoise.experiment.audited_unit import verify as verify_receipt
from string_isonoise.experiment.runner import source_identity
from string_isonoise.stage4.common import digest
from string_isonoise.stage5 import noise_policy
from tools.stage5 import postrun_analysis as postrun
from tools.stage5 import postrun_selection_optimized as optimized
from tools.stage5 import postrun_selection_report as writer
from tools.stage5 import revised_selection
from tools.stage5.audit_revised_selection import audit_selection


def _synthetic_report():
    units, rows = [], []
    for n, d, f1, queries in ((10, 0, .8, 4), (20, 15, .795, 2)):
        for subject in ("quixbugs:dev0", "quixbugs:dev1"):
            for rate in (.05, .1, .2):
                for seed in (101, 202, 303):
                    units.append({"N": n, "D": d, "subject_key": subject,
                                  "rate": rate, "seed": seed, "benchmark_type": "QuixBugs"})
                    rows.append({"N": n, "D": d, "subject": subject, "rate": rate,
                                 "seed": seed, "benchmark": "QuixBugs", "outcome": "completed",
                                 "noise_sha256": f"noise-{subject}-{rate}-{seed}",
                                 "detection": {"precision": f1, "recall": f1, "f1": f1},
                                 "query": {"SISON": {"trusted_relabelling_queries": queries}},
                                 "runtime_seconds": 1.0})
    report = revised_selection.select(units, rows, synthetic_test_only=True,
                                      provenance={"postrun": {"synthetic": True}})
    summary = audit_selection(units, rows, report, revised_selection.load_policy(),
                              synthetic_test_only=True)
    assert summary["verdict"] == "PASS"
    return units, rows, report, {**summary, "planned": 2700, "configurations": 25}


def _fake_package(monkeypatch):
    state = {"disk": "v1", "original_calls": 0, "unit_checks": [],
             "snapshots": [], "snapshot_sources": [], "bindings": []}
    units = [{"id": number} for number in range(8)]

    def original():
        state["original_calls"] += 1
        return ({"version": state["disk"], "source_call": state["original_calls"]},
                {"units": deepcopy(units)}, {}, {})

    def preflight(settings=None):
        baseline, plan, paths, inputs = noise_policy._verified_inputs()
        assert baseline["version"] == state["disk"]
        if settings is not None:
            if settings not in plan["units"]:
                raise ConfigurationError("unit is not in the approved frozen plan")
            state["unit_checks"].append(settings["id"])
            state["snapshots"].append(baseline)
            state["snapshot_sources"].append(baseline["source_call"])
            baseline["version"] = "mutated local return"  # Must not corrupt next unit.
        return {"verified": True}

    def binding():
        preflight()
        state["bindings"].append(state["disk"])
        return {"disk": state["disk"]}

    monkeypatch.setattr(optimized, "ORIGINAL_VERIFIED_INPUTS", original)
    monkeypatch.setattr(noise_policy, "_verified_inputs", original)
    monkeypatch.setattr(noise_policy, "require_approved_preflight", preflight)
    monkeypatch.setattr(postrun, "require_selection_binding", binding)
    return state, units


def _fake_authorization(monkeypatch, tmp_path):
    bindings = {"optimized_code_sha256": "a" * 64,
                "writer_code_sha256": optimized.EXPECTED["writer_code_sha256"],
                "existing_report_approval_sha256": optimized.EXPECTED["existing_report_approval_sha256"],
                "report_contract_sha256": optimized.EXPECTED["report_contract_sha256"],
                "selection_evidence_freeze_sha256": optimized.EXPECTED["selection_evidence_freeze_sha256"],
                "scientific_audit_sha256": optimized.EXPECTED["scientific_audit_sha256"],
                "attempt_marker": str(tmp_path / "operations/attempt.json")}
    record = {"schema_version": 1,
              "status": "APPROVED_STAGE5_POSTRUN_OPTIMIZED_SELECTION_REPORT_ONLY",
              "approved_by": "researcher", "source": "direct user message in this chat",
              "statement": optimized.approval_statement(bindings),
              "scopes": ["create_one_verified_revised_development_selection_report_with_pass_scoped_preflight_cache"],
              "bindings": deepcopy(bindings)}
    approval = tmp_path / "synthetic-approval.json"
    approval.write_text(json.dumps(record))
    (tmp_path / "operations").mkdir()
    monkeypatch.setattr(optimized, "current_bindings", lambda: deepcopy(bindings))
    monkeypatch.setattr(optimized, "APPROVAL", approval)
    monkeypatch.setattr(optimized, "ATTEMPT_MARKER", tmp_path / "operations/attempt.json")
    monkeypatch.setattr(writer, "ROOT", tmp_path)
    monkeypatch.setattr(writer, "CONTRACT", {**writer.CONTRACT, "output": "selection-report.json"})
    monkeypatch.setattr(writer, "REPORT", tmp_path / "selection-report.json")
    return bindings, record


def test_two_separate_passes_reduce_full_package_calls_and_keep_unit_gates(monkeypatch):
    state, units = _fake_package(monkeypatch)
    for _ in range(2):
        with optimized._pass_scoped_verified_inputs():
            for unit in units:
                noise_policy.require_approved_preflight(unit)
    assert state["original_calls"] == 6  # Before, snapshot, after for each pass.
    assert state["unit_checks"] == list(range(8)) * 2
    assert len({id(item) for item in state["snapshots"][:8]}) == 8
    assert len({id(item) for item in state["snapshots"][8:]}) == 8
    assert len(set(state["snapshot_sources"][:8])) == 1
    assert len(set(state["snapshot_sources"][8:])) == 1
    assert state["snapshot_sources"][0] != state["snapshot_sources"][8]
    assert state["bindings"] == ["v1"] * 4
    assert noise_policy._verified_inputs is optimized.ORIGINAL_VERIFIED_INPUTS


def test_original_and_cached_unit_gate_agree_and_reject_wrong_settings(monkeypatch):
    state, units = _fake_package(monkeypatch)
    baseline = [noise_policy.require_approved_preflight(unit) for unit in units]
    assert state["original_calls"] == 8
    state["original_calls"] = 0
    with optimized._pass_scoped_verified_inputs():
        cached = [noise_policy.require_approved_preflight(unit) for unit in units]
        with pytest.raises(ConfigurationError, match="frozen plan"):
            noise_policy.require_approved_preflight({"id": 99})
    assert cached == baseline
    assert state["original_calls"] == 3
    assert state["unit_checks"] == list(range(8)) * 2


@pytest.mark.parametrize("failure", ["before", "during", "between", "after", "interrupt"])
def test_pass_failures_restore_original_and_reject_changed_evidence(monkeypatch, failure):
    state, units = _fake_package(monkeypatch)
    if failure == "before":
        monkeypatch.setattr(postrun, "require_selection_binding",
                            lambda: (_ for _ in ()).throw(ConfigurationError("stale approval")))
    if failure == "after":
        original = postrun.require_selection_binding
        calls = {"n": 0}

        def changed_after():
            calls["n"] += 1
            if calls["n"] == 2:
                state["disk"] = "v2"
            return original()

        monkeypatch.setattr(postrun, "require_selection_binding", changed_after)
    expected = KeyboardInterrupt if failure == "interrupt" else (ConfigurationError if failure == "before" else RuntimeError)
    if failure in {"between", "after"}:
        expected = ConfigurationError
    with pytest.raises(expected):
        with optimized._pass_scoped_verified_inputs():
            if failure == "between":
                state["disk"] = "v2"
            elif failure == "interrupt":
                raise KeyboardInterrupt()
            elif failure == "during":
                raise RuntimeError("during pass")
            else:
                noise_policy.require_approved_preflight(units[0])
    assert noise_policy._verified_inputs is optimized.ORIGINAL_VERIFIED_INPUTS
    assert not optimized._PASS_LOCK.locked()


def test_current_bindings_retain_original_writer_and_reject_changed_identity(monkeypatch):
    old = {key: value for key, value in optimized.EXPECTED.items()
           if key != "existing_report_approval_sha256"}
    old.update(scientific_source_identity=postrun.SOURCE_SHA256,
               protocol_version=postrun.REVISED_PROTOCOL)
    monkeypatch.setattr(writer, "require_approval", lambda: deepcopy(old))
    bindings = optimized.current_bindings()
    assert bindings["optimized_code_sha256"] == digest(Path(optimized.__file__))
    assert bindings["existing_report_approval_sha256"] == digest(writer.APPROVAL)
    assert bindings["cache_scope"] == optimized.CACHE_SCOPE
    assert bindings["attempt_scope"] == optimized.ATTEMPT_SCOPE
    old["scientific_audit_sha256"] = "0" * 64
    with pytest.raises(ConfigurationError, match="Original report authorization"):
        optimized.current_bindings()


@pytest.mark.parametrize("change", [
    lambda r: r.update(statement="forged"),
    lambda r: r["bindings"].update(optimized_code_sha256="0" * 64),
    lambda r: r["bindings"].update(existing_report_approval_sha256="0" * 64),
    lambda r: r["bindings"].update(scientific_audit_sha256="0" * 64),
    lambda r: r["bindings"].update(selection_evidence_freeze_sha256="0" * 64),
    lambda r: r["scopes"].append("reserved_final"),
    lambda r: r.update(status="self-authorized"),
])
def test_optimized_approval_rejects_tampering(monkeypatch, tmp_path, change):
    bindings, record = _fake_authorization(monkeypatch, tmp_path)
    optimized.validate_approval(record, bindings)
    change(record)
    with pytest.raises(ConfigurationError, match="optimized selection approval"):
        optimized.validate_approval(record, bindings)


def test_missing_approval_rejected_before_attempt_or_selection(monkeypatch, tmp_path):
    _fake_authorization(monkeypatch, tmp_path)
    optimized.APPROVAL.unlink()
    monkeypatch.setattr(postrun, "select_postrun_official",
                        lambda: pytest.fail("selection started without approval"))
    with pytest.raises(ConfigurationError, match="PENDING_OPTIMIZED"):
        optimized.create_selection_report()
    assert not optimized.ATTEMPT_MARKER.exists()
    assert not writer.REPORT.exists()


def test_synthetic_select_and_independent_audit_preserve_report_and_single_use(monkeypatch, tmp_path):
    state, units = _fake_package(monkeypatch)
    _fake_authorization(monkeypatch, tmp_path)
    selected_units, rows, expected, summary = _synthetic_report()
    baseline = revised_selection.select(selected_units, rows, synthetic_test_only=True,
                                        provenance={"postrun": {"synthetic": True}})
    assert baseline == expected

    def selection():
        for unit in units:
            noise_policy.require_approved_preflight(unit)
        return revised_selection.select(selected_units, rows, synthetic_test_only=True,
                                        provenance={"postrun": {"synthetic": True}})

    def independent(report):
        for unit in units:
            noise_policy.require_approved_preflight(unit)
        return {**audit_selection(selected_units, rows, report, revised_selection.load_policy(),
                                  synthetic_test_only=True),
                "planned": 2700, "configurations": 25}

    monkeypatch.setattr(postrun, "select_postrun_official", selection)
    monkeypatch.setattr(postrun, "audit_postrun_official", independent)
    monkeypatch.setattr(subprocess, "Popen",
                        lambda *_a, **_k: pytest.fail("experimental worker launched"))
    actual = optimized.create_selection_report()
    assert actual == expected == json.loads(writer.REPORT.read_text())
    assert set(actual) == set(writer.REPORT_FIELDS)
    assert actual["selected_candidate"] == {"N": 20, "D": 15}
    assert actual["near_ties"] == [{"N": 10, "D": 0}, {"N": 20, "D": 15}]
    assert summary["verdict"] == "PASS"
    assert state["unit_checks"] == list(range(8)) * 2
    assert state["original_calls"] == 6
    assert optimized.ATTEMPT_MARKER.is_file()
    report_hash = digest(writer.REPORT)
    with pytest.raises(FileExistsError):
        optimized.create_selection_report()
    assert digest(writer.REPORT) == report_hash


@pytest.mark.parametrize("failure", ["selection", "independent", "final_gate"])
def test_failed_calculation_or_gate_never_publishes(monkeypatch, tmp_path, failure):
    state, units = _fake_package(monkeypatch)
    _fake_authorization(monkeypatch, tmp_path)
    _, _, report, summary = _synthetic_report()
    if failure == "selection":
        monkeypatch.setattr(postrun, "select_postrun_official",
                            lambda: (_ for _ in ()).throw(RuntimeError("selection failed")))
    else:
        monkeypatch.setattr(postrun, "select_postrun_official", lambda: deepcopy(report))
    if failure == "independent":
        monkeypatch.setattr(postrun, "audit_postrun_official",
                            lambda _: (_ for _ in ()).throw(AssertionError("scientific mismatch")))
    else:
        monkeypatch.setattr(postrun, "audit_postrun_official", lambda _: summary)
    if failure == "final_gate":
        original = optimized.require_approval
        calls = {"n": 0}

        def final_gate():
            calls["n"] += 1
            if calls["n"] == 2:
                raise ConfigurationError("stale final approval")
            return original()

        monkeypatch.setattr(optimized, "require_approval", final_gate)
    with pytest.raises((RuntimeError, AssertionError, ConfigurationError)):
        optimized.create_selection_report()
    assert optimized.ATTEMPT_MARKER.exists()
    assert not writer.REPORT.exists()
    assert noise_policy._verified_inputs is optimized.ORIGINAL_VERIFIED_INPUTS
    with pytest.raises(ConfigurationError, match="already been used"):
        optimized.create_selection_report()


def test_second_pass_requires_fresh_disk_backed_binding(monkeypatch, tmp_path):
    _fake_package(monkeypatch)
    _fake_authorization(monkeypatch, tmp_path)
    _, _, report, _ = _synthetic_report()
    monkeypatch.setattr(postrun, "select_postrun_official", lambda: deepcopy(report))
    monkeypatch.setattr(postrun, "audit_postrun_official",
                        lambda _: pytest.fail("independent pass bypassed failed binding"))
    original_binding = postrun.require_selection_binding
    calls = {"n": 0}

    def binding():
        calls["n"] += 1
        if calls["n"] == 3:  # First pass before/after, then second pass before.
            raise ConfigurationError("changed selection freeze")
        return original_binding()

    monkeypatch.setattr(postrun, "require_selection_binding", binding)
    with pytest.raises(ConfigurationError, match="changed selection freeze"):
        optimized.create_selection_report()
    assert calls["n"] == 3
    assert optimized.ATTEMPT_MARKER.exists()
    assert not writer.REPORT.exists()
    assert noise_policy._verified_inputs is optimized.ORIGINAL_VERIFIED_INPUTS


@pytest.mark.parametrize("existing", ["report", "staging", "marker"])
def test_existing_output_or_attempt_refused_before_calculation(monkeypatch, tmp_path, existing):
    _fake_package(monkeypatch)
    _fake_authorization(monkeypatch, tmp_path)
    if existing == "report":
        writer.REPORT.write_text("preserved")
    elif existing == "staging":
        (tmp_path / ".selection-report-staging-prior").write_text("preserved")
    else:
        optimized.ATTEMPT_MARKER.write_text("preserved")
    monkeypatch.setattr(postrun, "select_postrun_official",
                        lambda: pytest.fail("second selection started"))
    with pytest.raises((FileExistsError, ConfigurationError)):
        optimized.create_selection_report()
    if existing != "marker":
        assert not optimized.ATTEMPT_MARKER.exists()


@pytest.mark.parametrize(("flags", "optimize_env"), [(["-O"], None), (["-OO"], None), ([], "1")])
def test_optimized_python_rejected_before_any_artifact(tmp_path, flags, optimize_env):
    script = """
from pathlib import Path
import sys
from string_isonoise.exceptions import ConfigurationError
from tools.stage5 import postrun_selection_optimized as optimized
optimized.APPROVAL = Path(sys.argv[1]) / 'approval.json'
optimized.ATTEMPT_MARKER = Path(sys.argv[1]) / 'attempt.json'
try:
    optimized.create_selection_report()
except ConfigurationError as exc:
    if 'requires Python assertions' not in str(exc):
        raise SystemExit(str(exc))
else:
    raise SystemExit('optimized execution accepted')
if list(Path(sys.argv[1]).iterdir()):
    raise SystemExit('artifact created before rejection')
"""
    env = os.environ.copy()
    env.pop("PYTHONOPTIMIZE", None)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONPATH"] = "src:."
    if optimize_env:
        env["PYTHONOPTIMIZE"] = optimize_env
    result = subprocess.run([sys.executable, *flags, "-c", script, str(tmp_path)],
                            cwd=postrun.ROOT, env=env, capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr


def test_concurrent_thread_rejected_before_patch(monkeypatch):
    _fake_package(monkeypatch)
    ready, release = threading.Event(), threading.Event()

    def thread_body():
        ready.set()
        release.wait(timeout=10)

    worker = threading.Thread(target=thread_body)
    worker.start()
    try:
        assert ready.wait(timeout=10)
        with pytest.raises(ConfigurationError, match="single-threaded"):
            with optimized._pass_scoped_verified_inputs():
                pytest.fail("concurrent cache activated")
        assert noise_policy._verified_inputs is optimized.ORIGINAL_VERIFIED_INPUTS
    finally:
        release.set()
        worker.join(timeout=10)


def test_thread_started_during_pass_rejected_and_patch_restored(monkeypatch):
    _, units = _fake_package(monkeypatch)
    ready, release = threading.Event(), threading.Event()

    def thread_body():
        ready.set()
        release.wait(timeout=10)

    worker = threading.Thread(target=thread_body)
    with pytest.raises(ConfigurationError, match="single-threaded"):
        with optimized._pass_scoped_verified_inputs():
            worker.start()
            assert ready.wait(timeout=10)
            try:
                noise_policy.require_approved_preflight(units[0])
            finally:
                release.set()
                worker.join(timeout=10)
    assert noise_policy._verified_inputs is optimized.ORIGINAL_VERIFIED_INPUTS


def test_interrupted_publication_preserves_staging_and_attempt(monkeypatch, tmp_path):
    _fake_package(monkeypatch)
    _fake_authorization(monkeypatch, tmp_path)
    _, _, report, summary = _synthetic_report()
    monkeypatch.setattr(postrun, "select_postrun_official", lambda: deepcopy(report))
    monkeypatch.setattr(postrun, "audit_postrun_official", lambda _: summary)
    monkeypatch.setattr(writer.os, "link", lambda *_: (_ for _ in ()).throw(KeyboardInterrupt()))
    with pytest.raises(KeyboardInterrupt):
        optimized.create_selection_report()
    assert not writer.REPORT.exists()
    assert optimized.ATTEMPT_MARKER.exists()
    assert len(list(tmp_path.glob(".selection-report-staging-*"))) == 1
    assert noise_policy._verified_inputs is optimized.ORIGINAL_VERIFIED_INPUTS


def test_saved_c_and_quixbugs_reconstruction_equal_with_cache_and_receipts(tmp_path):
    plan = json.loads(postrun.ORIGINAL_PATHS["plan"].read_text())["units"]
    chosen = [next(unit for unit in plan if unit["benchmark_type"] == family)
              for family in ("Codeflaws", "QuixBugs")]
    baseline_auditor = postrun.corrected_scientific_auditor(protocol_version=postrun.REVISED_PROTOCOL)
    baseline = [baseline_auditor.audit_unit(unit, {}, {}, {}) for unit in chosen]
    with optimized._pass_scoped_verified_inputs():
        cached_auditor = postrun.corrected_scientific_auditor(protocol_version=postrun.REVISED_PROTOCOL)
        cached = [cached_auditor.audit_unit(unit, {}, {}, {}) for unit in chosen]
    assert cached == baseline
    assert [row["outcome"] for row in cached] == ["completed", "completed"]
    for unit in chosen:
        output = Path(unit["unit_output"])
        assert verify_receipt(output, unit, 900)["outcome"] == "completed"
    copy = tmp_path / "copied-unit"
    shutil.copytree(chosen[1]["unit_output"], copy)
    assert verify_receipt(copy, chosen[1], 900)["outcome"] == "completed"
    result = copy / "result.json"
    original_result = result.read_bytes()
    result.write_bytes(original_result + b"\n")
    with pytest.raises(ConfigurationError, match="artifacts/settings/timeout changed"):
        verify_receipt(copy, chosen[1], 900)
    altered_result = json.loads(original_result)
    altered_result["settings"]["seed"] = -1
    result.write_text(json.dumps(altered_result))
    receipt = copy / "receipt.json"
    original_receipt = json.loads(receipt.read_text())
    updated_receipt = deepcopy(original_receipt)
    updated_receipt["artifacts"]["result.json"] = digest(result)
    receipt.write_text(json.dumps(updated_receipt))
    with pytest.raises(ConfigurationError, match="result identity changed"):
        verify_receipt(copy, chosen[1], 900)
    result.write_bytes(original_result)
    copied_manifest = tmp_path / "altered-noise-manifest.json"
    copied_manifest.write_bytes(Path(original_receipt["noise_manifest"]).read_bytes() + b"\n")
    updated_receipt = deepcopy(original_receipt)
    updated_receipt["noise_manifest"] = str(copied_manifest)
    receipt.write_text(json.dumps(updated_receipt))
    with pytest.raises(ConfigurationError, match="noise manifest changed"):
        verify_receipt(copy, chosen[1], 900)


def test_protected_hashes_remain_exact():
    assert source_identity() == postrun.SOURCE_SHA256
    for name, path in postrun.ORIGINAL_PATHS.items():
        assert digest(path) == postrun.ORIGINAL_SHA256[name]
    assert digest(Path(postrun.__file__)) == optimized.EXPECTED["postrun_code_sha256"]
    assert digest(Path(writer.__file__)) == optimized.EXPECTED["writer_code_sha256"]
    assert digest(postrun.AUDIT) == optimized.EXPECTED["scientific_audit_sha256"]
    assert digest(postrun.SELECTION_FREEZE) == optimized.EXPECTED["selection_evidence_freeze_sha256"]
    assert writer.contract_sha256() == optimized.EXPECTED["report_contract_sha256"]
    assert postrun.receipt_index_sha256() == postrun.ORIGINAL_SHA256["receipt_index"]
    assert not writer.REPORT.exists()
    assert not optimized.APPROVAL.exists()

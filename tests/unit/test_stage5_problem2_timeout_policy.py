"""Synthetic checks for the revised executable policy; no benchmark unit runs."""
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
from copy import deepcopy
from types import SimpleNamespace

import pytest

from string_isonoise.configuration import load_config
from string_isonoise.exceptions import ConfigurationError
from string_isonoise.experiment import audited_unit, runner
from string_isonoise.models import Label
from string_isonoise.oracle.trusted_oracle import UnitDeadline, UnitDeadlineExceeded
from string_isonoise.stage4.common import digest
from tools.stage5 import revised_timeout_900 as revised


def test_all_frozen_development_settings_use_family_policy(tmp_path, monkeypatch):
    subjects = load_config(revised.HISTORICAL_SUBJECTS)
    base = load_config(revised.HISTORICAL_CONFIG)
    policy = revised.load_policy()
    # Planning rejects an existing campaign; inspect settings in an empty test namespace.
    output = tmp_path / "revised"
    original_effective = revised.effective_config
    monkeypatch.setattr(revised, "REVISED_OUTPUT", output)
    monkeypatch.setattr(revised, "load_policy", lambda *_args: policy)
    monkeypatch.setattr(revised, "effective_config", lambda cfg, pol: {
        **original_effective(cfg, pol), "output": str(output)})
    units = list(revised.planned_units(subjects, base, policy, base["ND_candidates"]))
    assert len(units) == 2700
    assert len({(u["subject_key"], u["rate"], u["seed"]) for u in units}) == 108
    assert {u["subject_key"] for u in units} == set(subjects["pilot_subjects"])
    assert len(subjects["pilot_subjects"]) == 12
    assert not {u["subject_key"] for u in units} & set(subjects["final_subjects"])
    assert len({(u["N"], u["D"]) for u in units}) == 25
    assert {u["whole_unit_timeout_seconds"] for u in units} == {900}
    assert {u["execution_identity"] for u in units} == {revised.IDENTITY}
    assert {u["protocol_version"] for u in units} == {policy["protocol_version"]}
    sample = {}
    for unit in units:
        family = unit["benchmark_type"]
        assert unit["oracle_execution_timeout_seconds"] == policy["oracle_execution_timeout_seconds"][family]
        if family != "QuixBugs":
            assert unit["c_kill_grace_seconds"] == 2
        sample.setdefault(family, unit)
    for unit in sample.values():
        assert revised.check_revised_settings(unit, policy) == Path(unit["unit_output"])


def test_subject_specific_binding_cannot_override_revised_policy():
    subjects = load_config(revised.HISTORICAL_SUBJECTS)
    changed = deepcopy(subjects)
    key = next(key for key in changed["pilot_subjects"]
               if changed["subject_bindings"][key]["benchmark_type"] == "QuixBugs")
    changed["subject_bindings"][key]["oracle_execution_timeout_seconds"] = None
    with pytest.raises(ConfigurationError, match="unchanged frozen subject allocation"):
        next(revised.planned_units(changed, load_config(revised.HISTORICAL_CONFIG),
                                   revised.load_policy(), [(10, 0)]))


def _revised_settings(tmp_path, family):
    policy = revised.load_policy()
    subjects = load_config(revised.HISTORICAL_SUBJECTS)
    key = next(key for key in subjects["pilot_subjects"]
               if subjects["subject_bindings"][key]["benchmark_type"] == family)
    binding = subjects["subject_bindings"][key]
    identity = dict(subject_key=key, subject=binding["subject"], benchmark_type=family,
                    audited_unit=True, seed=101, whole_unit_timeout_seconds=900,
                    oracle_execution_timeout_seconds=policy["oracle_execution_timeout_seconds"][family],
                    c_kill_grace_seconds=binding.get("c_kill_grace_seconds", 0.1),
                    execution_identity=revised.IDENTITY, protocol_version=policy["protocol_version"],
                    timeout_policy_sha256=digest(revised.POLICY_PATH),
                    subject_timeout_overrides_sha256=digest(revised.REVISED_SUBJECT_OVERRIDES),
                    source_sha256=runner.source_identity())
    output = tmp_path / "raw" / runner.fingerprint(identity)
    return {**identity, "unit_output": str(output)}, policy


@pytest.mark.parametrize("family", ["QuixBugs", "IntroClass", "Codeflaws"])
def test_independent_receipt_gate_rejects_wrong_family_timeout(tmp_path, monkeypatch, family):
    settings, policy = _revised_settings(tmp_path, family)
    monkeypatch.setattr(revised, "REVISED_OUTPUT", tmp_path)
    monkeypatch.setattr(revised, "load_policy", lambda: policy)
    assert revised.check_revised_settings(settings, policy) == Path(settings["unit_output"])
    bad = {**settings, "oracle_execution_timeout_seconds": 2 if family == "QuixBugs" else None}
    with pytest.raises(ConfigurationError, match="Individual executable timeout"):
        revised.verify_revised_unit(bad, policy)
    for change in ({"whole_unit_timeout_seconds": 600},
                   {"execution_identity": "stage5-revised-timeout-900-v1"},
                   {"protocol_version": "uncapped-query-matched-v1"},
                   {"source_sha256": "wrong"}):
        with pytest.raises(ConfigurationError):
            revised.verify_revised_unit({**settings, **change}, policy)
    if family != "QuixBugs":
        with pytest.raises(ConfigurationError, match="kill grace"):
            revised.verify_revised_unit({**settings, "c_kill_grace_seconds": None}, policy)
    with pytest.raises(ConfigurationError, match="subject binding"):
        revised.verify_revised_unit({**settings, "subject_key": "quixbugs:reserved"}, policy)


def test_runtime_rejects_unbounded_oracle_outside_revised_quixbugs(tmp_path):
    settings, _ = _revised_settings(tmp_path, "QuixBugs")
    assert runner.unit_oracle_timeout(settings) is None
    for change in ({"execution_identity": "stage5-revised-timeout-900-v1"},
                   {"benchmark_type": "IntroClass"},
                   {"whole_unit_timeout_seconds": 600},
                   {"audited_unit": False},
                   {"oracle_execution_timeout_seconds": 2}):
        with pytest.raises(ConfigurationError):
            runner.unit_oracle_timeout({**settings, **change})
    for family in ("IntroClass", "Codeflaws"):
        c_settings, _ = _revised_settings(tmp_path, family)
        assert runner.unit_oracle_timeout(c_settings) == 2
        for change in ({"oracle_execution_timeout_seconds": None},
                       {"oracle_execution_timeout_seconds": 3},
                       {"c_kill_grace_seconds": 1}):
            with pytest.raises(ConfigurationError):
                runner.unit_oracle_timeout({**c_settings, **change})
    with pytest.raises(ConfigurationError):
        runner.validation_suite(tmp_path, "is_valid_parenthesization", execution_timeout=None)


def test_short_outer_supervisor_kills_hanging_quixbugs_child_and_receipts_failure(tmp_path, monkeypatch):
    benchmark = tmp_path / "synthetic-python"
    pid_file = tmp_path / "oracle-child.pid"
    for folder, body in (("python_programs",
                          f"import os, subprocess, sys\n"
                          f"descendant = subprocess.Popen([sys.executable, '-c', 'while True: pass'])\n"
                          f"open({str(pid_file)!r}, 'w').write(f'{{os.getpid()}},{{descendant.pid}}')\n"
                          "while True: pass"),
                         ("correct_python_programs", "return s")):
        path = benchmark / folder / "is_valid_parenthesization.py"
        path.parent.mkdir(parents=True)
        path.write_text("def is_valid_parenthesization(s):\n" + "\n".join("    " + line for line in body.splitlines()))
    settings = dict(unit_output=str(tmp_path / "synthetic-unit"), seed=101, audited_unit=True,
                    benchmark=str(benchmark), oracle_execution_timeout_seconds=None,
                    source_sha256=runner.source_identity())
    code = ("import json,sys,pathlib; from string_isonoise.oracle.trusted_oracle import QuixBugsOracle; "
            "from string_isonoise.experiment.audited_unit import worker_deadline; "
            "s=json.loads(pathlib.Path(sys.argv[1]).read_text()); "
            "QuixBugsOracle(pathlib.Path(s['benchmark']), 'is_valid_parenthesization', "
            "timeout_seconds=None, unit_deadline=worker_deadline())(('x',))")
    real_popen = subprocess.Popen
    worker_pid = []
    def start_worker(args, **kw):
        worker = real_popen([sys.executable, "-c", code, args[-1]], **kw)
        worker_pid.append(worker.pid)
        return worker
    monkeypatch.setattr(audited_unit.subprocess, "Popen",
                        start_worker)
    try:
        result = audited_unit.run(settings, 1.5)
        assert pid_file.exists(), "Synthetic oracle child must start before the outer deadline"
        assert result["outcome"] == "timeout"
        assert "label" not in result
        assert audited_unit.verify(Path(settings["unit_output"]), settings, 1.5) == result
        receipt = json.loads((Path(settings["unit_output"]) / "receipt.json").read_text())
        assert receipt["timeout_seconds"] == 1.5
        assert worker_pid and result["worker_exit_code"] is not None
        with pytest.raises(ProcessLookupError):
            os.kill(worker_pid[0], 0)  # Popen.wait reaped the unit worker.
        for pid in map(int, pid_file.read_text().split(",")):
            for _ in range(40):
                status = Path(f"/proc/{pid}/stat")
                if not status.exists() or status.read_text().split()[2] == "Z":
                    break
                time.sleep(0.05)
            else:
                pytest.fail(f"QuixBugs descendant {pid} remained running after unit timeout")
    finally:
        if pid_file.exists():
            for pid in map(int, pid_file.read_text().split(",")):
                try:
                    os.kill(pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass


def test_audited_setting_alone_cannot_authorize_untimed_oracle(tmp_path, monkeypatch):
    monkeypatch.setattr("string_isonoise.stage5.noise_policy.require_approved_preflight", lambda *a: {})
    monkeypatch.delenv(audited_unit._DEADLINE_FD, raising=False)
    monkeypatch.delenv(audited_unit._SUPERVISOR_PID, raising=False)
    settings = dict(oracle_execution_timeout_seconds=None,
                    execution_identity=runner.REVISED_TIMEOUT_EXECUTION_IDENTITY,
                    protocol_version=runner.REVISED_TIMEOUT_PROTOCOL_VERSION,
                    whole_unit_timeout_seconds=900, audited_unit=True,
                    benchmark_type="QuixBugs")
    assert runner.unit_oracle_timeout(settings) is None
    with pytest.raises(ConfigurationError, match="supervisor deadline capability"):
        runner.execute_unit(settings)


def test_untimed_supervisor_requires_matching_finite_budget(tmp_path):
    settings = dict(unit_output=str(tmp_path / "unit"), seed=101,
                    source_sha256=runner.source_identity(),
                    oracle_execution_timeout_seconds=None,
                    whole_unit_timeout_seconds=900)
    with pytest.raises(ConfigurationError, match="finite, matching"):
        audited_unit.run(settings, 901)
    with pytest.raises(ConfigurationError, match="finite, matching"):
        audited_unit.run(settings, 600)


def test_revised_runner_reuses_deadline_for_validation_and_trusted_labels(tmp_path, monkeypatch):
    # Keep this test focused on the shared deadline; P3 has separate gate tests.
    monkeypatch.setattr("string_isonoise.stage5.noise_policy.require_approved_preflight", lambda *a: {})
    deadline = UnitDeadline(time.monotonic() + 10)
    settings = dict(unit_output=str(tmp_path / "unit"), seed=101, subject="is_valid_parenthesization",
                    benchmark=str(tmp_path), benchmark_type="QuixBugs", validation=None,
                    oracle_execution_timeout_seconds=None,
                    execution_identity=runner.REVISED_TIMEOUT_EXECUTION_IDENTITY,
                    protocol_version=runner.REVISED_TIMEOUT_PROTOCOL_VERSION,
                    whole_unit_timeout_seconds=900, audited_unit=True,
                    predicted_set="first_suspicious", mode="pilot", rate=0.2,
                    noise_manifests=str(tmp_path / "noise"), N=10, D=0)
    evidence = SimpleNamespace(T={("a",): Label.FAIL}, metadata={"run_id": "synthetic"})
    context = SimpleNamespace(f=("a",), serialize=lambda _x: None)
    validation = {("a",): Label.FAIL}
    seen = []
    monkeypatch.setattr(runner, "load_training", lambda _settings: (evidence, context))
    monkeypatch.setattr(runner, "validation_suite",
                        lambda *args, **kwargs: (seen.append(kwargs["unit_deadline"]) or validation))
    runner.load_unit(settings, unit_deadline=deadline)
    assert seen == [deadline]

    monkeypatch.setattr(audited_unit, "worker_deadline", lambda: deadline)
    monkeypatch.setattr(runner, "load_unit",
                        lambda _settings, *, unit_deadline: (seen.append(unit_deadline) or
                                                             (evidence, context, validation)))
    monkeypatch.setattr(runner, "validate_clean", lambda *args, **kwargs: ({"accepted": True}, validation))
    monkeypatch.setattr(runner, "evidence_digest", lambda _value: "synthetic")
    monkeypatch.setattr(runner, "derive_seed", lambda *args: 1)
    monkeypatch.setattr(runner, "plan_noise", lambda *args, **kwargs: SimpleNamespace())
    monkeypatch.setattr(runner, "apply_manifest", lambda *args: {})
    monkeypatch.setattr(runner, "save_manifest", lambda *args: None)
    monkeypatch.setattr(runner, "QuixBugsOracle",
                        lambda *args, **kwargs: (seen.append(kwargs["unit_deadline"]) or
                                                 (lambda _x: Label.PASS)))
    def expire(*_args):
        raise UnitDeadlineExceeded("synthetic unit budget exhausted")
    monkeypatch.setattr(runner, "string_isonoise", expire)
    Path(settings["unit_output"]).mkdir()
    result = runner.execute_unit(settings)
    assert seen == [deadline, deadline, deadline]
    assert result["outcome"] == "timeout"
    assert "label" not in result

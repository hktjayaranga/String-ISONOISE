"""RQ1 timeout wiring with complete-run doubles; no heavy upstream execution."""

from pathlib import Path
from types import SimpleNamespace

import pytest

from string_isonoise.configuration import load_config
from string_isonoise.exceptions import OracleExecutionTimeout
from string_isonoise.experiment import rq1
from string_isonoise.io import read_json
from string_isonoise.models import Label


@pytest.mark.parametrize("failure_stage", [None, "initial", "held_out"])
def test_rq1_timeout_propagation_and_failure_artifacts(tmp_path, monkeypatch, failure_stage):
    subject = "is_valid_parenthesization"
    subjects = load_config(Path(__file__).resolve().parents[2] / "config/subjects.yaml")
    subjects["pilot_subjects"] = [subject]
    config = {
        "rq1": dict(
            online_sampling=rq1.SAMPLING,
            seeds=[7],
            rates=[0.05, 0.1],
            timeout_seconds=20,
            oracle_execution_timeout_seconds=0.75,
            output=str(tmp_path),
        )
    }
    monkeypatch.setattr(rq1, "benchmark_path", lambda _: tmp_path)
    validations, exports, evaluated = [], [], []

    def validation(benchmark, name, path=None, *, execution_timeout):
        validations.append((name, path, execution_timeout))
        stage = "initial" if len(validations) == 1 else "held_out"
        if stage == failure_stage:
            raise OracleExecutionTimeout(name, "buggy", ("slow",), execution_timeout)
        return {("aa",): Label.FAIL, ("cc",): Label.FAIL, ("z",): Label.PASS}

    def export(**kwargs):
        exports.append(kwargs)
        return kwargs["output"]

    monkeypatch.setattr(rq1, "validation_suite", validation)
    monkeypatch.setattr(rq1, "export_evidence", export)
    monkeypatch.setattr(
        rq1,
        "load_evidence",
        lambda _: SimpleNamespace(
            T={("aa",): Label.FAIL},
            context=SimpleNamespace(f=("aa",)),
        ),
    )
    # Avoid random initial-input choice in this wiring test.
    subjects["candidate_subjects"][subject]["fixed_f"] = ["aa"]
    monkeypatch.setattr(rq1, "read_json", lambda _: {"f": ["aa"]})
    monkeypatch.setattr(rq1, "read_labels", lambda _: {("aa",): Label.FAIL})
    monkeypatch.setattr(rq1, "CompleteOracle", lambda *args: object())

    def evaluate(oracle, suite):
        evaluated.append(suite)
        return {"fixture": True}

    monkeypatch.setattr(rq1, "evaluate_oracle", evaluate)
    results = rq1.run_rq1(subjects, config, "pilot")
    assert len(results) == 2
    assert all(call[2] == 0.75 for call in validations)
    assert all(call["timeout"] == 20 for call in exports)
    assert read_json(tmp_path / "manifest.json")["config"] == config
    if failure_stage:
        assert not evaluated
        for result in results:
            assert result["outcome"] == "OracleExecutionTimeout"
            assert result["subject"] == subject and result["seed"] == 7
            assert result["implementation_role"] == "buggy"
            assert result["timeout_seconds"] == 0.75 and result["input"] == ("slow",)
            assert "clean" not in result and "noisy" not in result
            filename = "failure.json" if failure_stage == "initial" else "comparison.json"
            saved = read_json(tmp_path / subject / "7" / str(result["rate"]) / filename)
            assert saved["outcome"] == "OracleExecutionTimeout"
        if failure_stage == "initial":
            assert len(validations) == 1 and not exports
    else:
        assert len(validations) == 2  # Initial discovery plus one shared validation population.
        assert all(r["outcome"] == "completed" for r in results)
        assert len(exports) == 3 and all(e["f"] == ("aa",) for e in exports)
        assert len(evaluated) == 4
        assert evaluated[0] is evaluated[1] and evaluated[2] is evaluated[3]
        assert evaluated[0] == evaluated[2] == {("cc",): Label.FAIL, ("z",): Label.PASS}
    assert len(read_json(tmp_path / "summaries/comparisons.json")) == 2

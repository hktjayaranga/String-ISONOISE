from pathlib import Path
from dataclasses import replace
import pytest
from string_isonoise.models import Label
from string_isonoise.grammar2fix.evidence_loader import EvidenceRecord
from string_isonoise.experiment import runner
from string_isonoise.io import read_json, read_labels
from string_isonoise.exceptions import MutationSpaceExhausted
from string_isonoise.experiment.noise_injection import inject_noise, apply_manifest


def fixture_settings(tmp_path):
    return dict(
        subject="synthetic_fixture",
        evidence="fixture",
        benchmark="fixture",
        seed=42,
        rate=0.5,
        N=2,
        D=0,
        oracle_execution_timeout_seconds=2,
        clean_acceptance={"policy": "noncollapse_only"},
        predicted_set="first_suspicious",
        mode="pilot",
        unit_output=str(tmp_path / "unit"),
        noise_manifests=str(tmp_path / "noise"),
    )


def test_full_fixed_t_runner_separation(tmp_path, context, evidence, monkeypatch):
    original = dict(evidence)
    metadata = {"subject": "synthetic_fixture", "run_id": "unit"}
    loaded = EvidenceRecord(dict(evidence), context, metadata, (), {})
    validation = {("cc",): Label.FAIL, ("bb",): Label.PASS}
    monkeypatch.setattr(runner, "load_unit", lambda settings: (loaded, context, validation))
    monkeypatch.setattr(runner, "QuixBugsOracle", lambda *args, **kwargs: evidence.__getitem__)
    settings = fixture_settings(tmp_path)
    result = runner.execute_unit(settings)
    assert result["outcome"] == "completed"
    sets = [read_labels(tmp_path / "unit" / f"{name}.jsonl") for name in ["NC", "RND", "SISON", "FULL"]]
    assert all(set(T) == set(evidence) for T in sets)
    assert all(not set(T) & set(validation) for T in sets)
    assert result["query"]["RND"]["trusted_relabelling_queries"] <= 2
    assert result["query"]["SISON"]["trusted_relabelling_queries"] == result["query"]["RND"]["trusted_relabelling_queries"]
    assert evidence == original
    manifest = Path(result["noise_manifest"]).read_bytes()
    result2 = runner.execute_unit(settings)
    assert Path(result2["noise_manifest"]).read_bytes() == manifest
    assert result["detection"] == result2["detection"]


@pytest.mark.parametrize("eligible", [False, True])
def test_gate_precedes_noise_and_algorithm(tmp_path, context, evidence, monkeypatch, eligible):
    from string_isonoise.evaluation import clean_validation

    loaded = EvidenceRecord(evidence, context, {"run_id": "unit"}, (), {})
    validation = {("bb",): Label.PASS}
    if eligible:
        validation[("cc",)] = Label.FAIL
    monkeypatch.setattr(runner, "load_unit", lambda settings: (loaded, context, validation))
    monkeypatch.setattr(clean_validation, "build_detection_oracle", lambda *args: lambda x: Label.PASS)
    monkeypatch.setattr(
        runner, "plan_noise", lambda *a, **k: (_ for _ in ()).throw(AssertionError("noise before gate"))
    )
    result = runner.execute_unit(fixture_settings(tmp_path))
    assert result["outcome"] == ("clean_validation_rejected" if eligible else "UnsuitableValidation")
    assert not (tmp_path / "noise").exists()


def test_exceptional_mutation_outcome(tmp_path, context, evidence, monkeypatch):
    loaded = EvidenceRecord(evidence, context, {"run_id": "unit"}, (), {})
    monkeypatch.setattr(
        runner, "load_unit", lambda settings: (loaded, context, {("cc",): Label.FAIL, ("bb",): Label.PASS})
    )
    monkeypatch.setattr(runner, "QuixBugsOracle", lambda *args, **kwargs: evidence.__getitem__)

    def exhaust(*a, **k):
        raise MutationSpaceExhausted("1000 attempts")

    monkeypatch.setattr(runner, "string_isonoise", exhaust)
    result = runner.execute_unit(fixture_settings(tmp_path))
    assert result["outcome"] == "MutationSpaceExhausted"
    assert "algorithm_status" not in result
    assert read_json(tmp_path / "unit/result.json")["reason"] == "1000 attempts"


def test_manifest_rejects_tampering(context, evidence):
    _, manifest = inject_noise(evidence, context, subject="fixture", run_id="unit", rate=0.5, seed=1)
    with pytest.raises(Exception, match="manifest"):
        apply_manifest(evidence, context, replace(manifest, evidence_sha256="tampered"))


def test_output_manifest_cannot_be_repurposed(tmp_path):
    from string_isonoise.exceptions import ConfigurationError

    runner.prepare_output(tmp_path, {"seed": 1})
    runner.prepare_output(tmp_path, {"seed": 1})
    with pytest.raises(ConfigurationError, match="fresh output"):
        runner.prepare_output(tmp_path, {"seed": 2})


def test_validation_timeout_propagates_without_partial_suite(tmp_path, monkeypatch):
    from string_isonoise.exceptions import OracleExecutionTimeout

    directory = tmp_path / "json_testcases"
    directory.mkdir()
    (directory / "fixture.json").write_text('[["fast"], 0]\n[["slow"], 0]\n[["later"], 0]\n')
    seen = []

    def factory(benchmark, subject, *, timeout_seconds):
        assert timeout_seconds == 0.75

        def oracle(x):
            seen.append(x)
            if x == ("slow",):
                raise OracleExecutionTimeout(subject, "golden", x, timeout_seconds)
            return Label.PASS

        return oracle

    monkeypatch.setattr(runner, "QuixBugsOracle", factory)
    with pytest.raises(OracleExecutionTimeout):
        runner.validation_suite(tmp_path, "fixture", execution_timeout=0.75)
    assert seen == [("fast",), ("slow",)]


def test_explicit_validation_file_needs_no_execution(tmp_path, monkeypatch):
    path = tmp_path / "labels.jsonl"
    path.write_text('{"input": ["x"], "label": "Pass"}\n')

    def forbidden(*args, **kwargs):
        raise AssertionError("Explicit labels must not execute the oracle")

    monkeypatch.setattr(runner, "QuixBugsOracle", forbidden)
    assert runner.validation_suite(tmp_path, "fixture", path) == {("x",): Label.PASS}


def test_automatic_validation_requires_timeout(tmp_path):
    from string_isonoise.exceptions import ConfigurationError

    with pytest.raises(ConfigurationError, match="oracle_execution_timeout_seconds"):
        runner.validation_suite(tmp_path, "is_valid_parenthesization")


def test_unit_timeout_wiring(tmp_path, context, evidence, monkeypatch):
    from string_isonoise.configuration import load_config

    subjects = load_config(Path(__file__).resolve().parents[2] / "config/subjects.yaml")
    subject = "is_valid_parenthesization"
    subjects.update(pilot_subjects=[subject], runs={subject: [{"evidence": str(tmp_path)}]})
    monkeypatch.setattr(runner, "benchmark_path", lambda _: tmp_path)
    config = dict(
        output=str(tmp_path),
        seeds=[42],
        noise_rates=[0.5],
        predicted_set="first_suspicious",
        clean_acceptance={"policy": "noncollapse_only"},
        oracle_execution_timeout_seconds=0.75,
        noise_manifests=str(tmp_path / "noise"),
    )
    (settings,) = runner._units(subjects, config, "pilot", [(2, 0)])
    assert settings["oracle_execution_timeout_seconds"] == 0.75
    loaded = EvidenceRecord(
        evidence,
        context,
        {
            "subject": subject,
            "run_id": "unit",
            "benchmark_identity": {},
        },
        (),
        {},
    )
    monkeypatch.setattr(runner, "load_evidence", lambda _: loaded)
    directory = tmp_path / "json_testcases"
    directory.mkdir()
    (directory / f"{subject}.json").write_text('[["cc"], 0]\n[["bb"], 0]\n')
    calls = []

    def factory(benchmark, name, *, timeout_seconds):
        calls.append((benchmark, name, timeout_seconds))
        return {**evidence, ("cc",): Label.FAIL, ("bb",): Label.PASS}.__getitem__

    monkeypatch.setattr(runner, "QuixBugsOracle", factory)
    result = runner.execute_unit(settings)
    assert result["outcome"] == "completed"
    assert calls == [(tmp_path, subject, 0.75)] * 2  # load_unit validation and HR shared by SISON/RND.
    assert runner.experiment_manifest(subjects, config, "pilot")["config"] == config


@pytest.mark.parametrize("stage", ["validation", "sison", "random"])
def test_unit_records_oracle_timeout(tmp_path, context, evidence, monkeypatch, stage):
    from string_isonoise.exceptions import OracleExecutionTimeout

    settings = fixture_settings(tmp_path)
    loaded = EvidenceRecord(evidence, context, {"run_id": "unit"}, (), {})
    failure = OracleExecutionTimeout(settings["subject"], "golden", ("slow",), 2)

    def timeout(*args, **kwargs):
        raise failure

    monkeypatch.setattr(
        runner,
        "load_unit",
        timeout
        if stage == "validation"
        else lambda _: (
            loaded,
            context,
            {("cc",): Label.FAIL, ("bb",): Label.PASS},
        ),
    )
    monkeypatch.setattr(runner, "QuixBugsOracle", lambda *a, **k: timeout)
    if stage in {"sison", "random"}:
        original = runner.string_isonoise
        monkeypatch.setattr(runner, "string_isonoise",
            lambda T, tf, D, N, HR, ctx, rng: original(
                T, tf, D, N, evidence.__getitem__ if stage == "random" else HR, ctx, rng,
                learner=lambda *a: lambda x: Label.FAIL,
                disagreement=lambda *a, **k: 1))
    result = runner.execute_unit(settings)
    assert result["outcome"] == "OracleExecutionTimeout"
    assert result["implementation_role"] == "golden"
    assert result["input"] == ("slow",)
    assert result["seed"] == settings["seed"]
    assert result["settings"]["rate"] == settings["rate"]
    assert "algorithm_status" not in result and "query" not in result
    assert not (Path(settings["unit_output"]) / "verified_cache.json").exists()
    assert read_json(Path(settings["unit_output"]) / "result.json")["outcome"] == "OracleExecutionTimeout"


def test_validate_clean_passes_config_timeout_and_fails_explicitly(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from string_isonoise import cli
    from string_isonoise.grammar2fix import evidence_loader
    from string_isonoise.exceptions import OracleExecutionTimeout

    config = tmp_path / "config.yaml"
    config.write_text("oracle_execution_timeout_seconds: 0.75\n")
    monkeypatch.setattr(
        evidence_loader,
        "load_evidence",
        lambda _: SimpleNamespace(
            metadata={
                "subject": "is_valid_parenthesization",
                "benchmark_path": str(tmp_path),
            }
        ),
    )

    def validation(benchmark, subject, path, *, execution_timeout):
        assert execution_timeout == 0.75
        raise OracleExecutionTimeout(subject, "golden", ("slow",), execution_timeout)

    monkeypatch.setattr(runner, "validation_suite", validation)
    output = tmp_path / "validation.json"
    with pytest.raises(SystemExit) as exc:
        cli.main(
            [
                "validate-clean",
                "--evidence",
                str(tmp_path),
                "--config",
                str(config),
                "--output",
                str(output),
            ]
        )
    assert exc.value.code == 2
    assert not output.exists()


def test_manifest_records_frozen_production_learner():
    import platform
    import importlib.metadata
    from string_isonoise.core.detection_oracle import classifier_parameters

    manifest = runner.experiment_manifest({}, {}, "pilot")
    assert manifest["python"] == platform.python_version()
    assert manifest["dependencies"] == {
        name: importlib.metadata.version(name) for name in ("PyYAML", "numpy", "scipy", "scikit-learn")
    }
    identity = manifest["detection_learner"]
    assert identity["learner_name"] == "char_1_2_length_decision_tree"
    assert identity["ngram_range"] == [1, 2]
    assert identity["raw_counts"] and identity["component_lengths"] and identity["serialized_length"]
    assert not identity["tfidf"] and not identity["scaling"]
    assert identity["random_state"] == 17 and identity["sklearn_version"] == "1.7.2"
    assert identity["classifier_parameters"] == classifier_parameters()


def test_recovery_conditions_all_use_selected_learner(tmp_path, context, evidence, monkeypatch):
    from string_isonoise.core.detection_oracle import build_detection_oracle, classifier_parameters

    loaded = EvidenceRecord(evidence, context, {"run_id": "unit"}, (), {})
    validation = {("cc",): Label.FAIL, ("bb",): Label.PASS}
    monkeypatch.setattr(runner, "load_unit", lambda _: (loaded, context, validation))
    monkeypatch.setattr(runner, "QuixBugsOracle", lambda *a, **k: evidence.__getitem__)
    calls = []

    def build(T, ctx):
        model = build_detection_oracle(T, ctx)
        calls.append((dict(T), model))
        return model

    monkeypatch.setattr(runner, "build_detection_oracle", build)
    result = runner.execute_unit(fixture_settings(tmp_path))
    assert result["outcome"] == "completed"
    assert len(calls) == 4
    for (T, model), condition in zip(calls, ("NC", "RND", "SISON", "FULL")):
        assert T == read_labels(tmp_path / "unit" / f"{condition}.jsonl")
        assert model.classifier.get_params() == classifier_parameters()
        assert model.vectorizer.ngram_range == (1, 2)
        assert model.matrix(sorted(T)).shape[1] == len(model.vectorizer.vocabulary_) + 2
    assert len({id(model.vectorizer) for _, model in calls}) == 4


@pytest.mark.parametrize("mode", ["pilot", "final"])
@pytest.mark.parametrize("version", ["1.7.2", "1.8.0", None])
def test_experiment_runtime_guard_precedes_execution(tmp_path, monkeypatch, mode, version):
    from string_isonoise import runtime_environment as runtime
    from string_isonoise.configuration import load_config
    from string_isonoise.exceptions import ConfigurationError

    subjects = load_config(Path(__file__).resolve().parents[2] / "config/subjects.yaml")
    subjects.update(pilot_subjects=["lcs_length"], final_subjects=["is_valid_parenthesization"])
    config = dict(
        ND_candidates=[[2, 0]],
        N=2,
        D=0,
        seeds=[7],
        repetitions=1,
        noise_rates=[0.05, 0.10, 0.20],
        timeout_seconds=10,
        oracle_execution_timeout_seconds=2,
        output=str(tmp_path),
        frozen_parameters=str(tmp_path / "fixture.json"),
        clean_acceptance={"policy": "noncollapse_only"},
        predicted_set="first_suspicious",
        selection={"metric": "f1", "aggregation": "mean", "effective_tie_tolerance": 0},
    )
    events = []

    def environment():
        events.append("environment")
        return {"python": "3.13.9", "numpy": "2.3.5", "scipy": "1.16.3", "scikit-learn": version}

    monkeypatch.setattr(runtime, "current_environment", environment)
    monkeypatch.setattr(runner, "verify_upstream", lambda: events.append("upstream"))
    monkeypatch.setattr(runner, "check_frozen", lambda *a: events.append("freeze"))
    # The normal manifest is written only after preflight, in this test's temporary directory.
    actual_prepare = runner.prepare_output

    def prepare(*args):
        events.append("output")
        return actual_prepare(*args)

    monkeypatch.setattr(runner, "prepare_output", prepare)

    def units(*args):
        events.append("units")
        return [dict(subject="fixture", N=2, D=0, seed=7, rate=0.05)]

    def unit(*args):
        events.append("run_unit")
        return {
            "outcome": "completed",
            "detection": {"f1": 1},
            "query": {"SISON": {"trusted_relabelling_queries": 0}},
        }

    monkeypatch.setattr(runner, "_units", units)
    monkeypatch.setattr(runner, "run_unit", unit)
    function = runner.run_pilot if mode == "pilot" else runner.run_final
    if version != runtime.REQUIRED_SKLEARN_VERSION:
        with pytest.raises(ConfigurationError, match="scikit-learn"):
            function(subjects, config)
        assert events == ["environment"]
        assert not list(tmp_path.iterdir())
    else:
        function(subjects, config)
        assert events == ["environment", "upstream"] + (["freeze"] if mode == "final" else []) + [
            "environment",
            "output",
            "units",
            "run_unit",
        ]


def test_manifest_uses_exact_shared_environment(monkeypatch):
    from string_isonoise import runtime_environment as runtime
    from string_isonoise.core.detection_oracle import detection_learner_metadata

    expected = {"python": "3.12.9", "numpy": "2.2.0", "scipy": "1.15.0", "scikit-learn": "1.8.0"}
    monkeypatch.setattr(runtime, "current_environment", lambda: dict(expected))
    manifest = runner.experiment_manifest({}, {}, "pilot")
    assert manifest["python"] == expected["python"]
    for name in runtime.ENVIRONMENT_PACKAGES:
        assert manifest["dependencies"][name] == expected[name]
    assert manifest["detection_learner"]["sklearn_version"] == expected["scikit-learn"]
    assert manifest["detection_learner"]["required_sklearn_version"] == runtime.REQUIRED_SKLEARN_VERSION
    assert detection_learner_metadata()["sklearn_version"] == expected["scikit-learn"]

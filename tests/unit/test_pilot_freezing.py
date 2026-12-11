"""Mock scores in these tests are fixtures, never reported experiment results."""

from pathlib import Path
import pytest
from string_isonoise.configuration import load_config
from string_isonoise.exceptions import ConfigurationError
from string_isonoise.experiment import runner
from string_isonoise.io import read_json, write_json

ROOT = Path(__file__).resolve().parents[2]


def accept_mock_candidate(tmp_path):
    """Synthetic auditor approval for final compatibility tests; not research data."""
    candidate=read_json(tmp_path / "candidate_parameters.json")
    assert candidate["status"] == "provisional_unique_pilot_winner"
    candidate["status"] = "frozen_unique_pilot_winner"
    write_json(tmp_path / "frozen_parameters.json", candidate)
    return candidate


def pilot_fixture(tmp_path):
    subjects = load_config(ROOT / "config/subjects.yaml")
    subjects["pilot_subjects"] = ["lcs_length"]
    subjects["final_subjects"] = ["is_valid_parenthesization"]
    config = dict(
        ND_candidates=[[2, 0], [3, 0]],
        seeds=[7],
        noise_rates=[0.05, 0.1, 0.2],
        timeout_seconds=10,
        oracle_execution_timeout_seconds=2,
        output=str(tmp_path),
        clean_acceptance={"policy": "noncollapse_only"},
        predicted_set="first_suspicious",
        selection={"metric": "f1", "aggregation": "mean", "effective_tie_tolerance": 0},
    )
    return subjects, config


def unit_fixtures(subjects, config, group, parameters):
    assert group == "pilot"
    assert subjects["pilot_subjects"] == ["lcs_length"]
    for N, D in parameters:
        yield dict(subject="lcs_length", N=N, D=D, seed=7)


def test_pilot_only_freeze_and_final_integrity(tmp_path, monkeypatch):
    subjects, config = pilot_fixture(tmp_path)
    monkeypatch.setattr(runner, "_units", unit_fixtures)
    monkeypatch.setattr(
        runner,
        "run_unit",
        lambda s, timeout: {
            "outcome": "completed",
            "detection": {"f1": 1 / s["N"]},
            "query": {"SISON": {"trusted_relabelling_queries": 1}},
        },
    )
    summary = runner.run_pilot(subjects, config)
    assert summary["selection"]["status"] == "unique_winner"
    frozen = accept_mock_candidate(tmp_path)
    final = {**frozen["parameters"], "frozen_parameters": str(tmp_path / "frozen_parameters.json")}
    runner.check_frozen(subjects, final)
    final["N"] = 999
    with pytest.raises(ConfigurationError, match="exactly match"):
        runner.check_frozen(subjects, final)
    final["N"] = frozen["parameters"]["N"]
    summary["candidates"][0]["score"] = -1
    write_json(tmp_path / "summaries/parameters.json", summary)
    with pytest.raises(ConfigurationError, match="audit artifacts"):
        runner.check_frozen(subjects, final)


def test_unresolved_tie_never_frozen(tmp_path, monkeypatch):
    subjects, config = pilot_fixture(tmp_path)
    monkeypatch.setattr(runner, "_units", unit_fixtures)
    monkeypatch.setattr(
        runner,
        "run_unit",
        lambda *args: {
            "outcome": "completed",
            "detection": {"f1": 0.5},
            "query": {"SISON": {"trusted_relabelling_queries": 1}},
        },
    )
    result = runner.run_pilot(subjects, config)
    assert result["selection"]["status"] == "unresolved_tie"
    assert not (tmp_path / "candidate_parameters.json").exists()


def test_changed_scientific_source_rejects_frozen_run(tmp_path, monkeypatch):
    subjects, config = pilot_fixture(tmp_path)
    monkeypatch.setattr(runner, "_units", unit_fixtures)
    monkeypatch.setattr(
        runner,
        "run_unit",
        lambda s, timeout: {
            "outcome": "completed",
            "detection": {"f1": 1 / s["N"]},
            "query": {"SISON": {"trusted_relabelling_queries": 1}},
        },
    )
    runner.run_pilot(subjects, config)
    frozen = accept_mock_candidate(tmp_path)
    final = {**frozen["parameters"], "frozen_parameters": str(tmp_path / "frozen_parameters.json")}
    monkeypatch.setattr(runner, "source_identity", lambda: "changed-production-learner-source")
    with pytest.raises(ConfigurationError, match="Implementation changed after pilot selection"):
        runner.check_frozen(subjects, final)


@pytest.fixture
def frozen_environment_fixture(tmp_path, monkeypatch):
    from string_isonoise import runtime_environment as runtime

    environment = {"python": "3.13.9", "numpy": "2.3.5", "scipy": "1.16.3", "scikit-learn": "1.7.2"}
    monkeypatch.setattr(runtime, "current_environment", lambda: dict(environment))
    subjects, config = pilot_fixture(tmp_path)
    monkeypatch.setattr(runner, "_units", unit_fixtures)
    monkeypatch.setattr(
        runner,
        "run_unit",
        lambda s, timeout: {
            "outcome": "completed",
            "detection": {"f1": 1 / s["N"]},
            "query": {"SISON": {"trusted_relabelling_queries": 1}},
        },
    )
    runner.run_pilot(subjects, config)  # Mock unit scores only, never research execution.
    frozen = accept_mock_candidate(tmp_path)
    final = {
        **config,
        **frozen["parameters"],
        "repetitions": 1,
        "frozen_parameters": str(tmp_path / "frozen_parameters.json"),
        "output": str(tmp_path / "final"),
    }
    return subjects, final, environment


def test_frozen_environment_exact_match(frozen_environment_fixture, monkeypatch):
    subjects, final, _ = frozen_environment_fixture
    runner.check_frozen(subjects, final)
    # Also exercise the real final entry point, with all scientific unit work mocked.
    calls = []
    monkeypatch.setattr(runner, "_units", lambda *a: [dict(subject="fixture", seed=7, rate=0.05)])
    monkeypatch.setattr(runner, "run_unit", lambda *a: calls.append("mock unit") or {"outcome": "completed"})
    assert runner.run_final(subjects, final) == [{"outcome": "completed"}]
    assert calls == ["mock unit"]


@pytest.mark.parametrize("field", ["python", "numpy", "scipy", "scikit-learn"])
def test_frozen_environment_mismatch(frozen_environment_fixture, monkeypatch, field):
    from string_isonoise import runtime_environment as runtime

    subjects, final, environment = frozen_environment_fixture
    current = environment | {field: "9.9.9"}
    monkeypatch.setattr(runtime, "current_environment", lambda: current)
    with pytest.raises(ConfigurationError, match="Frozen pilot environment mismatch") as caught:
        runner.check_frozen(subjects, final)
    message = str(caught.value)
    assert field in message and environment[field] in message and current[field] in message

    def forbidden(*args):
        pytest.fail("Final scientific work started before environment rejection")

    monkeypatch.setattr(runner, "_units", forbidden)
    monkeypatch.setattr(runner, "run_unit", forbidden)
    monkeypatch.setattr(runner, "prepare_output", forbidden)
    with pytest.raises(ConfigurationError):
        runner.run_final(subjects, final)


@pytest.mark.parametrize("origin", ["pilot", "current"])
@pytest.mark.parametrize("field", ["python", "numpy", "scipy", "scikit-learn"])
@pytest.mark.parametrize("value", [None, "", "unknown", 123, "missing"])
def test_frozen_environment_unknown_rejected(frozen_environment_fixture, monkeypatch, origin, field, value):
    from string_isonoise import runtime_environment as runtime

    subjects, final, environment = frozen_environment_fixture
    if origin == "current":
        current = dict(environment)
        if value == "missing":
            del current[field]
        else:
            current[field] = value
        monkeypatch.setattr(runtime, "current_environment", lambda: current)
    else:
        # Model an older, validly hashed manifest with absent/unusable metadata.
        # Updating hashes is only part of constructing this temporary test fixture.
        root = Path(final["frozen_parameters"]).parent
        manifest = read_json(root / "manifest.json")
        target = manifest if field == "python" else manifest["dependencies"]
        if value == "missing":
            del target[field]
        else:
            target[field] = value
        write_json(root / "manifest.json", manifest)
        frozen = read_json(root / "frozen_parameters.json")
        frozen["manifest_sha256"] = runner.fingerprint(manifest)
        write_json(root / "frozen_parameters.json", frozen)
    with pytest.raises(ConfigurationError, match=field):
        runner.check_frozen(subjects, final)


def test_manifest_hash_checked_before_environment(frozen_environment_fixture, monkeypatch):
    from string_isonoise import runtime_environment as runtime

    subjects, final, _ = frozen_environment_fixture
    root = Path(final["frozen_parameters"]).parent
    manifest = read_json(root / "manifest.json")
    manifest["dependencies"]["scipy"] = "9.9.9"
    write_json(root / "manifest.json", manifest)  # Deliberately retain the original hash.

    def forbidden(*args):
        pytest.fail("Unverified pilot environment was trusted")

    monkeypatch.setattr(runtime, "validate_frozen_environment", forbidden)
    with pytest.raises(ConfigurationError, match="audit artifacts"):
        runner.check_frozen(subjects, final)


@pytest.mark.parametrize("allocation", [[], ["is_valid_parenthesization"]])
def test_freeze_allocation_checks_preserved(frozen_environment_fixture, allocation):
    subjects, final, _ = frozen_environment_fixture
    path = Path(final["frozen_parameters"])
    frozen = read_json(path)
    frozen["pilot_subjects"] = allocation
    write_json(path, frozen)
    with pytest.raises(ConfigurationError, match="overlap final allocation or are missing"):
        runner.check_frozen(subjects, final)


@pytest.mark.parametrize("value", [None, [], "missing"])
def test_missing_frozen_dependencies_container(frozen_environment_fixture, value):
    subjects, final, _ = frozen_environment_fixture
    root = Path(final["frozen_parameters"]).parent
    manifest = read_json(root / "manifest.json")
    if value == "missing":
        del manifest["dependencies"]
    else:
        manifest["dependencies"] = value
    write_json(root / "manifest.json", manifest)
    frozen = read_json(root / "frozen_parameters.json")
    frozen["manifest_sha256"] = runner.fingerprint(manifest)
    write_json(root / "frozen_parameters.json", frozen)
    with pytest.raises(ConfigurationError, match="frozen pilot environment: dependencies"):
        runner.check_frozen(subjects, final)


def test_unreadable_current_dependency_metadata(frozen_environment_fixture, monkeypatch):
    from string_isonoise import runtime_environment as runtime

    subjects, final, _ = frozen_environment_fixture

    def unreadable(name):
        raise OSError("metadata unreadable")

    monkeypatch.setattr(runtime.metadata, "version", unreadable)
    monkeypatch.setattr(
        runtime,
        "current_environment",
        lambda: {
            "python": "3.13.9",
            **{name: runtime.package_version(name) for name in runtime.ENVIRONMENT_PACKAGES},
        },
    )
    with pytest.raises(ConfigurationError, match="current environment version: numpy=None"):
        runner.check_frozen(subjects, final)


def test_provisional_candidate_not_final_ready(tmp_path,monkeypatch):
    subjects,config=pilot_fixture(tmp_path)
    monkeypatch.setattr(runner,"_units",unit_fixtures)
    monkeypatch.setattr(runner,"run_unit",lambda s,t:dict(outcome="completed",detection={"f1":1/s["N"]},query={"SISON":{"trusted_relabelling_queries":1}}))
    runner.run_pilot(subjects,config)
    candidate=read_json(tmp_path/"candidate_parameters.json")
    assert not (tmp_path/"frozen_parameters.json").exists()
    with pytest.raises(ConfigurationError,match="unique frozen"):
        runner.check_frozen(subjects,{**candidate["parameters"],"frozen_parameters":str(tmp_path/"candidate_parameters.json")})

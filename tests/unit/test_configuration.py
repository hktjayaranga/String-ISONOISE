from pathlib import Path
import pytest
from string_isonoise.configuration import load_config, validate_subjects, validate_final, validate_pilot
from string_isonoise.exceptions import ConfigurationError
from string_isonoise.experiment.runner import choose_parameters

ROOT = Path(__file__).resolve().parents[2]


def test_no_silent_final_defaults():
    with pytest.raises(ConfigurationError, match="Configure"):
        validate_final(load_config(ROOT / "config/experiment.yaml"))


@pytest.mark.parametrize("field", ["ND_candidates", "seeds", "predicted_set", "selection", "timeout_seconds", "oracle_execution_timeout_seconds"])
def test_no_silent_pilot_defaults(field):
    config = load_config(ROOT / "config/pilot.yaml")
    config[field] = None
    with pytest.raises(ConfigurationError):
        validate_pilot(config)


def test_explicit_approved_development_pilot():
    config = load_config(ROOT / "config/pilot.yaml")
    validate_pilot(config)
    assert len(config["ND_candidates"]) == 25
    assert [20, 15] in config["ND_candidates"]
    assert config["predicted_set"] == "union_suspicious"


def test_disjoint_subjects():
    config = load_config(ROOT / "config/subjects.yaml")
    config["pilot_subjects"] = ["lcs_length"]
    config["final_subjects"] = ["lcs_length"]
    with pytest.raises(ConfigurationError, match="overlap"):
        validate_subjects(config)


def test_parameter_tie_and_query_preference():
    selection = {"effective_tie_tolerance": 0.01}
    rows = [dict(N=1, D=0, score=0.9, queries=3), dict(N=2, D=0, score=0.895, queries=2)]
    result = choose_parameters(rows, selection)
    assert result["status"] == "unique_winner" and result["tied"][0]["N"] == 2
    rows[0]["queries"] = 2
    assert choose_parameters(rows, selection)["status"] == "unresolved_tie"
    assert choose_parameters([], selection)["status"] == "no_feasible_candidates"


@pytest.mark.parametrize("value", [None, 0, -1, True, "1", float("inf"), float("nan")])
@pytest.mark.parametrize("rq1", [False, True])
def test_invalid_oracle_execution_timeout(value, rq1):
    from string_isonoise.configuration import validate_common, validate_rq1_timeouts

    config = dict(
        predicted_set="first_suspicious",
        clean_acceptance={"policy": "noncollapse_only"},
        timeout_seconds=10,
        seeds=[1],
        noise_rates=[0.05, 0.10, 0.20],
    )
    check = validate_rq1_timeouts if rq1 else lambda c: validate_common(c, final=False)
    with pytest.raises(ConfigurationError, match="oracle_execution_timeout_seconds"):
        check(config)
    config["oracle_execution_timeout_seconds"] = value
    with pytest.raises(ConfigurationError, match="oracle_execution_timeout_seconds"):
        check(config)


@pytest.mark.parametrize("value", [1, 0.5])
def test_positive_oracle_execution_timeout(value):
    from string_isonoise.configuration import validate_common, validate_rq1_timeouts

    config = dict(
        predicted_set="first_suspicious",
        clean_acceptance={"policy": "noncollapse_only"},
        timeout_seconds=10,
        oracle_execution_timeout_seconds=value,
        seeds=[1],
        noise_rates=[0.05, 0.10, 0.20],
    )
    validate_common(config, final=False)
    assert validate_rq1_timeouts(config) == (10, value)
    config["timeout_seconds"] = 0
    with pytest.raises(ConfigurationError, match="timeout_seconds"):
        validate_common(config, final=False)
    with pytest.raises(ConfigurationError, match="timeout_seconds"):
        validate_rq1_timeouts(config)


@pytest.mark.parametrize("field", ["B", "B_candidates"])
def test_capped_pilot_rejected(field):
    config=load_config(ROOT / "config/pilot.yaml")
    config[field]=1
    with pytest.raises(ConfigurationError,match="Superseded capped"):
        validate_pilot(config)


def test_capped_unit_cannot_be_executed(tmp_path):
    from string_isonoise.experiment.runner import execute_unit
    with pytest.raises(ConfigurationError,match="Superseded capped unit"):
        execute_unit(dict(B=1,unit_output=str(tmp_path)))

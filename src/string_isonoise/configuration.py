from pathlib import Path
import os
import math
import yaml
from .exceptions import ConfigurationError
from .oracle.trusted_oracle import CANDIDATES, validate_execution_timeout
from .core.algorithm import validate_parameters
from .evaluation.clean_validation import validate_acceptance_config

SEMANTICS = {"confirmed_corrections", "first_suspicious", "union_suspicious"}


def load_config(path: Path):
    value = yaml.safe_load(path.read_text())
    if not isinstance(value, dict):
        raise ConfigurationError(f"Expected a mapping in {path}")
    return value


def required(config, key):
    value = config.get(key)
    if value is None or value == [] or value == "":
        raise ConfigurationError(f"Configure {key}: no scientifically fixed default exists")
    return value


def resolve_path(value) -> Path:
    expanded = os.path.expandvars(str(value))
    if "$" in expanded:
        raise ConfigurationError(f"Unset environment variable in path: {value}")
    return Path(expanded).expanduser().resolve()


def validate_subjects(config, group=None):
    family = config.get("benchmark_type")
    if family == "Mixed":
        from .stage5.handoff import validate_mixed_subjects

        return validate_mixed_subjects(config, group)
    if family not in {"QuixBugs", "IntroClass", "Codeflaws"}:
        raise ConfigurationError("benchmark_type must be QuixBugs, IntroClass or Codeflaws")
    candidates = config.get("candidate_subjects", {})
    if not isinstance(candidates, dict) or not candidates:
        raise ConfigurationError("Configure explicit candidate_subjects; do not invent subject lists")
    if family == "QuixBugs" and set(candidates) != set(CANDIDATES):
        raise ConfigurationError("QuixBugs candidate pool must contain the four verified subjects")
    pilot, final = config.get("pilot_subjects", []), config.get("final_subjects", [])
    if set(pilot) & set(final):
        raise ConfigurationError("Pilot and final subjects overlap")
    if (
        any(s not in candidates for s in pilot + final)
        or len(set(pilot)) != len(pilot)
        or len(set(final)) != len(final)
    ):
        raise ConfigurationError("Unknown or duplicate allocated subject")
    if group and not config.get(group + "_subjects"):
        raise ConfigurationError(f"Explicit {group}_subjects allocation required")
    for subject, entry in candidates.items():
        if not isinstance(entry, dict):
            raise ConfigurationError(f"Invalid subject settings: {subject}")
        if family == "QuixBugs":
            arity = 1 if subject == "is_valid_parenthesization" else 2
        else:
            # Validate subject identity syntax without requiring the entire dataset at config-read time.
            from .oracle.c_trusted_oracle import _INTRO, _CODE

            regex = _INTRO if family == "IntroClass" else _CODE
            if regex.fullmatch(subject) is None:
                raise ConfigurationError(f"Unsupported {family} subject identity: {subject}")
            arity = 1
        if entry.get("arity") != arity:
            raise ConfigurationError(f"{subject} requires arity={arity}")
    return config


def benchmark_path(config):
    family = config.get("benchmark_type")
    env = {"QuixBugs": "QUIXBUGS_PATH", "IntroClass": "INTROCLASS_PATH", "Codeflaws": "CODEFLAWS_PATH"}.get(
        family
    )
    if env is None:
        raise ConfigurationError(f"Unknown benchmark_type {family!r}")
    value = config.get("benchmark_path") or os.environ.get(env)
    if not value:
        raise ConfigurationError(f"Set benchmark_path or {env} to an existing {family} installation")
    p = resolve_path(value)
    if family == "QuixBugs":
        valid = (p / "json_testcases").is_dir()
    elif family == "IntroClass":
        valid = (p / "checksum" / "tests" / "whitebox").is_dir() and (
            p / "syllables" / "tests" / "whitebox"
        ).is_dir()
    else:
        from .oracle.c_trusted_oracle import codeflaws_metadata
        valid = codeflaws_metadata(p).is_file()
    if not valid:
        raise ConfigurationError(f"{family} benchmark root is missing required test/metadata files: {p}")
    return p


def validate_common(config, *, final):
    if required(config, "predicted_set") not in SEMANTICS:
        raise ConfigurationError(f"predicted_set must be one of {sorted(SEMANTICS)}")
    validate_acceptance_config(config.get("clean_acceptance"), final=final)
    timeout = required(config, "timeout_seconds")
    if not isinstance(timeout, (int, float)) or timeout <= 0:
        raise ConfigurationError("timeout_seconds must be positive")
    validate_execution_timeout(required(config, "oracle_execution_timeout_seconds"))
    seeds = required(config, "seeds")
    if any(type(s) is not int or not 0 <= s < 2**32 for s in seeds) or len(set(seeds)) != len(seeds):
        raise ConfigurationError("Seeds must be distinct uint32 integers")
    rates = required(config, "noise_rates")
    if rates != [0.05, 0.10, 0.20]:
        raise ConfigurationError("Primary experiment noise_rates must be [0.05, 0.10, 0.20]")


def validate_final(config):
    if "B" in config or "B_candidates" in config:
        raise ConfigurationError("Superseded capped protocol is not supported")
    validate_common(config, final=True)
    validate_parameters(required(config, "N"), required(config, "D"))
    repetitions = required(config, "repetitions")
    if type(repetitions) is not int or repetitions < 1 or repetitions != len(config["seeds"]):
        raise ConfigurationError("repetitions must equal the number of explicit seeds")
    required(config, "frozen_parameters")


def validate_pilot(config):
    validate_common(config, final=False)
    if "B" in config or "B_candidates" in config:
        raise ConfigurationError("Superseded capped protocol is not supported")
    pairs = required(config, "ND_candidates")
    if not isinstance(pairs, list) or any(not isinstance(p, (list, tuple)) or len(p) != 2 for p in pairs):
        raise ConfigurationError("ND_candidates must contain explicit N/D pairs")
    if len({tuple(p) for p in pairs}) != len(pairs):
        raise ConfigurationError("Distinct N/D pairs required")
    for N, D in pairs:
        validate_parameters(N, D)
    selection = required(config, "selection")
    if (
        required(selection, "metric") not in {"precision", "recall", "f1"}
        or required(selection, "aggregation") != "mean"
    ):
        raise ConfigurationError("Explicit metric precision/recall/f1 and aggregation=mean required")
    tolerance = required(selection, "effective_tie_tolerance")
    if not isinstance(tolerance, (int, float)) or not 0 <= tolerance <= 1:
        raise ConfigurationError("effective_tie_tolerance must be in [0,1]")


def validate_rq1_timeouts(spec: dict) -> tuple[float, float]:
    timeout = required(spec, "timeout_seconds")
    if (
        isinstance(timeout, bool)
        or not isinstance(timeout, (int, float))
        or not math.isfinite(timeout)
        or timeout <= 0
    ):
        raise ConfigurationError("rq1.timeout_seconds must be finite and positive")
    oracle_timeout = validate_execution_timeout(required(spec, "oracle_execution_timeout_seconds"))
    return timeout, oracle_timeout

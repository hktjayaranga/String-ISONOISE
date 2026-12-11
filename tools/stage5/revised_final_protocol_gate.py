"""Read-only reserved-final protocol and configuration gate.

This gate approves preparation/implementation metadata only. It cannot prepare
noise, create a plan, run a subject, or authorize final execution. A future
final adapter needs its own reviewed code identity and separate launch approval.
"""

import argparse
import hashlib
import io
import itertools
import json
import os
from pathlib import Path
import stat
import sys

from string_isonoise.configuration import load_config
from string_isonoise.exceptions import ConfigurationError
from string_isonoise.experiment.runner import source_identity
from tools.stage5 import revised_development_parameter_freeze as development_freeze


ROOT = Path(__file__).resolve().parents[2]
PROTOCOL_REL = "docs/protocol-records/REVISED_RESERVED_FINAL_PROTOCOL_30_REPETITIONS_REVIEW_READY_DRAFT.md"
APPROVAL_REL = "docs/protocol-records/stage5-revised-reserved-final-protocol-approval.json"
DEVELOPMENT_FREEZE_REL = (
    "results/stage5/g2f600/revised-benchmark-timeout-pilot/development-parameter-freeze.json"
)
DEVELOPMENT_APPROVAL_REL = (
    "docs/protocol-records/stage5-revised-development-parameter-freeze-approval.json"
)
SUBJECTS_REL = "config/subjects_stage5_g2f600_pilot.yaml"
PROTOCOL = ROOT / PROTOCOL_REL
APPROVAL = ROOT / APPROVAL_REL
DEVELOPMENT_FREEZE = ROOT / DEVELOPMENT_FREEZE_REL
DEVELOPMENT_APPROVAL = ROOT / DEVELOPMENT_APPROVAL_REL
SUBJECTS = ROOT / SUBJECTS_REL

PROTOCOL_SHA256 = "2b20e09d93738759a370604e27c47ef05ff98a816c42cb605ea4e19bce5589af"
APPROVAL_SHA256 = "03d9ac6aa64e71539f3aa0496beafb421414f2de16baa043a3f7485ffdf07065"
DEVELOPMENT_FREEZE_SHA256 = "a86b93ad058f921ac76dd5180d1427239eecdceefd0d67f60a1288eba465dc55"
DEVELOPMENT_APPROVAL_SHA256 = "63c86081d0f85e2738f404987f38b5d789ae3e4940834bd47136d30d1046f616"
SUBJECTS_SHA256 = "824e7af0819fb7609c0e739b4ab3a4a0bebee9d8aece49922bc998f4907b4aec"
DEVELOPMENT_SOURCE_IDENTITY = "a14e42ca6dffc19abd9e537642ba1c6daa6fb99fea24b66aa14824e9a170567d"
APPROVAL_STATEMENT_SHA256 = "91a9102bf6bedc7801dcf9aea6ed8a46a45c69f751bad1fda9f4433c94be1507"
FINAL_SUBJECTS_SHA256 = "7d571157733d5a28917cd2ee22543243cd7d52a045e8153a63beace7b4acc899"
DEVELOPMENT_SUBJECTS_SHA256 = "35a75e881084f7f06963bb28d59d5671a56a394d307909adf5b26d8f7f0f35a5"
FINAL_BASELINE_METADATA_SHA256 = "440bffb0c41614171213adce304e455afb49f57f321412f86542e886efc96c1c"

SEEDS = [101 * i for i in range(1, 31)]
RATES = [0.05, 0.10, 0.20]
CONDITIONS = ["NC", "RND", "SISON", "FULL"]
CONFIG_FIELDS = {
    "N", "D", "final_subjects", "noise_rates", "seeds", "repetitions",
    "planned_units", "conditions", "whole_unit_timeout_seconds",
    "oracle_execution_timeout_seconds", "c_kill_grace_seconds",
    "approved_protocol_sha256", "protocol_approval_sha256",
    "development_parameter_freeze_sha256", "development_scientific_source_identity",
}
APPROVAL_FIELDS = {
    "schema_version", "status", "approved_by", "source", "statement", "scopes", "bindings",
}


def _sha256_bytes(value):
    return hashlib.sha256(value).hexdigest()


def _regular_bytes(path):
    """Read one regular-file snapshot without following a final-component symlink."""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except OSError as exc:
        raise ConfigurationError(f"Missing or unsafe final protocol evidence: {path}") from exc
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ConfigurationError(f"Missing or unsafe final protocol evidence: {path}")
        with os.fdopen(fd, "rb") as stream:
            fd = None
            return stream.read()
    finally:
        if fd is not None:
            os.close(fd)


def _file_sha256(path):
    return _sha256_bytes(_regular_bytes(path))


def _verified_bytes(path, expected):
    snapshot = _regular_bytes(path)
    if _sha256_bytes(snapshot) != expected:
        raise ConfigurationError(f"Final protocol evidence identity changed: {path}")
    return snapshot


def _require_hash(path, expected):
    _verified_bytes(path, expected)


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ConfigurationError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def _reject_json_constant(value):
    raise ConfigurationError(f"Nonfinite JSON value: {value}")


def _regular_json(path, expected_sha256=None):
    snapshot = (_verified_bytes(path, expected_sha256) if expected_sha256 is not None
                else _regular_bytes(path))
    try:
        value = json.loads(snapshot.decode("utf-8"), object_pairs_hook=_unique_pairs,
                           parse_constant=_reject_json_constant)
    except (ValueError, UnicodeError) as exc:
        raise ConfigurationError(f"Malformed JSON evidence: {path}") from exc
    if not isinstance(value, dict):
        raise ConfigurationError(f"Expected a JSON object: {path}")
    return value


class _SnapshotPath:
    """Supply verified text to the unchanged safe YAML load_config implementation."""

    def __init__(self, path, text):
        self._path = path
        self._text = text

    def read_text(self):
        return self._text

    def __str__(self):
        return str(self._path)


def _load_verified_subjects(snapshot):
    # Match Path.read_text's default decoding and newline handling in memory.
    with io.TextIOWrapper(io.BytesIO(snapshot)) as stream:
        text = stream.read()
    return load_config(_SnapshotPath(SUBJECTS, text))


def _sequence_sha256(values):
    return _sha256_bytes(json.dumps(values, ensure_ascii=False,
                                    separators=(",", ":")).encode("utf-8"))


def expected_approval_bindings():
    return {
        "approved_protocol_path": PROTOCOL_REL,
        "approved_protocol_sha256": PROTOCOL_SHA256,
        "development_parameter_freeze_path": DEVELOPMENT_FREEZE_REL,
        "development_parameter_freeze_sha256": DEVELOPMENT_FREEZE_SHA256,
        "development_parameter_freeze_approval_sha256": DEVELOPMENT_APPROVAL_SHA256,
        "development_parameters": {"N": 30, "D": 22},
        "development_scientific_source_identity": DEVELOPMENT_SOURCE_IDENTITY,
        "final_subject_allocation_sha256": SUBJECTS_SHA256,
        "planned_final_units": 3960,
    }


def validate_approval_record(record):
    """Check exact recorded provenance and scope; never infer a new approval."""
    if not isinstance(record, dict) or set(record) != APPROVAL_FIELDS:
        raise ConfigurationError("Invalid final protocol approval schema")
    if (type(record["schema_version"]) is not int or record["schema_version"] != 1 or
            record["status"] != "APPROVED_REVISED_STAGE5_RESERVED_FINAL_PROTOCOL_PREPARATION_ONLY" or
            record["approved_by"] != "researcher" or
            record["source"] != "direct user message in this chat" or
            record["scopes"] != ["final_specific_preparation_and_implementation_subject_to_independent_review"] or
            record["bindings"] != expected_approval_bindings() or
            not isinstance(record["statement"], str) or
            _sha256_bytes(record["statement"].encode("utf-8")) != APPROVAL_STATEMENT_SHA256 or
            "It does not authorize reserved-final execution." not in record["statement"]):
        raise ConfigurationError("Missing, stale, or mismatched final protocol researcher approval")


def validate_subject_metadata(metadata):
    """Use allocation metadata only; do not open reserved baseline evidence."""
    if not isinstance(metadata, dict) or metadata.get("benchmark_type") != "Mixed":
        raise ConfigurationError("Invalid reserved-final allocation metadata")
    final = metadata.get("final_subjects")
    development = metadata.get("pilot_subjects")
    if (not isinstance(final, list) or not isinstance(development, list) or
            len(final) != 44 or len(development) != 12 or
            any(not isinstance(s, str) for s in final + development) or
            len(set(final)) != 44 or len(set(development)) != 12 or
            set(final) & set(development) or
            _sequence_sha256(final) != FINAL_SUBJECTS_SHA256 or
            _sequence_sha256(development) != DEVELOPMENT_SUBJECTS_SHA256 or
            sum(s.startswith("codeflaws:") for s in final) != 29 or
            sum(s.startswith("introclass:") for s in final) != 15):
        raise ConfigurationError("Reserved-final subject allocation differs from approval")
    runs = metadata.get("runs")
    bindings = metadata.get("subject_bindings")
    candidates = metadata.get("candidate_subjects")
    if not all(isinstance(x, dict) for x in (runs, bindings, candidates)):
        raise ConfigurationError("Missing final baseline allocation metadata")
    baseline_rows = []
    for subject in final:
        bound = bindings.get(subject)
        one = runs.get(subject)
        if (subject not in candidates or not isinstance(bound, dict) or
                not isinstance(one, list) or len(one) != 1 or not isinstance(one[0], dict) or
                set(one[0]) != {"evidence", "validation"} or
                not isinstance(one[0]["evidence"], str) or not one[0]["evidence"] or
                one[0]["validation"] is not None or
                one[0]["evidence"] != bound.get("evidence") or
                bound.get("benchmark_type") != (
                    "Codeflaws" if subject.startswith("codeflaws:") else "IntroClass") or
                type(bound.get("oracle_execution_timeout_seconds")) is not int or
                bound["oracle_execution_timeout_seconds"] != 2 or
                type(bound.get("c_kill_grace_seconds")) is not int or
                bound["c_kill_grace_seconds"] != 2):
            raise ConfigurationError("Final baseline/run metadata differs from approval")
        baseline_rows.append((subject, one[0], bound["evidence"], bound["benchmark_type"],
                              bound["oracle_execution_timeout_seconds"],
                              bound["c_kill_grace_seconds"]))
    encoded = json.dumps(baseline_rows, sort_keys=True, ensure_ascii=False,
                         separators=(",", ":")).encode("utf-8")
    if _sha256_bytes(encoded) != FINAL_BASELINE_METADATA_SHA256:
        raise ConfigurationError("Final baseline metadata identity differs from approved allocation")
    return final


def approved_configuration(final_subjects):
    """Configuration proposal in memory, never a runnable plan."""
    return {
        "N": 30, "D": 22, "final_subjects": list(final_subjects),
        "noise_rates": list(RATES), "seeds": list(SEEDS), "repetitions": 30,
        "planned_units": 3960, "conditions": list(CONDITIONS),
        "whole_unit_timeout_seconds": 900, "oracle_execution_timeout_seconds": 2,
        "c_kill_grace_seconds": 2,
        "approved_protocol_sha256": PROTOCOL_SHA256,
        "protocol_approval_sha256": APPROVAL_SHA256,
        "development_parameter_freeze_sha256": DEVELOPMENT_FREEZE_SHA256,
        "development_scientific_source_identity": DEVELOPMENT_SOURCE_IDENTITY,
    }


def validate_proposed_configuration(config, metadata):
    """One indexed seed per repetition; no seed-by-repetition nested loop."""
    final = validate_subject_metadata(metadata)
    expected = approved_configuration(final)
    if not isinstance(config, dict) or set(config) != CONFIG_FIELDS:
        raise ConfigurationError("Final configuration has missing or unsupported fields")
    for key in ("N", "D", "repetitions", "planned_units", "whole_unit_timeout_seconds",
                "oracle_execution_timeout_seconds", "c_kill_grace_seconds"):
        if type(config[key]) is not int:
            raise ConfigurationError(f"Final configuration {key} must be an integer")
    if (not isinstance(config["noise_rates"], list) or
            any(type(rate) is not float for rate in config["noise_rates"]) or
            not isinstance(config["seeds"], list) or
            any(type(seed) is not int or not 0 <= seed < 2**32 for seed in config["seeds"]) or
            len(config["seeds"]) != 30 or len(set(config["seeds"])) != 30 or
            config["repetitions"] != len(config["seeds"]) or
            config != expected):
        raise ConfigurationError("Final configuration differs from approved 30-repetition protocol")
    runs = metadata["runs"]
    keys = {
        (subject, runs[subject][0]["evidence"], rate, repetition, seed, 30, 22)
        for subject, rate, (repetition, seed) in itertools.product(
            final, config["noise_rates"], enumerate(config["seeds"], start=1)
        )
    }
    if len(keys) != config["planned_units"] or len(keys) != 3960:
        raise ConfigurationError("Final unit identities are incomplete or duplicated")
    return len(keys)


def require_final_protocol_approval():
    """Production read-only gate for final-specific preparation work only."""
    if sys.flags.optimize:
        raise ConfigurationError("Optimized Python is not approved for final protocol validation")
    paths = ((PROTOCOL, PROTOCOL_REL), (APPROVAL, APPROVAL_REL),
             (DEVELOPMENT_FREEZE, DEVELOPMENT_FREEZE_REL),
             (DEVELOPMENT_APPROVAL, DEVELOPMENT_APPROVAL_REL), (SUBJECTS, SUBJECTS_REL))
    if any(path != ROOT / relative for path, relative in paths):
        raise ConfigurationError("Final protocol evidence path differs from approved location")
    for path, expected in ((PROTOCOL, PROTOCOL_SHA256),
                           (DEVELOPMENT_FREEZE, DEVELOPMENT_FREEZE_SHA256),
                           (DEVELOPMENT_APPROVAL, DEVELOPMENT_APPROVAL_SHA256)):
        _require_hash(path, expected)
    validate_approval_record(_regular_json(APPROVAL, APPROVAL_SHA256))
    subjects_snapshot = _verified_bytes(SUBJECTS, SUBJECTS_SHA256)
    if source_identity() != DEVELOPMENT_SOURCE_IDENTITY:
        raise ConfigurationError("Development scientific source identity changed; final code needs review")
    freeze = development_freeze.validate_completed_freeze()
    if (not isinstance(freeze, dict) or freeze.get("verdict") != "PASS" or
            freeze.get("sha256") != DEVELOPMENT_FREEZE_SHA256 or
            freeze.get("parameters") != {"N": 30, "D": 22}):
        raise ConfigurationError("Development parameter freeze did not validate")
    metadata = _load_verified_subjects(subjects_snapshot)
    final = validate_subject_metadata(metadata)
    count = validate_proposed_configuration(approved_configuration(final), metadata)
    return metadata, count


def check_preparation(config=None):
    metadata, count = require_final_protocol_approval()
    if config is None:
        config = approved_configuration(metadata["final_subjects"])
    validate_proposed_configuration(config, metadata)
    return {
        "status": "PROTOCOL_VALIDATED_CONFIGURATION_READY",
        "planned_unit_keys_checked": count,
        "development_scientific_source_identity": DEVELOPMENT_SOURCE_IDENTITY,
        "final_specific_code_identity": "NOT_BOUND",
        "final_execution_adapter": "NOT_IMPLEMENTED",
        "reserved_final_execution": "NOT_AUTHORIZED",
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description="Read-only reserved-final protocol gate")
    parser.add_argument("action", nargs="?", default="check-preparation")
    parser.add_argument("--configuration", type=Path,
                        help="Read-only JSON proposal with the exact approved configuration fields")
    args = parser.parse_args(argv)
    try:
        config = _regular_json(args.configuration) if args.configuration else None
        result = check_preparation(config)
        if args.action != "check-preparation":
            result = {**result, "status": "NOT_IMPLEMENTED",
                      "requested_action": args.action}
            print(json.dumps(result, sort_keys=True))
            return 2
    except (ConfigurationError, OSError, KeyError, TypeError, UnicodeError) as exc:
        print(json.dumps({"status": "NOT_AUTHORIZED", "reason": str(exc)}, sort_keys=True))
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

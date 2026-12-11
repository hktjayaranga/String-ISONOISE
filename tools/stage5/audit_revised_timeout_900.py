"""Read-only Stage 5 scientific audit adapter for a later approved 900s pilot.

No campaign entry point is provided while the revised research protocol remains
unresolved. Historical 600-second audit code remains unchanged.
"""
import importlib.util
import hashlib
import json
from pathlib import Path
import subprocess

from string_isonoise.configuration import load_config
from string_isonoise.exceptions import ConfigurationError
from tools.stage5.revised_timeout_900 import load_policy, verify_revised_unit

ROOT = Path(__file__).resolve().parents[2]


def audit_c_watchdog_provenance():
    """Independently verify the frozen C watchdog and current GNU executable."""
    from string_isonoise.oracle.c_trusted_oracle import GNU_WATCHDOG, GNU_WATCHDOG_SHA256

    def sha(path):
        return hashlib.sha256(Path(path).read_bytes()).hexdigest()

    gnu = Path("/usr/bin/gnutimeout")
    expected_gnu = "1ba715580334044dbd32873bddd7f8a19687cda1cf5e9f44be7266af6c048766"
    if (GNU_WATCHDOG != gnu or GNU_WATCHDOG_SHA256 != expected_gnu or
        gnu.is_symlink() or not gnu.is_file() or sha(gnu) != expected_gnu):
        raise AssertionError("Problem 2 provenance audit: live GNU watchdog identity differs")
    version = subprocess.run([str(gnu), "--version"], capture_output=True, text=True, check=True)
    if not version.stdout.startswith("timeout (GNU coreutils) 9.7\n"):
        raise AssertionError("Problem 2 provenance audit: live watchdog is not GNU coreutils 9.7")

    subjects = load_config(ROOT / "config/subjects_stage5_g2f600_pilot.yaml")
    handoff = ROOT / "results/stage4/final-audit-g2f600/corpus/stage5-handoff.json"
    if (Path(subjects["stage4_handoff"]).resolve() != handoff or
        subjects["stage4_handoff_sha256"] != sha(handoff)):
        raise AssertionError("Problem 2 provenance audit: frozen handoff identity differs")
    entries = json.loads(handoff.read_text())
    by_key = {entry["benchmark"] + ":" + entry["subject_id"]: entry for entry in entries}
    c_keys = [key for key in subjects["pilot_subjects"] if key.startswith(("codeflaws:", "introclass:"))]
    if len(c_keys) != 10 or len(subjects["pilot_subjects"]) != 12 or len(set(c_keys)) != 10:
        raise AssertionError("Problem 2 provenance audit: wrong development C scope")
    historical = {"watchdog_path": "/usr/bin/timeout",
                  "watchdog_sha256": "f84e76ea4da1e0c4e92254bd0d7dccdabe2c8b3098e734f27997dae3ee5d8e02"}
    for key in c_keys:
        entry = by_key[key]
        evidence = Path(entry["evidence"])
        context = json.loads((evidence / "context.json").read_text())
        execution = context["benchmark_identity"]["execution"]
        completion_path = Path(entry["completion_manifest"])
        completion = json.loads(completion_path.read_text())
        audit_path = Path(entry["independent_audit"])
        audit = json.loads(audit_path.read_text())
        receipt = json.loads((audit_path.parent / "receipt.json").read_text())
        if (context["subject"] != entry["subject_id"] or
            context["benchmark_identity"] != entry["source_reference_identity"] or
            {name: execution.get(name) for name in historical} != historical or
            sha(completion_path) != entry["completion_sha256"] or
            any(sha(evidence / name.removeprefix("evidence/")) != value
                for name, value in completion["artifacts"].items()
                if name.startswith("evidence/")) or
            audit["outcome"] != "PASS" or
            audit["details"]["handoff"] != {k: v for k, v in entry.items() if k != "independent_audit"} or
            sha(audit_path) != receipt["result_sha256"] or
            sha(audit_path.parent / "execution.log") != receipt["log_sha256"]):
            raise AssertionError(f"Problem 2 provenance audit: historical C evidence differs: {key}")
    return {"historical_c_subjects": 10, "live_gnu_sha256": expected_gnu}


def audit_p2_approval(record_path=None, policy_path=None):
    """Independently check the scoped timeout approval and reviewed bindings."""
    from string_isonoise.experiment import runner
    from string_isonoise.io import read_json
    from string_isonoise.stage5.noise_policy import P3_APPROVAL, validate_p3_approval
    from tools.stage5.audit_revised_selection import audit_p1_approval

    policy_path = Path(policy_path) if policy_path is not None else ROOT / "config/stage5_revised_benchmark_timeout_900.yaml"
    record_path = Path(record_path) if record_path is not None else ROOT / "docs/protocol-records/stage5-problem2-timeout-approval.json"
    def require(condition, message):
        if not condition:
            raise AssertionError("Problem 2 approval audit: " + message)
    def sha(path):
        return hashlib.sha256(path.read_bytes()).hexdigest()

    policy = load_config(policy_path)
    expected = {
        "status": "approved_researcher",
        "historical_config": "config/pilot.yaml",
        "subjects": "config/subjects_stage5_g2f600_pilot.yaml",
        "subject_overrides": "config/subjects_stage5_revised_timeout_overrides.yaml",
        "output": "results/stage5/g2f600/revised-benchmark-timeout-pilot",
        "timeout_seconds": 900,
        "oracle_execution_timeout_seconds": {"QuixBugs": None, "IntroClass": 2, "Codeflaws": 2},
        "c_kill_grace_seconds": 2,
        "execution_identity": "stage5-revised-benchmark-timeout-900-v2",
        "protocol_version": "uncapped-query-matched-benchmark-timeout-v2",
    }
    require(policy == expected, "timeout terms or approved status differ")
    require(runner.REVISED_TIMEOUT_EXECUTION_IDENTITY == expected["execution_identity"] and
            runner.REVISED_TIMEOUT_PROTOCOL_VERSION == expected["protocol_version"] and
            runner.REVISED_ORACLE_TIMEOUT_SECONDS == expected["oracle_execution_timeout_seconds"],
            "runner execution identity or benchmark limits differ")
    require(record_path.is_file(), "scoped approval record is missing")
    original_path = ROOT / "docs/protocol-records/stage5-problem2-timeout-approval-original-c6dd5cd6.json"
    require(original_path.is_file() and sha(original_path) ==
            "c963b5215f9e043b16509c440ab7cc0c5683d5a17b81f407b8b753e3e527dcbc",
            "original scoped approval provenance is missing or changed")
    prior_path = ROOT / "docs/protocol-records/stage5-problem2-timeout-approval-original-04e930f7.json"
    require(prior_path.is_file() and sha(prior_path) ==
            "64182656132c520514d18cdd6de93c71424552f810fb0a2c56fdefbb4c031dd3",
            "prior scoped approval provenance is missing or changed")
    record = json.loads(record_path.read_text())
    require(isinstance(record, dict) and set(record) == {
        "status", "approved_by", "source", "statement", "policy_version", "scopes", "bindings"
    }, "approval record structure")
    require(record["status"] == "APPROVED_REVISED_BENCHMARK_TIMEOUT_POLICY" and
            record["approved_by"] == "researcher" and
            record["source"] == "direct user message in this chat" and
            isinstance(record["statement"], str) and
            hashlib.sha256(record["statement"].encode()).hexdigest() ==
            "3e35183d38dd5e04067b6c76bd368887613f662abadf38632229dfce67c78986" and
            record["policy_version"] == expected["protocol_version"] and
            record["scopes"] == [f"P2.{number}" for number in range(1, 9)],
            "approval scope, version, or statement")
    require(isinstance(record["bindings"], dict) and
            record["bindings"].get("source_identity") ==
            "a14e42ca6dffc19abd9e537642ba1c6daa6fb99fea24b66aa14824e9a170567d",
            "source rebinding differs from researcher decision")
    files = {
        "policy": policy_path,
        "policy_document": ROOT / "docs/STAGE5_PROBLEM2_TIMEOUT_POLICY_VERIFICATION.md",
        "subject_overrides": ROOT / "config/subjects_stage5_revised_timeout_overrides.yaml",
        "development_subjects": ROOT / "config/subjects_stage5_g2f600_pilot.yaml",
        "experiment_config": ROOT / "config/pilot.yaml",
        "development_allocation": ROOT / "results/stage5/g2f600/corpus-report/clean-accepted-subjects.json",
        "historical_plan": ROOT / "results/stage5/g2f600/uncapped-pilot-preparation/experiment-plan.json",
        "planner_code": ROOT / "tools/stage5/revised_timeout_900.py",
        "scientific_adapter_code": ROOT / "tools/stage5/audit_revised_timeout_900.py",
    }
    require(record["bindings"] == {
        **{name: sha(path) for name, path in files.items()},
        "source_identity": runner.source_identity()}, "stale or incompatible file/source identity")
    config, subjects = load_config(files["experiment_config"]), load_config(files["development_subjects"])
    allocation, plan = read_json(files["development_allocation"]), read_json(files["historical_plan"])
    overlay = load_config(files["subject_overrides"])
    development = {row["benchmark"] + ":" + row["subject_id"] for row in allocation["subjects"]
                   if row["allocation"] == "development"}
    reserved = {row["benchmark"] + ":" + row["subject_id"] for row in allocation["subjects"]
                if row["allocation"] == "reserved_final"}
    quixbugs = {key for key in development if subjects["subject_bindings"][key]["benchmark_type"] == "QuixBugs"}
    require(len(development) == 12 and len(reserved) == 44 and not development & reserved and
            set(subjects["pilot_subjects"]) == development and set(subjects["final_subjects"]) == reserved and
            len(config["ND_candidates"]) == 25 and config["noise_rates"] == [0.05, 0.1, 0.2] and
            config["seeds"] == [101, 202, 303] and config["timeout_seconds"] == 600 and
            config["oracle_execution_timeout_seconds"] == 2 and
            (plan["planned"], plan["configurations"], plan["per_configuration"]) == (2700, 25, 108),
            "frozen development allocation or historical design differs")
    require(all(subjects["subject_bindings"][key]["oracle_execution_timeout_seconds"] == 2 and
                (key in quixbugs or subjects["subject_bindings"][key]["c_kill_grace_seconds"] == 2)
                for key in development), "frozen per-family timeout bindings differ")
    require(set(overlay) == {"historical_subjects", "historical_subjects_sha256", "pilot_subject_overrides"} and
            overlay["historical_subjects"] == expected["subjects"] and
            overlay["historical_subjects_sha256"] == sha(files["development_subjects"]) and
            set(overlay["pilot_subject_overrides"]) == quixbugs and
            all(value == {"oracle_execution_timeout_seconds": None}
                for value in overlay["pilot_subject_overrides"].values()),
            "revised subject overlay differs")
    require(audit_p1_approval()["verdict"] == "PASS", "Problem 1 scoped approval is invalid")
    validate_p3_approval(read_json(P3_APPROVAL))
    provenance = audit_c_watchdog_provenance()
    return {"verdict": "PASS", "policy_sha256": sha(policy_path),
            "approval_sha256": sha(record_path), "source_identity": runner.source_identity(),
            "development_subjects": 12, "reserved_final_subjects": 44,
            "problem1_approval": "PASS", "problem3_approval": "PASS", **provenance}


def scientific_auditor(policy=None, *, protocol_version=None):
    policy = load_policy() if policy is None else policy
    path = ROOT / "tools/stage5/audit_g2f600_pilot.py"
    spec = importlib.util.spec_from_file_location("stage5_historical_scientific_audit_for_revised_timeout", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    def verify_900(output, settings, historical_call_timeout):
        # The historical scientific reconstruction calls its verifier with 600.
        # The revised adapter replaces only that receipt expectation.
        if historical_call_timeout != 600 or Path(settings["unit_output"]) != Path(output):
            raise ConfigurationError("Revised scientific audit received mismatched unit identity")
        revised_settings = dict(settings)
        if protocol_version is not None:
            if revised_settings.get("protocol_version") != "uncapped-query-matched-v1":
                raise ConfigurationError("Unexpected scientific audit compatibility settings")
            revised_settings["protocol_version"] = protocol_version
        return verify_revised_unit(revised_settings, policy)

    module.verify = verify_900
    if protocol_version is not None:
        historical_audit_unit = module.audit_unit

        def audit_revised_unit(settings, paired, cache, training_cache):
            if settings.get("protocol_version") != protocol_version:
                raise ConfigurationError("Wrong revised scientific protocol")
            # The saved historical auditor asserts its original protocol tag.
            # Only that assertion sees the legacy tag; verify_900 restores the
            # real settings before checking the 900-second receipt identity.
            compatible = {**settings, "protocol_version": "uncapped-query-matched-v1"}
            return historical_audit_unit(compatible, paired, cache, training_cache)

        module.audit_unit = audit_revised_unit
    return module

"""Synthetic frozen C evidence and the revised historical/live watchdog boundary."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path

import pytest
import yaml

from string_isonoise import GRAMMAR2FIX_COMMIT
from string_isonoise.exceptions import ConfigurationError, InvalidEvidence
from string_isonoise.experiment import runner
from string_isonoise.io import evidence_digest, read_json, write_json
from string_isonoise.models import Label
from string_isonoise.oracle import c_trusted_oracle as c_oracle
from tools.stage5 import revised_timeout_900 as revised


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


@pytest.fixture
def provenance(tmp_path, monkeypatch):
    subject = "113-A-bug-683826-683913"
    key = "codeflaws:" + subject
    benchmark = tmp_path / "synthetic-benchmark"
    benchmark.mkdir()
    source = benchmark / "fixture.c"
    source.write_text("int main(void) { return 0; }\n")
    evidence_dir = tmp_path / "stage4-attempt" / "evidence"
    evidence_dir.mkdir(parents=True)
    build_dir = tmp_path / "synthetic-build"
    build_dir.mkdir()
    build = {"family": "Codeflaws", "subject": subject,
             "compiler": "/synthetic/gcc", "compiler_sha256": "a" * 64,
             "binary_sha256": {"buggy": "b" * 64, "golden": "c" * 64}}
    write_json(build_dir / "build.json", build)
    old_execution = {
        "stdin": "GNU echo single argument", "stdout": "UTF-8 universal newlines",
        "echo_path": "/synthetic/echo", "echo_sha256": "d" * 64,
        "platform": "synthetic-linux", "libc": ["glibc", "synthetic"],
        "watchdog_path": "/usr/bin/timeout",
        "watchdog_sha256": runner._HISTORICAL_C_WATCHDOG["watchdog_sha256"],
        "watchdog_kill_grace_seconds": 2,
        "cwd": "disposable temporary directory", "output_limit_bytes": 4 * 1024 * 1024,
    }
    live_execution = {**old_execution, "watchdog_path": str(c_oracle.GNU_WATCHDOG),
                      "watchdog_sha256": c_oracle.GNU_WATCHDOG_SHA256}
    identity = {"family": "Codeflaws", "subject": subject,
                "sha256": {"fixture.c": sha(source)}, "build": build,
                "execution": old_execution, "commit": "synthetic-source"}
    metadata = {
        "subject": subject, "benchmark_type": "Codeflaws", "benchmark_path": str(benchmark),
        "benchmark_identity": identity, "grammar2fix_commit": GRAMMAR2FIX_COMMIT,
        "f": ["a"], "fmin": "a", "multiple_inputs": False,
        "run_seed": 17, "run_id": "synthetic-clean", "allowed_characters": None,
    }
    write_json(evidence_dir / "context.json", metadata)
    (evidence_dir / "evidence.jsonl").write_text('{"input": ["a"], "label": "Fail"}\n')
    (evidence_dir / "provenance.jsonl").write_text(
        '{"input": ["a"], "query_order": 0, "stage": "trusted_seed", "branch_id": "initial"}\n')
    write_json(evidence_dir / "manifest.json", {
        "schema_version": 1, "condition": "clean", "scope": "selected_learning_run",
        "evidence_sha256": evidence_digest({("a",): Label.FAIL}),
    })
    write_json(evidence_dir / "request.json", {"oracle_timeout": 2, "c_kill_grace_seconds": 2})
    write_json(evidence_dir / "complete_oracle.json", {"synthetic": True})
    (evidence_dir / "online_noise.jsonl").write_text("")
    (evidence_dir / "upstream_predictions.jsonl").write_text("")
    write_json(evidence_dir / "instrumentation.json", {"synthetic": True})
    (evidence_dir / "upstream.log").write_text("synthetic only\n")
    evidence_hashes = {p.name: sha(p) for p in evidence_dir.iterdir() if p.suffix in (".json", ".jsonl")}
    completion = {"campaign_identity": "synthetic-stage4",
                  "artifacts": {"evidence/" + p.name: sha(p) for p in evidence_dir.iterdir()},
                  "verification": {"outcome": "ok"}}
    completion_path = evidence_dir.parent / "completion.json"
    write_json(completion_path, completion)
    audit_dir = tmp_path / "synthetic-audit"
    audit_dir.mkdir()
    audit_path = audit_dir / "result.json"
    (audit_dir / "execution.log").write_text("synthetic audit\n")
    binding = {"benchmark_type": "Codeflaws", "subject": subject,
               "benchmark": str(benchmark), "evidence": str(evidence_dir),
               "c_build_root": str(build_dir), "c_kill_grace_seconds": 2}
    entry = {"benchmark": "codeflaws", "subject_id": subject,
             "settings": binding, "evidence": str(evidence_dir),
             "source_reference_identity": identity,
             "completion_manifest": str(completion_path),
             "completion_sha256": sha(completion_path),
             "independent_audit": str(audit_path)}
    write_json(audit_path, {"outcome": "PASS", "details": {
        "handoff": {k: v for k, v in entry.items() if k != "independent_audit"}}})
    write_json(audit_dir / "receipt.json", {"result_sha256": sha(audit_path),
                                              "log_sha256": sha(audit_dir / "execution.log")})
    handoff_path = tmp_path / "handoff.json"
    handoff_path.write_text(json.dumps([entry]))
    subjects_path = tmp_path / "subjects.yaml"
    subjects_path.write_text(yaml.safe_dump({
        "stage4_handoff": str(handoff_path), "stage4_handoff_sha256": sha(handoff_path),
        "pilot_subjects": [key], "final_subjects": [], "subject_bindings": {key: binding},
    }))
    settings = {**binding, "subject_key": key, "stage4_handoff_sha256": sha(handoff_path),
                "evidence_artifacts": evidence_hashes,
                "execution_identity": runner.REVISED_TIMEOUT_EXECUTION_IDENTITY,
                "protocol_version": runner.REVISED_TIMEOUT_PROTOCOL_VERSION,
                "audited_unit": True, "whole_unit_timeout_seconds": 900,
                "source_sha256": "synthetic-source-identity",
                "unit_output": str(tmp_path / "results/stage5/g2f600/revised-benchmark-timeout-pilot/raw/unit"),
                "representation": {"arity": 1, "fixed_f": ["a"]}}

    class FakeSpec:
        def __init__(self):
            self.root = benchmark
            self.build_dir = build_dir

        def identity(self):
            return {**identity, "execution": deepcopy(live_execution)}

    spec = FakeSpec()
    monkeypatch.setattr(runner, "_STAGE5_ROOT", tmp_path)
    monkeypatch.setattr(runner, "_STAGE5_SUBJECTS", subjects_path)
    monkeypatch.setattr(runner, "_STAGE5_HANDOFF", handoff_path)
    monkeypatch.setattr(runner, "source_identity", lambda: "synthetic-source-identity")
    monkeypatch.setattr(runner, "resolve_c_subject", lambda *args, **kwargs: spec)
    monkeypatch.setattr(revised, "require_p2_approval", lambda: {"p2_approval_sha256": "synthetic-approved"})
    monkeypatch.setattr(revised, "load_policy", lambda: {"synthetic": True})
    monkeypatch.setattr(revised, "check_revised_settings", lambda *_args: None)
    return settings, metadata, evidence_dir, spec, live_execution, handoff_path


def test_approved_historical_uutils_and_live_gnu(provenance):
    settings, _, _, _, _, _ = provenance
    evidence, context = runner.load_training(settings)
    assert evidence.T == {("a",): Label.FAIL}
    assert context.f == ("a",)
    assert runner.load_frozen_stage5_training_for_preflight(settings | {
        "execution_identity": "historical-preflight", "protocol_version": "historical-preflight",
        "unit_output": "historical-preflight"})[0].T == evidence.T


def test_historical_execution_stays_strict_outside_revised_workflow(provenance):
    settings, *_ = provenance
    historical = settings | {"execution_identity": "historical-experiment",
                             "protocol_version": "historical-experiment",
                             "unit_output": "historical-experiment"}
    with pytest.raises(ConfigurationError, match="C execution environment differs"):
        runner.load_training(historical)


@pytest.mark.parametrize("change,reason", [
    ("historical_hash", "Historical C source/reference identity"),
    ("historical_as_gnu", "Historical C source/reference identity"),
    ("missing_historical", "Historical C source/reference identity"),
    ("evidence_file", "Historical C evidence file"),
    ("manifest", "Evidence fingerprint"),
    ("evidence_index", "Historical C evidence manifest"),
    ("subject", "Evidence subject"),
    ("handoff", "Frozen Stage 4 handoff"),
    ("compiler", "C build differs"),
    ("live_uutils", "Live C watchdog"),
    ("live_hash", "Live C watchdog"),
    ("missing_live", "Live C watchdog"),
    ("unrelated_execution", "Unapproved C execution-environment"),
    ("scope", "outside approved revised Stage 5 scope"),
    ("source", "outside approved revised Stage 5 scope"),
])
def test_unapproved_provenance_rejected(provenance, change, reason):
    settings, metadata, evidence_dir, spec, live, _ = provenance
    if change in {"historical_hash", "historical_as_gnu", "missing_historical"}:
        value = deepcopy(metadata)
        ex = value["benchmark_identity"]["execution"]
        if change == "historical_hash": ex["watchdog_sha256"] = "0" * 64
        if change == "historical_as_gnu": ex.update(watchdog_path=str(c_oracle.GNU_WATCHDOG),
                                                   watchdog_sha256=c_oracle.GNU_WATCHDOG_SHA256)
        if change == "missing_historical": value["benchmark_identity"].pop("execution")
        write_json(evidence_dir / "context.json", value)
    elif change == "evidence_file":
        (evidence_dir / "upstream.log").write_text("altered\n")
    elif change == "manifest":
        record = read_json(evidence_dir / "manifest.json")
        record["evidence_sha256"] = "0" * 64
        write_json(evidence_dir / "manifest.json", record)
    elif change == "evidence_index":
        settings["evidence_artifacts"]["context.json"] = "0" * 64
    elif change == "subject": settings["subject"] = "different-subject"
    elif change == "handoff": settings["stage4_handoff_sha256"] = "0" * 64
    elif change == "compiler":
        build = read_json(spec.build_dir / "build.json")
        build["compiler_sha256"] = "0" * 64
        write_json(spec.build_dir / "build.json", build)
    elif change == "live_uutils": live["watchdog_path"] = "/usr/bin/timeout"
    elif change == "live_hash": live["watchdog_sha256"] = "0" * 64
    elif change == "missing_live": live.pop("watchdog_path")
    elif change == "unrelated_execution": live["platform"] = "different-platform"
    elif change == "scope": settings["protocol_version"] = "unapproved-protocol"
    elif change == "source": settings["source_sha256"] = "stale-source"
    with pytest.raises((ConfigurationError, InvalidEvidence), match=reason):
        runner.load_training(settings)


def test_missing_p2_policy_authorization_rejected(provenance, monkeypatch):
    settings, *_ = provenance
    monkeypatch.setattr(revised, "require_p2_approval", lambda: (_ for _ in ()).throw(
        ConfigurationError("missing scoped P2 authorization")))
    with pytest.raises(ConfigurationError, match="missing scoped P2 authorization"):
        runner.load_training(settings)

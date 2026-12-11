"""Synthetic final preparation tests; no reserved-final evidence is opened."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from string_isonoise.core.context import Grammar2FixContext
from string_isonoise.core.trusted_set import general_inputs
from string_isonoise.exceptions import ConfigurationError
from string_isonoise.io import evidence_digest
from string_isonoise.models import Label
from string_isonoise.oracle.c_trusted_oracle import c_validation_inputs
from string_isonoise.stage4.common import digest
from string_isonoise.stage4.campaign import artifacts
from string_isonoise.stage4.verification import REPLAY
from tools.stage5 import audit_revised_final_preparation as independent
from tools.stage5 import revised_final_preparation as prep
from tools.stage5 import revised_final_protocol_gate as gate


def synthetic_run(subject, *, only_trusted=False):
    training = {("x",): Label.FAIL}
    if not only_trusted:
        training.update({("a",): Label.FAIL, ("b",): Label.PASS,
                         ("c",): Label.PASS, ("d",): Label.PASS, ("e",): Label.FAIL})
    context = Grammar2FixContext.from_input(("x",), "a")
    binding = {"subject_key": subject, "run_id": "clean-run-1",
               "evidence_sha256": evidence_digest(training),
               "completion_sha256": "1" * 64, "stage4_audit_sha256": "2" * 64,
               "stage4_handoff_sha256": "3" * 64,
               "benchmark_identity_sha256": "5" * 64,
               "historical_watchdog_sha256": prep.HISTORICAL_WATCHDOG["watchdog_sha256"],
               "live_watchdog_sha256": prep.LIVE_WATCHDOG["watchdog_sha256"]}
    binding.update(prep.verify_validation_separation(training, (("z",),)))
    return prep.BoundRun(binding, training, context)


def synthetic_config(subjects=("synthetic:C1", "synthetic:C2"),
                     rates=(0.05, 0.10, 0.20), seeds=(101, 202, 303)):
    return {"final_subjects": list(subjects), "noise_rates": list(rates),
            "seeds": list(seeds), "repetitions": len(seeds),
            "planned_units": len(subjects) * len(rates) * len(seeds),
            "N": 30, "D": 22, "conditions": list(gate.CONDITIONS),
            "whole_unit_timeout_seconds": 900,
            "oracle_execution_timeout_seconds": 2, "c_kill_grace_seconds": 2}


@pytest.fixture
def prepared(tmp_path):
    config = synthetic_config()
    runs = {subject: synthetic_run(subject) for subject in config["final_subjects"]}
    plan = prep.build_plan(config, runs)
    manifests = prep.prepare_manifests(plan, runs)
    output = tmp_path / "synthetic-package"
    prep.publish_package(output, plan, manifests)
    return output, config, runs, plan, manifests


def rewrite_plan_and_index(output, plan):
    raw = prep.canonical_bytes(plan)
    (output / "experiment-plan.json").write_bytes(raw)
    index_path = output / "package-index.json"
    index = json.loads(index_path.read_text())
    index["plan_sha256"] = sha256(raw).hexdigest()
    index_path.write_bytes(prep.canonical_bytes(index))


def test_full_synthetic_grid_has_3960_unique_units_and_one_seed_per_repetition():
    subjects = tuple(f"synthetic:C{i:02d}" for i in range(44))
    config = synthetic_config(subjects, tuple(gate.RATES), tuple(gate.SEEDS))
    runs = {subject: synthetic_run(subject) for subject in subjects}
    plan = prep.build_plan(config, runs)
    assert plan["planned_units"] == len(plan["units"]) == 3960
    assert len({row["unit_id"] for row in plan["units"]}) == 3960
    assert len({(row["subject_key"], row["requested_rate"], row["repetition_index"],
                 row["base_seed"]) for row in plan["units"]}) == 3960
    assert {row["conditions"][0] for row in plan["units"]} == {"NC"}
    assert all(row["base_seed"] == gate.SEEDS[row["repetition_index"] - 1]
               for row in plan["units"])
    assert plan["dependencies"] == prep.dependency_identity()
    assert all(row["historical_watchdog_sha256"] ==
               prep.HISTORICAL_WATCHDOG["watchdog_sha256"] and
               row["live_watchdog_sha256"] == prep.LIVE_WATCHDOG["watchdog_sha256"]
               for row in plan["units"])


def test_byte_identical_preparation_and_independent_audit(prepared, tmp_path, monkeypatch):
    output, config, runs, plan, manifests = prepared
    monkeypatch.setattr("subprocess.Popen", lambda *a, **k: pytest.fail("worker launched"))
    monkeypatch.setattr("os.system", lambda *a, **k: pytest.fail("command launched"))
    other_plan = prep.build_plan(deepcopy(config), runs)
    other_manifests = prep.prepare_manifests(other_plan, runs)
    assert prep.canonical_bytes(plan) == prep.canonical_bytes(other_plan)
    assert manifests == other_manifests
    other = tmp_path / "second-package"
    prep.publish_package(other, other_plan, other_manifests)
    assert {(p.relative_to(output), p.read_bytes()) for p in output.rglob("*") if p.is_file()} == \
           {(p.relative_to(other), p.read_bytes()) for p in other.rglob("*") if p.is_file()}
    report = independent.audit_package(output, config, runs)
    assert report["verdict"] == "PASS" and report["planned_units"] == 18
    assert report["prepared_manifests"] == 18
    assert report["execution_authorized"] is False
    assert plan["duplicate_assignment_groups"]
    assert plan["cross_rate_duplicate_groups"]
    assert len(plan["distinct_assignment_counts"]) == 6
    assert all(row["prepared_units"] == 3 and row["infeasible_units"] == 0 and
               1 <= row["distinct_assignments"] <= 3
               for row in plan["distinct_assignment_counts"])
    protected = {("x",), ("a",)}
    assert all(not protected.intersection(m.selected[i].input for i in range(len(m.selected)))
               for m in [prep.plan_noise(runs[u["subject_key"]].training,
                                          runs[u["subject_key"]].context,
                                          subject=u["subject_key"], run_id=u["run_id"],
                                          rate=u["requested_rate"], seed=u["noise_seed"])
                         for u in plan["units"]])


@pytest.mark.parametrize("change", [
    lambda c: c.update(N=20), lambda c: c.update(D=15),
    lambda c: c["final_subjects"].pop(),
    lambda c: c["seeds"].append(404),
    lambda c: c["seeds"].__setitem__(1, c["seeds"][0]),
    lambda c: c.update(repetitions=30),
    lambda c: c.update(planned_units=999),
    lambda c: c["noise_rates"].append(0.30),
    lambda c: c.update(conditions=["NC", "SISON"]),
    lambda c: c.update(whole_unit_timeout_seconds=600),
])
def test_invalid_grid_rejected(change):
    config = synthetic_config()
    runs = {subject: synthetic_run(subject) for subject in config["final_subjects"]}
    change(config)
    with pytest.raises(ConfigurationError):
        prep.build_plan(config, runs)


def test_changed_clean_training_rejected():
    config = synthetic_config()
    runs = {subject: synthetic_run(subject) for subject in config["final_subjects"]}
    runs[config["final_subjects"][0]].training[("extra",)] = Label.PASS
    with pytest.raises(ConfigurationError, match="Bound training identity"):
        prep.build_plan(config, runs)


def test_changed_bound_watchdog_rejected():
    config = synthetic_config(subjects=("synthetic:C1",), rates=(0.05,), seeds=(101,))
    runs = {"synthetic:C1": synthetic_run("synthetic:C1")}
    runs["synthetic:C1"].binding["live_watchdog_sha256"] = "0" * 64
    with pytest.raises(ConfigurationError, match="C watchdog identity"):
        prep.build_plan(config, runs)


def test_changed_grammar2fix_dependency_manifest_rejected(monkeypatch):
    original_digest = prep.digest
    monkeypatch.setattr(prep, "digest", lambda path:
                        "0" * 64 if Path(path).name == "grammar2fix.sha256.json"
                        else original_digest(path))
    with pytest.raises(ConfigurationError, match="Grammar2Fix manifest identity changed"):
        prep.dependency_identity()


def test_derived_seed_and_manifest_path_collisions_rejected(monkeypatch):
    config = synthetic_config(subjects=("synthetic:C1",), rates=(0.05,), seeds=(101, 202))
    runs = {"synthetic:C1": synthetic_run("synthetic:C1")}
    original_seed = prep.derive_seed
    monkeypatch.setattr(prep, "derive_seed", lambda seed, *parts:
                        1 if parts[0] == "noise" else original_seed(seed, *parts))
    with pytest.raises(ConfigurationError, match="Derived noise-seed collision"):
        prep.build_plan(config, runs)
    monkeypatch.setattr(prep, "derive_seed", original_seed)
    original_fingerprint = prep.fingerprint
    monkeypatch.setattr(prep, "fingerprint", lambda value:
                        "f" * 64 if isinstance(value, list) else original_fingerprint(value))
    with pytest.raises(ConfigurationError, match="Manifest-path collision"):
        prep.build_plan(config, runs)


def test_empty_pool_is_explicit_infeasible_and_no_manifest(tmp_path):
    config = synthetic_config(subjects=("synthetic:C1",), rates=(0.05,), seeds=(101,))
    runs = {"synthetic:C1": synthetic_run("synthetic:C1", only_trusted=True)}
    plan = prep.build_plan(config, runs)
    manifests = prep.prepare_manifests(plan, runs)
    assert manifests == {}
    assert plan["units"][0]["manifest_status"] == "INFEASIBLE_NOISE"
    assert plan["units"][0]["execution_eligible"] is False
    assert plan["units"][0]["unit_output"] is None
    output = tmp_path / "infeasible"
    prep.publish_package(output, plan, manifests)
    result = independent.audit_package(output, config, runs)
    assert result["verdict"] == "PASS" and result["planned_units"] == 1
    assert result["infeasible_units"] == 1 and result["prepared_manifests"] == 0


def test_forged_infeasible_status_and_missing_feasible_manifest_are_rejected(prepared):
    output, config, runs, plan, _ = prepared
    modified = deepcopy(plan)
    unit = modified["units"][0]
    manifest = output / unit["manifest_path"]
    manifest.unlink()
    index_path = output / "package-index.json"
    index = json.loads(index_path.read_text())
    index["manifest_sha256"].pop(unit["manifest_path"])
    index_path.write_bytes(prep.canonical_bytes(index))
    with pytest.raises(ConfigurationError):
        independent.audit_package(output, config, runs)
    unit.update(manifest_status="INFEASIBLE_NOISE", manifest_sha256=None,
                execution_eligible=False, infeasible_reason="forged", selected_input_ids=[],
                actual_flips=0, realized_eligible_rate=None, full_training_fraction=None)
    rewrite_plan_and_index(output, modified)
    with pytest.raises(ConfigurationError):
        independent.audit_package(output, config, runs)


@pytest.mark.parametrize("protected_input", ["x", "a"])
def test_independent_audit_rejects_forged_protected_flip_with_updated_hashes(
        prepared, protected_input):
    output, config, runs, plan, _ = prepared
    modified = deepcopy(plan)
    manifest_path = next((output / "noise-manifests").iterdir())
    relative = str(manifest_path.relative_to(output))
    manifest = json.loads(manifest_path.read_text())
    manifest["selected"][0]["input"] = [protected_input]
    raw = prep.canonical_bytes(manifest)
    manifest_path.write_bytes(raw)
    manifest_hash = sha256(raw).hexdigest()
    next(unit for unit in modified["units"] if unit["manifest_path"] == relative)[
        "manifest_sha256"] = manifest_hash
    rewrite_plan_and_index(output, modified)
    index_path = output / "package-index.json"
    index = json.loads(index_path.read_text())
    index["manifest_sha256"][relative] = manifest_hash
    index_path.write_bytes(prep.canonical_bytes(index))
    with pytest.raises(ConfigurationError, match="Manifest differs from seeded approved noise"):
        independent.audit_package(output, config, runs)


def test_validation_overlap_removed_and_wrong_c_watchdogs_rejected():
    run = synthetic_run("synthetic:C1")
    row = prep.verify_validation_separation(run.training, [("x",), ("z",)])
    assert row["validation_candidate_count"] == 2
    assert row["heldout_validation_count"] == 1
    assert row["validation_overlap_removed"] == 1
    assert row["validation_candidate_inputs_sha256"] != row["heldout_validation_inputs_sha256"]
    with pytest.raises(ConfigurationError, match="No held-out validation"):
        prep.verify_validation_separation(run.training, [("x",)])
    saved = {"execution": {**prep.HISTORICAL_WATCHDOG,
                            "platform": prep.HISTORICAL_PLATFORM},
             "sha256": {"src": "hash"}, "build": {"binary": "hash"},
             "family": "Codeflaws", "subject": "synthetic"}
    live = deepcopy(saved)
    live["execution"].update(prep.LIVE_WATCHDOG)
    live["execution"]["platform"] = prep.LIVE_PLATFORM
    prep.verify_c_provenance(saved, live)
    live["execution"]["watchdog_sha256"] = "0" * 64
    with pytest.raises(ConfigurationError, match="Live C watchdog"):
        prep.verify_c_provenance(saved, live)
    saved["execution"]["watchdog_sha256"] = "0" * 64
    with pytest.raises(ConfigurationError, match="Historical C watchdog"):
        prep.verify_c_provenance(saved, live)


@pytest.mark.parametrize("side,field,value", [
    ("saved", "platform", "Linux-7.0.0-37-generic-x86_64-with-glibc2.43"),
    ("live", "platform", "Linux-7.0.0-43-generic-x86_64-with-glibc2.43"),
    ("live", "platform", "Linux-7.0.0-42-generic-aarch64-with-glibc2.43"),
    ("live", "platform", "Linux-7.0.0-42-generic-x86_64-with-glibc2.44"),
    ("live", "stdin", "changed input convention"),
    ("live", "echo_sha256", "0" * 64),
    ("saved", "watchdog_path", "/usr/bin/gnutimeout"),
    ("live", "watchdog_sha256", "0" * 64),
    ("live", "sha256", {"src": "changed"}),
    ("live", "sha256", {"src": "hash", "tests": "changed"}),
    ("live", "build", {"binary": "changed"}),
    ("live", "family", "IntroClass"),
    ("live", "subject", "other"),
])
def test_exact_kernel_exception_rejects_other_identity_changes(side, field, value):
    saved = {"execution": {**prep.HISTORICAL_WATCHDOG,
                            "platform": prep.HISTORICAL_PLATFORM,
                            "stdin": "same input convention", "echo_sha256": "1" * 64},
             "sha256": {"src": "hash", "tests": "hash"},
             "build": {"binary": "hash"}, "family": "Codeflaws", "subject": "synthetic"}
    live = deepcopy(saved)
    live["execution"].update(prep.LIVE_WATCHDOG)
    live["execution"]["platform"] = prep.LIVE_PLATFORM
    prep.verify_c_provenance(saved, live)
    target = saved if side == "saved" else live
    if field in target["execution"]:
        target["execution"][field] = value
    else:
        target[field] = value
    with pytest.raises(ConfigurationError):
        prep.verify_c_provenance(saved, live)


@pytest.mark.parametrize("tamper", ["missing_index", "missing_manifest", "changed_manifest",
                                   "symlink_manifest", "extra_directory",
                                   "wrong_unit_seed", "wrong_flip_count", "missing_unit",
                                   "duplicate_unit",
                                   "changed_dependencies", "wrong_watchdog_identity",
                                   "forged_duplicate_report", "forged_distinct_count", "extra_file"])
def test_independent_audit_rejects_incomplete_or_tampered_package(prepared, tamper):
    output, config, runs, plan, _ = prepared
    if tamper == "missing_index":
        (output / "package-index.json").unlink()
    elif tamper in {"missing_manifest", "changed_manifest", "symlink_manifest"}:
        manifest = next((output / "noise-manifests").iterdir())
        if tamper == "missing_manifest":
            manifest.unlink()
        elif tamper == "symlink_manifest":
            manifest.unlink()
            manifest.symlink_to(output / "experiment-plan.json")
        else:
            manifest.write_text("{}\n")
    elif tamper == "extra_file":
        (output / "unexpected.txt").write_text("unexpected")
    elif tamper == "extra_directory":
        (output / "unexpected").mkdir()
    else:
        modified = deepcopy(plan)
        if tamper == "wrong_unit_seed": modified["units"][0]["base_seed"] = 999
        if tamper == "wrong_flip_count": modified["units"][0]["actual_flips"] = 99
        if tamper == "missing_unit": modified["units"].pop()
        if tamper == "duplicate_unit": modified["units"][1] = deepcopy(modified["units"][0])
        if tamper == "changed_dependencies":
            modified["dependencies"]["runtime_environment"]["scikit-learn"] = "0"
        if tamper == "wrong_watchdog_identity":
            modified["units"][0]["live_watchdog_sha256"] = "0" * 64
        if tamper == "forged_duplicate_report": modified["duplicate_assignment_groups"] = []
        if tamper == "forged_distinct_count":
            modified["distinct_assignment_counts"][0]["distinct_assignments"] = 99
        rewrite_plan_and_index(output, modified)
    with pytest.raises((ConfigurationError, OSError, ValueError, StopIteration)):
        independent.audit_package(output, config, runs)


def test_create_only_refuses_overwrite_and_preserves_interrupted_package(prepared, tmp_path):
    output, _, _, plan, manifests = prepared
    with pytest.raises((ConfigurationError, FileExistsError)):
        prep.publish_package(output, plan, manifests)
    partial = tmp_path / "partial"
    partial.mkdir()
    (partial / "attempt.txt").write_text("preserve")
    with pytest.raises((ConfigurationError, FileExistsError)):
        prep.publish_package(partial, plan, manifests)
    assert (partial / "attempt.txt").read_text() == "preserve"


def test_production_publisher_requires_phase1_gate(monkeypatch, tmp_path):
    monkeypatch.setattr(prep, "FINAL_PREPARATION", tmp_path / "not-created")
    monkeypatch.setattr(gate, "require_final_protocol_approval",
                        lambda: (_ for _ in ()).throw(ConfigurationError("phase 1 rejected")))
    with pytest.raises(ConfigurationError, match="phase 1 rejected"):
        prep.prepare_approved_package()
    assert not prep.FINAL_PREPARATION.exists()


def test_preparation_authorization_contract_and_missing_record(monkeypatch, tmp_path):
    original = prep.PREPARATION_APPROVAL.read_bytes()
    monkeypatch.setattr(prep, "FINAL_PREPARATION", tmp_path / "unused-package")
    monkeypatch.setattr(prep, "PREPARATION_APPROVAL", tmp_path / "predecessor.json")
    monkeypatch.setattr(prep, "SUCCESSOR_PREPARATION_APPROVAL", tmp_path / "successor.json")
    prep.PREPARATION_APPROVAL.write_bytes(original)
    assert digest(prep.PREPARATION_APPROVAL) == prep.PREDECESSOR_APPROVAL_SHA256
    bindings = prep.successor_preparation_bindings()
    record = {"schema_version": 1,
              "status": "APPROVED_REVISED_STAGE5_FINAL_PREPARATION_KERNEL_TRANSITION_ONLY",
              "approved_by": "researcher", "source": "direct user message in this chat",
              "statement": prep.successor_approval_statement(bindings),
              "scope": prep.PREPARATION_SCOPE, "bindings": bindings}
    with pytest.raises(ConfigurationError):
        prep.require_preparation_approval()
    with pytest.raises(ConfigurationError):
        independent.require_preparation_approval_independent()
    prep.SUCCESSOR_PREPARATION_APPROVAL.write_bytes(prep.canonical_bytes(record))
    assert prep.require_preparation_approval() == digest(prep.SUCCESSOR_PREPARATION_APPROVAL)
    assert independent.require_preparation_approval_independent() == digest(
        prep.SUCCESSOR_PREPARATION_APPROVAL)
    for field, value in (("status", "UNAPPROVED"), ("source", "inferred"),
                         ("scope", "execution"), ("statement", "different")):
        altered = deepcopy(record)
        altered[field] = value
        with pytest.raises(ConfigurationError):
            prep.validate_successor_approval(altered, bindings)
    for field in ("preparation_code_sha256", "independent_auditor_sha256",
                  "protocol_sha256", "output", "predecessor_approval_sha256",
                  "historical_platform", "live_platform", "historical_watchdog",
                  "live_watchdog"):
        altered = deepcopy(record)
        altered["bindings"][field] = "changed"
        with pytest.raises(ConfigurationError):
            prep.validate_successor_approval(altered, bindings)
        prep.SUCCESSOR_PREPARATION_APPROVAL.write_bytes(prep.canonical_bytes(altered))
        with pytest.raises(ConfigurationError):
            prep.require_preparation_approval()
        with pytest.raises(ConfigurationError):
            independent.require_preparation_approval_independent()
    prep.SUCCESSOR_PREPARATION_APPROVAL.write_text("{}\n")
    with pytest.raises(ConfigurationError):
        prep.require_preparation_approval()
    with pytest.raises(ConfigurationError):
        independent.require_preparation_approval_independent()
    for malformed in (b'{"x":', b'{"x":1,"x":2}', b'{"x":NaN}'):
        prep.SUCCESSOR_PREPARATION_APPROVAL.write_bytes(malformed)
        with pytest.raises(ConfigurationError):
            prep.require_preparation_approval()
        with pytest.raises(ConfigurationError):
            independent.require_preparation_approval_independent()
    prep.SUCCESSOR_PREPARATION_APPROVAL.write_bytes(prep.canonical_bytes(record))
    prep.PREPARATION_APPROVAL.write_text("{}\n")
    with pytest.raises(ConfigurationError, match="Original preparation approval"):
        prep.require_preparation_approval()
    with pytest.raises(ConfigurationError, match="Original preparation approval"):
        independent.require_preparation_approval_independent()


def test_production_entry_rejects_missing_phase2_approval_before_evidence(monkeypatch, tmp_path):
    monkeypatch.setattr(prep, "FINAL_PREPARATION", tmp_path / "not-created")
    monkeypatch.setattr(prep, "PREPARATION_APPROVAL", tmp_path / "missing-approval.json")
    monkeypatch.setattr(gate, "require_final_protocol_approval", lambda: ({}, 3960))
    monkeypatch.setattr(prep, "verify_bound_runs",
                        lambda _: pytest.fail("reserved-final evidence opened"))
    with pytest.raises(ConfigurationError):
        prep.prepare_approved_package()
    assert not prep.FINAL_PREPARATION.exists()


def test_direct_production_publisher_rejects_missing_approval(monkeypatch, tmp_path):
    monkeypatch.setattr(prep, "FINAL_PREPARATION", tmp_path / "production-package")
    monkeypatch.setattr(prep, "PREPARATION_APPROVAL", tmp_path / "missing-approval.json")
    monkeypatch.setattr(gate, "require_final_protocol_approval",
                        lambda: ({"final_subjects": []}, 3960))
    monkeypatch.setattr(gate, "approved_configuration", lambda _: {"planned_units": 0})
    with pytest.raises(ConfigurationError):
        prep.publish_package(prep.FINAL_PREPARATION,
                             {"configuration": {"planned_units": 0}}, {})
    assert not prep.FINAL_PREPARATION.exists()


@pytest.fixture
def synthetic_bound_evidence(tmp_path, monkeypatch):
    """Real handoff, completion and receipt files; only bulky C/Stage 4 readers mocked."""
    subject_id = "123-A-bug-1-2"
    key = "codeflaws:" + subject_id
    run = synthetic_run(key)
    benchmark = tmp_path / "benchmark"
    tests_dir = benchmark / subject_id
    tests_dir.mkdir(parents=True)
    (tests_dir / "input-1.txt").write_text("x\n")
    (tests_dir / "output-1.txt").write_text("not read by preparation\n")
    (tests_dir / "input-2.txt").write_text("z\n")
    (tests_dir / "output-2.txt").write_text("not read by preparation\n")
    attempt = tmp_path / "attempt"
    evidence = attempt / "evidence"
    repeat = attempt / "repeat"
    evidence.mkdir(parents=True)
    repeat.mkdir()
    for name in REPLAY:
        (evidence / name).write_text("synthetic repeat evidence\n")
        (repeat / name).write_text("synthetic repeat evidence\n")
    settings = {"subject": subject_id, "benchmark_type": "Codeflaws",
                "seed": 7, "benchmark": str(benchmark), "evidence": str(evidence),
                "c_build_root": str(tmp_path / "build"),
                "oracle_execution_timeout_seconds": 2, "c_kill_grace_seconds": 2}
    (evidence / "request.json").write_bytes(prep.canonical_bytes({
        "seed": 7, "online_rate": 0, "noise_seed": None, "oracle_timeout": 2,
        "c_kill_grace_seconds": 2, "c_build_root": settings["c_build_root"]}))
    (attempt / "status.json").write_bytes(prep.canonical_bytes({
        "status": "EVIDENCE_VERIFIED", "subject_id": subject_id,
        "benchmark": "codeflaws"}))
    completion = attempt / "completion.json"
    completion.write_bytes(prep.canonical_bytes({
        "campaign_identity": "synthetic-campaign", "artifacts": artifacts(attempt),
        "verification": {"outcome": "ok"}}))
    saved = {"execution": {**prep.HISTORICAL_WATCHDOG,
                            "platform": prep.HISTORICAL_PLATFORM},
             "sha256": {"source": "synthetic"}, "build": {"binary": "synthetic"},
             "family": "Codeflaws", "subject": subject_id}
    live = deepcopy(saved)
    live["execution"].update(prep.LIVE_WATCHDOG)
    live["execution"]["platform"] = prep.LIVE_PLATFORM
    audit_path = tmp_path / "audit" / "independent.json"
    audit_path.parent.mkdir()
    log = audit_path.parent / "execution.log"
    log.write_text("synthetic audit\n")
    entry = {"benchmark": "codeflaws", "subject_id": subject_id,
             "settings": settings, "evidence": str(evidence),
             "completion_manifest": str(completion),
             "completion_sha256": digest(completion),
             "independent_audit": str(audit_path),
             "source_reference_identity": saved}
    audit_path.write_bytes(prep.canonical_bytes({"outcome": "PASS", "details": {
        "handoff": {k: v for k, v in entry.items() if k != "independent_audit"}}}))
    (audit_path.parent / "receipt.json").write_bytes(prep.canonical_bytes({
        "result_sha256": digest(audit_path), "log_sha256": digest(log)}))
    handoff = tmp_path / "handoff.json"
    handoff.write_bytes(prep.canonical_bytes([entry]))
    metadata = {"stage4_handoff": str(handoff), "stage4_handoff_sha256": digest(handoff),
                "final_subjects": [key], "subject_bindings": {key: settings},
                "runs": {key: [{"evidence": str(evidence), "validation": None}]}}
    record = SimpleNamespace(T=run.training, context=run.context,
                             metadata={"benchmark_identity": saved, "run_id": "clean-run-1",
                                       "subject": subject_id, "benchmark_path": str(benchmark)})
    spec = SimpleNamespace(family="Codeflaws", root=benchmark, test_dir=tests_dir,
                           identity=lambda: live)
    monkeypatch.setattr(gate, "validate_subject_metadata", lambda _: [key])
    monkeypatch.setattr(prep, "structural", lambda *_: (record, {}))
    monkeypatch.setattr(independent, "structural", lambda *_: (record, {}))
    monkeypatch.setattr(prep, "resolve_c_subject", lambda *_a, **_k: spec)
    monkeypatch.setattr(independent, "resolve_c_subject", lambda *_a, **_k: spec)
    return SimpleNamespace(key=key, run=run, saved=saved, live=live, metadata=metadata,
                           completion=completion, audit_path=audit_path,
                           input_path=tests_dir / "input-2.txt", spec=spec)


def test_independent_provenance_matches_preparation_without_reusing_verifier(
        synthetic_bound_evidence, monkeypatch):
    fixture = synthetic_bound_evidence
    assert prep.validation_inputs_without_outputs(fixture.spec) == tuple(
        c_validation_inputs(fixture.spec))
    first = prep.verify_bound_runs(fixture.metadata)
    monkeypatch.setattr(prep, "verify_bound_runs",
                        lambda _: pytest.fail("preparation verifier reused"))
    second = independent.verify_bound_runs_independent(fixture.metadata)
    for key in ("evidence_sha256", "completion_sha256", "stage4_audit_sha256",
                "validation_candidate_inputs_sha256", "heldout_validation_inputs_sha256",
                "validation_overlap_removed", "benchmark_identity_sha256"):
        assert first[fixture.key].binding[key] == second[fixture.key].binding[key]
    assert second[fixture.key].binding["validation_overlap_removed"] == 1


@pytest.mark.parametrize("tamper", ["completion", "receipt", "baseline", "watchdog", "status"])
def test_independent_provenance_rejects_changed_stage4_evidence(synthetic_bound_evidence, tamper):
    fixture = synthetic_bound_evidence
    if tamper == "completion":
        fixture.completion.write_text("changed\n")
    elif tamper == "receipt":
        (fixture.audit_path.parent / "receipt.json").write_text("{}\n")
    elif tamper == "baseline":
        fixture.saved["sha256"]["source"] = "changed"
    elif tamper == "watchdog":
        fixture.live["execution"]["watchdog_sha256"] = "0" * 64
    elif tamper == "status":
        (fixture.completion.parent / "status.json").write_text("{}\n")
    with pytest.raises((ConfigurationError, ValueError, KeyError)):
        independent.verify_bound_runs_independent(fixture.metadata)


@pytest.mark.parametrize("field,value", [
    ("platform", "Linux-7.0.0-43-generic-x86_64-with-glibc2.43"),
    ("platform", "Linux-7.0.0-42-generic-aarch64-with-glibc2.43"),
    ("platform", "Linux-7.0.0-42-generic-x86_64-with-glibc2.44"),
    ("stdin", "unexpected convention"),
    ("watchdog_sha256", "0" * 64),
])
def test_independent_provenance_rejects_unreviewed_live_transition(
        synthetic_bound_evidence, field, value):
    fixture = synthetic_bound_evidence
    fixture.live["execution"][field] = value
    with pytest.raises(ConfigurationError, match="Independent C source, build, platform"):
        independent.verify_bound_runs_independent(fixture.metadata)


def test_independent_audit_detects_changed_validation_identity(synthetic_bound_evidence,
                                                               tmp_path):
    fixture = synthetic_bound_evidence
    config = synthetic_config(subjects=(fixture.key,), rates=(0.05,), seeds=(101,))
    prepared = prep.verify_bound_runs(fixture.metadata)
    plan = prep.build_plan(config, prepared)
    manifests = prep.prepare_manifests(plan, prepared)
    output = tmp_path / "package"
    prep.publish_package(output, plan, manifests)
    fixture.input_path.write_text("w\n")
    changed = independent.verify_bound_runs_independent(fixture.metadata)
    with pytest.raises(ConfigurationError, match="identity"):
        independent.audit_package(output, config, changed)


def test_protected_source_and_phase1_gate_hashes():
    from string_isonoise.experiment.runner import source_identity
    assert source_identity() == gate.DEVELOPMENT_SOURCE_IDENTITY
    assert digest(Path(gate.__file__)) == prep.PHASE1_GATE_SHA256
    assert digest(gate.PROTOCOL) == gate.PROTOCOL_SHA256
    assert digest(gate.APPROVAL) == gate.APPROVAL_SHA256


def test_synthetic_stage4_binding_checks(tmp_path, monkeypatch):
    """Exercise the real binding checks while replacing only bulky Stage 4 readers."""
    subject_id = "123-A-bug-1-2"
    key = "codeflaws:" + subject_id
    run = synthetic_run(key)
    evidence = tmp_path / "attempt" / "evidence"
    evidence.mkdir(parents=True)
    completion = evidence.parent / "completion.json"
    completion.write_text('{"campaign_identity":"synthetic-campaign"}')
    audit_path = tmp_path / "audit" / "independent.json"
    audit_path.parent.mkdir()
    log_path = audit_path.parent / "execution.log"
    log_path.write_text("synthetic")
    settings = {"subject": subject_id, "benchmark_type": "Codeflaws",
                "seed": 7, "benchmark": str(tmp_path / "benchmark"),
                "evidence": str(evidence), "c_build_root": str(tmp_path / "build"),
                "c_kill_grace_seconds": 2}
    saved = {"execution": {**prep.HISTORICAL_WATCHDOG,
                            "platform": prep.HISTORICAL_PLATFORM},
             "sha256": {"source": "synthetic"}, "build": {"binary": "synthetic"},
             "family": "Codeflaws", "subject": subject_id}
    live = deepcopy(saved)
    live["execution"].update(prep.LIVE_WATCHDOG)
    live["execution"]["platform"] = prep.LIVE_PLATFORM
    entry = {"benchmark": "codeflaws", "subject_id": subject_id,
             "settings": settings, "evidence": str(evidence),
             "completion_manifest": str(completion),
             "completion_sha256": digest(completion),
             "independent_audit": str(audit_path),
             "source_reference_identity": saved}
    audit_path.write_bytes(prep.canonical_bytes({"outcome": "PASS", "details": {
        "handoff": {k: v for k, v in entry.items() if k != "independent_audit"}}}))
    (audit_path.parent / "receipt.json").write_bytes(prep.canonical_bytes({
        "result_sha256": digest(audit_path), "log_sha256": digest(log_path)}))
    handoff = tmp_path / "handoff.json"
    handoff.write_text("synthetic handoff")
    metadata = {"stage4_handoff": str(handoff), "stage4_handoff_sha256": digest(handoff),
                "final_subjects": [key], "subject_bindings": {key: settings},
                "runs": {key: [{"evidence": str(evidence), "validation": None}]}}
    calls = []
    monkeypatch.setattr(gate, "validate_subject_metadata", lambda _: [key])
    monkeypatch.setattr(prep, "read_handoff", lambda _: [entry])
    monkeypatch.setattr(prep, "check_completion", lambda *_: calls.append("completion"))
    record = SimpleNamespace(T=run.training, context=run.context,
                             metadata={"benchmark_identity": saved, "run_id": "clean-run-1",
                                       "subject": subject_id})
    monkeypatch.setattr(prep, "structural", lambda *_: (record, {}))
    monkeypatch.setattr(prep, "verify_repeat", lambda *_: calls.append("repeat"))
    monkeypatch.setattr(prep, "resolve_c_subject",
                        lambda *_args, **_kwargs: SimpleNamespace(identity=lambda: live))
    monkeypatch.setattr(prep, "validation_inputs_without_outputs", lambda _: (("z",),))
    verified = prep.verify_bound_runs(metadata)
    assert set(verified) == {key}
    assert verified[key].binding["evidence_sha256"] == evidence_digest(run.training)
    assert calls == ["completion", "repeat"]
    completion.write_text("tampered")
    with pytest.raises(ConfigurationError, match="completion identity"):
        prep.verify_bound_runs(metadata)

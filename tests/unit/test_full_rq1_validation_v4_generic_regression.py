"""Synthetic-only end-to-end verification of the rebound Stage B collector correction."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from tools.full_rq1_validation_v1 import collector as original_collector
from tools.full_rq1_validation_v4 import cli, collector, contract, execution, verifier


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, sort_keys=True) + "\n", encoding="utf-8")


def fixture(tmp_path: Path, monkeypatch) -> tuple[Path, Path, str, str]:
    """Only temporary, synthetic source and simulated researcher records are used."""
    identity, attempt_id = "QuixBugs/synthetic_fixture", "synthetic-001"
    domain = contract.domain_for("QuixBugs", 1)
    buggy, golden = tmp_path / "buggy.py", tmp_path / "golden.py"
    buggy.write_text("def synthetic_fixture(s): return True\n", encoding="utf-8")
    golden.write_text("def synthetic_fixture(s): return s.startswith('(')\n", encoding="utf-8")
    suite = tmp_path / "suite.json"
    suite.write_text('[[")("], false]\n', encoding="utf-8")
    row = {
        "canonical_identity": identity, "benchmark_family": "QuixBugs", "rank_in_family": 1,
        "ranking_sha256": "a" * 64,
        "buggy_program_path": str(buggy), "buggy_sha256": digest(buggy),
        "golden_program_path": str(golden), "golden_sha256": digest(golden),
        "original_test_suite_path": str(suite), "original_test_suite_sha256": digest(suite),
    }
    tranche, review = tmp_path / "tranche.json", tmp_path / "review.json"
    save(tranche, {"initial_tranche_candidates": [row]})
    save(review, {"candidate_reviews": [dict(row, static_review_category="DOMAIN_PLAUSIBLE_UNVERIFIED")]})
    monkeypatch.setattr(contract, "TRANCHE", tranche)
    monkeypatch.setattr(contract, "STATIC_REVIEW", review)
    monkeypatch.setattr(contract, "BOUND_SHA256", {tranche: digest(tranche), review: digest(review)})
    monkeypatch.setattr(contract, "ROOT", tmp_path)
    monkeypatch.setattr(contract, "verify_cgroup", lambda resources: None)
    monkeypatch.setattr(verifier, "TRANCHE", tranche)
    monkeypatch.setattr(verifier, "STATIC_REVIEW", review)
    monkeypatch.setattr(verifier, "BOUND_SHA256", contract.BOUND_SHA256)
    original = [[")("]]
    excluded_first = list(contract.generate(identity, 0, domain))
    exclusions = {
        "canonical_identity": identity, "original_suite_inputs": original,
        "training_inputs": original, "prescan_inputs": [excluded_first],
        "protected_inputs": original,
    }
    exclusion_path = tmp_path / "exclusions.json"
    save(exclusion_path, exclusions)
    decision_path = tmp_path / "source_decision.json"
    save(decision_path, {
        "canonical_identity": identity, "status": "CLEARED_FOR_COLLECTION",
        "domain_sha256": hashlib.sha256(contract.json_bytes(domain)).hexdigest(),
        "buggy_sha256": digest(buggy), "golden_sha256": digest(golden),
    })
    frontier_path = tmp_path / "frontier.json"
    save(frontier_path, {"campaign": contract.CAMPAIGN,
                         "benchmark_family": "QuixBugs", "prior_decisions": []})
    receipt_path = tmp_path / "prescan_receipt.json"
    save(receipt_path, {
        "canonical_identity": identity, "status": "VERIFIED",
        "exclusions_sha256": digest(exclusion_path), "training_only_prescan": True,
    })
    runtime = Path(sys.executable).resolve()
    subject = dict(row)
    subject.update({
        "domain": domain, "attempt_id": attempt_id,
        "python_function": "synthetic_fixture",
        "python_execution": {"interpreter_path": str(runtime), "interpreter_sha256": digest(runtime)},
        "source_decision_path": str(decision_path), "source_decision_sha256": digest(decision_path),
        "frontier_path": str(frontier_path), "frontier_sha256": digest(frontier_path),
        "exclusions_path": str(exclusion_path), "exclusions_sha256": digest(exclusion_path),
        "prescan_isolation_receipt_path": str(receipt_path),
        "prescan_isolation_receipt_sha256": digest(receipt_path),
        "protected_failing_input_sha256": contract.input_sha256(original[0]),
    })
    resources = {
        "per_call_wall_seconds": 2.0, "compiler_wall_seconds": 120.0,
        "whole_attempt_seconds": 3600.0, "kill_grace_seconds": 0.1,
        "address_space_bytes": 128 * 1024 * 1024, "output_cap_bytes": 1024 * 1024,
        "file_cap_bytes": 1024 * 1024, "aggregate_memory_bytes": 256 * 1024 * 1024,
        "max_pids": 4, "call_cpu_soft_seconds": 3, "call_cpu_hard_seconds": 4,
        "compiler_cpu_soft_seconds": 130, "compiler_cpu_hard_seconds": 131,
        "cgroup_path": str(tmp_path / "synthetic-cgroup"),
    }
    (tmp_path / "data").mkdir()
    manifest = {
        "schema_version": "1.0", "campaign": contract.CAMPAIGN,
        "status": "APPROVED_FOR_EXECUTABLE_COLLECTION",
        "output_root": str(tmp_path / "data/full-rq1-validation-synthetic"),
        "required_researcher_confirmation": "SYNTHETIC TEST ONLY",
        "implementation_sha256": {n: digest(contract.PACKAGE / n) for n in contract.IMPLEMENTATION_FILES},
        "resources": resources, "subjects": [subject],
    }
    manifest_path, auth_path = tmp_path / "manifest.json", tmp_path / "authorization.json"
    save(manifest_path, manifest)
    save(auth_path, {
        "schema_version": "1.0", "campaign": contract.CAMPAIGN,
        "status": "APPROVED_EXECUTABLE_COLLECTION", "manifest_sha256": digest(manifest_path),
        "researcher_name": "SYNTHETIC FIXTURE", "review_date": "2026-11-08",
        "confirmation": "SYNTHETIC TEST ONLY", "permitted_subjects": [identity],
        "output_root": manifest["output_root"],
    })
    return manifest_path, auth_path, identity, attempt_id


def fake_process(argv, cwd, output, resources, wall, soft, hard, stdin_path=None):
    """Create raw synthetic records; never launch a subject or child process."""
    output.mkdir(parents=True, exist_ok=False)
    args = json.loads(Path(argv[5]).read_text(encoding="utf-8"))
    role = output.name
    value = True if role == "buggy" else args[0].startswith("(")
    save(Path(argv[6]), {"status": "RETURNED", "type": "bool", "value": value})
    stdout, stderr = output / "stdout.bin", output / "stderr.bin"
    stdout.write_bytes(b"")
    stderr.write_bytes(b"")
    return {
        "argv": argv, "returncode": 0, "timed_out": False, "output_cap_hit": False,
        "stdout_path": str(stdout), "stdout_sha256": digest(stdout), "stdout_bytes": 0,
        "stderr_path": str(stderr), "stderr_sha256": digest(stderr), "stderr_bytes": 0,
        "cgroup_path": resources["cgroup_path"], "wall_limit_seconds": wall,
    }


def test_original_setup_defect_is_reproduced_without_subject_execution(tmp_path: Path) -> None:
    context = SimpleNamespace(manifest={"resources": {"whole_attempt_seconds": 1}}, subject={})
    with pytest.raises(NameError, match="identity"):
        original_collector._collect_created(context, tmp_path)


def test_corrected_setup_rejects_wrong_attempt_before_writing(tmp_path: Path) -> None:
    context = SimpleNamespace(
        manifest={"resources": {"whole_attempt_seconds": 1}},
        subject={"canonical_identity": "QuixBugs/synthetic_fixture", "attempt_id": "authorized-001"},
        attempt_path=tmp_path / "authorized-001",
    )
    with pytest.raises(contract.ContractError, match="Created attempt differs"):
        collector._collect_created(context, tmp_path / "wrong-001")
    assert not (tmp_path / "wrong-001" / "request.json").exists()


def test_corrected_check_collect_verify_and_create_only(tmp_path: Path, monkeypatch, capsys) -> None:
    manifest, auth, identity, attempt_id = fixture(tmp_path, monkeypatch)
    monkeypatch.setattr(execution, "run_process", fake_process)
    args = ["--manifest", str(manifest), "--authorization", str(auth),
            "--subject", identity, "--attempt-id", attempt_id]
    assert cli.main(["check", *args]) == 0
    assert json.loads(capsys.readouterr().out)["result"] == "PASS"
    assert cli.main(["collect", *args]) == 0
    assert json.loads(capsys.readouterr().out)["result"] == "ATTEMPT_RECORDED"
    attempt = Path(json.loads(manifest.read_text())["output_root"]) / attempt_id
    request = json.loads((attempt / "request.json").read_text())
    summary = json.loads((attempt / "summary.json").read_text())
    events = [json.loads(x) for x in (attempt / "events.jsonl").read_text().splitlines()]
    assert request["canonical_identity"] == summary["canonical_identity"] == identity
    assert request["attempt_id"] == summary["attempt_id"] == attempt.name
    assert all(event["canonical_identity"] == identity and event["attempt_id"] == attempt_id for event in events)
    assert len(events) == 500 and events[0]["disposition"] == "EXCLUDED_ORIGINAL_TRAINING_PRESCAN_OR_PROTECTED"
    assert events[0].get("execution") is None
    assert summary["retained_count"] == 64
    assert summary["label_counts"]["DEFINED_PASS"] >= 5
    assert summary["label_counts"]["DEFINED_FAIL"] >= 5
    receipt = tmp_path / "independent_receipt.json"
    assert cli.main(["verify", "--attempt", str(attempt), "--receipt", str(receipt)]) == 0
    assert json.loads(capsys.readouterr().out)["result"] == "PASS"
    assert json.loads(receipt.read_text())["verified_proposals"] == 500
    original_inventory = digest(attempt / "file_inventory.json")
    assert cli.main(["collect", *args]) == 2
    assert "Create-only attempt already exists" in capsys.readouterr().err
    assert digest(attempt / "file_inventory.json") == original_inventory
    assert cli.main(["verify", "--attempt", str(attempt), "--receipt", str(receipt)]) == 2
    assert "already exists" in capsys.readouterr().err


def test_invalid_execution_is_unlabelled_and_independently_reconciled(tmp_path: Path, monkeypatch, capsys) -> None:
    manifest, auth, identity, attempt_id = fixture(tmp_path, monkeypatch)

    def crash(argv, cwd, output, resources, wall, soft, hard, stdin_path=None):
        record = fake_process(argv, cwd, output, resources, wall, soft, hard, stdin_path)
        save(Path(argv[6]), {"status": "EXCEPTION", "type": "ValueError", "message": "synthetic"})
        return record

    monkeypatch.setattr(execution, "run_process", crash)
    args = ["--manifest", str(manifest), "--authorization", str(auth),
            "--subject", identity, "--attempt-id", attempt_id]
    assert cli.main(["check", *args]) == 0
    capsys.readouterr()
    assert cli.main(["collect", *args]) == 3
    capsys.readouterr()
    attempt = Path(json.loads(manifest.read_text())["output_root"]) / attempt_id
    summary = json.loads((attempt / "summary.json").read_text())
    events = [json.loads(x) for x in (attempt / "events.jsonl").read_text().splitlines()]
    assert summary["status"] == "INCOMPLETE"
    assert summary["retained_count"] == 0 and summary["label_counts"] == {}
    assert events[-1]["outcome"] == "CRASH" and events[-1]["terminal"] is True
    assert "retained_index" not in events[-1]
    receipt = tmp_path / "incomplete_receipt.json"
    assert cli.main(["verify", "--attempt", str(attempt), "--receipt", str(receipt)]) == 3
    assert json.loads(receipt.read_text())["result"] == "INCOMPLETE_RECONCILED"


def test_authorization_rejects_wrong_attempt_and_modified_fingerprint(tmp_path: Path, monkeypatch) -> None:
    manifest, auth, identity, attempt_id = fixture(tmp_path, monkeypatch)
    with pytest.raises(contract.ContractError, match="Unauthorized subject or attempt"):
        contract.authorize(manifest, auth, identity, "another-attempt")
    modified = json.loads(manifest.read_text())
    modified["implementation_sha256"]["collector.py"] = "0" * 64
    save(manifest, modified)
    approval = json.loads(auth.read_text())
    approval["manifest_sha256"] = digest(manifest)
    save(auth, approval)
    with pytest.raises(contract.ContractError, match="Implementation changed"):
        contract.authorize(manifest, auth, identity, attempt_id)


def test_authorization_rejects_missing_approval_and_resource_change(tmp_path: Path, monkeypatch) -> None:
    manifest, auth, identity, attempt_id = fixture(tmp_path, monkeypatch)
    missing = tmp_path / "missing-approval.json"
    with pytest.raises(contract.ContractError, match="Missing bound JSON"):
        contract.authorize(manifest, missing, identity, attempt_id)
    changed = json.loads(manifest.read_text())
    changed["resources"]["max_pids"] = 0
    save(manifest, changed)
    approval = json.loads(auth.read_text())
    approval["manifest_sha256"] = digest(manifest)
    save(auth, approval)
    with pytest.raises(contract.ContractError, match="Invalid max_pids"):
        contract.authorize(manifest, auth, identity, attempt_id)


def test_independent_verifier_rejects_changed_raw_result(tmp_path: Path, monkeypatch) -> None:
    manifest, auth, identity, attempt_id = fixture(tmp_path, monkeypatch)
    monkeypatch.setattr(execution, "run_process", fake_process)
    attempt = collector.collect(manifest, auth, identity, attempt_id)
    assert verifier.verify_attempt(attempt)["result"] == "PASS"
    events = [json.loads(x) for x in (attempt / "events.jsonl").read_text().splitlines()]
    first = next(x for x in events if x["disposition"] == "EXECUTED")
    raw = Path(first["execution"]["records"]["golden"]["result_path"])
    changed = json.loads(raw.read_text())
    changed["value"] = not changed["value"]
    save(raw, changed)
    with pytest.raises(contract.ContractError, match="Raw evidence path/hash mismatch"):
        verifier.verify_attempt(attempt)


def test_independent_verifier_rejects_changed_event_identity(tmp_path: Path, monkeypatch) -> None:
    manifest, auth, identity, attempt_id = fixture(tmp_path, monkeypatch)
    monkeypatch.setattr(execution, "run_process", fake_process)
    attempt = collector.collect(manifest, auth, identity, attempt_id)
    assert verifier.verify_attempt(attempt)["result"] == "PASS"
    event_path = attempt / "events.jsonl"
    events = [json.loads(line) for line in event_path.read_text().splitlines()]
    events[0]["attempt_id"] = "different-attempt"
    event_path.write_text("".join(json.dumps(event, sort_keys=True) + "\n" for event in events))
    with pytest.raises(contract.ContractError, match="Event subject/attempt binding mismatch"):
        verifier.verify_attempt(attempt)

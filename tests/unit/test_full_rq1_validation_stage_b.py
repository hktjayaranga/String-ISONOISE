"""Disposable Stage-C tests. Written during Stage B; DO NOT EXECUTE without approval."""

from __future__ import annotations

import hashlib
import json
import os
import signal
import subprocess
import sys
from pathlib import Path

import pytest

from tools.full_rq1_validation_v1 import cli, collector, contract, execution, python_worker, verifier


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _resources(cgroup: Path) -> dict:
    return {
        "per_call_wall_seconds": 2.0, "compiler_wall_seconds": 120.0,
        "whole_attempt_seconds": 3600.0, "kill_grace_seconds": 0.1,
        "address_space_bytes": 128 * 1024 * 1024, "output_cap_bytes": 1024 * 1024,
        "file_cap_bytes": 1024 * 1024, "aggregate_memory_bytes": 256 * 1024 * 1024,
        "max_pids": 4, "call_cpu_soft_seconds": 3, "call_cpu_hard_seconds": 4,
        "compiler_cpu_soft_seconds": 130, "compiler_cpu_hard_seconds": 131,
        "cgroup_path": str(cgroup),
    }


def _authorized_fixture(tmp_path: Path, monkeypatch) -> tuple[Path, Path, str, str]:
    """Synthetic future authorization files; never an actual researcher record."""
    tranche = json.loads(contract.TRANCHE.read_text(encoding="utf-8"))
    row = next(x for x in tranche["initial_tranche_candidates"]
               if x["benchmark_family"] == "IntroClass Syllables" and x["rank_in_family"] == 1)
    identity = row["canonical_identity"]
    domain = contract.domain_for(row["benchmark_family"], row["rank_in_family"])
    originals = [list(x) for x in contract.original_inputs(row)]
    exclusion = {"canonical_identity": identity, "original_suite_inputs": originals,
                 "training_inputs": originals[:1], "prescan_inputs": originals,
                 "protected_inputs": originals[:1]}
    exclusions_path = tmp_path / "exclusions.json"
    exclusions_path.write_text(json.dumps(exclusion), encoding="utf-8")
    source_decision = {"canonical_identity": identity, "status": "CLEARED_FOR_COLLECTION",
                       "domain_sha256": hashlib.sha256(contract.json_bytes(domain)).hexdigest(),
                       "buggy_sha256": row["buggy_sha256"], "golden_sha256": row["golden_sha256"]}
    decision_path = tmp_path / "source_decision.json"
    decision_path.write_text(json.dumps(source_decision), encoding="utf-8")
    frontier_path = tmp_path / "frontier.json"
    frontier_path.write_text(json.dumps({"campaign": contract.CAMPAIGN,
                                        "benchmark_family": row["benchmark_family"],
                                        "prior_decisions": []}), encoding="utf-8")
    receipt_path = tmp_path / "prescan_receipt.json"
    receipt_path.write_text(json.dumps({"canonical_identity": identity, "status": "VERIFIED",
                                        "exclusions_sha256": _sha(exclusions_path),
                                        "training_only_prescan": True}), encoding="utf-8")
    subject = dict(row)
    subject.update(domain=domain, attempt_id="synthetic-attempt",
                   source_decision_path=str(decision_path), source_decision_sha256=_sha(decision_path),
                   frontier_path=str(frontier_path), frontier_sha256=_sha(frontier_path),
                   exclusions_path=str(exclusions_path), exclusions_sha256=_sha(exclusions_path),
                   prescan_isolation_receipt_path=str(receipt_path),
                   prescan_isolation_receipt_sha256=_sha(receipt_path),
                   protected_failing_input_sha256=contract.input_sha256(originals[0]),
                   c_execution={"compiler_path": "/usr/bin/true", "compiler_sha256": _sha(Path("/usr/bin/true")),
                                "normal_flags": ["-Wall"],
                                "diagnostic_flags": ["-fsanitize=address,undefined", "-fno-sanitize-recover=all"]})
    (tmp_path / "data").mkdir()
    monkeypatch.setattr(contract, "ROOT", tmp_path)
    monkeypatch.setattr(contract, "verify_cgroup", lambda resources: None)
    manifest = {"schema_version": "1.0", "campaign": contract.CAMPAIGN,
                "status": "APPROVED_FOR_EXECUTABLE_COLLECTION",
                "output_root": str(tmp_path / "data/full-rq1-validation-synthetic"),
                "required_researcher_confirmation": "synthetic fixture confirmation",
                "implementation_sha256": {name: _sha(contract.PACKAGE / name)
                                          for name in contract.IMPLEMENTATION_FILES},
                "resources": _resources(tmp_path / "cg"), "subjects": [subject]}
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    approval = {"schema_version": "1.0", "campaign": contract.CAMPAIGN,
                "status": "APPROVED_EXECUTABLE_COLLECTION", "manifest_sha256": _sha(manifest_path),
                "researcher_name": "SYNTHETIC TEST ONLY", "review_date": "2026-11-07",
                "confirmation": "synthetic fixture confirmation",
                "permitted_subjects": [identity], "output_root": manifest["output_root"]}
    approval_path = tmp_path / "authorization.json"
    approval_path.write_text(json.dumps(approval), encoding="utf-8")
    return manifest_path, approval_path, identity, "synthetic-attempt"


def test_sha256_generator_has_independent_replay_and_finite_bound() -> None:
    for family, rank in (("IntroClass Syllables", 1), ("IntroClass Checksum", 4),
                         ("QuixBugs", 1), ("QuixBugs", 2)):
        domain = contract.domain_for(family, rank)
        identity = f"{family}/synthetic-{rank}"
        for index in (0, 1, 17, 499):
            value = contract.generate(identity, index, domain)
            assert list(value) == verifier._replay(identity, index, domain)
            assert contract.validate_input(value, domain)
            assert value == contract.generate(identity, index, domain)
        with pytest.raises(contract.ContractError):
            contract.generate(identity, 500, domain)


def test_source_domains_and_c_percent_s_consumed_token_boundary() -> None:
    domain = contract.domain_for("IntroClass Syllables", 7)
    assert contract.validate_input(("a" * 18,), domain)
    assert not contract.validate_input(("a" * 19,), domain)
    assert not contract.validate_input((" a",), domain)
    assert not contract.validate_input(("a-b",), domain)
    assert not contract.validate_input(("a\0b",), domain)
    pair = contract.domain_for("QuixBugs", 2)
    assert contract.validate_input(("", "abc"), pair)
    assert not contract.validate_input(("a_b", "c"), pair)
    assert not contract.validate_input(("a" * 9, "b"), pair)


def test_nonsemantic_outcomes_never_become_labels() -> None:
    assert contract.SEMANTIC == {"DEFINED_PASS", "DEFINED_FAIL"}
    assert contract.SEMANTIC.isdisjoint({"INVALID_INPUT", "UNDEFINED_EXECUTION", "CRASH", "TIMEOUT", "INCONCLUSIVE"})


def test_class_blind_first_64_and_collision_handling() -> None:
    excluded = frozenset({"original", "prescan", "protected"})
    seen = set()
    assert collector.proposal_disposition("original", seen, excluded, 0) == "EXCLUDED_ORIGINAL_TRAINING_PRESCAN_OR_PROTECTED"
    assert collector.proposal_disposition("prescan", seen, excluded, 0) == "EXCLUDED_ORIGINAL_TRAINING_PRESCAN_OR_PROTECTED"
    assert collector.proposal_disposition("protected", seen, excluded, 0) == "EXCLUDED_ORIGINAL_TRAINING_PRESCAN_OR_PROTECTED"
    assert collector.proposal_disposition("fresh", seen, excluded, 0) == "EXECUTED"
    seen.add("fresh")
    assert collector.proposal_disposition("fresh", seen, excluded, 0) == "DUPLICATE_PROPOSAL"
    assert collector.proposal_disposition("another", seen, excluded, 64) == "NOT_EXECUTED_RETENTION_FULL"
    assert collector.validation_status(19, 10, 9) == "INSUFFICIENT_VALIDATION_EVIDENCE"
    assert collector.validation_status(20, 4, 16) == "INSUFFICIENT_VALIDATION_EVIDENCE"
    assert collector.validation_status(20, 5, 15) == "VALIDATION_SET_CANDIDATE_READY_FOR_VERIFICATION"


def test_resource_contract_rejects_missing_or_modified_limits(tmp_path: Path) -> None:
    resources = _resources(tmp_path / "cgroup")
    contract.validate_resources(resources)
    for key, value in (("per_call_wall_seconds", 0), ("max_pids", 0),
                       ("call_cpu_hard_seconds", 2), ("address_space_bytes", 1.5)):
        altered = dict(resources, **{key: value})
        with pytest.raises(contract.ContractError):
            contract.validate_resources(altered)
    with pytest.raises(contract.ContractError):
        contract.verify_cgroup(resources)


def test_missing_approval_and_tampered_historical_binding_fail_closed(tmp_path: Path, monkeypatch) -> None:
    with pytest.raises(contract.ContractError):
        contract.authorize(tmp_path / "missing-manifest.json", tmp_path / "missing-approval.json", "x", "attempt")
    first = next(iter(contract.BOUND_SHA256))
    monkeypatch.setitem(contract.BOUND_SHA256, first, "0" * 64)
    with pytest.raises(contract.ContractError, match="Historical RQ1 binding changed"):
        contract.authorize(tmp_path / "m.json", tmp_path / "a.json", "x", "attempt")


def test_synthetic_valid_authorization_and_negative_bindings(tmp_path: Path, monkeypatch) -> None:
    manifest, approval, identity, attempt_id = _authorized_fixture(tmp_path, monkeypatch)
    context = contract.authorize(manifest, approval, identity, attempt_id)
    assert context.subject["canonical_identity"] == identity
    with pytest.raises(contract.ContractError, match="Unauthorized subject"):
        contract.authorize(manifest, approval, "QuixBugs/lcs_length", attempt_id)
    changed = json.loads(approval.read_text(encoding="utf-8"))
    changed["campaign"] = "WRONG_CAMPAIGN"
    approval.write_text(json.dumps(changed), encoding="utf-8")
    with pytest.raises(contract.ContractError, match="Wrong campaign"):
        contract.authorize(manifest, approval, identity, attempt_id)
    changed["campaign"] = contract.CAMPAIGN
    approval.write_text(json.dumps(changed), encoding="utf-8")
    modified = json.loads(manifest.read_text(encoding="utf-8"))
    modified["implementation_sha256"]["collector.py"] = "0" * 64
    manifest.write_text(json.dumps(modified), encoding="utf-8")
    changed["manifest_sha256"] = _sha(manifest)
    approval.write_text(json.dumps(changed), encoding="utf-8")
    with pytest.raises(contract.ContractError, match="Implementation changed"):
        contract.authorize(manifest, approval, identity, attempt_id)
    modified["implementation_sha256"]["collector.py"] = _sha(contract.PACKAGE / "collector.py")
    modified["output_root"] = str(tmp_path / "outside")
    manifest.write_text(json.dumps(modified), encoding="utf-8")
    changed["manifest_sha256"] = _sha(manifest)
    changed["output_root"] = modified["output_root"]
    approval.write_text(json.dumps(changed), encoding="utf-8")
    with pytest.raises(contract.ContractError, match="Unauthorized output root"):
        contract.authorize(manifest, approval, identity, attempt_id)


def test_modified_resource_and_create_only_attempt_rejected(tmp_path: Path, monkeypatch) -> None:
    manifest, approval, identity, attempt_id = _authorized_fixture(tmp_path, monkeypatch)
    altered = json.loads(manifest.read_text(encoding="utf-8"))
    altered["resources"]["max_pids"] = 0
    manifest.write_text(json.dumps(altered), encoding="utf-8")
    attestation = json.loads(approval.read_text(encoding="utf-8"))
    attestation["manifest_sha256"] = _sha(manifest)
    approval.write_text(json.dumps(attestation), encoding="utf-8")
    with pytest.raises(contract.ContractError, match="Invalid max_pids"):
        contract.authorize(manifest, approval, identity, attempt_id)
    altered["resources"]["max_pids"] = 4
    manifest.write_text(json.dumps(altered), encoding="utf-8")
    attestation["manifest_sha256"] = _sha(manifest)
    approval.write_text(json.dumps(attestation), encoding="utf-8")
    context = contract.authorize(manifest, approval, identity, attempt_id)
    context.attempt_path.parent.mkdir()
    context.attempt_path.mkdir()
    with pytest.raises(contract.ContractError, match="Create-only attempt already exists"):
        contract.authorize(manifest, approval, identity, attempt_id)


def test_python_worker_preserves_typed_result_and_exception(tmp_path: Path, monkeypatch) -> None:
    src = tmp_path / "synthetic.py"
    src.write_text("def good(x): return x == \'a\'\ndef bad(x): raise ValueError(\'synthetic\')\n", encoding="utf-8")
    args = tmp_path / "args.json"
    args.write_text('["a"]', encoding="utf-8")
    monkeypatch.setattr("sys.argv", ["worker", str(src), "good", str(args), str(tmp_path / "good.json")])
    assert python_worker.main() == 0
    assert json.loads((tmp_path / "good.json").read_text())["type"] == "bool"
    monkeypatch.setattr("sys.argv", ["worker", str(src), "bad", str(args), str(tmp_path / "bad.json")])
    assert python_worker.main() == 3
    assert json.loads((tmp_path / "bad.json").read_text())["status"] == "EXCEPTION"


def test_c_diagnostic_failure_is_unlabelled(tmp_path: Path, monkeypatch) -> None:
    normal = tmp_path / "normal"
    diagnostic = tmp_path / "diagnostic"
    normal.write_bytes(b"normal")
    diagnostic.write_bytes(b"diagnostic")
    build = {"binaries": {f"{role}_{mode}": {"path": str(path), "sha256": _sha(path)}
                          for role in ("buggy", "golden")
                          for mode, path in (("normal", normal), ("diagnostic", diagnostic))}}
    def fake_run(argv, cwd, output, resources, wall, soft, hard, stdin_path=None):
        output.mkdir(parents=True)
        stdout = output / "stdout.bin"
        stderr = output / "stderr.bin"
        stdout.write_bytes(b"same")
        stderr.write_bytes(b"runtime error" if "diagnostic" in output.name else b"")
        return {"returncode": 1 if "diagnostic" in output.name else 0,
                "timed_out": False, "output_cap_hit": False,
                "stdout_path": str(stdout), "stdout_sha256": _sha(stdout),
                "stderr_path": str(stderr), "stderr_sha256": _sha(stderr)}
    monkeypatch.setattr(execution, "run_process", fake_run)
    (tmp_path / "calls").mkdir()
    result = execution.evaluate_c({"benchmark_family": "IntroClass Checksum"}, ("12",), tmp_path, 0,
                                  build, _resources(tmp_path / "cg"), float("inf"))
    assert result["outcome"] == "UNDEFINED_EXECUTION"
    assert "retained_index" not in result


def test_process_group_cleanup_on_timeout_uses_term_and_kill(monkeypatch, tmp_path: Path) -> None:
    seen = []
    class FakeProcess:
        pid = 4321
        def wait(self, timeout=None):
            if timeout is not None:
                raise subprocess.TimeoutExpired("synthetic", timeout)
            return 0
    monkeypatch.setattr(os, "killpg", lambda pid, sig: seen.append((pid, sig)))
    cgroup = tmp_path / "cg"
    cgroup.mkdir()
    (cgroup / "cgroup.kill").write_text("", encoding="ascii")
    execution._stop_tree(FakeProcess(), _resources(cgroup))
    assert seen == [(4321, signal.SIGTERM), (4321, signal.SIGKILL)]
    assert (cgroup / "cgroup.kill").read_text() == "1"


def test_disposable_process_timeout_and_limit_receipt(tmp_path: Path, monkeypatch) -> None:
    """Stage C only: synthetic child, no benchmark program or research input."""
    monkeypatch.setattr(execution, "verify_cgroup", lambda resources: None)
    cgroup = tmp_path / "cg"
    cgroup.mkdir()
    (cgroup / "cgroup.procs").write_text("", encoding="ascii")
    (cgroup / "cgroup.kill").write_text("", encoding="ascii")
    resources = _resources(cgroup)
    record = execution.run_process(
        [sys.executable, "-c", "import time; time.sleep(10)"],
        tmp_path, tmp_path / "timeout-call", resources, 0.1, 3, 4)
    assert record["timed_out"] is True
    assert record["returncode"] is None
    assert Path(record["stdout_path"]).is_file()


def test_disposable_child_receives_cpu_and_memory_limits(tmp_path: Path, monkeypatch) -> None:
    """Stage C only: inspect rlimits inside a synthetic contained child."""
    monkeypatch.setattr(execution, "verify_cgroup", lambda resources: None)
    cgroup = tmp_path / "cg"
    cgroup.mkdir()
    (cgroup / "cgroup.procs").write_text("", encoding="ascii")
    (cgroup / "cgroup.kill").write_text("", encoding="ascii")
    resources = _resources(cgroup)
    code = "import resource; print(resource.getrlimit(resource.RLIMIT_CPU)); print(resource.getrlimit(resource.RLIMIT_AS))"
    record = execution.run_process([sys.executable, "-c", code], tmp_path,
                                   tmp_path / "limits-call", resources, 2.0, 3, 4)
    assert record["returncode"] == 0
    stdout = Path(record["stdout_path"]).read_text()
    assert "(3, 4)" in stdout
    assert str(resources["address_space_bytes"]) in stdout


def test_independent_raw_hash_and_typed_comparison_rejects_tampering(tmp_path: Path) -> None:
    args = tmp_path / "args.json"
    args.write_text('["a"]\n', encoding="utf-8")
    records = {}
    for role, value in (("buggy", True), ("golden", False)):
        out = tmp_path / f"{role}.json"
        out.write_text(json.dumps({"status": "RETURNED", "type": "bool", "value": value}), encoding="utf-8")
        records[role] = {"returncode": 0, "timed_out": False, "output_cap_hit": False,
                         "result_path": str(out), "result_sha256": _sha(out),
                         "argv": [sys.executable, "-I", "synthetic_worker.py",
                                  str(tmp_path / f"{role}.py"), "f", str(args), str(out)]}
    event = {"input": ["a"], "execution": {"args_path": str(args), "args_sha256": _sha(args),
                                          "records": records}}
    assert verifier._semantic_from_raw(event, {"benchmark_family": "QuixBugs"}, tmp_path) == "DEFINED_FAIL"
    (tmp_path / "buggy.json").write_text("tampered", encoding="utf-8")
    with pytest.raises(contract.ContractError):
        verifier._semantic_from_raw(event, {"benchmark_family": "QuixBugs"}, tmp_path)


def test_setup_failure_preserves_create_only_terminal_receipt(tmp_path: Path, monkeypatch) -> None:
    """Stage C only: a synthetic failure before the event ledger exists."""
    attempt = tmp_path / "synthetic-attempt"
    attempt.mkdir()
    context = type("SyntheticContext", (), {"attempt_path": attempt})()
    monkeypatch.setattr(collector, "authorize", lambda *args: context)
    monkeypatch.setattr(collector, "_create_namespace", lambda ctx: attempt)
    monkeypatch.setattr(collector, "_collect_created", lambda ctx, path: (_ for _ in ()).throw(OSError("synthetic setup failure")))
    with pytest.raises(OSError, match="synthetic setup failure"):
        collector.collect(tmp_path / "m.json", tmp_path / "a.json", "synthetic/id", "synthetic-attempt")
    terminal = json.loads((attempt / "terminal_setup_failure.json").read_text())
    assert terminal["status"] == "INCOMPLETE"
    assert terminal["rq1_subject_eligibility"] == "NOT_DETERMINED"
    assert (attempt / "file_inventory.json").is_file()


def test_finalize_failure_cannot_be_accepted_as_complete(tmp_path: Path, monkeypatch) -> None:
    """Stage C only: synthetic exception after a summary but before inventory."""
    attempt = tmp_path / "synthetic-attempt"
    attempt.mkdir()
    (attempt / "summary.json").write_text('{"status":"VALIDATION_SET_CANDIDATE_READY_FOR_VERIFICATION"}\n')
    context = type("SyntheticContext", (), {"attempt_path": attempt})()
    monkeypatch.setattr(collector, "authorize", lambda *args: context)
    monkeypatch.setattr(collector, "_create_namespace", lambda ctx: attempt)
    monkeypatch.setattr(collector, "_collect_created", lambda ctx, path: (_ for _ in ()).throw(OSError("synthetic finalize failure")))
    with pytest.raises(OSError, match="synthetic finalize failure"):
        collector.collect(tmp_path / "m.json", tmp_path / "a.json", "synthetic/id", "synthetic-attempt")
    terminal = json.loads((attempt / "terminal_finalize_failure.json").read_text())
    assert terminal["status"] == "INCOMPLETE"
    with pytest.raises(contract.ContractError, match="Terminal setup/finalization failure"):
        verifier.verify_attempt(attempt)


def test_verifier_rejects_noncanonical_or_outside_raw_paths(tmp_path: Path) -> None:
    attempt = tmp_path / "attempt"
    attempt.mkdir()
    (attempt / "sub").mkdir()
    evidence = attempt / "evidence.bin"
    evidence.write_bytes(b"synthetic")
    with pytest.raises(contract.ContractError, match="Raw evidence path/hash mismatch"):
        verifier._safe_file(attempt, str(attempt / "sub" / ".." / "evidence.bin"), _sha(evidence))
    outside = tmp_path / "outside.bin"
    outside.write_bytes(b"synthetic")
    with pytest.raises(contract.ContractError, match="Raw evidence path/hash mismatch"):
        verifier._safe_file(attempt, str(outside), _sha(outside))


def test_incomplete_collection_cli_exit_is_nonzero(tmp_path: Path, monkeypatch, capsys) -> None:
    """Stage C only: no real manifest, subject, or child process."""
    attempt = tmp_path / "synthetic-attempt"
    attempt.mkdir()
    (attempt / "summary.json").write_text('{"status":"INCOMPLETE"}\n')
    context = type("SyntheticContext", (), {"attempt_path": attempt})()
    monkeypatch.setattr(cli, "authorize", lambda *args: context)
    monkeypatch.setattr(cli, "collect", lambda *args: attempt)
    result = cli.main(["collect", "--manifest", str(tmp_path / "m.json"),
                       "--authorization", str(tmp_path / "a.json"),
                       "--subject", "synthetic/id", "--attempt-id", "synthetic-attempt"])
    assert result == 3
    assert '"status": "INCOMPLETE"' in capsys.readouterr().out

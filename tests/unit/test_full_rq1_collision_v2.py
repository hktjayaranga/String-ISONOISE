"""Synthetic-only regression checks; no benchmark programs are imported or run."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from tools.full_rq1_collision_v2.envelope import (CollisionPolicyError, derive_exclusions,
                                                   digest, file_sha, identity,
                                                   minimizer_may_query)
from tools.full_rq1_collision_v2.freeze import construct, create_only
from tools.full_rq1_collision_v2.proposals import plan_proposals
from tools.full_rq1_collision_v2.bindings import verify_shared_validation
from tools.full_rq1_collision_v2.verifier import verify_directory
from tools.full_rq1_stage_c3_v1.contract import FrozenSplit, IntegrationError


DELTA = Path("/home/thilina-jayaranga/Documents/grammar2fix/Utils/DeltaMinimize.py")
FAMILIES = ("Codeflaws", "IntroClass Syllables", "IntroClass Checksum", "QuixBugs")


def save(path: Path, value: dict) -> None:
    path.write_text(json.dumps(value, sort_keys=True, indent=2) + "\n", encoding="utf-8")


def fixture(tmp_path: Path, family: str) -> tuple[dict, dict, Path, Path]:
    buggy = tmp_path / "synthetic_buggy.txt"
    golden = tmp_path / "synthetic_golden.txt"
    suite = tmp_path / "synthetic_suite.json"
    buggy.write_text("synthetic buggy source, never executed\n")
    golden.write_text("synthetic reference source, never executed\n")
    suite.write_text("synthetic training suite, never executed\n")
    transport = "PYTHON_TYPED_JSON" if family == "QuixBugs" else "GNU_ECHO_ONE_ARGUMENT"
    config = {
        "schema": "full-rq1-query-envelope-v1", "canonical_subject": f"{family}/synthetic",
        "family": family,
        "source_paths": {"buggy": str(buggy), "golden": str(golden)},
        "source_sha256": {"buggy": file_sha(buggy), "golden": file_sha(golden)},
        "training_suite_path": str(suite), "training_suite_sha256": file_sha(suite),
        "upstream_delta_path": str(DELTA), "upstream_delta_sha256": file_sha(DELTA),
        "output_contract": "C_FULL_STDOUT" if family != "QuixBugs" else "PYTHON_TYPED_JSON",
        "domain": {"components": [{"min_length": 0, "max_length": 5,
                                   "alphabet": "()abc", "first_alphabet": "()abc"}],
                   "transport": transport},
        "training_inputs": [["(("], ["abc"]],
        "protected_seed_candidates": [["(("], ["abc"]],
        "planned_prescan_inputs": [["(("], ["abc"]],
        "original_suite_inputs": [["(("], ["abc"]],
    }
    # Deliberately use only synthetic normalized raw records, not real subjects.
    values = [[""], ["("], ["(("], ["abc"]]
    values += [[a + b + c] for a in "abc" for b in "abc" for c in "abc"]
    values += [[a + b + "a" + c] for a in "ab" for b in "abc" for c in "abc"]
    values = list(dict.fromkeys(tuple(value) for value in values))
    values = [list(value) for value in values]
    cases = []
    for index, value in enumerate(values):
        fail = index % 3 == 0
        output = "F" if transport == "GNU_ECHO_ONE_ARGUMENT" else False
        other = "P" if transport == "GNU_ECHO_ONE_ARGUMENT" else True
        raw = {"canonical_subject": config["canonical_subject"], "input": value,
               "source_sha256": config["source_sha256"],
               "buggy": {"outcome": "DEFINED_OUTPUT", "output": output},
               "golden": {"outcome": "DEFINED_OUTPUT", "output": other if fail else output}}
        path = tmp_path / f"raw-{index:03d}.json"
        save(path, raw)
        cases.append({"input": value, "input_sha256": identity(value),
                      "label": "FAIL" if fail else "PASS",
                      "raw_record_path": str(path), "raw_record_sha256": file_sha(path)})
    pool = {"schema": "full-rq1-source-evidence-pool-v1",
            "canonical_subject": config["canonical_subject"], "family": family,
            "source_sha256": config["source_sha256"],
            "training_suite_sha256": config["training_suite_sha256"],
            "domain_sha256": digest(config["domain"]), "cases": cases}
    config_path, pool_path = tmp_path / "config.json", tmp_path / "pool.json"
    save(config_path, config)
    save(pool_path, pool)
    return config, pool, config_path, pool_path


@pytest.mark.parametrize("family", FAMILIES)
def test_cross_family_create_only_and_independent_reconstruction(tmp_path: Path, family: str):
    config, pool, cp, pp = fixture(tmp_path, family)
    result = construct(config, pool)
    assert result["status"] == "READY_FOR_INDEPENDENT_ACCEPTANCE"
    assert result["validation_count"] >= 20
    assert result["label_counts"]["PASS"] >= 5 and result["label_counts"]["FAIL"] >= 5
    excluded = {row["input_sha256"] for row in result["excluded"]}
    assert identity(["("]) in excluded and identity(["abc"]) in excluded
    assert {row["input_sha256"] for row in result["validation"]}.isdisjoint(excluded)
    out = (tmp_path / "review-only").resolve()
    create_only(cp.resolve(), file_sha(cp), pp.resolve(), file_sha(pp), out)
    receipt = verify_directory(out)
    assert receipt["result"] == "VERIFIED_CONSTRUCTION_ONLY"
    assert receipt["learning_authorized"] is False
    with pytest.raises(CollisionPolicyError, match="Create-only"):
        create_only(cp.resolve(), file_sha(cp), pp.resolve(), file_sha(pp), out)


def test_determinism_label_independence_and_upstream_binding(tmp_path: Path):
    config, pool, _, _ = fixture(tmp_path, "QuixBugs")
    values = [r["input"] for r in pool["cases"]]
    first = derive_exclusions(config, values)
    second = derive_exclusions(config, values)
    assert first == second
    # Exclusions do not accept or inspect any labels, including changed labels.
    changed = copy.deepcopy(pool)
    changed["cases"][5]["label"] = "FAIL"
    assert derive_exclusions(config, [r["input"] for r in changed["cases"]]) == first
    config["upstream_delta_sha256"] = "0" * 64
    with pytest.raises(CollisionPolicyError, match="Pinned minimizer"):
        derive_exclusions(config, values)


@pytest.mark.parametrize("family", FAMILIES)
def test_class_blind_finite_proposal_plan(tmp_path: Path, family: str):
    config, _, _, _ = fixture(tmp_path, family)
    first = plan_proposals(config)
    assert first == plan_proposals(config)
    assert len(first["proposals"]) == 500
    assert len(first["planned_eligible_executions"]) == 64
    assert first["source_execution_authorized"] is False
    assert [row["proposal_index"] for row in first["planned_eligible_executions"]] == sorted(
        row["proposal_index"] for row in first["planned_eligible_executions"])
    config["protected_seed_candidates"] = [["(("]]
    with pytest.raises(CollisionPolicyError, match="every training input"):
        plan_proposals(config)


def test_minimizer_multi_argument_legacy_decode():
    assert minimizer_may_query(["a", ""], ["a", "b"])
    assert minimizer_may_query(["a", "b"], ["a", "b"])
    assert not minimizer_may_query(["b", "a"], ["a", "b"])
    assert minimizer_may_query([""], ["(("])


def test_invalid_input_and_changed_source_are_rejected(tmp_path: Path):
    config, pool, _, _ = fixture(tmp_path, "IntroClass Checksum")
    bad = copy.deepcopy(pool)
    bad["cases"][0]["input"] = ["-bad"]
    with pytest.raises(CollisionPolicyError, match="Invalid candidate"):
        construct(config, bad)
    Path(config["source_paths"]["buggy"]).write_text("changed")
    with pytest.raises(CollisionPolicyError, match="Source fingerprint"):
        construct(config, pool)


def test_raw_unlabelled_and_mislabelled_rejected(tmp_path: Path):
    config, pool, _, _ = fixture(tmp_path, "QuixBugs")
    row = pool["cases"][5]
    raw_path = Path(row["raw_record_path"])
    raw = json.loads(raw_path.read_text())
    raw["buggy"]["outcome"] = "TIMEOUT"
    save(raw_path, raw)
    row["raw_record_sha256"] = file_sha(raw_path)
    with pytest.raises(CollisionPolicyError, match="Undefined or invalid"):
        construct(config, pool)
    raw["buggy"]["outcome"] = "DEFINED_OUTPUT"
    save(raw_path, raw)
    row["raw_record_sha256"] = file_sha(raw_path)
    row["label"] = "FAIL" if row["label"] == "PASS" else "PASS"
    with pytest.raises(CollisionPolicyError, match="semantic label mismatch"):
        construct(config, pool)


def test_adequacy_failure_does_not_promote_a_set(tmp_path: Path):
    config, pool, _, _ = fixture(tmp_path, "Codeflaws")
    pool["cases"] = pool["cases"][:12]
    result = construct(config, pool)
    assert result["status"] == "INSUFFICIENT_VALIDATION_EVIDENCE"
    assert result["learning_authorized"] is False


def test_tampering_and_residual_collision_fail_closed(tmp_path: Path):
    config, pool, cp, pp = fixture(tmp_path, "QuixBugs")
    out = (tmp_path / "review-only").resolve()
    create_only(cp.resolve(), file_sha(cp), pp.resolve(), file_sha(pp), out)
    constructed = json.loads((out / "construction.json").read_text())
    training = [tuple(x) for x in config["training_inputs"]]
    split = FrozenSplit(constructed["validation"], training, ("((",))
    # A later adaptive query outside the minimizer envelope can still collide.
    held_out = tuple(constructed["validation"][0]["input"])
    with pytest.raises(IntegrationError, match="Held-out collision"):
        split.guard(held_out, "grammar_extension")
    assert split.worker_binding()["validation_input_sha256"]
    assert "label" not in str(split.worker_binding())
    constructed["validation"][0]["label"] = "FAIL"
    save(out / "construction.json", constructed)
    with pytest.raises(CollisionPolicyError, match="inventory mismatch"):
        verify_directory(out)
    inventory = json.loads((out / "file_inventory.json").read_text())
    inventory["construction.json"] = file_sha(out / "construction.json")
    save(out / "file_inventory.json", inventory)
    with pytest.raises(CollisionPolicyError, match="independently reconstruct"):
        verify_directory(out)


def test_four_arm_validation_binding_is_identical():
    sha = "a" * 64
    arms = [{"canonical_subject": "QuixBugs/synthetic", "base_seed": 101,
             "online_rate": rate, "validation_sha256": sha}
            for rate in (0.0, 0.05, 0.1, 0.2)]
    verify_shared_validation(arms, subject="QuixBugs/synthetic", seed=101,
                             validation_sha256=sha)
    arms[-1]["validation_sha256"] = "b" * 64
    with pytest.raises(CollisionPolicyError, match="binding differs"):
        verify_shared_validation(arms, subject="QuixBugs/synthetic", seed=101,
                                 validation_sha256=sha)

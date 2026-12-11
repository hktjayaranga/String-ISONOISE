#!/usr/bin/env python3
"""Separate read-only verifier of the v5 proposal outputs; no experiment execution."""
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
V4 = HERE.parent / "grammar2fix-final-cohort-readiness-v4-20261103"


def read(path):
    return json.loads(Path(path).read_text())


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def key(row):
    return row["benchmark_family"], row["subject_identifier"]


def main():
    old = read(V4 / "proposed_expanded_cohort_manifest_200.json")["subjects"]
    new = read(HERE / "exact_proposed_cohort_manifest_200.json")
    excluded = read(HERE / "exact_proposed_exclusions_148.json")
    splits = read(V4 / "validated_training_heldout_split_plan_200.json")["subjects"]
    duplicate = read(HERE / "duplicate_content_groups_20.json")
    aliases = read(HERE / "noise_alias_subjects_14.json")
    validation = read(HERE / "validation_representativeness_200.json")
    decisions = read(HERE / "researcher_approval_matrix_D1_D7.json")
    below = read(HERE / "training_below_30_66.json")
    assert new["status"] == "DRAFT_REQUIRES_RESEARCHER_APPROVAL"
    assert new["basis_v4_manifest_sha256"] == sha(V4 / "proposed_expanded_cohort_manifest_200.json")
    assert new["subjects"] == old
    assert excluded == read(V4 / "exact_exclusions_148.json")
    assert len(old) == len(splits) == len(validation) == 200 and len(excluded) == 148
    assert len({key(x) for x in old}) == 200
    assert not ({key(x) for x in old} & {key(x) for x in excluded})
    assert {key(x) for x in splits} == {key(x) for x in validation} == {key(x) for x in old}
    configs = defaultdict(list)
    for x in old:
        configs[(x["buggy_sha256"], x["golden_sha256"], x["original_suite_sha256"])].append(key(x))
    assert len(configs) == duplicate["distinct_configurations"] == 132
    assert len(duplicate["groups"]) == 20
    assert sum(g["identity_count"] for g in duplicate["groups"]) == 88
    assert duplicate["excess_identical_configuration_identities"] == 68
    for group in duplicate["groups"]:
        cfg = (group["buggy_sha256"], group["golden_sha256"], group["original_suite_sha256"])
        assert set(group["identities"]) == {sid for fam, sid in configs[cfg]}
        assert group["identity_count"] == len(configs[cfg])
        assert group["distinct_v4_clean_evidence_hashes"] == 1
        assert group["distinct_protected_seed_hashes"] == 1
    assert len(below) == 66 and {key(x) for x in below} == {key(x) for x in old if x["clean_training_count"] < 30}
    assert len(aliases) == 14 and sum(x["all_three_same_flip_count"] for x in aliases) == 1
    assert {key(x) for x in aliases} == {
        key(x) for x in old if len({r["realized_flips"] for r in x["requested_realized_noise_rates"]}) < 3
    }
    assert sum(x["validation_distinct_count"] in (3, 4) for x in validation) == 119
    assert Counter(x["validation_distinct_count"] for x in validation if x["validation_distinct_count"] in (3, 4)) == {3: 3, 4: 116}
    assert sum(x["validation_pass"] for x in validation) == 3452
    assert sum(x["validation_fail"] for x in validation) == 1173
    assert all(x["validation_pass"] > 0 and x["validation_fail"] > 0 for x in validation)
    assert [x["id"] for x in decisions] == [f"D{i}" for i in range(1, 8)]
    assert all(x["status"] == "OPEN_REQUIRES_EXPLICIT_RESEARCHER_APPROVAL" for x in decisions)
    report = read(HERE / "independent_consistency_verification.json")
    assert report["status"] == "PASS" and report["historical_hash_errors"] == []
    assert report["new_reserved_final_units_executed"] == 0
    required = [
        "duplicate_content_audit_and_analysis_policy.md", "n_d_seed_and_limits_audit.md",
        "noise_dose_alias_policy.md", "metric_definitions_and_undefinedness.md",
        "validation_representativeness_assessment.md", "revised_final_scientific_protocol_DRAFT.md",
        "methodological_closure_report.md",
    ]
    assert all((HERE / name).is_file() for name in required)
    print(json.dumps({"status": "PASS", "v4_identity_equality": True,
                      "subject_count": 200, "configuration_count": 132,
                      "duplicate_excess": 68, "noise_aliases": 14,
                      "validation_small_sets": 119, "open_decisions": 7,
                      "historical_units_preserved": 7,
                      "new_final_units_executed": 0}, indent=2))


if __name__ == "__main__":
    main()

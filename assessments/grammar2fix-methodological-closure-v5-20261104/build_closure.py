#!/usr/bin/env python3
"""Read-only rechecks of the v4 proposal and new, non-executable v5 artifacts."""
from __future__ import annotations

from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path
import shutil

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
V4 = ROOT / "assessments/grammar2fix-final-cohort-readiness-v4-20261103"
V3 = ROOT / "assessments/grammar2fix-expanded-readiness-v3-20261103"


def read(path):
    return json.loads(Path(path).read_text())


def write(name, value):
    (HERE / name).write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def key(row):
    return row["benchmark_family"], row["subject_identifier"]


def suite_sha(row):
    t = Path(row["original_test_suite_path"])
    family = row["benchmark_family"]
    if family == "QuixBugs":
        return sha(t)
    if family.startswith("IntroClass"):
        ins = [p for p in t.iterdir() if p.is_file() and p.name.endswith("in") and "_" not in p.name]
        pairs = [(p, p.with_name(p.name.replace("in", "out"))) for p in ins]
    else:
        ins = [p for p in t.iterdir() if p.is_file() and "input-" in p.name]
        pairs = [(p, p.with_name(p.name.replace("input", "output"))) for p in ins]
    h = hashlib.sha256()
    for p, q in sorted(pairs):
        for f in (p, q):
            h.update(str(f).encode())
            h.update(b"\0")
            h.update(bytes.fromhex(sha(f)) if f.is_file() else b"MISSING")
    return h.hexdigest() if pairs else None


def input_identity(row):
    if "input_components" in row:
        return tuple(row["input_components"])
    return (Path(row["input_path"]).read_text().rstrip("\n"),)


def main():
    manifest_path = V4 / "proposed_expanded_cohort_manifest_200.json"
    manifest = read(manifest_path)
    subjects = manifest["subjects"]
    splits = read(V4 / "validated_training_heldout_split_plan_200.json")["subjects"]
    exclusions = read(V4 / "exact_exclusions_148.json")
    split_by_key = {key(x): x for x in splits}
    assert len(subjects) == len(splits) == len(split_by_key) == 200
    assert len({key(x) for x in subjects}) == 200
    assert len(exclusions) == 148 and not {key(x) for x in exclusions} & {key(x) for x in subjects}

    groups = defaultdict(list)
    family = Counter()
    family_configs = defaultdict(set)
    suite_cache = {}
    validation = []
    aliases = []
    hash_errors = []
    split_errors = []
    for x in subjects:
        k = key(x)
        cfg = tuple(x[n] for n in ("buggy_sha256", "golden_sha256", "original_suite_sha256"))
        groups[cfg].append(x)
        family[x["benchmark_family"]] += 1
        family_configs[x["benchmark_family"]].add(cfg)
        for path, expected in ((x["buggy_program_path"], x["buggy_sha256"]),
                               (x["golden_program_path"], x["golden_sha256"])):
            if sha(path) != expected:
                hash_errors.append([*k, path])
        suite = x["original_test_suite_path"]
        if suite not in suite_cache:
            suite_cache[suite] = suite_sha(x)
        if suite_cache[suite] != x["original_suite_sha256"]:
            hash_errors.append([*k, suite])
        split = split_by_key[k]
        training = [input_identity(y) for y in split["training"]]
        valid = [input_identity(y) for y in split["validation"]]
        if set(training) & set(valid) or len(valid) != len(set(valid)):
            split_errors.append(k)
        counts = Counter(y["label"] for y in split["validation"])
        if counts["PASS"] != x["validation_labels"]["PASS"] or counts["FAIL"] != x["validation_labels"]["FAIL"]:
            split_errors.append(k)
        validation.append({
            "benchmark_family": k[0], "subject_identifier": k[1],
            "validation_distinct_count": len(valid), "validation_pass": counts["PASS"],
            "validation_fail": counts["FAIL"], "pass_proportion": counts["PASS"] / len(valid),
            "fail_proportion": counts["FAIL"] / len(valid),
            "original_validation_removed_count": len(split["removed_original_validation"]),
            "original_validation_added_count": len(split["added_original_validation"]),
            "assessment_quix_validation_added_count": len(split["added_quix_v4_validation"]),
            "clean_training_count": x["clean_training_count"],
            "mutable_training_count": x["mutable_training_count"],
            "source_configuration_sha256": hashlib.sha256(json.dumps(cfg).encode()).hexdigest(),
        })
        flips = [r["realized_flips"] for r in x["requested_realized_noise_rates"]]
        if len(set(flips)) < 3:
            aliases.append({"benchmark_family": k[0], "subject_identifier": k[1],
                            "mutable_training_count": x["mutable_training_count"],
                            "requested_rates": [0.05, 0.10, 0.20], "realized_flips_v4": flips,
                            "distinct_realized_doses_v4": len(set(flips)),
                            "all_three_same_flip_count": len(set(flips)) == 1})

    repeated = []
    for cfg, members in sorted(groups.items(), key=lambda z: (z[1][0]["benchmark_family"], z[0])):
        if len(members) < 2:
            continue
        repeated.append({
            "benchmark_family": members[0]["benchmark_family"],
            "buggy_sha256": cfg[0], "golden_sha256": cfg[1], "original_suite_sha256": cfg[2],
            "identity_count": len(members),
            "identities": [x["subject_identifier"] for x in members],
            "distinct_v4_clean_evidence_hashes": len({x["clean_evidence_sha256"] for x in members}),
            "distinct_protected_seed_hashes": len({json.dumps(x["protected_failing_input"], sort_keys=True)
                                                   for x in members}),
        })
    assert len(groups) == 132 and len(repeated) == 20
    assert sum(g["identity_count"] for g in repeated) == 88
    assert 200 - len(groups) == 68
    assert len(aliases) == 14 and sum(a["all_three_same_flip_count"] for a in aliases) == 1
    assert sum(x["clean_training_count"] < 30 for x in subjects) == 66
    assert sum(x["validation_distinct_count"] in (3, 4) for x in subjects) == 119
    assert not hash_errors and not split_errors

    # Preserve the exact v4 list and all per-subject hashes, while explicitly keeping it a proposal.
    write("exact_proposed_cohort_manifest_200.json", {
        "status": "DRAFT_REQUIRES_RESEARCHER_APPROVAL",
        "provenance": "archive-derived; not the exact original 329-subject paper inclusion list",
        "basis_v4_manifest_sha256": sha(manifest_path),
        "subject_count": len(subjects), "subjects": subjects,
    })
    write("exact_proposed_exclusions_148.json", exclusions)
    write("duplicate_content_groups_20.json", {
        "distinct_configurations": len(groups), "repeated_configuration_groups": len(repeated),
        "identities_in_repeated_groups": 88, "excess_identical_configuration_identities": 68,
        "groups": repeated,
    })
    write("noise_alias_subjects_14.json", aliases)
    write("training_below_30_66.json", [
        {"benchmark_family": x["benchmark_family"],
         "subject_identifier": x["subject_identifier"],
         "clean_training_count": x["clean_training_count"],
         "mutable_training_count": x["mutable_training_count"]}
        for x in subjects if x["clean_training_count"] < 30
    ])
    write("validation_representativeness_200.json", validation)
    with (HERE / "validation_representativeness_200.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(validation[0]))
        w.writeheader()
        w.writerows(validation)
    old = read(V3 / "previous_seven_preservation_audit.json")
    prior_errors = []
    for unit in old["units"]:
        for item in unit["files"]:
            path = Path(unit["canonical_path"]) / item["relative_path"]
            if sha(path) != item["expected_sha256"]:
                prior_errors.append(str(path))
    if sha(old["inventory_path"]) != old["inventory_sha256"]:
        prior_errors.append(old["inventory_path"])
    verification = {
        "status": "PASS" if not (hash_errors or split_errors or prior_errors) else "FAIL",
        "v4_manifest_sha256": sha(manifest_path),
        "v4_split_sha256": sha(V4 / "validated_training_heldout_split_plan_200.json"),
        "v4_exclusions_sha256": sha(V4 / "exact_exclusions_148.json"),
        "subject_identities": len(subjects), "excluded_identities": len(exclusions),
        "distinct_source_reference_suite_configurations": len(groups),
        "families": dict(family),
        "distinct_configurations_by_family": {k: len(v) for k, v in family_configs.items()},
        "buggy_golden_files_rehashed": 400, "suite_paths_rehashed": len(suite_cache),
        "source_or_suite_hash_errors": hash_errors, "split_errors": split_errors,
        "train_count_below_30": 66, "alias_subjects": 14,
        "validation_count_3_or_4": 119,
        "validation_pass_total": sum(v["validation_pass"] for v in validation),
        "validation_fail_total": sum(v["validation_fail"] for v in validation),
        "seven_historical_units_rechecked": len(old["units"]),
        "historical_files_rechecked": sum(len(u["files"]) for u in old["units"]),
        "historical_hash_errors": prior_errors,
        "new_reserved_final_units_executed": 0,
    }
    write("independent_consistency_verification.json", verification)
    print(json.dumps(verification, indent=2))


if __name__ == "__main__":
    main()

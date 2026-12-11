#!/usr/bin/env python3
"""Independent read-only consistency verification for the completed v4 draft."""
from __future__ import annotations

from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
V3 = OUT.parent / "grammar2fix-expanded-readiness-v3-20261103"
sys.path.insert(0, str(ROOT / "src"))
from string_isonoise.grammar2fix.evidence_loader import load_evidence
from string_isonoise.core.trusted_set import general_inputs
from string_isonoise.experiment.noise_injection import plan_noise, apply_manifest
from string_isonoise.randomness import derive_seed
from string_isonoise.io import evidence_digest


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(name):
    return json.loads((OUT / name).read_text())


def key(row):
    return row["benchmark_family"], row["subject_identifier"]


def value(row):
    return tuple(row["input_components"]) if "input_components" in row else (Path(row["input_path"]).read_text().rstrip("\n"),)


def main():
    inventory = read("updated_subject_readiness_inventory_348.json")
    manifest = read("proposed_expanded_cohort_manifest_200.json")["subjects"]
    split = read("validated_training_heldout_split_plan_200.json")["subjects"]
    report = read("coverage_and_readiness_summary.json")
    provenance = read("independent_consistency_and_provenance_verification.json")
    assert len(inventory) == 348 and len({key(x) for x in inventory}) == 348
    assert len(manifest) == len(split) == 200
    inv = {key(x): x for x in inventory}
    splits = {key(x): x for x in split}
    assert len({key(x) for x in manifest}) == 200 and len(splits) == 200
    assert len(read("exact_exclusions_148.json")) == 148
    assert len(read("collision_identity_ledger_50.json")) == 50
    assert len(read("original_validation_augmentation_105.json")) == 105
    assert len(read("prospective_identity_amendments_before_rerun.json")["subjects"]) == 8
    assert len(read("prospective_rate_alias_extension_freeze.json")["subjects"]) == 13
    assert len(read("prospective_quix_validation_amendment_before_clean_rerun.json")["subjects"]) == 2

    fhash = {
        "base": sha(OUT / "prospective_validation_split_freeze.json"),
        "identity_amendment": sha(OUT / "prospective_identity_amendments_before_rerun.json"),
        "rate_alias": sha(OUT / "prospective_rate_alias_extension_freeze.json"),
        "quix_amendment": sha(OUT / "prospective_quix_validation_amendment_before_clean_rerun.json"),
    }
    assert read("prospective_validation_split_freeze.json")["basis_v3_manifest_sha256"] == sha(V3 / "proposed_expanded_cohort_manifest.json")
    assert read("prospective_rate_alias_extension_freeze.json")["basis_v3_inventory_sha256"] == sha(V3 / "subject_readiness_inventory_348.json")
    assert read("prospective_identity_amendments_before_rerun.json")["basis_split_sha256"] == fhash["base"]
    assert read("prospective_quix_validation_amendment_before_clean_rerun.json")["basis_v4_split_sha256"] == fhash["base"]

    checks = {key(x): x for x in read("validation_label_and_provenance_rechecks.json")}
    checks.update({key(x): x for x in read("validation_label_and_provenance_rechecks_aliases.json")})
    checks.update({key(x): x for x in read("validation_label_and_provenance_rechecks_quix_amended.json")})
    assert len(checks) == 200
    last = {key(x): x for x in (json.loads(z) for z in (OUT / "bounded_clean_preflight_results.jsonl").read_text().splitlines())}
    last.update({key(x): x for x in (json.loads(z) for z in (OUT / "rate_alias_clean_preflight_results.jsonl").read_text().splitlines())})
    last.update({key(x): x for x in (json.loads(z) for z in (OUT / "amended_clean_preflight_results.jsonl").read_text().splitlines())})
    last.update({key(x): x for x in read("quix_v4_amended_clean_preflight_results.json")})
    assert len(last) == 200

    family = Counter()
    alias_count = 0
    val_count = Counter()
    repeat_count = 0
    checked_evidence = 0
    checked_source = 0
    for item in manifest:
        k = key(item)
        subject, p, c = splits[k], last[k], checks[k]
        assert p["result"] == "EVIDENCE_LOADED" and p["validation_overlap_count"] == 0
        assert p["split_freeze_sha256"] in set(fhash.values())
        assert subject["protected_failing_input"] in subject["training"]
        train = {value(x) for x in subject["training"]}
        valid = {value(x) for x in subject["validation"]}
        assert not train & valid and len(valid) == len(subject["validation"])
        assert c["rechecks_all_stable_and_matching"] and c["all_original_validation_records_verified"]
        assert c["copied_source_and_training_hashes_match"]
        assert c["prospective_validation_distinct_count"] == len(valid)
        assert c["validation_labels"].get("PASS", 0) and c["validation_labels"].get("FAIL", 0)
        assert sha(Path(p["output"]) / "evidence.jsonl") == p["evidence_sha256"] == item["clean_evidence_sha256"]
        assert sha(Path(p["output"]) / "context.json") == p["context_sha256"]
        assert sha(item["buggy_program_path"]) == item["buggy_sha256"]
        assert sha(item["golden_program_path"]) == item["golden_sha256"]
        checked_source += 2
        e = load_evidence(Path(p["output"]))
        assert set(e.T).isdisjoint(valid)
        assert tuple(e.context.f) == value(subject["protected_failing_input"])
        mutable = general_inputs(e.T, e.context)
        assert len(mutable) == item["mutable_training_count"] == p["mutable_count"]
        assert len(e.T) == item["clean_training_count"]
        rates = item["requested_realized_noise_rates"]
        assert [x["requested_rate"] for x in rates] == [.05, .10, .20]
        for rate in rates:
            seed = derive_seed(17, "v4-nonfinal-noise", evidence_digest(e.T), rate["requested_rate"])
            assert seed == rate["seed"]
            noise = plan_noise(e.T, e.context, subject=k[1], run_id=e.metadata["run_id"],
                               rate=rate["requested_rate"], seed=seed)
            assert noise.number_requested == rate["requested_flips"]
            assert noise.number_applied == rate["realized_flips"] > 0
            changed = apply_manifest(e.T, e.context, noise)
            assert set(changed) == set(e.T)
            assert all(changed[x] == e.T[x] for x in set(e.T) - set(mutable))
        distinct = len({x["realized_flips"] for x in rates}) == 3
        assert distinct == item["noise_ready"] == inv[k]["v4_noise_ready"]
        if not distinct:
            alias_count += 1
            assert item["proposed_tier"] == "CONDITIONAL_RESEARCHER_DECISION"
        val_count.update(c["validation_labels"])
        family[k[0]] += 1
        repeat_count += sum(len(x["repeats"]) for x in c["representative_rechecks"])
        checked_evidence += 1
    assert checked_evidence == 200 and checked_source == 400
    assert alias_count == 14
    assert val_count == Counter({"PASS": 3452, "FAIL": 1173})
    assert family == Counter({"Codeflaws": 81, "IntroClass Syllables": 80,
                              "IntroClass Checksum": 35, "QuixBugs": 4})
    assert sum(x["proposed_tier"] == "UNCONDITIONAL_WITHIN_DRAFT" for x in manifest) == 126
    assert sum(x["proposed_tier"] == "CONDITIONAL_RESEARCHER_DECISION" for x in manifest) == 74
    assert report["technical_ready"] == sum(x["v4_technical_ready"] for x in inventory) == 226
    assert report["clean_evidence_ready"] == sum(x["v4_clean_evidence_ready"] for x in inventory) == 200
    assert report["validation_ready"] == sum(x["v4_validation_ready"] for x in inventory) == 200
    assert report["noise_ready"] == sum(x["v4_noise_ready"] for x in inventory) == 186
    assert all(x["prospective_validation_distinct_count"] >= 3 for x in checks.values())
    assert not provenance["archived_source_hash_mismatches"] and not provenance["previous_final_file_hash_mismatches"]
    historical = json.loads((V3 / "previous_seven_preservation_audit.json").read_text())
    assert len(historical["units"]) == 7
    historical_file_count = 0
    for unit in historical["units"]:
        for entry in unit["files"]:
            path = Path(unit["canonical_path"]) / entry["relative_path"]
            assert sha(path) == entry["expected_sha256"]
            historical_file_count += 1
    for row in inventory:
        assert sha(row["buggy_program_path"]) == row["buggy_sha256"]
        assert sha(row["golden_program_path"]) == row["golden_sha256"]
    assert len(read("researcher_policy_decisions_required.json")) == 7
    result = {"status": "PASS", "archived_unique": 348, "proposed_unique": 200,
              "clean_evidence_artifacts_reloaded": checked_evidence,
              "proposed_buggy_and_golden_sources_rehashed": checked_source,
              "validation_pass": val_count["PASS"], "validation_fail": val_count["FAIL"],
              "validation_repeated_bounded_program_checks": repeat_count,
              "rate_alias_subjects": alias_count,
              "no_two_input_validation_subject": True,
              "all_600_noise_plans_recomputed_without_final_conditions": True,
              "seven_historical_units_match_expected_hashes": True,
              "seven_historical_files_rehashed": historical_file_count,
              "all_696_archived_buggy_and_golden_files_rehashed": True,
              "new_reserved_final_units_executed": 0}
    target = OUT / "independent_v4_output_verification_recheck.json"
    assert not target.exists()
    target.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(result)


if __name__ == "__main__":
    main()

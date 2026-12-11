"""Read-only dataset/controller precheck. This does not authorize final units."""
import collections
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "assessments/final-production-isolation-v4-20261106"),
                str(ROOT / "assessments/final-production-authorization-v2-20261106"),
                str(ROOT), str(ROOT / "src")]

from tools.expanded_v11.common import digest, read, sha
from tools.expanded_v9.controller import verify_source, verify_clean_reference_evidence
from tools.expanded_v7.packaging import verify_split, source_input
from tools.expanded_v7.common import label
from tools.expanded_v18.verifier import inspect as inspect_original
from production_v2 import inspect_new as inspect_v2
from production_v4 import inspect_new as inspect_v4


def verify():
    out = Path(__file__).resolve().parent
    review = ROOT / "assessments/final-production-review-20261106"
    manifest_path = review / "PROPOSED_ACCEPTED_DATASET_MANIFEST.json"
    accepted = read(manifest_path)
    receipt = read(review / "DATASET_ACCEPTANCE_RECEIPT.json")
    campaign = read(out / "final_95_campaign_PENDING.json")
    cohort = read(campaign["cohort"])
    dataset = read(campaign["production_dataset"])
    splits = read(campaign["split"])
    units = read(campaign["unit_manifest"])
    original = read(ROOT / "assessments/final-benchmark-selection-20261105/FINAL_STRING_ISONOISE_SUBJECT_MANIFEST.json")
    outcomes = read(ROOT / "data/expanded-production-candidates-v11/final-selection-98-isolated-v4-20261106/ALL_98_PRODUCTION_OUTCOMES.json")
    frozen = {(s["benchmark_family"], s["subject_identifier"]) for s in original["subjects"]}
    selected = {(s["benchmark_family"], s["subject_identifier"]) for s in accepted["subjects"]}
    failed = {tuple(s["subject"]) for s in outcomes["subjects"] if s["status"] != "VERIFIED"}
    assert len(frozen) == 98 and len(selected) == 95 and len(failed) == 3 and selected | failed == frozen
    assert sha(manifest_path) == receipt["accepted_manifest"]["sha256"]
    assert outcomes["unauthorized_retries"] == 0 and outcomes["not_attempted_subjects"] == 0
    assert receipt["status"] == "ACCEPTED_FOR_FINAL_EXPERIMENT_PREPARATION_ONLY"
    cohorts = {(s["benchmark_family"], s["subject_identifier"]): s for s in cohort["subjects"]}
    entries = {(s["family"], s["subject_id"]): s for s in dataset["subjects"]}
    split_map = {(s["benchmark_family"], s["subject_identifier"]): s for s in splits["subjects"]}
    assert len(cohorts) == len(entries) == len(split_map) == 95
    assert set(cohorts) == set(entries) == set(split_map) == selected
    assert units["units"] == __import__("tools.expanded_v9.controller", fromlist=["enumerate_units"]).enumerate_units(cohort)
    assert units["unit_count"] == 8550 and units["condition_execution_count"] == 34200
    reviewed = []
    for accepted_row in accepted["subjects"]:
        key = (accepted_row["benchmark_family"], accepted_row["subject_identifier"])
        source = cohorts[key]
        package = entries[key]
        split = split_map[key]
        frozen_source = accepted_row["frozen_selected_subject"]
        assert source["buggy_program_path"] == frozen_source["buggy_program_path"]
        assert source["buggy_sha256"] == frozen_source["buggy_sha256"]
        assert source["golden_program_path"] == frozen_source["golden_program_path"]
        assert source["golden_sha256"] == frozen_source["golden_sha256"]
        assert source["original_suite_sha256"] == frozen_source["original_test_suite_sha256"]
        verify_source(source)
        checked = verify_split(source, split)
        assert not set(checked["training"]) & {source_input(r) for r in split["validation"]}
        assert set(checked["training"]) == {tuple(x) for x in package["receipt"]["training_inputs"]}
        assert tuple(package["receipt"]["protected_seed"]) == checked["protected_seed"]
        assert {source_input(r): label(r["label"]) for r in split["validation"]} == {
            tuple(r["input"]): label(r["label"]) for r in package["validation"]}
        assert digest(package["validation"]) == package["validation_sha256"]
        assert digest(split) == package["split_sha256"]
        assert package["package_manifest_sha256"] == accepted_row["production"]["package_manifest_sha256"]
        for artifact in package["artifacts"]:
            assert sha(artifact["path"]) == artifact["sha256"]
        verify_clean_reference_evidence(package)
        root = Path(accepted_row["production"]["package_path"])
        origin = accepted_row["production"]["origin"]
        if origin == "REUSED_ORIGINAL_VERIFIED":
            inspect_original(root)
        elif origin == "REUSED_V2_COMPLETED_VERIFIED":
            inspect_v2(root)
        elif origin == "FRESH":
            inspect_v4(root)
        else:
            raise ValueError("Unknown package origin")
        reviewed.append(dict(subject=list(key), package_manifest_sha256=sha(root / "package_manifest.json"),
                             split_sha256=digest(split), verified_noise_assignments=90))
    assert len(reviewed) == 95
    counts = dict(sorted(collections.Counter(x["benchmark_family"] for x in accepted["subjects"]).items()))
    assert counts == accepted["family_counts"]
    assert len({x["configuration_identity"] for x in accepted["subjects"]}) == 90
    report = dict(status="PASS_READ_ONLY_PREAUTHORIZATION", accepted_manifest_sha256=sha(manifest_path),
                  dataset_sha256=sha(campaign["production_dataset"]), cohort_sha256=sha(campaign["cohort"]),
                  split_sha256=sha(campaign["split"]), unit_manifest_sha256=sha(campaign["unit_manifest"]),
                  selected=98, accepted=95, failed=3, unattempted=0, configurations=90,
                  family_counts=counts, units=8550, condition_executions=34200,
                  verified_noise_assignments=8550, validation_overlap=0,
                  final_scientific_units_executed=0, final_execution_authorized=False,
                  subjects=reviewed)
    destination = out / "INDEPENDENT_95_READINESS_CHECK.json"
    if destination.exists():
        raise FileExistsError(destination)
    destination.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    return report


if __name__ == "__main__":
    print(json.dumps({k: v for k, v in verify().items() if k != "subjects"}, sort_keys=True))

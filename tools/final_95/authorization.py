"""Extra fail-closed bindings for the accepted 95-package final campaign.

The V11 authorizer remains the scientific and resource gate. This module adds
the researcher-accepted dataset receipt and exact 95-subject membership gate.
"""
from pathlib import Path

from tools.expanded_v11.common import ROOT, digest, environment_snapshot, read, sha
from tools.expanded_v11.campaign_authorization import authorize as authorize_v11
from tools.expanded_v9.controller import enumerate_units
from tools.expanded_v11.resource_policy import mode

VERSION = "final-fixed-evidence-95-controller-1.0.0"
ACCEPTED_MANIFEST_SHA256 = "1fec49acbb0da089d71a59ea11c6af8786a0c71076bcc886ede1566232b1f45b"
OUTPUT = ROOT / "results/expanded-fixed-v9/v11/final-selection-95-v1-20261106"


def static_check(campaign):
    """Check dataset/grid/bindings without granting execution authority."""
    if campaign.get("controller_version") != VERSION or Path(campaign.get("output", "")).resolve() != OUTPUT:
        raise ValueError("Wrong 95-subject controller or output namespace")
    manifest_path = Path(campaign["accepted_manifest"])
    if sha(manifest_path) != ACCEPTED_MANIFEST_SHA256:
        raise ValueError("Accepted manifest fingerprint mismatch")
    manifest = read(manifest_path)
    if manifest.get("status") != "PROPOSED_PENDING_RESEARCHER_ACCEPTANCE" or manifest.get("proposed_subject_count") != 95:
        raise ValueError("Wrong frozen proposed manifest")
    acceptance_path = Path(campaign["dataset_acceptance_receipt"])
    receipt = read(acceptance_path)
    if (receipt.get("status") != "ACCEPTED_FOR_FINAL_EXPERIMENT_PREPARATION_ONLY"
            or receipt.get("final_execution_authorized") is not False
            or receipt.get("accepted_manifest") != {"path": str(manifest_path), "sha256": ACCEPTED_MANIFEST_SHA256}
            or receipt.get("accepted_subjects") != 95
            or receipt.get("selected_subjects") != 98):
        raise ValueError("Missing exact preparation-only researcher dataset acceptance")
    cohort = read(campaign["cohort"])
    dataset = read(campaign["production_dataset"])
    splits = read(campaign["split"])
    planned = read(campaign["unit_manifest"])
    accepted = {(x["benchmark_family"], x["subject_identifier"]): x for x in manifest["subjects"]}
    subjects = {(x["benchmark_family"], x["subject_identifier"]): x for x in cohort["subjects"]}
    packages = {(x["family"], x["subject_id"]): x for x in dataset["subjects"]}
    split_map = {(x["benchmark_family"], x["subject_identifier"]): x for x in splits["subjects"]}
    if (len(accepted) != 95 or len(subjects) != 95 or len(packages) != 95 or len(split_map) != 95
            or set(accepted) != set(subjects) or set(accepted) != set(packages) or set(accepted) != set(split_map)):
        raise ValueError("Accepted cohort, dataset or split membership differs")
    if cohort.get("provenance") != "ARCHIVE_DERIVED" or cohort.get("subject_count") != 95:
        raise ValueError("Wrong cohort provenance/count")
    if dataset.get("scope") != "APPROVED_PRODUCTION_TRAIN_ONLY" or dataset.get("accepted_manifest_sha256") != ACCEPTED_MANIFEST_SHA256:
        raise ValueError("Dataset is not bound to accepted package manifest")
    if campaign.get("population_count") != 95 or planned.get("unit_count") != 8550 or planned.get("units") != enumerate_units(cohort):
        raise ValueError("Wrong 95-subject unit grid")
    if planned.get("status") != "PENDING_RESEARCHER_FINAL_EXPERIMENT_APPROVAL":
        raise ValueError("Unexpected unit-manifest state")
    if len({x["configuration_identity"] for x in manifest["subjects"]}) != 90:
        raise ValueError("Accepted configuration denominator differs")
    parameters = read(campaign["parameters"])
    if (parameters.get("N") != 30 or parameters.get("D") != 22
            or parameters.get("noise_rates") != [0.05, 0.1, 0.2]
            or parameters.get("seeds") != [101 * i for i in range(1, 31)]):
        raise ValueError("Frozen scientific parameters differ")
    policy = read(campaign["runtime_policy"])
    expected_policy = dict(whole_unit_seconds=900, c_oracle_seconds=2, c_grace_seconds=2,
                           levenshtein_seconds=2, other_quixbugs="remaining_unit_deadline",
                           memory_bytes=1536 * 1024**2, process_limit=4096,
                           automatic_retry=False, max_concurrent_units=1,
                           memory_management=dict(mode=mode(policy.get("memory_management", {}).get("mode")),
                                                  collection_interval_fits=100, max_entries=4096,
                                                  max_features=250000))
    if policy != expected_policy:
        raise ValueError("Unbound final resource policy")
    environment = environment_snapshot()
    if read(campaign["environment"]) != environment or campaign.get("environment_sha256") != digest(environment):
        raise ValueError("Runtime environment fingerprint differs")
    if campaign.get("algorithm_sha256") != digest({str(p.relative_to(ROOT)): sha(p)
                                                      for p in sorted((ROOT / "src").rglob("*.py"))}):
        raise ValueError("Frozen scientific algorithm fingerprint differs")
    implementation = read(campaign["implementation"])
    if (len({r["path"] for r in implementation}) != len(implementation)
            or any(sha(r["path"]) != r["sha256"] for r in implementation)):
        raise ValueError("Final controller implementation fingerprint differs")
    required = {str((ROOT / "tools/final_95" / name).resolve())
                for name in ("authorization.py", "controller.py", "worker.py")}
    if not required <= {str(Path(r["path"]).resolve()) for r in implementation}:
        raise ValueError("Missing versioned final controller binding")
    for key, row in accepted.items():
        frozen = row["frozen_selected_subject"]
        if (subjects[key]["buggy_program_path"] != frozen["buggy_program_path"]
                or subjects[key]["buggy_sha256"] != frozen["buggy_sha256"]
                or subjects[key]["golden_program_path"] != frozen["golden_program_path"]
                or subjects[key]["golden_sha256"] != frozen["golden_sha256"]
                or subjects[key]["original_suite_sha256"] != frozen["original_test_suite_sha256"]):
            raise ValueError("Cohort source/suite identity differs from frozen selection")
        if (sha(subjects[key]["buggy_program_path"]) != subjects[key]["buggy_sha256"]
                or sha(subjects[key]["golden_program_path"]) != subjects[key]["golden_sha256"]):
            raise ValueError("Selected source fingerprint changed")
        if sha(Path(row["production"]["package_path"]) / "package_manifest.json") != row["production"]["package_manifest_sha256"]:
            raise ValueError("Accepted package manifest changed")
        if packages[key].get("package_manifest_sha256") != row["production"]["package_manifest_sha256"]:
            raise ValueError("Controller dataset package binding differs")
        if packages[key].get("split_sha256") != row["production"]["source_split_sha256"]:
            raise ValueError("Controller dataset split fingerprint differs")
    return {"status": "STATIC_95_BINDINGS_PASS_PENDING_FINAL_AUTHORIZATION", "subjects": 95,
            "configurations": 90, "units": 8550, "condition_executions": 34200,
            "final_execution_authorized": False}


def authorize(campaign, subject_key=None):
    static_check(campaign)
    record = read(campaign["approval"])
    for name, path in (("accepted_manifest", campaign["accepted_manifest"]),
                       ("dataset_acceptance_receipt", campaign["dataset_acceptance_receipt"])):
        binding = record.get("bindings", {}).get(name, {})
        if (binding.get("approval_status") != "APPROVED" or binding.get("path") != path
                or binding.get("sha256") != sha(path)):
            raise ValueError("Unapproved or mismatched " + name)
    return authorize_v11(campaign, subject_key)

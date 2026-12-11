"""Prepare the revised Stage 5 package from frozen evidence; never execute units.

This command deliberately has no call to run_unit, an oracle, or noise sampling.
The combined researcher approval remains a separate, later launch requirement.
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import shutil
import tempfile

from string_isonoise.configuration import load_config
from string_isonoise.experiment.runner import source_identity
from string_isonoise.io import write_json
from string_isonoise.stage4.common import digest
from string_isonoise.stage5 import noise_policy
from tools.stage5 import revised_timeout_900 as revised
from tools.stage5.audit_revised_selection import audit_p1_approval
from tools.stage5.audit_revised_timeout_900 import audit_p2_approval
from tools.stage5.preflight_noise_rates import build_report
from tools.stage5.revised_selection import validate_plan


ROOT = Path(__file__).resolve().parents[2]
FREEZE_NAME = "preparation-freeze.json"
TOOL_PATHS = {
    "preparation_code": ROOT / "tools/stage5/prepare_revised_campaign.py",
    "preparation_auditor_code": ROOT / "tools/stage5/audit_revised_preparation.py",
    "campaign_launcher_code": ROOT / "tools/stage5/launch_revised_campaign.py",
}


def verified_source_inputs():
    """Read only the approved development plan and independently checked manifests."""
    assert audit_p1_approval()["verdict"] == "PASS"
    assert audit_p2_approval()["verdict"] == "PASS"
    noise_policy.validate_p3_approval(noise_policy.read_json(noise_policy.P3_APPROVAL))
    policy = revised.load_policy()
    subjects = load_config(revised.HISTORICAL_SUBJECTS)
    config = load_config(revised.HISTORICAL_CONFIG)
    revised.load_subject_overrides(subjects)
    baseline = build_report(include_inventory=False)
    grid = baseline["planned_grid"]
    if (grid["development_subjects"], grid["reserved_final_subjects_excluded"],
        grid["evidence_runs"], grid["unique_noise_instances"],
        grid["nd_configurations"], grid["planned_units"]) != (12, 44, 12, 108, 25, 2700):
        raise ValueError("Frozen development evidence does not match the reviewed grid")
    if baseline["validation_warnings"] or any(not row["manifest_verified"] for row in baseline["seed_instances"]):
        raise ValueError("Every frozen preparation manifest must independently verify")
    return policy, subjects, config, baseline


def prepare():
    """Create a new package once; refuse overwrites and incomplete source evidence."""
    base = revised.REVISED_OUTPUT
    if base.exists():
        raise FileExistsError(f"Revised package already exists: {base}")
    policy, subjects, config, baseline = verified_source_inputs()
    units = list(revised.planned_units(subjects, config, policy,
                                       [tuple(pair) for pair in config["ND_candidates"]]))
    matrix, cases, _ = validate_plan(units, config["ND_candidates"],
                                     set(subjects["pilot_subjects"]),
                                     config["noise_rates"], config["seeds"])
    if len(units) != 2700 or len(matrix) != 25 or len(cases) != 108 or \
       set(subjects["pilot_subjects"]) & set(subjects["final_subjects"]):
        raise ValueError("Revised plan is incomplete or includes reserved-final subjects")
    for family in {unit["benchmark_type"] for unit in units}:
        revised.check_revised_settings(next(unit for unit in units
                                            if unit["benchmark_type"] == family), policy)
    instances = baseline["seed_instances"]
    names = [Path(row["manifest_path"]).name for row in instances]
    if len(instances) != 108 or len(set(names)) != 108:
        raise ValueError("Expected 108 unique saved noise assignments")
    for row in instances:
        if digest(row["manifest_path"]) != row["expected_manifest_sha256"]:
            raise ValueError("Frozen noise assignment changed before copying")

    base.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=".revised-stage5-preparation-", dir=base.parent))
    try:
        write_json(staging / "experiment-plan.json", {
            "planned": 2700, "configurations": 25,
            "per_configuration": 108, "units": units})
        rows = []
        for item in sorted(instances, key=lambda row: (row["subject"], row["requested_rate"],
                                                      row["experiment_seed"])):
            name = Path(item["manifest_path"]).name
            copied = staging / "noise-manifests" / name
            copied.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(item["manifest_path"], copied)
            if digest(copied) != item["expected_manifest_sha256"]:
                raise ValueError("Copied manifest differs from verified source")
            rows.append({"subject": item["subject"], "rate": item["requested_rate"],
                         "seed": item["experiment_seed"],
                         "path": str(base / "noise-manifests" / name),
                         "sha256": item["expected_manifest_sha256"]})
        write_json(staging / "noise-preflight.json", {
            "verdict": "PASS", "instances": 108, "rows": rows})
        if base.exists():
            raise FileExistsError(f"Revised package appeared during preparation: {base}")
        os.rename(staging, base)
    finally:
        if staging.exists():
            shutil.rmtree(staging)
    report = noise_policy.build_revised_preflight()
    write_json(base / "noise-rate-preflight.json", report)
    freeze = {
        "schema_version": 1, "status": "PREPARED_NOT_AUTHORIZED_TO_LAUNCH",
        "source_identity": source_identity(),
        "protocol_version": policy["protocol_version"],
        "execution_identity": policy["execution_identity"],
        "planned_units": len(units), "unique_noise_assignments": len(rows),
        "bindings": {
            "experiment_plan": digest(base / "experiment-plan.json"),
            "noise_index": digest(base / "noise-preflight.json"),
            "noise_rate_preflight": digest(base / "noise-rate-preflight.json"),
            "p1_approval": digest(ROOT / "docs/protocol-records/stage5-problem1-selection-approval.json"),
            "p2_approval": digest(revised.P2_APPROVAL),
            "p3_approval": digest(noise_policy.P3_APPROVAL),
            "selection_policy": digest(ROOT / "config/stage5_revised_selection_policy.yaml"),
            "timeout_policy": digest(revised.POLICY_PATH),
            "noise_policy": digest(noise_policy.POLICY),
            "development_subjects": digest(revised.HISTORICAL_SUBJECTS),
            "experiment_config": digest(revised.HISTORICAL_CONFIG),
            **{name: digest(path) for name, path in TOOL_PATHS.items()},
        },
    }
    write_json(base / FREEZE_NAME, freeze)
    return freeze


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepare-only", action="store_true", required=True,
                        help="Create plans and derived evidence only; never launch units")
    parser.parse_args()
    result = prepare()
    print(f"Prepared {result['planned_units']} settings and "
          f"{result['unique_noise_assignments']} verified assignments; launch remains unauthorized")


if __name__ == "__main__":
    main()

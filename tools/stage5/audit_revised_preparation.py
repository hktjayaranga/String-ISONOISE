"""Independent, read-only audit of the prepared revised Stage 5 package.

The historical evidence verifier is shared; grid, timeout, manifest-copy,
derived-rate and package checks are reconstructed here from frozen inputs.
No benchmark program or unit runner is imported or invoked for execution.
"""
from __future__ import annotations

import argparse
from collections import Counter
from fractions import Fraction
from pathlib import Path

from string_isonoise.configuration import load_config
from string_isonoise.experiment.runner import fingerprint, source_identity
from string_isonoise.io import read_json
from string_isonoise.stage4.common import digest
from string_isonoise.stage5 import noise_policy
from tools.stage5 import revised_timeout_900 as revised
from tools.stage5.audit_revised_selection import audit_p1_approval
from tools.stage5.audit_revised_timeout_900 import audit_p2_approval
from tools.stage5.preflight_noise_rates import build_report
from tools.stage5.prepare_revised_campaign import FREEZE_NAME, ROOT, TOOL_PATHS


def require(condition, message):
    if not condition:
        raise ValueError("Revised preparation audit: " + message)


def audit(*, allow_results=False):
    """Return the verdict only after checking artifacts against frozen sources."""
    base = revised.REVISED_OUTPUT
    require(base.is_dir(), "package is absent")
    require(audit_p1_approval()["verdict"] == "PASS", "P1 approval")
    require(audit_p2_approval()["verdict"] == "PASS", "P2 approval")
    noise_policy.validate_p3_approval(read_json(noise_policy.P3_APPROVAL))
    require(not noise_policy.APPROVAL.exists() or allow_results,
            "combined launch approval appeared during preparation-only audit")
    policy = revised.load_policy()
    config = load_config(revised.HISTORICAL_CONFIG)
    subjects = load_config(revised.HISTORICAL_SUBJECTS)
    revised.load_subject_overrides(subjects)
    development, reserved = set(subjects["pilot_subjects"]), set(subjects["final_subjects"])
    require(len(development) == 12 and len(reserved) == 44 and not development & reserved,
            "development/final allocation")
    candidates = {tuple(pair) for pair in config["ND_candidates"]}
    rates, seeds = config["noise_rates"], config["seeds"]
    require(len(candidates) == len(config["ND_candidates"]) == 25 and
            rates == [0.05, 0.1, 0.2] and seeds == [101, 202, 303], "frozen grid")
    plan = read_json(base / "experiment-plan.json")
    units = plan["units"]
    require(set(plan) == {"planned", "configurations", "per_configuration", "units"} and
            (plan["planned"], plan["configurations"], plan["per_configuration"], len(units)) ==
            (2700, 25, 108, 2700), "plan totals")
    historical = read_json(ROOT / "results/stage5/g2f600/uncapped-pilot-preparation/experiment-plan.json")
    old = {(u["subject_key"], u["rate"], u["seed"], u["N"], u["D"]): u
           for u in historical["units"]}
    require(len(old) == 2700, "historical plan contains duplicate identities")
    expected_cases = {(s, r, seed) for s in development for r in rates for seed in seeds}
    expected_keys = {(s, r, seed, n, d) for s, r, seed in expected_cases for n, d in candidates}
    require(len(expected_cases) == 108 and len(expected_keys) == 2700,
            "planned Cartesian product")
    seen = set()
    counts = Counter()
    current_source = source_identity()
    timeout_hash = digest(revised.POLICY_PATH)
    overrides_hash = digest(revised.REVISED_SUBJECT_OVERRIDES)
    noise_policy_hash = digest(noise_policy.POLICY)
    representative = {}
    for unit in units:
        key = (unit["subject_key"], unit["rate"], unit["seed"], unit["N"], unit["D"])
        require(key in expected_keys and key not in seen and key in old,
                "duplicate, reserved-final, or unplanned unit")
        seen.add(key)
        counts[(unit["N"], unit["D"])] += 1
        expected = {k: v for k, v in old[key].items() if k != "unit_output"}
        expected.update(source_sha256=current_source, whole_unit_timeout_seconds=900,
                        execution_identity=policy["execution_identity"],
                        protocol_version=policy["protocol_version"],
                        oracle_execution_timeout_seconds=policy["oracle_execution_timeout_seconds"][unit["benchmark_type"]],
                        timeout_policy_sha256=timeout_hash,
                        subject_timeout_overrides_sha256=overrides_hash,
                        noise_rate_policy_sha256=noise_policy_hash,
                        noise_manifests=str(base / "noise-manifests"))
        expected["unit_output"] = str(base / "raw" / fingerprint(expected))
        require(unit == expected, "unit differs from frozen evidence, source, or timeout policy")
        representative.setdefault(unit["benchmark_type"], unit)
    require(seen == expected_keys and set(counts) == candidates and set(counts.values()) == {108},
            "incomplete N/D case coverage")
    require(set(representative) == set(policy["oracle_execution_timeout_seconds"]),
            "missing benchmark family")
    for unit in representative.values():
        revised.check_revised_settings(unit, policy)

    baseline = build_report(include_inventory=False)
    instances = baseline["seed_instances"]
    require(len(instances) == 108 and all(row["manifest_verified"] for row in instances) and
            not baseline["validation_warnings"], "historical saved assignments are not verified")
    expected_noise = {(r["subject"], r["requested_rate"], r["experiment_seed"]): r
                      for r in instances}
    require(len(expected_noise) == 108 and set(expected_noise) == expected_cases,
            "noise assignment case identities")
    index = read_json(base / "noise-preflight.json")
    require(set(index) == {"verdict", "instances", "rows"} and
            index["verdict"] == "PASS" and index["instances"] == len(index["rows"]) == 108,
            "noise index structure or count")
    paths = {}
    for row in index["rows"]:
        require(set(row) == {"subject", "rate", "seed", "path", "sha256"},
                "noise index row structure")
        key = (row["subject"], row["rate"], row["seed"])
        require(key in expected_noise and key not in paths, "duplicate or unexpected noise assignment")
        source = expected_noise[key]
        path = base / "noise-manifests" / Path(source["manifest_path"]).name
        require(Path(row["path"]).resolve() == path.resolve() and path.is_file() and
                row["sha256"] == source["expected_manifest_sha256"] == digest(path) ==
                digest(source["manifest_path"]), "manifest path or byte identity")
        paths[key] = path
    require(set(paths) == expected_cases and
            {p.name for p in (base / "noise-manifests").iterdir()} == {p.name for p in paths.values()},
            "missing or extra noise manifests")
    require(all(unit["noise_manifests"] == str(base / "noise-manifests") for unit in units),
            "noise assignments are not shared across N/D configurations")

    sidecar = read_json(base / "noise-rate-preflight.json")
    require({k: v for k, v in sidecar.items() if k != "records"} == {
        "schema_version": 1, "mode": "revised_preflight",
        "policy_version": noise_policy.load_policy()["version"],
        "policy_sha256": digest(noise_policy.POLICY),
        "plan_sha256": digest(base / "experiment-plan.json")},
        "noise-rate preflight identity")
    noise_policy.audit_records(sidecar, baseline, paths)
    classifications = {}
    for row in sidecar["records"]:
        classifications.setdefault(row["subject_key"], set()).add(row["noise_level_classification"])
    require(len(sidecar["records"]) == 108 and len(classifications) == 12 and
            all(len(values) == 1 for values in classifications.values()), "classification completeness")
    categories = Counter(next(iter(values)) for values in classifications.values())
    require(sum(categories.values()) == 12 and
            set(categories) <= {"THREE_DISTINCT_REALIZED_LEVELS",
                                "TWO_DISTINCT_REALIZED_LEVELS", "ONE_REALIZED_LEVEL"},
            "unverifiable rate classification")

    freeze = read_json(base / FREEZE_NAME)
    bindings = {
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
    }
    require(freeze == {"schema_version": 1, "status": "PREPARED_NOT_AUTHORIZED_TO_LAUNCH",
                       "source_identity": current_source,
                       "protocol_version": policy["protocol_version"],
                       "execution_identity": policy["execution_identity"],
                       "planned_units": 2700, "unique_noise_assignments": 108,
                       "bindings": bindings}, "preparation freeze or tool identity is stale")
    if allow_results:
        from string_isonoise.experiment.audited_unit import verify
        expected_outputs = {Path(unit["unit_output"]): unit for unit in units}
        raw = base / "raw"
        if raw.exists():
            for directory in raw.iterdir():
                require(directory.is_dir() and directory in expected_outputs,
                        "unplanned experimental output")
                require((directory / "receipt.json").is_file(),
                        "unreceipted interrupted output requires explicit recovery")
                verify(directory, expected_outputs[directory], 900)
    else:
        require(not (base / "raw").exists(), "preparation contains experimental outputs")
        require(not any(base.rglob("receipt.json")), "preparation contains a receipt")
        require(not any(base.rglob("result.json")), "preparation contains a result")
    return {"verdict": "PASS", "planned_units": 2700, "noise_assignments": 108,
            "development_subjects": 12, "reserved_final_subjects_used": 0,
            "rate_classifications": dict(categories),
            "source_identity": current_source,
            "plan_sha256": bindings["experiment_plan"],
            "noise_index_sha256": bindings["noise_index"],
            "noise_rate_preflight_sha256": bindings["noise_rate_preflight"],
            "freeze_sha256": digest(base / FREEZE_NAME),
            "combined_launch_approval_present": noise_policy.APPROVAL.exists()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allow-results", action="store_true",
                        help="Audit already receipted outputs before an authorized resume")
    args = parser.parse_args()
    import json
    print(json.dumps(audit(allow_results=args.allow_results), sort_keys=True, indent=2))


if __name__ == "__main__":
    main()

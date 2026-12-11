"""Read-only Stage 5 noise-rate preflight for the frozen development allocation.

This module reads historical preparation evidence. It never calls plan_noise,
apply_manifest, an oracle, or an experimental-unit runner.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from hashlib import sha256
from itertools import combinations
from pathlib import Path
from random import Random

from string_isonoise.configuration import load_config, validate_pilot, validate_subjects
from string_isonoise.core.trusted_set import general_inputs, trusted_inputs
from string_isonoise.experiment.noise_injection import load_manifest
from string_isonoise.experiment.runner import (
    fingerprint, load_frozen_stage5_training_for_preflight, source_identity,
)
from string_isonoise.io import evidence_digest, read_json, write_json
from string_isonoise.models import Label, canonical_id
from string_isonoise.randomness import derive_seed
from string_isonoise.stage4.common import digest
from string_isonoise.stage5.allocation import load_allocation
from tools.stage5.revised_selection import validate_plan

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "config/pilot.yaml"
SUBJECTS = ROOT / "config/subjects_stage5_g2f600_pilot.yaml"
BASE = ROOT / "results/stage5/g2f600"
PREPARATION = BASE / "uncapped-pilot-preparation"
PLAN = PREPARATION / "experiment-plan.json"
RECEIPT = PREPARATION / "protocol-receipt.json"
NOISE_PREFLIGHT = PREPARATION / "noise-preflight.json"
ACCEPTED = BASE / "corpus-report/clean-accepted-subjects.json"
ALLOCATION = BASE / "allocation/subject-allocation.json"
HANDOFF = ROOT / "results/stage4/final-audit-g2f600/corpus/stage5-handoff.json"
PROPOSAL = BASE / "pilot-proposal.json"
MARKDOWN = ROOT / "docs/STAGE5_PROBLEM3_NOISE_RATE_PREFLIGHT.md"
JSON_REPORT = ROOT / "docs/STAGE5_PROBLEM3_NOISE_RATE_PREFLIGHT.json"
PROTECTED = (ROOT / "results/stage5/g2f600", ROOT / "results/stage4", ROOT / "results/historical")
PRE_EDIT_INVENTORY = {"file_count": 52213,
                      "sorted_path_and_sha256_inventory_sha256":
                      "3e82a264da045b08e8d737c41f133afd9a854b84b4cf29080aa065217f7ee47d"}


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def planned_flip_count(rate: float, eligible_count: int) -> int | None:
    """Mirror noise_injection.plan_noise:8-14 without sampling or changing T.

    None denotes the existing method's infeasible empty eligible pool; its
    max(1, round(...)) request would be one and then raise InfeasibleNoise.
    """
    require(isinstance(eligible_count, int) and eligible_count >= 0, "Invalid eligible count")
    require(0 < rate <= 1, "Invalid requested noise rate")
    requested = max(1, round(rate * eligible_count))  # Python round: ties to even.
    return requested if requested <= eligible_count else None


def excluded_counts(T, context) -> dict[str, int]:
    protected = trusted_inputs(T, context)
    require(context.f in protected, "Initial failing input is not protected")
    return {"initial_failing_input": 1,
            "other_inputs_serializing_to_fmin": len(protected - {context.f})}


def verify_saved_manifest(path: Path, expected_hash: str, *, T, context,
                          subject: str, run_id: str, rate: float, seed: int) -> dict | None:
    """Verify an existing manifest in place; return None when it is unavailable."""
    if not path.is_file():
        return None
    require(digest(path) == expected_hash, f"Changed noise manifest: {path}")
    manifest = load_manifest(path)
    eligible = general_inputs(T, context)
    expected = planned_flip_count(rate, len(eligible))
    require(expected is not None, "Saved manifest exists for an infeasible empty pool")
    require(manifest.schema_version == 1 and manifest.subject == subject and
            manifest.run_id == run_id and manifest.evidence_sha256 == evidence_digest(T) and
            manifest.rate == rate and manifest.seed == seed and
            manifest.eligible == tuple(eligible) and
            manifest.number_requested == manifest.number_applied == len(manifest.selected) == expected,
            f"Noise manifest identity, pool or count mismatch: {path}")
    selected = [change.input for change in manifest.selected]
    require(len(set(selected)) == expected and
            sorted(selected) == sorted(Random(seed).sample(eligible, expected)),
            f"Noise manifest seeded input selection mismatch: {path}")
    for change in manifest.selected:
        require(change.input in T and change.input in eligible and
                change.old is T[change.input] and change.new is change.old.flipped() and
                not (change.new is Label.FAIL and context.serialize(change.input) == ""),
                f"Noise manifest contains an invalid or protected label flip: {path}")
    return {"observation_basis": "verified_saved_preflight_manifest_not_completed_unit",
            "observed_applied_flips": len(selected),
            "observed_realized_rate": len(selected) / len(eligible),
            "observed_full_training_fraction": len(selected) / len(T),
            "selected_input_ids": sorted(canonical_id(x) for x in selected)}


def analyse_run(T, context, rates, seeds, *, manifests=None) -> tuple[list[dict], list[dict]]:
    """Pure rate arithmetic; manifests maps (rate, experiment_seed) to observations."""
    eligible = general_inputs(T, context)
    exclusions = excluded_counts(T, context)
    require(len(T) == len(eligible) + sum(exclusions.values()), "Eligible/excluded partition mismatch")
    manifests = manifests or {}
    calculations, instances = [], []
    for rate in rates:
        ideal = rate * len(eligible)
        planned = planned_flip_count(rate, len(eligible))
        observed = [manifests.get((rate, seed)) for seed in seeds]
        verified = [row for row in observed if row is not None]
        common_observed = (verified[0]["observed_applied_flips"] if len(verified) == len(seeds) and
                           len({row["observed_applied_flips"] for row in verified}) == 1 else None)
        projected = planned / len(eligible) if planned is not None else None
        calculations.append({
            "requested_rate": rate, "training_size": len(T), "eligible_count": len(eligible),
            "excluded_count": sum(exclusions.values()), "excluded_reasons": exclusions,
            "ideal_fractional_flips": ideal,
            "rule_requested_flips": max(1, round(ideal)), "planned_flips": planned,
            "feasible": planned is not None,
            "projected_realized_rate": projected,
            "projected_full_training_fraction": planned / len(T) if planned is not None and T else None,
            "absolute_difference_percentage_points": abs(projected - rate) * 100 if projected is not None else None,
            "verified_manifest_count": len(verified),
            "observed_applied_flips": common_observed,
            "observed_realized_rate": common_observed / len(eligible) if common_observed is not None else None,
            "observed_full_training_fraction": common_observed / len(T) if common_observed is not None else None,
        })
        for seed, observation in zip(seeds, observed):
            instances.append({"requested_rate": rate, "experiment_seed": seed,
                              "planned_flips": planned, "observation": observation})
    return calculations, instances


def collisions(calculations: list[dict], instances: list[dict]) -> list[dict]:
    by_rate = {row["requested_rate"]: row for row in calculations}
    observed = {(row["requested_rate"], row["experiment_seed"]): row["observation"]
                for row in instances}
    seeds = sorted({row["experiment_seed"] for row in instances})
    result = []
    for left, right in combinations(sorted(by_rate), 2):
        a, b = by_rate[left], by_rate[right]
        if a["planned_flips"] is None or a["planned_flips"] != b["planned_flips"]:
            continue
        same = {}
        for seed in seeds:
            x, y = observed[(left, seed)], observed[(right, seed)]
            same[str(seed)] = (set(x["selected_input_ids"]) == set(y["selected_input_ids"])
                               if x is not None and y is not None else None)
        result.append({"rates": [left, right], "same_planned_flip_count": True,
                       "planned_flips": a["planned_flips"],
                       "same_projected_realized_rate": a["projected_realized_rate"] == b["projected_realized_rate"],
                       "same_verified_selected_inputs_by_seed": same})
    return result


def protected_inventory() -> dict:
    """Match the existing sorted path-and-SHA-256 preservation inventory."""
    files = sorted((path for root in PROTECTED for path in root.rglob("*") if path.is_file()),
                   key=lambda path: str(path.relative_to(ROOT)))
    aggregate = sha256()
    for path in files:
        relative = path.relative_to(ROOT)
        aggregate.update(f"{digest(path)}  {relative}\n".encode())
    return {"file_count": len(files), "sorted_path_and_sha256_inventory_sha256": aggregate.hexdigest()}


def build_report(*, include_inventory: bool = True) -> dict:
    """Validate the frozen development plan and inspect saved noise evidence."""
    config, subjects = load_config(CONFIG), load_config(SUBJECTS)
    validate_pilot(config)
    validate_subjects(subjects, "pilot")
    receipt, plan, preflight = read_json(RECEIPT), read_json(PLAN), read_json(NOISE_PREFLIGHT)
    accepted = read_json(ACCEPTED)
    allocation = load_allocation(ALLOCATION, HANDOFF)
    require(receipt["status"] == "APPROVED_FROZEN_BEFORE_EXECUTION" and
            receipt["config"] == config and
            receipt["config_sha256"] == digest(CONFIG) and
            receipt["subjects_sha256"] == digest(SUBJECTS) and
            receipt["plan_sha256"] == digest(PLAN) and
            receipt["handoff_sha256"] == digest(HANDOFF) == subjects["stage4_handoff_sha256"] and
            receipt["accepted_manifest_sha256"] == digest(ACCEPTED) and
            receipt["allocation_sha256"] == digest(ALLOCATION) and
            receipt["proposal_sha256"] == digest(PROPOSAL),
            "Frozen preparation receipt or input hash mismatch")
    development = list(subjects["pilot_subjects"])
    reserved = set(subjects["final_subjects"])
    accepted_dev = {f'{row["benchmark"]}:{row["subject_id"]}' for row in accepted["subjects"]
                    if row["allocation"] == "development"}
    accepted_final = {f'{row["benchmark"]}:{row["subject_id"]}' for row in accepted["subjects"]
                      if row["allocation"] == "reserved_final"}
    require(len(development) == 12 and len(reserved) == 44 and
            set(development) == accepted_dev == set(receipt["development_subjects"]) and
            reserved == accepted_final == set(receipt["excluded_final_subjects"]) and
            not set(development) & reserved,
            "Frozen development/final allocation mismatch")
    allocated = {row["subject_key"]: row["allocation"]
                 for row in allocation["proposal"]["subjects"]}
    require(all(allocated.get(key) == "development" for key in development) and
            all(allocated.get(key) == "reserved_final" for key in reserved),
            "Approved allocation disagrees with frozen development/final subjects")
    require(config["noise_rates"] == [0.05, 0.1, 0.2] and
            config["seeds"] == [101, 202, 303] and
            len(config["ND_candidates"]) == 25 and
            len({tuple(nd) for nd in config["ND_candidates"]}) == 25,
            "Frozen rate, seed or N/D grid differs from the reviewed plan")
    units = plan["units"]
    matrix, cases, _ = validate_plan(units, config["ND_candidates"], set(development),
                                     config["noise_rates"], config["seeds"])
    require((plan["planned"], plan["configurations"], plan["per_configuration"], len(units), len(cases)) ==
            (2700, 25, 108, 2700, 108), "Frozen experiment-plan totals mismatch")
    representative = {}
    for unit in units:
        key = unit["subject_key"]
        require(key in development and key not in reserved and
                unit["source_sha256"] == receipt["source_sha256"] and
                unit["stage4_handoff_sha256"] == digest(HANDOFF) and
                unit["evidence"] in {r["evidence"] for r in subjects["runs"][key]} and
                unit["evidence"] == subjects["subject_bindings"][key]["evidence"] and
                unit["noise_manifests"] == str((BASE / "uncapped-pilot-noise-manifests").resolve()),
                "Planned unit differs from frozen development evidence binding")
        representative.setdefault((key, unit["evidence"]), unit)
    require(len(representative) == 12 and set(key for key, _ in representative) == set(development),
            "Unexpected number of bound development evidence runs")
    require(preflight.get("verdict") == "PASS" and preflight.get("instances") == len(cases) and
            len(preflight.get("rows", [])) == len(cases), "Historical noise preflight is incomplete")
    saved = {}
    for row in preflight["rows"]:
        key = (row["subject"], row["rate"], row["seed"])
        require(key in cases and key not in saved, "Duplicate or unexpected noise preflight case")
        saved[key] = row
    require(set(saved) == cases, "Noise preflight omits a planned case")

    inventory, calculations, instances, all_collisions, warnings = [], [], [], [], []
    for index, ((subject, evidence_path), unit) in enumerate(sorted(representative.items()), 1):
        evidence_dir = Path(evidence_path)
        required_artifacts = {"evidence.jsonl", "context.json", "manifest.json", "provenance.jsonl"}
        require(required_artifacts <= set(unit["evidence_artifacts"]), "Missing frozen evidence artifact hashes")
        for name, expected_hash in unit["evidence_artifacts"].items():
            require(digest(evidence_dir / name) == expected_hash,
                    f"Frozen evidence artifact changed: {evidence_dir / name}")
        evidence, context = load_frozen_stage5_training_for_preflight(unit)
        T = evidence.T
        eligible = general_inputs(T, context)
        exclusions = excluded_counts(T, context)
        run = evidence.metadata["run_id"]
        ev_hash = evidence_digest(T)
        require(evidence.manifest["evidence_sha256"] == ev_hash,
                "Evidence manifest fingerprint mismatch")
        inventory.append({"subject_alias": f"S{index:02d}", "subject": subject,
                          "benchmark_family": unit["benchmark_type"],
                          "evidence_path": evidence_path, "evidence_run_id": run,
                          "evidence_sha256": ev_hash,
                          "evidence_file_sha256": digest(evidence_dir / "evidence.jsonl"),
                          "evidence_artifact_sha256": unit["evidence_artifacts"],
                          "training_size": len(T), "eligible_count": len(eligible),
                          "excluded_count": len(T) - len(eligible),
                          "excluded_reasons": exclusions})
        observations = {}
        for rate in config["noise_rates"]:
            for seed in config["seeds"]:
                row = saved[(subject, rate, seed)]
                derived = derive_seed(seed, "noise", ev_hash, rate)
                expected_path = Path(unit["noise_manifests"]) / (
                    fingerprint([subject, run, ev_hash, rate, derived]) + ".json")
                path = Path(row["path"])
                require(path.resolve() == expected_path.resolve() and
                        path.resolve().is_relative_to((BASE / "uncapped-pilot-noise-manifests").resolve()),
                        "Noise preflight path differs from runner identity")
                expected_flips = planned_flip_count(rate, len(eligible))
                require(row["eligible"] == len(eligible) and row["flips"] == expected_flips and
                        row["realized"] == expected_flips / len(eligible),
                        "Saved noise preflight arithmetic differs from current rule")
                observed = verify_saved_manifest(path, row["sha256"], T=T, context=context,
                                                 subject=subject, run_id=run, rate=rate, seed=derived)
                if observed is None:
                    warnings.append(f"Saved manifest unavailable: {path}")
                observations[(rate, seed)] = observed
                instances.append({"subject": subject, "evidence_run_id": run,
                                  "evidence_sha256": ev_hash, "requested_rate": rate,
                                  "experiment_seed": seed, "derived_noise_seed": derived,
                                  "manifest_path": str(path), "expected_manifest_sha256": row["sha256"],
                                  "manifest_verified": observed is not None,
                                  "observation_basis": observed["observation_basis"] if observed else None,
                                  "planned_flips": expected_flips,
                                  "observed_applied_flips": observed["observed_applied_flips"] if observed else None,
                                  "observed_realized_rate": observed["observed_realized_rate"] if observed else None,
                                  "observed_full_training_fraction": observed["observed_full_training_fraction"] if observed else None,
                                  "selected_input_ids": observed["selected_input_ids"] if observed else None,
                                  "shared_by_nd_configurations": len(matrix)})
        rows, run_instances = analyse_run(T, context, config["noise_rates"], config["seeds"],
                                          manifests=observations)
        for row in rows:
            calculations.append({"subject_alias": f"S{index:02d}", "subject": subject,
                                 "benchmark_family": unit["benchmark_type"],
                                 "evidence_run_id": run, "evidence_sha256": ev_hash, **row})
        for collision in collisions(rows, run_instances):
            all_collisions.append({"subject_alias": f"S{index:02d}", "subject": subject,
                                   "evidence_run_id": run, "evidence_sha256": ev_hash, **collision})
    require(len(instances) == 108 and len(calculations) == 36,
            "Development noise preflight did not cover the complete run/rate/seed grid")
    current_inventory = protected_inventory() if include_inventory else None
    if current_inventory is not None:
        require(current_inventory == PRE_EDIT_INVENTORY,
                "Protected Stage 4, Stage 5 or historical evidence changed since pre-edit inventory")
    selected_comparisons = [value for collision in all_collisions
                            for value in collision["same_verified_selected_inputs_by_seed"].values()]
    seed_groups = defaultdict(list)
    for instance in instances:
        seed_groups[(instance["subject"], instance["evidence_sha256"], instance["requested_rate"])].append(
            instance["derived_noise_seed"])
    reused_seed_groups = sum(len(values) != len(set(values)) for values in seed_groups.values())
    return {"schema_version": 1, "status": "NOISE_RATE_POLICY_PENDING_RESEARCHER_APPROVAL",
            "inputs": {name: {"path": str(path), "sha256": digest(path)} for name, path in {
                "config": CONFIG, "subjects": SUBJECTS, "historical_plan": PLAN,
                "historical_protocol_receipt": RECEIPT, "historical_noise_preflight": NOISE_PREFLIGHT,
                "accepted_allocation": ACCEPTED, "approved_allocation": ALLOCATION,
                "stage4_handoff": HANDOFF, "historical_proposal": PROPOSAL}.items()},
            "source_identity": source_identity(),
            "historical_plan_source_identity": receipt["source_sha256"],
            "relevant_source_sha256": {name: digest(ROOT / name) for name in (
                "src/string_isonoise/experiment/noise_injection.py",
                "src/string_isonoise/core/trusted_set.py",
                "src/string_isonoise/experiment/runner.py",
                "src/string_isonoise/grammar2fix/evidence_loader.py",
                "tools/stage5/preflight_noise_rates.py")},
            "planned_grid": {"development_subjects": len(development),
                             "reserved_final_subjects_used": 0,
                             "reserved_final_subjects_excluded": len(reserved),
                             "evidence_runs": len(inventory), "rates": config["noise_rates"],
                             "experiment_seeds": config["seeds"],
                             "nd_configurations": len(matrix), "planned_units": len(units),
                             "unique_noise_instances": len(instances)},
            "rule": {"formula": "max(1, round(requested_rate * eligible_count))",
                     "rounding": "Python built-in round; ties to even",
                     "official_denominator": "eligible general_inputs(T, context)",
                     "zero_eligible": "InfeasibleNoise; no applied flip or realized rate"},
            "subjects": inventory, "calculations": calculations,
            "seed_instances": instances, "collisions": all_collisions,
            "summary": {"subjects_with_collisions": len({r["subject"] for r in all_collisions}),
                        "evidence_runs_with_collisions": len({(r["subject"], r["evidence_sha256"])
                                                              for r in all_collisions}),
                        "collision_pairs": len(all_collisions),
                        "verified_saved_manifests": sum(r["manifest_verified"] for r in instances),
                        "unavailable_saved_manifests": sum(not r["manifest_verified"] for r in instances),
                        "collision_selected_sets_equal": selected_comparisons.count(True),
                        "collision_selected_sets_different": selected_comparisons.count(False),
                        "collision_selected_sets_unavailable": selected_comparisons.count(None),
                        "derived_seed_reuse_groups": reused_seed_groups,
                        "largest_absolute_difference_percentage_points": max(
                            row["absolute_difference_percentage_points"] for row in calculations)},
            "validation_warnings": warnings,
            "pre_edit_protected_evidence_inventory": PRE_EDIT_INVENTORY,
            "protected_evidence_inventory": current_inventory}


def _pct(value) -> str:
    return "N/A" if value is None else f"{100 * value:.2f}%"


def render_markdown(report: dict, *, test_summary: str) -> str:
    subjects = report["subjects"]
    calculations = report["calculations"]
    collisions_rows = report["collisions"]
    largest = report["summary"]["largest_absolute_difference_percentage_points"]
    inventory = report["protected_evidence_inventory"]
    lines = ["# Stage 5 Problem 3 — Noise-rate preflight", "",
             "## 1. Investigation summary", "",
             f"The frozen development plan contains {len(subjects)} subjects and {len(subjects)} distinct evidence runs. "
             f"{report['summary']['subjects_with_collisions']} subjects have requested rates that plan the same number of flips. "
             "These are planning and saved-manifest facts, not results from a revised pilot.", "",
             "## 2. Existing implementation", "",
             "`load_training` verifies the bound clean Grammar2Fix evidence without querying validation labels "
             "(`runner.py:128–168`; `evidence_loader.py:17–54`). `general_inputs` removes the trusted initial failing "
             "input and every input serializing to `fmin` (`trusted_set.py:7–20`). "
             "`plan_noise` requests `max(1, round(rate × eligible_count))` flips, using Python's ties-to-even "
             "`round`, then samples distinct eligible inputs with the derived noise seed (`noise_injection.py:8–20`). "
             "An empty eligible pool raises `InfeasibleNoise`. The official noise denominator is the eligible "
             "pool; full-training-set fractions below are supplementary. The runner derives the seed from "
             "experiment seed, the `noise` stream name, evidence digest and requested rate, and uses a manifest "
             "identity without N or D (`runner.py:228–250`; `randomness.py:7–9`). Saved manifests were validated "
             "read-only against those identities, hashes, label changes and seeded selections.", "",
             "## 3. Development subject inventory", "",
             "| ID | Subject | Benchmark | Evidence run | Training size | Eligible | Excluded |",
             "|---|---|---|---|---:|---:|---:|"]
    for row in subjects:
        lines.append(f"| {row['subject_alias']} | `{row['subject']}` | {row['benchmark_family']} | "
                     f"{row['evidence_run_id']} | {row['training_size']} | {row['eligible_count']} | "
                     f"{row['excluded_count']} |")
    lines += ["", "Each exclusion count is decomposed in the JSON report into the initial failing input and "
              "other inputs serializing to `fmin`. Evidence paths and SHA-256 fingerprints are also in JSON.", "",
              "## 4. Detailed noise-rate calculations", "",
              "| Subject | Run | Requested | Eligible | Ideal flips | Planned flips | Projected realized | Observed flips | Observed rate | Full-set projected |",
              "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for row in calculations:
        observed = ("N/A" if row["observed_applied_flips"] is None else
                    f"{row['observed_applied_flips']} ({row['verified_manifest_count']}/3 saved manifests)")
        lines.append(f"| {row['subject_alias']} | {row['evidence_run_id']} | {_pct(row['requested_rate'])} | "
                     f"{row['eligible_count']} | {row['ideal_fractional_flips']:.2f} | "
                     f"{row['planned_flips'] if row['planned_flips'] is not None else 'N/A'} | "
                     f"{_pct(row['projected_realized_rate'])} | {observed} | "
                     f"{_pct(row['observed_realized_rate'])} | "
                     f"{_pct(row['projected_full_training_fraction'])} |")
    lines += ["", "Observed columns describe only verified saved historical preparation manifests. "
              "They do not claim a revised experimental unit completed.", "",
              "## 5. Noise-rate collisions", "",
              f"{report['summary']['subjects_with_collisions']} subjects and "
              f"{report['summary']['evidence_runs_with_collisions']} distinct evidence runs have collisions; "
              f"there are {len(collisions_rows)} pairwise rate collisions.", "",
              "| Subject | Requested rates | Planned flips | Same selected inputs across seeds 101/202/303? |",
              "|---|---|---:|---|"]
    for row in collisions_rows:
        comparisons = ", ".join(f"{seed}: {'N/A' if equal is None else 'yes' if equal else 'no'}"
                                for seed, equal in row["same_verified_selected_inputs_by_seed"].items())
        lines.append(f"| {row['subject_alias']} | {_pct(row['rates'][0])} and {_pct(row['rates'][1])} | "
                     f"{row['planned_flips']} | {comparisons} |")
    lines += ["", "Equal flip counts imply equal eligible-pool percentages for the same evidence run. "
              f"Across verified rate-pair/seed comparisons, {report['summary']['collision_selected_sets_equal']} "
              f"selected input sets match and {report['summary']['collision_selected_sets_different']} differ. "
              "Equal counts do not imply identical flipped inputs or identical experimental conditions.", "",
              "## 6. Difference between requested and realized noise", "",
              "| Subject | Requested | Projected realized | Absolute difference (percentage points) |",
              "|---|---:|---:|---:|"]
    for row in calculations:
        pp = row["absolute_difference_percentage_points"]
        lines.append(f"| {row['subject_alias']} | {_pct(row['requested_rate'])} | "
                     f"{_pct(row['projected_realized_rate'])} | {pp:.2f} |")
    biggest = [row for row in calculations if row["absolute_difference_percentage_points"] == largest]
    lines += ["", f"Largest discrepancy: {largest:.2f} percentage points, at " +
              ", ".join(f"{row['subject_alias']} ({_pct(row['requested_rate'])} requested)" for row in biggest) +
              ". No acceptable-error threshold is assumed.", "",
              "## 7. Seed and evidence-run consistency", "",
              "All three experiment seeds use the same frozen eligible pool and planned flip count within a "
              "subject/run/rate. "
              f"Derived noise seeds are distinct in {len(subjects) * len(report['planned_grid']['rates']) - report['summary']['derived_seed_reuse_groups']} "
              f"of {len(subjects) * len(report['planned_grid']['rates'])} subject/run/rate groups; selected input identities are "
              "recorded per saved manifest in JSON. The frozen plan binds one distinct Stage 4 evidence run "
              "to each of the 12 subjects, so within-subject run variation cannot be assessed from this plan. "
              "Each subject/rate/seed manifest is shared by all 25 N/D settings, "
              "so the 2,700 units represent 108 unique noise instances, not 2,700 independent corruptions.", "",
              "## 8. Scientific implications", "",
              "RQ1 comparisons can attribute differences to requested-rate groups whose actual corruption "
              "fractions coincide. RQ2 detection metrics and RQ3 trusted-query comparisons may then reflect "
              "different selected inputs rather than different noise intensity. RQ4 recovery comparisons have "
              "the same interpretation limit. These are design implications; no revised performance result is inferred.", "",
              "## 9. Possible policy directions", "",
              "**Option A — Retain the 12 development subjects.** Report both requested and realized rates and "
              "limit interpretation where rates collide. This preserves the frozen allocation but weakens "
              "a dose-response interpretation for the affected runs.", "",
              "**Option B — Require larger eligible pools.** A researcher could set an explicit fidelity or "
              "eligibility requirement and revisit development subjects or clean evidence. This could improve "
              "rate separation but would change the design and require new approval. No threshold or replacement "
              "is chosen here.", "",
              "## 10. Preservation and verification", "",
              "The tool read the frozen config, subject bindings, accepted allocation, approved allocation, "
              "Stage 4 handoff, historical plan and receipt, 12 development evidence runs and the 108 saved "
              "noise-preflight entries. This task added `tools/stage5/preflight_noise_rates.py`, "
              "`tests/unit/test_stage5_problem3_noise_preflight.py`, this Markdown report and its JSON companion. "
              "It did not read reserved-final evidence, run benchmarks, generate manifests or change configuration.", "",
              f"Protected Stage 5, Stage 4 and historical results: {inventory['file_count']} files; sorted "
              f"path-and-SHA-256 inventory `{inventory['sorted_path_and_sha256_inventory_sha256']}`. "
              "This matches the pre-edit inventory recorded in the JSON report.", "",
              f"Focused tests: {test_summary}. "
              f"Verified saved manifests: {report['summary']['verified_saved_manifests']}; "
              f"unavailable: {report['summary']['unavailable_saved_manifests']}. "
              f"Validation warnings: {len(report['validation_warnings'])}.", "",
              "Limitations: these historical preparation manifests record selected label flips, not completed "
              "revised experimental units. Only one evidence run is bound per subject. Local hashes verify "
              "integrity against the frozen references, not who created the evidence. The historical plan's "
              "source identity is retained separately from the current source identity in JSON.", "",
              "Reproduce with `PYTHONPATH=. PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m "
              "tools.stage5.preflight_noise_rates --write-reports --test-summary '" + test_summary + "'`.", "",
              "## 11. Decision required from researcher", "",
              "NOISE_RATE_POLICY_PENDING_RESEARCHER_APPROVAL", ""]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write-reports", action="store_true",
                        help="write only the two requested docs files")
    parser.add_argument("--test-summary", default="not supplied",
                        help="actual completed focused test result for the Markdown report")
    args = parser.parse_args()
    report = build_report()
    if args.write_reports:
        write_json(JSON_REPORT, report)
        MARKDOWN.write_text(render_markdown(report, test_summary=args.test_summary))
        print(f"Wrote {JSON_REPORT} and {MARKDOWN}")
    else:
        print(report["summary"])


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Read-only source/evidence audit; write only this assessment directory."""
import csv
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

import yaml

from string_isonoise.core.context import Grammar2FixContext
from string_isonoise.core.trusted_set import general_inputs, trusted_inputs
from string_isonoise.experiment.noise_injection import apply_manifest, plan_noise
from string_isonoise.io import evidence_digest, read_labels
from string_isonoise.models import canonical_id
from string_isonoise.randomness import derive_seed

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
V1 = ROOT / "assessments/grammar2fix-feasibility-v1-20261103/candidate_identity_inventory.json"
V2 = ROOT / "assessments/grammar2fix-feasibility-v2-20261103/subject_feasibility_inventory.json"
V4 = ROOT / "assessments/grammar2fix-final-cohort-readiness-v4-20261103"
V5 = ROOT / "assessments/grammar2fix-methodological-closure-v5-20261104"
OLD = ROOT / "config/subjects_stage5_g2f600_pilot.yaml"
SCREEN = ROOT / "results/stage5/g2f600/reserved-final-screening/summary.json"
OLDPLAN = ROOT / "results/stage5/g2f600/revised-reserved-final-preparation/experiment-plan.json"
SEVEN = ROOT / "assessments/grammar2fix-expanded-readiness-v3-20261103/previous_seven_preservation_audit.json"
RATES = (0.05, 0.10, 0.20)
SEEDS = tuple(101 * i for i in range(1, 31))


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def canonical_digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def suite_sha(row):
    root = Path(row["original_test_suite_path"])
    if row["benchmark_family"] == "QuixBugs":
        return sha(root)
    if row["benchmark_family"].startswith("IntroClass"):
        ins = [p for p in root.iterdir() if p.is_file() and p.name.endswith("in") and "_" not in p.name]
        pairs = [(p, p.with_name(p.name.replace("in", "out"))) for p in ins]
    else:
        ins = [p for p in root.iterdir() if p.is_file() and "input-" in p.name]
        pairs = [(p, p.with_name(p.name.replace("input", "output"))) for p in ins]
    h = hashlib.sha256()
    for p, q in sorted(pairs):
        for file in (p, q):
            h.update(str(file).encode())
            h.update(b"\0")
            h.update(bytes.fromhex(sha(file)) if file.is_file() else b"MISSING")
    return h.hexdigest() if pairs else None


def key(row):
    fam = row["benchmark_family"]
    prefix = "codeflaws" if fam == "Codeflaws" else "quixbugs" if fam == "QuixBugs" else "introclass"
    return prefix + ":" + row["subject_identifier"]


def write_csv(name, rows):
    fields = list(rows[0])
    with (OUT / name).open("w", newline="") as f:
        writer = csv.DictWriter(f, fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: json.dumps(v, sort_keys=True) if isinstance(v, (dict, list)) else v for k, v in row.items()})


def write_json(name, value):
    (OUT / name).write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def read_evidence(path):
    folder = Path(path)
    labels = read_labels(folder / "evidence.jsonl")
    raw = json.loads((folder / "context.json").read_text())
    context = Grammar2FixContext.from_input(tuple(raw["f"]), raw["fmin"], raw.get("allowed_characters"))
    protected = trusted_inputs(labels, context)
    mutable = general_inputs(labels, context)
    return labels, context, protected, mutable


def noise_audit(subject, cohort, labels, context, protected, mutable, old_plan):
    digest = evidence_digest(labels)
    data = []
    for rate in RATES:
        requested = max(1, round(rate * len(mutable)))
        assignments = []
        passes = []
        fails = []
        invalid = []
        plan_disagreements = []
        for index, base_seed in enumerate(SEEDS, 1):
            seed = derive_seed(base_seed, "noise", digest, rate)
            manifest = plan_noise(labels, context, subject=subject, run_id="assessment-only", rate=rate, seed=seed)
            chosen = tuple(canonical_id(c.input) for c in manifest.selected)
            p_count = sum(c.old.value == "Pass" for c in manifest.selected)
            f_count = sum(c.old.value == "Fail" for c in manifest.selected)
            reason = None
            try:
                apply_manifest(labels, context, manifest)
            except Exception as exc:
                reason = str(exc)
            if cohort == "original_44":
                frozen = old_plan[(subject, rate, base_seed)]
                if (frozen["noise_seed"] != seed or frozen["actual_flips"] != (requested if reason is None else 0)
                        or (reason is None and set(frozen["selected_input_ids"]) != set(chosen))
                        or frozen["execution_eligible"] != (reason is None)):
                    plan_disagreements.append(index)
            assignments.append({"repetition": index, "base_seed": base_seed, "noise_seed": seed,
                                "selected_input_ids_sha256": canonical_digest(sorted(chosen)),
                                "selected_input_ids": sorted(chosen), "pass_to_fail": p_count,
                                "fail_to_pass": f_count, "applicable": reason is None,
                                "applied_flips": requested if reason is None else None,
                                "failure_reason": reason})
            passes.append(p_count)
            fails.append(f_count)
            if reason:
                invalid.append(index)
        data.append({"requested_rate": rate, "mutable_clean_labels": len(mutable),
                     "protected_trusted_inputs": len(protected), "requested_flips": requested,
                     "actual_flips_if_applicable": requested, "realized_mutable_rate": requested / len(mutable),
                     "realized_all_training_rate": requested / len(labels),
                     "valid_manifest_count_30": 30 - len(invalid), "invalid_repetitions": invalid,
                     "derived_noise_seeds_unique_30": len({a["noise_seed"] for a in assignments}) == 30,
                     "distinct_corruption_identities_30": len({tuple(a["selected_input_ids"]) for a in assignments}),
                     "seeds_with_pass_to_fail": sum(v > 0 for v in passes),
                     "seeds_with_fail_to_pass": sum(v > 0 for v in fails),
                     "seeds_with_both_directions": sum(p > 0 and f > 0 for p, f in zip(passes, fails)),
                     "max_feasible_pass_to_fail": min(requested, sum(labels[x].value == "Pass" for x in mutable)),
                     "max_feasible_fail_to_pass": min(requested, sum(labels[x].value == "Fail" for x in mutable)),
                     "frozen_plan_disagreements": plan_disagreements,
                     "assignment_ledger_sha256": canonical_digest(assignments), "assignments": assignments})
    return data


def main():
    config = yaml.safe_load(OLD.read_text())
    old_ids = set(config["final_subjects"])
    v5_doc = json.loads((V5 / "exact_proposed_cohort_manifest_200.json").read_text())
    v5_rows = {key(r): r for r in v5_doc["subjects"]}
    proposed_ids = set(v5_rows)
    union_ids = old_ids | proposed_ids
    assert len(old_ids) == 44 and len(proposed_ids) == 200 and len(union_ids) == 202
    v4_file = V4 / "proposed_expanded_cohort_manifest_200.json"
    assert v5_doc["basis_v4_manifest_sha256"] == sha(v4_file)
    assert v5_doc["subjects"] == json.loads(v4_file.read_text())["subjects"]
    v1 = {key(r): r for r in json.loads(V1.read_text())}
    v2 = {key(r): r for r in json.loads(V2.read_text())}
    split = {key(r): r for r in json.loads((V4 / "validated_training_heldout_split_plan_200.json").read_text())["subjects"]}
    rechecks = {}
    for name in ("validation_label_and_provenance_rechecks.json",
                 "validation_label_and_provenance_rechecks_aliases.json",
                 "validation_label_and_provenance_rechecks_quix_amended.json"):
        for item in json.loads((V4 / name).read_text()):
            rechecks[key(item)] = item
    assert set(rechecks) == proposed_ids
    screen = {r["subject_key"]: r for r in json.loads(SCREEN.read_text())["subjects"] if r["subject_key"] in old_ids}
    frozen_units = json.loads(OLDPLAN.read_text())["units"]
    old_plan = {(r["subject_key"], r["requested_rate"], r["base_seed"]): r for r in frozen_units}
    assert len(old_plan) == 3960 and len(screen) == 44
    assert all(r["accepted"] and r["acceptance_policy"] == {"min_f1": {"Fail": 0.5, "Pass": 0.5}, "policy": "per_class_min_f1"} for r in screen.values())
    assert set(old_plan) == {(sid, rate, seed) for sid in old_ids for rate in RATES for seed in SEEDS}
    assert all(r["N"] == 30 and r["D"] == 22 and r["whole_unit_timeout_seconds"] == 900
               and r["oracle_execution_timeout_seconds"] == 2 and r["conditions"] == ["NC", "RND", "SISON", "FULL"]
               for r in frozen_units)
    hashes = {}
    hash_errors = []
    for sid in sorted(union_ids):
        src = v1[sid]
        observed = (sha(src["buggy_program_path"]), sha(src["golden_program_path"]), suite_sha(src))
        expected = (src["buggy_sha256"], src["golden_sha256"], src["original_test_suite_sha256"])
        hashes[sid] = observed
        if observed != expected:
            hash_errors.append({"subject_key": sid, "observed": observed, "expected": expected})
        if sid in proposed_ids and observed != (v5_rows[sid]["buggy_sha256"], v5_rows[sid]["golden_sha256"], v5_rows[sid]["original_suite_sha256"]):
            hash_errors.append({"subject_key": sid, "error": "v5 manifest fingerprint differs"})
    assert not hash_errors, hash_errors[:3]

    groups = defaultdict(list)
    for sid, triple in hashes.items():
        groups[triple].append(sid)
    group_id = {sid: canonical_digest(triple) for triple, ids in groups.items() for sid in ids}
    crosswalk = []
    rows = []
    noise_csv = []
    direction_csv = []
    oracle_csv = []
    errors = []
    for sid in sorted(union_ids):
        src = v1[sid]
        triple = hashes[sid]
        shared = sid in old_ids and sid in proposed_ids
        crosswalk.append({"subject_key": sid, "benchmark_family": src["benchmark_family"],
                          "in_original_44": sid in old_ids, "in_proposed_200": sid in proposed_ids,
                          "buggy_sha256": triple[0], "golden_sha256": triple[1],
                          "original_suite_sha256": triple[2], "shared_hashes_identical": shared,
                          "content_configuration_sha256": group_id[sid],
                          "same_configuration_ids_in_union": sorted(groups[triple]),
                          "old_evidence_path": config["subject_bindings"][sid]["evidence"] if sid in old_ids else "",
                          "v4_disposable_evidence_path": v5_rows[sid]["clean_evidence_path"] if sid in proposed_ids else ""})
        for cohort in ("original_44", "proposed_200"):
            if cohort == "original_44" and sid not in old_ids:
                continue
            if cohort == "proposed_200" and sid not in proposed_ids:
                continue
            is_old = cohort == "original_44"
            meta = None if is_old else v5_rows[sid]
            folder = config["subject_bindings"][sid]["evidence"] if is_old else meta["clean_evidence_path"]
            labels, context, protected, mutable = read_evidence(folder)
            if not mutable or context.f not in protected or labels[context.f].value != "Fail":
                errors.append({"subject_key": sid, "cohort": cohort, "error": "invalid protected seed or mutable set"})
            if not is_old:
                if sha(Path(folder) / "evidence.jsonl") != meta["clean_evidence_sha256"] or len(labels) != meta["clean_training_count"] or len(mutable) != meta["mutable_training_count"]:
                    errors.append({"subject_key": sid, "error": "v4 evidence mismatch"})
                if meta["protected_failing_input"].get("label") != "FAIL" or not meta["protected_failing_input"].get("golden_matches_original_expected"):
                    errors.append({"subject_key": sid, "error": "protected semantic failure not verified"})
                sp = split[sid]
                train_ids = [r["canonical_input_sha256"] for r in sp["training"]]
                val_ids = [r.get("canonical_input_sha256") or canonical_id(tuple(r["input_components"])) for r in sp["validation"]]
                support = Counter(r["label"].title() for r in sp["validation"])
                disjoint = not set(train_ids) & set(val_ids)
                unique_val = len(set(val_ids)) == len(val_ids)
                valid_labels = support == Counter({k.title(): v for k, v in meta["validation_labels"].items()})
                stable = sp["full_validation_suite_provenance_verified"] and sp["representative_pass_fail_rechecks_stable"]
                check = rechecks[sid]
                stable = stable and check["train_validation_identity_disjoint"] and check["all_original_validation_records_verified"] and not check["original_record_failures"] and check["copied_source_and_training_hashes_match"] and check["clean_probe_outcome"] == "EVIDENCE_LOADED" and check["clean_probe_validation_overlap_count"] == 0
                stable = stable and check["prospective_validation_distinct_count"] == len(val_ids) and check["validation_labels"] == dict(meta["validation_labels"])
                for representative in check["representative_rechecks"]:
                    stable = stable and representative["stable_and_matches_expected"] and len(representative["repeats"]) == 2
                    stable = stable and all(rep["outcome"] == "LABELLED" and rep["label"] == representative["expected_label"] for rep in representative["repeats"])
                policy_reasons = list(meta["conditional_reasons"])
            else:
                sr = screen[sid]
                held = [json.loads(line) for line in (Path(sr["attempt"]) / "held-out.jsonl").read_text().splitlines() if line]
                train_ids = [canonical_id(x) for x in labels]
                val_ids = [r["id"] for r in held]
                support = Counter(r["label"] for r in held)
                disjoint = not set(train_ids) & set(val_ids)
                unique_val = len(set(val_ids)) == len(val_ids)
                valid_labels = support == Counter(sr["validation_support"])
                stable = sr["trusted_validation"]["raw_repeats"] == 2 and sr["trusted_validation"]["held_out_labels_checked"] == len(held)
                policy_reasons = ["D7 mixed-input interpretation unresolved"] if sid == "codeflaws:118-A-bug-18103516-18103560" else []
            if not (disjoint and unique_val and valid_labels and stable and support["Pass"] and support["Fail"]):
                errors.append({"subject_key": sid, "cohort": cohort, "error": "validation verification failed"})
            noise = noise_audit(sid, cohort, labels, context, protected, mutable, old_plan)
            if any(n["frozen_plan_disagreements"] for n in noise):
                errors.append({"subject_key": sid, "cohort": cohort, "error": "old noise plan mismatch"})
            k_list = [n["requested_flips"] for n in noise]
            p_mut = sum(labels[x].value == "Pass" for x in mutable)
            f_mut = sum(labels[x].value == "Fail" for x in mutable)
            full_noise = all(n["valid_manifest_count_30"] == 30 for n in noise)
            bidirectional_possible = p_mut > 0 and f_mut > 0 and max(k_list) >= 2
            bidirectional_observed = any(n["seeds_with_both_directions"] > 0 for n in noise)
            alias = len(set(k_list)) < 3
            reasons = []
            if not is_old:
                reasons.append("final production clean evidence and new protocol not frozen")
            if alias:
                reasons.append("requested rates alias in realized flip count")
            if len(val_ids) <= 4:
                reasons.append("only 3-4 distinct held-out inputs")
            if not full_noise:
                reasons.append("one or more deterministic noise assignments infeasible")
            reasons.extend(policy_reasons)
            quix_exception = src["benchmark_family"] == "QuixBugs" and sid.endswith(("is_valid_parenthesization", "levenshtein"))
            if quix_exception:
                reasons.append("subject-specific QuixBugs validation or timeout policy pending")
            # A failed fixed-seed assignment is an essential protocol failure for that evidence version.
            category = ("UNSUITABLE" if not full_noise else
                        "FULLY_SUITABLE" if is_old and not alias and not policy_reasons else
                        "CONDITIONALLY_SUITABLE")
            dimension = {"source": "PASS", "string_input": "CONDITIONAL_MIXED_SOURCE" if "mixed-input" in " ".join(policy_reasons) else "PASS_STRING_ONLY_OBSERVED" if v2[sid]["input_type_assessment"] == "STRING_ONLY_OBSERVED" else "PASS",
                         "clean_evidence": "PASS_HISTORICAL" if is_old else "PASS_DISPOSABLE_PREFLIGHT_FINAL_PENDING",
                         "noise_assignment": "PASS" if full_noise else "FAIL",
                         "three_distinct_doses": "PASS" if not alias else "CONDITIONAL",
                         "noise_direction": "PASS_BIDIRECTIONAL_POSSIBLE" if bidirectional_possible else "CONDITIONAL_ONE_DIRECTION_PER_UNIT",
                         "validation": "CONDITIONAL_SMALL_FIXED_SET" if len(val_ids) <= 4 else "CONDITIONAL_SPLIT_APPROVAL" if (not is_old and policy_reasons) else "PASS",
                         "trusted_oracle": "CONDITIONAL_POLICY" if quix_exception or (is_old and policy_reasons) else "PASS_RECORDED_RECHECKS",
                         "equal_query_budget": "PASS_IMPLEMENTATION_FINAL_UNTESTED",
                         "metric_reporting": "CONDITIONAL_NA_ADAPTER_REQUIRED",
                         "final_protocol": "BLOCKED_HISTORICAL" if is_old else "DRAFT_NEW_APPROVAL_REQUIRED"}
            row = {"cohort": cohort, "subject_key": sid, "benchmark_family": src["benchmark_family"],
                   "language": src["language"], "content_configuration_sha256": group_id[sid],
                   "overall_category": category, "dimension_statuses": dimension, "conditional_reasons": reasons,
                   "subject_specific_policy_reasons": policy_reasons + (["QuixBugs data/timeout exception"] if quix_exception else []),
                   "buggy_sha256": triple[0], "golden_sha256": triple[1], "original_suite_sha256": triple[2],
                   "clean_evidence_path": folder, "clean_evidence_file_sha256": sha(Path(folder) / "evidence.jsonl"),
                   "clean_evidence_digest": evidence_digest(labels), "clean_training_count": len(labels),
                   "protected_trusted_count": len(protected), "mutable_training_count": len(mutable),
                   "mutable_pass": p_mut, "mutable_fail": f_mut, "noise_flips_5_10_20": k_list,
                   "three_distinct_realized_doses": not alias, "all_90_assignments_applicable": full_noise,
                   "bidirectional_possible_at_any_rate": bidirectional_possible,
                   "bidirectional_observed_in_30_seed_projection": bidirectional_observed,
                   "validation_distinct_count": len(val_ids), "validation_pass": support["Pass"],
                   "validation_fail": support["Fail"], "validation_disjoint": disjoint,
                   "validation_unique_within_subject": unique_val, "validation_labels_verified": valid_labels and stable,
                   "validation_strength_descriptive_10_and_2_each": len(val_ids) >= 10 and support["Pass"] >= 2 and support["Fail"] >= 2,
                   "noise": noise}
            rows.append(row)
            direction_csv.append({k: row[k] for k in ("cohort", "subject_key", "mutable_training_count", "protected_trusted_count", "mutable_pass", "mutable_fail", "noise_flips_5_10_20", "bidirectional_possible_at_any_rate", "bidirectional_observed_in_30_seed_projection")}
                                 | {"max_pass_to_fail_flips_5_10_20": [n["max_feasible_pass_to_fail"] for n in noise],
                                    "max_fail_to_pass_flips_5_10_20": [n["max_feasible_fail_to_pass"] for n in noise],
                                    "observed_pass_to_fail_seeds_5_10_20": [n["seeds_with_pass_to_fail"] for n in noise],
                                    "observed_fail_to_pass_seeds_5_10_20": [n["seeds_with_fail_to_pass"] for n in noise],
                                    "observed_bidirectional_seeds_5_10_20": [n["seeds_with_both_directions"] for n in noise]})
            oracle_csv.append({k: row[k] for k in ("cohort", "subject_key", "benchmark_family", "language", "validation_distinct_count", "validation_pass", "validation_fail", "validation_disjoint", "validation_unique_within_subject", "validation_labels_verified", "validation_strength_descriptive_10_and_2_each")}
                              | {"buggy_program_path": src["buggy_program_path"], "golden_program_path": src["golden_program_path"],
                                 "original_test_suite_path": src["original_test_suite_path"], "input_representation": src["input_representation"],
                                 "v1_string_input_assessment": src["string_input"], "v2_input_type_assessment": v2[sid]["input_type_assessment"],
                                 "v2_technical_feasibility": v2[sid]["technical_feasibility"],
                                 "protected_failing_input_verified": labels[context.f].value == "Fail",
                                 "oracle_status": dimension["trusted_oracle"], "execution_status": dimension["clean_evidence"], "policy_reasons": policy_reasons})
            for n in noise:
                noise_csv.append({"cohort": cohort, "subject_key": sid, "requested_rate": n["requested_rate"],
                                  "mutable_clean_labels": len(mutable), "protected_trusted_inputs": len(protected),
                                  "requested_flips": n["requested_flips"], "actual_flips_if_applicable": n["actual_flips_if_applicable"],
                                  "realized_mutable_rate": n["realized_mutable_rate"], "realized_all_training_rate": n["realized_all_training_rate"],
                                  "valid_manifest_count_30": n["valid_manifest_count_30"], "invalid_repetitions": n["invalid_repetitions"],
                                  "actual_flips_by_seed": [a["applied_flips"] for a in n["assignments"]],
                                  "derived_noise_seeds_unique_30": n["derived_noise_seeds_unique_30"],
                                  "distinct_corruption_identities_30": n["distinct_corruption_identities_30"],
                                  "seeds_with_pass_to_fail": n["seeds_with_pass_to_fail"], "seeds_with_fail_to_pass": n["seeds_with_fail_to_pass"],
                                  "seeds_with_both_directions": n["seeds_with_both_directions"],
                                  "assignment_ledger_sha256": n["assignment_ledger_sha256"]})
    assert not errors, errors[:5]
    seven = json.loads(SEVEN.read_text())
    seven_errors = []
    for unit in seven["units"]:
        for file in unit["files"]:
            p = Path(unit["canonical_path"]) / file["relative_path"]
            if sha(p) != file["expected_sha256"]:
                seven_errors.append(str(p))
    assert not seven_errors
    public = [{k: v for k, v in row.items() if k != "noise"} for row in rows]
    write_csv("cohort_identity_crosswalk.csv", crosswalk)
    write_csv("subject_by_subject_suitability.csv", public)
    write_json("subject_by_subject_suitability.json", rows)
    write_csv("noise_rate_feasibility_comparison.csv", noise_csv)
    write_csv("noise_direction_feasibility.csv", direction_csv)
    write_csv("oracle_and_validation_comparison.csv", oracle_csv)
    summary = {}
    for cohort in ("original_44", "proposed_200"):
        subset = [r for r in rows if r["cohort"] == cohort]
        summary[cohort] = {"identities": len(subset), "distinct_configurations": len({r["content_configuration_sha256"] for r in subset}),
                           "categories": dict(Counter(r["overall_category"] for r in subset)),
                           "distinct_noise_doses": sum(r["three_distinct_realized_doses"] for r in subset),
                           "bidirectional_possible": sum(r["bidirectional_possible_at_any_rate"] for r in subset),
                           "bidirectional_observed": sum(r["bidirectional_observed_in_30_seed_projection"] for r in subset),
                           "validation_ready": sum(r["validation_disjoint"] and r["validation_labels_verified"] and r["validation_pass"] > 0 and r["validation_fail"] > 0 for r in subset),
                           "validation_10_and_2_each": sum(r["validation_strength_descriptive_10_and_2_each"] for r in subset),
                           "all_90_noise_assignments_applicable": sum(r["all_90_assignments_applicable"] for r in subset),
                           "source_hashes_verified": len(subset),
                           "mutable_pass_supported": sum(r["mutable_pass"] > 0 for r in subset),
                           "mutable_fail_supported": sum(r["mutable_fail"] > 0 for r in subset),
                           "policy_decision_subjects": sum(bool(r["subject_specific_policy_reasons"]) for r in subset)}
    dev_used = set(config["pilot_subjects"]) | {"quixbugs:is_valid_parenthesization"}
    recommended_ids = sorted(proposed_ids - dev_used)
    dev_pairs = {(v1[s]["buggy_sha256"], v1[s]["golden_sha256"]) for s in dev_used}
    extra_source_equivalents = sorted(s for s in recommended_ids if (v5_rows[s]["buggy_sha256"], v5_rows[s]["golden_sha256"]) in dev_pairs)
    assert len(recommended_ids) == 188 and not extra_source_equivalents
    by_cohort = {(r["cohort"], r["subject_key"]): r for r in rows}
    consistency = {"status": "PASS_WITH_DOCUMENTED_PROTOCOL_LIMITATIONS", "source_inputs_sha256": {str(p.relative_to(ROOT)): sha(p) for p in (V1, V2, V4 / "proposed_expanded_cohort_manifest_200.json", V5 / "exact_proposed_cohort_manifest_200.json", OLD, SCREEN, OLDPLAN, SEVEN)},
                   "cohort_intersection": len(old_ids & proposed_ids), "original_only": sorted(old_ids - proposed_ids),
                   "proposed_only_count": len(proposed_ids - old_ids), "union_identities": len(union_ids),
                   "shared_identity_source_reference_suite_hash_differences": 0,
                   "shared_identity_clean_evidence_file_hash_differences": sum(by_cohort[("original_44", s)]["clean_evidence_file_sha256"] != by_cohort[("proposed_200", s)]["clean_evidence_file_sha256"] for s in old_ids & proposed_ids),
                   "development_used_ids_in_proposed": sorted(dev_used & proposed_ids),
                   "additional_source_equivalent_development_ids": extra_source_equivalents,
                   "conditional_recommended_final_identity_count": len(recommended_ids),
                   "conditional_recommended_distinct_configurations": len({group_id[s] for s in recommended_ids}),
                   "source_or_suite_hash_errors": hash_errors, "assessment_errors": errors,
                   "frozen_plan_units_checked": len(old_plan), "noise_seed_vector": SEEDS,
                   "frozen_plan_N": 30, "frozen_plan_D": 22, "frozen_plan_whole_unit_timeout_seconds": 900,
                   "frozen_plan_direct_C_oracle_timeout_seconds": 2,
                   "frozen_plan_conditions": ["NC", "RND", "SISON", "FULL"],
                   "frozen_plan_infeasible_units": sum(not r["execution_eligible"] for r in frozen_units),
                   "derived_seed_collision_subject_rates": [{"cohort": r["cohort"], "subject_key": r["subject_key"], "rate": n["requested_rate"]} for r in rows for n in r["noise"] if not n["derived_noise_seeds_unique_30"]],
                   "seven_previous_units_rehashed": len(seven["units"]),
                   "seven_previous_files_rehashed": sum(len(u["files"]) for u in seven["units"]),
                   "seven_previous_hash_errors": seven_errors, "summary": summary,
                   "scientific_source_modified": False, "new_final_experiments_executed": 0}
    write_json("independent_consistency_verification.json", consistency)
    print(json.dumps(summary, indent=2))
    print("intersection", len(old_ids & proposed_ids), "union", len(union_ids), "seven files", consistency["seven_previous_files_rehashed"])


if __name__ == "__main__":
    main()

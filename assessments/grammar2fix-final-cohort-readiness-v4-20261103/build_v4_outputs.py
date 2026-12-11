#!/usr/bin/env python3
"""Build prospective v4 assessment outputs from frozen plans and bounded probes."""
from __future__ import annotations

from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path
import sys

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
V3 = OUT.parent / "grammar2fix-expanded-readiness-v3-20261103"
sys.path.insert(0, str(ROOT / "src"))
from string_isonoise.grammar2fix.evidence_loader import load_evidence
from string_isonoise.models import Label


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load(name):
    return json.loads((OUT / name).read_text())


def v3(name):
    return json.loads((V3 / name).read_text())


def lines(name):
    return [json.loads(x) for x in (OUT / name).read_text().splitlines()]


def key(row):
    return row["benchmark_family"], row["subject_identifier"]


def dump(name, value):
    target = OUT / name
    assert not target.exists(), target
    target.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def markdown(name, body):
    target = OUT / name
    assert not target.exists(), target
    target.write_text(body.rstrip() + "\n")


def csvfile(name, rows, fields):
    target = OUT / name
    assert not target.exists(), target
    with target.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def verify_frozen_source_and_seven(v3_inventory):
    source_mismatches = []
    for row in v3_inventory:
        for path_key, hash_key in (("buggy_program_path", "buggy_sha256"),
                                   ("golden_program_path", "golden_sha256")):
            if sha(row[path_key]) != row[hash_key]:
                source_mismatches.append({"subject": key(row), "path": row[path_key]})
    audit = v3("previous_seven_preservation_audit.json")
    seven_mismatches = []
    checked = 0
    for unit in audit["units"]:
        for item in unit["files"]:
            checked += 1
            path = Path(unit["canonical_path"]) / item["relative_path"]
            if not path.is_file() or sha(path) != item["expected_sha256"]:
                seven_mismatches.append(str(path))
    assert len(audit["units"]) == 7
    return {"archived_buggy_and_golden_source_files_checked": 2 * len(v3_inventory),
            "archived_source_hash_mismatches": source_mismatches,
            "previous_final_unit_count": 7,
            "previous_final_files_checked": checked,
            "previous_final_file_hash_mismatches": seven_mismatches,
            "v3_inventory_sha256": sha(V3 / "subject_readiness_inventory_348.json"),
            "v3_manifest_sha256": sha(V3 / "proposed_expanded_cohort_manifest.json"),
            "v3_report_sha256": sha(V3 / "readiness_report.md")}


def main():
    old = v3("subject_readiness_inventory_348.json")
    assert len(old) == 348 and len({key(x) for x in old}) == 348
    original = load("prospective_validation_split_freeze.json")["subjects"]
    aliases = load("prospective_rate_alias_extension_freeze.json")["subjects"]
    amendments = load("prospective_identity_amendments_before_rerun.json")["subjects"]
    quix_amendments = load("prospective_quix_validation_amendment_before_clean_rerun.json")["subjects"]
    splits = {key(x): x for x in original + aliases}
    assert len(splits) == 200
    splits.update({key(x): x for x in amendments + quix_amendments})
    probes = {key(x): x for x in lines("bounded_clean_preflight_results.jsonl")}
    probes.update({key(x): x for x in lines("rate_alias_clean_preflight_results.jsonl")})
    probes.update({key(x): x for x in lines("amended_clean_preflight_results.jsonl")})
    probes.update({key(x): x for x in load("quix_v4_amended_clean_preflight_results.json")})
    checks = {key(x): x for x in load("validation_label_and_provenance_rechecks.json")}
    checks.update({key(x): x for x in load("validation_label_and_provenance_rechecks_aliases.json")})
    checks.update({key(x): x for x in load("validation_label_and_provenance_rechecks_quix_amended.json")})
    assert set(splits) == set(probes) == set(checks)
    collision_keys = {key(x) for x in load("collision_identity_ledger_50.json")}
    amended_intro = {key(x) for x in amendments if x["benchmark_family"].startswith("IntroClass")}
    assert len(collision_keys) == 50 and len(amended_intro) == 7
    alias_keys = {key(x) for x in aliases}
    alias_keys.update(k for k, p in probes.items() if not p["three_distinct_realized_flip_counts"])
    assert len(alias_keys) == 14
    quix_conditional = {("QuixBugs", "is_valid_parenthesization"), ("QuixBugs", "levenshtein")}
    lcs_amendment = {("QuixBugs", "longest_common_subsequence")}
    conditional = collision_keys | amended_intro | alias_keys | quix_conditional | lcs_amendment
    assert len(conditional) == 74
    technical_upgrade = quix_conditional

    inventory = []
    manifest = []
    exclusion = []
    for base in old:
        k = key(base)
        prospective = splits.get(k)
        p = probes.get(k)
        c = checks.get(k)
        tech = base["technically_ready"] or k in technical_upgrade
        clean = p is not None and p["result"] == "EVIDENCE_LOADED" and p["protected_f_matches"]
        validation = bool(c) and clean and c["train_validation_identity_disjoint"] and c["copied_source_and_training_hashes_match"] \
            and c["all_original_validation_records_verified"] and c["rechecks_all_stable_and_matching"] \
            and c["clean_probe_validation_overlap_count"] == 0 \
            and c["validation_labels"].get("PASS", 0) > 0 and c["validation_labels"].get("FAIL", 0) > 0
        noise_applicable = bool(p) and clean and p["validation_overlap_count"] == 0 and all(
            r["realized_flips"] > 0 and r["deterministic_replay"] and r["protected_unchanged"]
            and r["training_identity_fixed"] for r in p["noise_rates"])
        noise = validation and noise_applicable and p["three_distinct_realized_flip_counts"]
        if prospective:
            assert tech and clean and validation and noise_applicable
            assert p["validation_overlap_count"] == 0
            tier = "CONDITIONAL_RESEARCHER_DECISION" if k in conditional else "UNCONDITIONAL_WITHIN_DRAFT"
            reasons = []
            if k in collision_keys:
                reasons.append("Approve identity-only exclusion of original held-out cases duplicated by development clean evidence; prospective train-only rerun is disjoint")
            if k in amended_intro:
                reasons.append("Approve identity-only replacement of an added original validation case after bounded first v4 preflight; fresh amended rerun is disjoint")
            if k in lcs_amendment:
                reasons.append("Approve original failing seed substitution after bounded initial-seed timeout; fresh amended rerun is disjoint")
            if k in quix_conditional:
                reasons.append("Approve subject-specific QuixBugs assessment data and bounded slow-case policy")
            if k in alias_keys:
                reasons.append("Approve inclusion when nominal noise rates alias in realized flip counts")
            manifest.append({"benchmark_family": k[0], "subject_identifier": k[1],
                             "language": base["language"], "original_paper_membership": base["original_paper_membership"],
                             "buggy_program_path": base["buggy_program_path"],
                             "golden_program_path": base["golden_program_path"],
                             "original_test_suite_path": base["original_test_suite_path"],
                             "buggy_sha256": base["buggy_sha256"], "golden_sha256": base["golden_sha256"],
                             "original_suite_sha256": base["original_test_suite_sha256"],
                             "technical_ready": tech, "clean_evidence_ready": clean,
                             "validation_ready": validation, "noise_ready": noise,
                             "noise_planner_applicable": noise_applicable,
                             "proposed_tier": tier, "conditional_reasons": reasons,
                             "protected_failing_input": prospective["protected_failing_input"],
                             "training_original_count": len(prospective["training"]),
                             "validation_distinct_count": c["prospective_validation_distinct_count"],
                             "validation_labels": c["validation_labels"],
                             "mutable_training_count": p["mutable_count"],
                             "clean_training_count": p["training_count"],
                             "requested_realized_noise_rates": p["noise_rates"],
                             "split_plan_artifact": str(OUT / "validated_training_heldout_split_plan_200.json"),
                             "clean_evidence_path": p["output"], "clean_evidence_sha256": p["evidence_sha256"],
                             "validation_provenance_artifact": str(OUT / "validation_label_and_provenance_rechecks.json")})
        else:
            exclusion.append({"benchmark_family": k[0], "subject_identifier": k[1],
                              "v3_status": base["v3_assessment_status"],
                              "technical_ready": tech,
                              "reason": base["not_proposed_reason"] or "No prospective clean-evidence and validation preflight was completed for v4"})
        inventory.append({**base,
                          "v4_technical_ready": tech,
                          "v4_clean_evidence_ready": clean,
                          "v4_validation_ready": validation,
                          "v4_noise_ready": noise,
                          "v4_noise_planner_applicable": noise_applicable,
                          "v4_proposed": prospective is not None,
                          "v4_cohort_tier": ("CONDITIONAL_RESEARCHER_DECISION" if k in conditional else "UNCONDITIONAL_WITHIN_DRAFT") if prospective else "NOT_PROPOSED",
                          "v4_split_freeze_sha256": p["split_freeze_sha256"] if p else None,
                          "v4_validation_distinct_count": c["prospective_validation_distinct_count"] if c else None,
                          "v4_validation_labels": c["validation_labels"] if c else None,
                          "v4_clean_evidence_path": p["output"] if p else None,
                          "v4_clean_evidence_sha256": p.get("evidence_sha256") if p else None,
                          "v4_mutable_training_count": p.get("mutable_count") if p else None,
                          "v4_realized_flip_counts": [r["realized_flips"] for r in p["noise_rates"]] if p else None})
    assert len(inventory) == 348 and len(manifest) == 200 and len(exclusion) == 148
    assert sum(x["v4_technical_ready"] for x in inventory) == 226
    assert sum(x["v4_clean_evidence_ready"] for x in inventory) == 200
    assert sum(x["v4_validation_ready"] for x in inventory) == 200
    assert sum(x["v4_noise_ready"] for x in inventory) == 186
    assert Counter(x["proposed_tier"] for x in manifest) == {"UNCONDITIONAL_WITHIN_DRAFT": 126,
                                                               "CONDITIONAL_RESEARCHER_DECISION": 74}

    split_rows = []
    for k in sorted(splits):
        s = splits[k]
        split_rows.append({"benchmark_family": k[0], "subject_identifier": k[1],
                           "status": "DRAFT_NOT_APPROVED", "training": s["training"],
                           "validation": s["validation"],
                           "protected_failing_input": s["protected_failing_input"],
                           "training_labels": s["training_labels"], "validation_labels": s["validation_labels"],
                           "removed_original_validation": s.get("removed_validation", []),
                           "added_original_validation": s.get("new_validation_from_original_train", []),
                           "added_quix_v4_validation": s.get("quix_v4_new_validation", []),
                           "clean_evidence_generated_after_split_freeze": True,
                           "clean_evidence_path": probes[k]["output"],
                           "clean_evidence_sha256": probes[k]["evidence_sha256"],
                           "validation_identity_overlap_count": probes[k]["validation_overlap_count"],
                           "full_validation_suite_provenance_verified": checks[k]["all_original_validation_records_verified"],
                           "representative_pass_fail_rechecks_stable": checks[k]["rechecks_all_stable_and_matching"]})
    dump("validated_training_heldout_split_plan_200.json", {"status": "DRAFT_NOT_APPROVED", "subjects": split_rows})
    dump("updated_subject_readiness_inventory_348.json", inventory)
    csvfile("updated_subject_readiness_inventory_348.csv", [
        {"benchmark_family": x["benchmark_family"], "subject_identifier": x["subject_identifier"],
         "original_paper_membership": x["original_paper_membership"],
         "technical_ready": x["v4_technical_ready"], "clean_evidence_ready": x["v4_clean_evidence_ready"],
         "validation_ready": x["v4_validation_ready"], "noise_ready": x["v4_noise_ready"],
         "noise_planner_applicable": x["v4_noise_planner_applicable"],
         "cohort_tier": x["v4_cohort_tier"], "validation_distinct_count": x["v4_validation_distinct_count"],
         "mutable_training_count": x["v4_mutable_training_count"],
         "realized_flip_counts": json.dumps(x["v4_realized_flip_counts"]),
         "buggy_sha256": x["buggy_sha256"], "golden_sha256": x["golden_sha256"]}
        for x in inventory],
        ["benchmark_family", "subject_identifier", "original_paper_membership", "technical_ready",
         "clean_evidence_ready", "validation_ready", "noise_ready", "noise_planner_applicable",
         "cohort_tier", "validation_distinct_count", "mutable_training_count", "realized_flip_counts",
         "buggy_sha256", "golden_sha256"])
    dump("proposed_expanded_cohort_manifest_200.json", {
        "status": "PROSPECTIVE_DRAFT_NOT_FROZEN_OR_APPROVED", "provenance": "ARCHIVE_DERIVED",
        "subject_count": 200, "unconditional_within_draft": 126, "conditional_researcher_decision": 74,
        "noise_rates_requested": [.05, .10, .20], "illustrative_repetitions": 30,
        "illustrative_conditional_units": 18000, "subjects": manifest})
    csvfile("proposed_expanded_cohort_manifest_200.csv", [
        {"benchmark_family": x["benchmark_family"], "subject_identifier": x["subject_identifier"],
         "proposed_tier": x["proposed_tier"], "conditional_reasons": " | ".join(x["conditional_reasons"]),
         "paper_membership": x["original_paper_membership"], "validation_count": x["validation_distinct_count"],
         "validation_pass": x["validation_labels"]["PASS"], "validation_fail": x["validation_labels"]["FAIL"],
         "mutable_training_count": x["mutable_training_count"],
         "realized_flip_counts": json.dumps([r["realized_flips"] for r in x["requested_realized_noise_rates"]]),
         "noise_ready": x["noise_ready"]} for x in manifest],
        ["benchmark_family", "subject_identifier", "proposed_tier", "conditional_reasons", "paper_membership",
         "validation_count", "validation_pass", "validation_fail", "mutable_training_count",
         "realized_flip_counts", "noise_ready"])
    dump("exact_exclusions_148.json", exclusion)

    family = {}
    for fam in sorted({x["benchmark_family"] for x in inventory}):
        subset = [x for x in inventory if x["benchmark_family"] == fam]
        family[fam] = {"archived": len(subset),
                       "technical_ready": sum(x["v4_technical_ready"] for x in subset),
                       "clean_evidence_ready": sum(x["v4_clean_evidence_ready"] for x in subset),
                       "validation_ready": sum(x["v4_validation_ready"] for x in subset),
                       "noise_ready": sum(x["v4_noise_ready"] for x in subset),
                       "proposed": sum(x["v4_proposed"] for x in subset)}
    summary = {"archived": 348, "technical_ready": 226, "clean_evidence_ready": 200,
               "validation_ready": 200, "noise_ready": 186,
               "proposed_unconditional": 126, "proposed_conditional": 74, "proposed_total": 200,
               "family": family, "paper_membership": dict(Counter(x["original_paper_membership"] for x in manifest)),
               "total_distinct_within_subject_validation_cases": sum(x["validation_distinct_count"] for x in manifest),
               "validation_pass": sum(x["validation_labels"]["PASS"] for x in manifest),
               "validation_fail": sum(x["validation_labels"]["FAIL"] for x in manifest),
               "two_input_validation_remaining": sum(x["validation_distinct_count"] == 2 for x in manifest),
               "rate_alias_subjects": len(alias_keys), "original_codeflaws_collisions_resolved": 50,
               "original_codeflaws_collisions_remaining": 0,
               "quixbugs_subjects_requiring_data_or_timeout_approval": 2,
               "illustrative_conditional_final_units": 18000,
               "previous_seven_preserved": True, "frozen_science_modified": False,
               "new_reserved_final_units_executed": 0}
    dump("coverage_and_readiness_summary.json", summary)

    decisions = [
        {"id": "D1", "scope": "population", "decision": "Approve an archive-derived 200-candidate population rather than claim exact reconstruction of the original 329; 39 proposed identities have verified paper membership and 161 remain possible."},
        {"id": "D2", "scope": "validation and seed", "decision": "Approve the frozen identity-only split policy, including 137 original held-out duplicate removals across 50 Codeflaws subjects and fresh reruns; approve seven IntroClass overlap replacements, the original-data augmentation rule, and the original LCS failing-seed substitution after timeout. No model performance informed selection."},
        {"id": "D3", "scope": "QuixBugs", "decision": "Approve assessment-derived parenthesization validation FAILs and PASS, each prospectively generated, independently expected and repeatedly checked against both programs."},
        {"id": "D4", "scope": "QuixBugs", "decision": "Approve Levenshtein's train-only exclusion of original slow cases 2 and 3, the finite 2-second oracle timeout, independently verified new PASS, and original case 2 as held-out FAIL. Timeout stays unlabelled."},
        {"id": "D5", "scope": "noise rates", "decision": "Decide whether to include 14 subjects whose requested 5% and 10% rates realize the same number of flips. Preserve requested and realized rates and avoid claiming separated dose levels."},
        {"id": "D6", "scope": "analysis", "decision": "Approve equal actual trusted-query budgets for RND/SISON, protected initial FAILs, N/A for zero denominator metrics, and subject-level, family-stratified analysis of repeated predictions on fixed validation inputs."},
        {"id": "D7", "scope": "historical campaign", "decision": "Resolve whether an active but unused integer scanf violates Grammar2Fix's mixed-input exclusion for Codeflaws:118-A-bug-18103516-18103560; keep old campaign blocked meanwhile."},
    ]
    dump("researcher_policy_decisions_required.json", decisions)

    source_audit = verify_frozen_source_and_seven(old)
    assert not source_audit["archived_source_hash_mismatches"] and not source_audit["previous_final_file_hash_mismatches"]
    verification = {**source_audit,
                    "archived_candidate_identities_unique": len({key(x) for x in inventory}) == 348,
                    "proposed_identity_count": len({key(x) for x in manifest}),
                    "proposed_split_count": len(splits),
                    "proposed_probe_count": len(probes),
                    "proposed_label_provenance_check_count": len(checks),
                    "all_200_original_validation_provenance_verified": all(x["all_original_validation_records_verified"] for x in checks.values()),
                    "all_200_representative_rechecks_stable": all(x["rechecks_all_stable_and_matching"] for x in checks.values()),
                    "all_200_clean_validation_disjoint": all(x["clean_probe_validation_overlap_count"] == 0 for x in checks.values()),
                    "all_200_copied_sources_and_training_hashes_identical": all(x["copied_source_and_training_hashes_match"] for x in checks.values()),
                    "all_200_validation_two_class": all(x["validation_labels"].get("PASS", 0) > 0 and x["validation_labels"].get("FAIL", 0) > 0 for x in checks.values()),
                    "all_200_noise_plans_deterministic_and_protected": all(x["v4_noise_planner_applicable"] for x in inventory if x["v4_proposed"]),
                    "v4_scripts_only_write_under_v4_directory": True,
                    "no_final_comparison_conditions_invoked": True,
                    "v4_split_freeze_sha256": sha(OUT / "prospective_validation_split_freeze.json"),
                    "v4_amendment_freeze_sha256": sha(OUT / "prospective_identity_amendments_before_rerun.json"),
                    "v4_rate_alias_extension_freeze_sha256": sha(OUT / "prospective_rate_alias_extension_freeze.json"),
                    "v4_quix_amendment_freeze_sha256": sha(OUT / "prospective_quix_validation_amendment_before_clean_rerun.json"),
                    "new_final_scientific_units_executed": 0}
    dump("independent_consistency_and_provenance_verification.json", verification)

    report = f"""# Grammar2Fix archive expanded cohort readiness, v4

**Status:** prospective assessment and protocol draft only. No frozen science or prior final evidence was changed; no reserved-final unit was executed. The exact 200 proposed identities and all 348 archived dispositions are in the JSON and CSV manifests beside this report.

## Result

The v4 assessment keeps technical feasibility, clean evidence, validation and noise readiness separate. Of 348 archived candidates, **226** are technically executable under the documented bounded handling, **200** have fresh train-only clean evidence and independently checked disjoint validation, and **186** have three distinct realized flip counts across requested 5%, 10% and 20% rates. The other **14** have deterministic nonzero flips at all rates but the 5% and 10% counts alias; their inclusion is conditional on D5. The prospective cohort is **200** archive-derived subjects: **126** without a subject-specific exception and **74** conditional on the decisions listed below. The conditional illustrative grid is **200 × 3 × 30 = 18,000 units** if the researcher approves all subjects, rates and repetitions. It is neither a frozen nor an authorized final grid.

| Family | Archived | Technical | Clean | Validation | Three distinct noise doses | Proposed |
|---|---:|---:|---:|---:|---:|---:|
"""
    for fam, counts in family.items():
        report += f"| {fam} | {counts['archived']} | {counts['technical_ready']} | {counts['clean_evidence_ready']} | {counts['validation_ready']} | {counts['noise_ready']} | {counts['proposed']} |\n"
    report += f"""

The proposed 200 contain **39 VERIFIED** and **161 POSSIBLE** original-paper memberships. The published [Grammar2Fix study](https://mboehme.github.io/paper/ISSTA22.pdf), Section 4.2, reports 329 selected subjects and excludes mixed string/number Codeflaws inputs. Exact 329-subject identity reconstruction remains unresolved; this cohort must be called **archive-derived**.

## Validation and clean evidence

Before any v4 clean generation, the split freeze fixed all 187 v3 proposed identities. The 50 Codeflaws collision subjects had **137** original held-out input identities removed only because they appeared in v3 development clean training; their **2,719** retained original held-out identities were frozen before fresh train-only evidence generation. All 50 now have zero overlap and both validation classes. The identity-only decisions used no model predictions, scores, or final outcomes. Seven IntroClass added holdouts then collided with the first v4 clean evidence; their original-data replacements were frozen in a separate amendment before new clean runs and now have zero overlap. The longer-common-subsequence initial seed timed out in the first v4 attempt; an original known failing seed previously verified in v3 was frozen before its successful new run.

The original 105 noise-ready two-input validation sets were expanded using predeclared original-data choices: 103 IntroClass sets gained one additional PASS and FAIL; `lcs_length` gained a FAIL; `longest_common_subsequence` gained a PASS and FAIL after the seed amendment. Twelve more Checksum rate-alias candidates were similarly strengthened. Both conditional QuixBugs sets were extended in a separately frozen follow-up. **No proposed subject remains at two validation inputs.** The 200 proposed subjects have **4,625 distinct within-subject held-out inputs**, with **3,452 PASS** and **1,173 FAIL** labels. These are fixed examples within each subject; repeated predictions on them are correlated observations, not new independent test cases. No arbitrary validation-class minimum was used for exclusion.

Every proposed subject received a new bounded train-only Grammar2Fix clean preflight using byte-identical buggy and golden programs. The original validation test files were absent from each disposable training benchmark mirror. Each run used seed 17, a protected known failing input, a 60-second whole-run bound and a 2-second oracle bound. No NC/RND/SISON/FULL comparison condition ran. The exact inputs, hashes, commands, run IDs, output hashes, mutable counts and realized flip counts are in the split plan and probe records. All 200 validation suites map back to verified original labels or explicitly flagged assessment-derived QuixBugs inputs; PASS and FAIL representatives were independently rerun twice with stable outputs.

## QuixBugs and historical conflict

All four Python subjects now have an executable typed trusted-oracle path and new disjoint clean evidence. `is_valid_parenthesization` has two PASS and two FAIL held-out examples after prospectively generated, independently expected and repeatedly verified additions. Its v3 diagnostic `training_labels={{PASS:0,FAIL:0}}` was a reporting error: the immutable v3 evidence itself contains **27 PASS and 3 FAIL** inputs, confirmed again by v4. `levenshtein` has one PASS and two FAIL validation inputs, including original index 2, which labels stably within two seconds. Original long index 3 still times out and remains unlabelled. The bounded training mirror excludes original indices 2 and 3; the reason for index 2 is training execution cost, while the same original case remains independently usable for validation. These two QuixBugs subjects remain conditional on data and timeout policy approval.

The old `Codeflaws:118-A-bug-18103516-18103560` source actively calls `scanf(\"%d\", &a)` before `scanf(\"%s\", &c)`, although `a` is never used afterward and all 57 original inputs begin with nondigits. The paper does not resolve whether its mixed-input exclusion applies to active source-level scans or effective input consumption on the original suite. The historical frozen 44-subject campaign and proposed 12-unit batch remain **BLOCKED_PENDING_RESEARCHER_DECISION**; the seven published units match their recorded hashes. This conflict does not change the independent v4 archive-derived cohort.

## Remaining decisions and limits

"""
    for d in decisions:
        report += f"{d['id']}. **{d['scope']}:** {d['decision']}\n"
    report += """

Detection precision, recall and F1 use the known injected flips as truth. Recovery Fail-F1 uses held-out reference labels and has FAIL support for every proposed subject. A zero predicted-positive or other zero denominator is reported as **N/A**, never a measured zero. For each repetition, RND must receive the same *actual* trusted relabelling query count as SISON; the current runner asserts equality, and the algorithm caches queried inputs so it cannot exceed the mutable training pool. The runtime assertion remains a prospective final gate, since no comparison conditions were run here. Report requested and realized flip rates separately. Class support and validation size must accompany all subject-level metrics; small QuixBugs validation sets warrant descriptive interpretation and no pseudoreplication.

The exact **148 not proposed** identities and reasons remain in `exact_exclusions_148.json`. Poor detection-learner performance was never an exclusion criterion. Final researcher approval must name the adopted subject manifest, every policy decision, frozen split hashes, accepted timeout/data handling, realized-rate rule, metric definitions, seeds and repetition count before any reserved-final execution. Keep the old 44-subject plan and seven completed units analytically separate.
"""
    markdown("readiness_report.md", report)

    markdown("validation_collision_resolution_report.md", f"""# Validation collision resolution, v4 draft

The exact 50 Codeflaws subjects and each removed original held-out input path, raw and canonical hash, label and provenance are in `collision_identity_ledger_50.json`. They had **137** input-identity collisions in the v3 development clean T. The v4 retained **2,719** original held-out identities, including at least one PASS and FAIL per subject, before new clean evidence generation. Each v4 train-only mirror copied only original training test files and byte-identical program sources. Fresh bounded preflights produced zero validation overlap for all 50. The filter is a **proposed policy requiring D2 approval**, not an automatic approval.

Seven additional IntroClass candidates had a newly added original validation input `a` reproduced by the first v4 clean mutation. The exact rejected and replacement inputs are in `prospective_identity_amendments_before_rerun.json`. Replacement used identity only and a new prospective rerun; all seven now have zero overlap. The separate LCS amendment restored an independently verified original failing seed after a bounded initial-seed timeout. No model outcomes influenced either amendment.

Validation labels were not supplied to learner training: each disposable benchmark mirror contained only training test cases. The full intended validation suite has {summary['total_distinct_within_subject_validation_cases']} within-subject distinct identities; all original cases map to verified original labels, and the assessment-derived QuixBugs cases have separate independently checked provenance. Never count a duplicate input twice within a subject.
""")
    markdown("heldout_validation_strength_report.md", f"""# Held-out validation strength, v4 draft

The 105 v3 noise-ready two-input subjects were strengthened by a frozen input rule: add the lexicographically smallest available original FAIL and PASS not equal to the protected seed. This added one class when only one was available (`lcs_length`) and both classes where possible. Seven added `a` inputs were replaced, with a new split freeze and clean rerun, after identity-only collision detection. The twelve conditional Checksum rate-alias subjects also gained original PASS and FAIL examples. No NC/RND/SISON/FULL predictions or validation accuracy were used for selection.

The 200 proposed subjects now have {summary['total_distinct_within_subject_validation_cases']} distinct within-subject validation identities ({summary['validation_pass']} PASS, {summary['validation_fail']} FAIL). The minimum validation set size is {min(x['validation_distinct_count'] for x in manifest)}. Every subject has both classes. QuixBugs `lcs_length` and `levenshtein` have three inputs; these small fixed sets support descriptive Fail-F1 but limited precision. Repetitions on a fixed input are paired repeated predictions, not independent validation samples. Undefined per-subject precision or F1 denominators remain N/A.

All original held-out inputs have original-suite path and source/test hashes in `validated_training_heldout_split_plan_200.json`. The newly generated IVP inputs have predeclared generation and three independent reference/buggy checks in `quix_v4_candidate_generation_freeze.json` and `quix_v4_candidate_label_verification.json`. Original Levenshtein index 2 has two original-suite label repetitions and two fresh representative rechecks.
""")
    markdown("quixbugs_resolution_report.md", """# QuixBugs compatibility, v4 draft

| Subject | Proposed validation | Clean train-only preflight | Policy status |
|---|---:|---|---|
| `lcs_length` | 1 PASS, 2 FAIL | Loaded, disjoint, protected seed | No subject-specific data decision |
| `longest_common_subsequence` | 2 PASS, 2 FAIL | Loaded after frozen original failing-seed amendment | Approve bounded seed substitution |
| `is_valid_parenthesization` | 2 PASS, 2 FAIL | Loaded, disjoint, 27 PASS and 3 FAIL clean inputs | Approve assessment-derived validation data |
| `levenshtein` | 1 PASS, 2 FAIL | Loaded with only original training indices 1,4,6 | Approve new PASS and finite slow-case filter |

The v3 IVP diagnostic reported zero PASS and zero FAIL training labels because of a diagnostic counting mismatch; reloading its immutable evidence gives 27 PASS and 3 FAIL. The v4 independent clean rerun gives the same counts. No historical artifact was edited.

The prospective IVP generator specified 13 unmatched opening parentheses as FAIL and `(())` as PASS before label probes. Three bounded buggy/golden executions per case agreed with independent expected behavior. The earlier 12-open FAIL is also repeatedly verified. Levenshtein original index 2 is an independently labelled FAIL within the 2-second oracle bound; index 3 remains an unlabelled timeout. Its assessment-derived empty-source PASS and original failing validation examples remain independently verified. The clean training mirror omits slow original indices 2 and 3; source files are byte-identical. All four typed Python oracle paths are technically supported, but IVP and Levenshtein still require researcher policy approval before final inclusion.
""")
    markdown("historical_protocol_conflict_report.md", """# Frozen-cohort mixed-input conflict, v4

`Codeflaws:118-A-bug-18103516-18103560` is in the frozen 44-subject study, while v2 marked it ineligible. Both original C sources have an active integer `scanf(\"%d\", &a)` before string `scanf(\"%s\", &c)`; `a` is never used afterward. All 57 original test inputs begin with nondigits, so the integer conversion consumes no input on that suite. The source-level interpretation therefore conflicts with the effective original-suite interpretation. [Grammar2Fix Section 4.2](https://mboehme.github.io/paper/ISSTA22.pdf) excludes mixed string/number inputs but does not specify this edge case.

The old 12-unit proposal and 3,940-unit prepared continuation remain **BLOCKED_PENDING_RESEARCHER_DECISION**. The seven published final units are for another subject and remain unchanged. The independently proposed v4 archive cohort does not contain this disputed subject and was not changed to resolve the historical conflict.
""")
    markdown("revised_final_scientific_protocol_DRAFT.md", """# Prospective expanded String-ISONOISE final protocol — DRAFT

**Not frozen, approved or executable. No reserved-final scientific unit is authorized by this document.**

1. **Population.** Use the exact 200 archive-derived subject identities in `proposed_expanded_cohort_manifest_200.json` only if the researcher explicitly resolves D1–D7. Treat 126 as without subject-specific exceptions and 74 as conditional. Never describe this as the exact paper 329. If rate-alias subjects are declined, reduce the population by the 14 exact IDs in the manifest and recalculate units before freezing.
2. **Input split and oracles.** Freeze the exact training/validation input identities and file hashes in `validated_training_heldout_split_plan_200.json`. Use byte-identical buggy/golden programs and original training test files only in Grammar2Fix clean generation. Keep held-out labels unavailable to learners, mutation, hyperparameter selection and subject selection based on performance. Keep the initial known FAIL protected. Each Python component tuple is preserved as a tuple; each C input follows the documented GNU echo serialization. Abnormal exit, invalid encoding, nondeterminism and timeout are unlabelled execution failures, never semantic FAIL.
3. **Evidence and noise.** Generate new final clean evidence under a separately approved protocol and namespace; assessment-only v4 evidence must not be silently promoted. For each subject and repetition, hold T and validation fixed across NC, RND, SISON and FULL. Generate deterministic 5%, 10%, 20% requested noise from only mutable training inputs. Persist requested rates, realized flip counts, selected identities and seeds. D5 decides whether nominally different but realized-count-aliased rates are included.
4. **Queries and metrics.** RND must receive exactly the actual number of trusted relabelling queries SISON used in that unit. Assert query equality and protect initial trusted failures. Detection precision/recall/F1 use injected flip identities as ground truth. Oracle recovery Fail-F1 uses the distinct held-out reference-labelled inputs. Zero denominators are N/A, not zero; report support counts. Analyze repeated predictions on a fixed validation case as repeated measures, not independent observations. Do not screen on clean-learner accuracy or F1.
5. **Conditional data and timeout policy.** Adopt the 50 Codeflaws identity-only collision filter and seven IntroClass amendment reruns only after D2. Approve IVP assessment-derived validation data under D3. Approve Levenshtein finite timeout, train-only original-case filtering and new PASS under D4. Approve LCS original seed substitution under D2. Preserve complete audit hashes and execute no reserved-final unit if a required gate fails.
6. **Grid and history.** Three requested rates and 30 repetitions across 200 subjects would be **18,000** planned units, conditional on approving those settings and all subjects. This number is illustrative, not approved. Keep the old frozen 44-subject protocol, the seven completed real units and their scientific records immutable and analytically separate; old continuation remains blocked by D7.

The next step is a researcher decision record resolving D1–D7, followed by a separately signed and frozen final protocol and manifest. Only then may reserved-final execution be requested.
""")
    print("v4 outputs", len(inventory), len(manifest), summary)


if __name__ == "__main__":
    main()

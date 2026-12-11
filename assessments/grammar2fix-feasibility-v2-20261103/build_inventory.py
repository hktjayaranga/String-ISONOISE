#!/usr/bin/env python3
"""Assemble independent v2 feasibility decisions from immutable v1 identities and v2 probes."""

import collections
import csv
import hashlib
import json
from pathlib import Path

OUT = Path(__file__).resolve().parent
V1 = OUT.parent / "grammar2fix-feasibility-v1-20261103"


def read_jsonl(name):
    return [json.loads(line) for line in (OUT / name).read_text().splitlines()]


identities = json.loads((V1 / "candidate_identity_inventory.json").read_text())
fingerprint_recheck = json.loads((OUT / "v1_fingerprint_recheck.json").read_text())
assert fingerprint_recheck["candidate_count"] == 348 and not fingerprint_recheck["mismatches"]
summaries = {(r["benchmark_family"], r["subject_identifier"]): r for r in read_jsonl("c_subject_summaries.jsonl")}
builds = {(r["benchmark_family"], r["subject_identifier"]): r for r in read_jsonl("c_build_records.jsonl")}
cases = collections.defaultdict(list)
for record in read_jsonl("c_case_probe_records.jsonl"):
    if record["repeat_index"] == 0:
        cases[(record["benchmark_family"], record["subject_identifier"])].append(record)
for filename in ("c_case_cap_extensions.json", "c_heldout_extension_probes.json"):
    for item in json.loads((OUT / filename).read_text()):
        for record in item["records"]:
            cases[(record["benchmark_family"], record["subject_identifier"])].append(record)
reviews = collections.defaultdict(list)
for record in json.loads((OUT / "golden_expected_disagreement_review.json").read_text()):
    reviews[(record["benchmark_family"], record["subject_identifier"])].append(record)
quix = collections.defaultdict(list)
for record in json.loads((OUT / "quixbugs_original_case_probes.json").read_text()):
    quix[record["subject_identifier"]].append(record)

assert len(identities) == 348
assert len({(r["benchmark_family"], r["subject_identifier"]) for r in identities}) == 348
assert len(summaries) == len(builds) == 344

output = []
for identity in identities:
    family, subject = identity["benchmark_family"], identity["subject_identifier"]
    key = (family, subject)
    row = {k: identity[k] for k in (
        "benchmark_family", "subject_identifier", "language", "buggy_program_path",
        "golden_program_path", "original_test_suite_path", "input_representation", "provenance",
        "buggy_sha256", "golden_sha256", "original_test_suite_sha256", "original_test_case_count",
        "metadata_path", "metadata_sha256", "dataset_git_head", "grammar2fix_git_head")}
    row["original_paper_membership"] = "VERIFIED" if family in ("IntroClass Checksum", "QuixBugs") else "POSSIBLE"
    row["paper_membership_basis"] = (
        "Named original artifact set has the paper-reported family count; archived IDs are one-to-one"
        if row["original_paper_membership"] == "VERIFIED" else
        "Named GI archive candidate; individual inclusion within the paper-reported smaller family is unproved")
    row["source_fingerprints_rechecked"] = True
    row["historical_gi_archive_provenance"] = identity["provenance"]
    row["input_type_assessment"] = "STRING_ONLY_OBSERVED"
    row["disjoint_heldout_policy"] = "Split by original input identity before evidence generation; reserve a FAIL and PASS in validation where available"
    row["protected_seed_policy"] = "Keep at least one verified training FAIL immutable and outside noise injection"
    row["noise_design_status"] = "PROSPECTIVE_ONLY; no NC/RND/SISON/FULL experiment run"
    row["grammar2fix_evidence_entrypoint"] = "AVAILABLE_IN_STAGE4_DYNAMIC_FAMILY_ADAPTER; SUBJECT_RUN_NOT_EXECUTED"
    row["string_mutation_interface"] = "TUPLE_OF_STRING_COMPONENTS_SUPPORTED; SUBJECT_MUTATION_PREFLIGHT_NOT_RUN"
    row["mutable_clean_training_count"] = None
    row["distinct_realized_noise_rates_verified"] = False
    row["equal_query_budget_comparison"] = "SUPPORTED_BY_EXISTING_RUNNER; MUST_BE_FROZEN_AND_AUDITED_PROSPECTIVELY"
    row["nc_rnd_sison_full_feasibility"] = "CONDITIONAL_ON_CLEAN_EVIDENCE_AND_NOISE_PREFLIGHT"
    row["detection_metric_defined_when"] = "Known corruption identities and denominator support; undefined denominators recorded null"
    row["recovery_fail_f1_defined_when"] = "Golden-labelled disjoint validation FAIL support and valid bounded oracle outcomes"

    if family == "QuixBugs":
        q = quix[subject]
        labels = collections.Counter(x["label"] for x in q)
        outcomes = collections.Counter(x["buggy"]["outcome"] for x in q)
        row.update({
            "build_status": "PYTHON_TRUSTED_ORACLE_INTEGRATED",
            "probe_case_count": len(q), "probe_pass_count": labels["PASS"],
            "probe_fail_count": labels["FAIL"], "probe_nonlabel_count": labels[None],
            "probe_outcomes": dict(outcomes), "probe_record_file": "quixbugs_original_case_probes.json",
            "comparison_rule": "Python typed return-value equality after JSON tuple/list input serialization; timeout is unlabelled",
            "repeat_stable": all(x.get("repeat_stable", True) for x in q),
            "golden_matches_original_labels": all(x["golden_matches_expected"] is True for x in q if x["label"]),
            "original_input_identity_hashes": [x["input_identity_sha256"] for x in q],
            "independent_heldout_support": "CURRENT_ORIGINAL_SUITE_ONLY",
        })
        if subject == "levenshtein":
            status, reason = "ENGINEERING_GAP", "Two original inputs exceed the 0.5 s bounded Python oracle call; timeout must remain unlabelled. Need a bounded execution policy and independent train/validation split."
        elif labels["FAIL"] < 2 or labels["PASS"] < 2:
            status, reason = "DATA_GAP", "Original suite lacks two verified examples in each class for a protected failing training seed and disjoint two-class validation; independently verified additional data are needed."
        else:
            status, reason = "READY", "Original typed inputs, golden labels, two-class support and repeated bounded oracle calls verified."
    else:
        summary = summaries[key]
        build = builds[key]
        q = summary["probe"]
        unique = {x["input_path"]: x for x in cases[key]}
        labels = collections.Counter(x["label"] for x in unique.values())
        outcomes = collections.Counter(
            (x.get("input_problem") or x.get("buggy", {}).get("outcome", "UNKNOWN"))
            for x in unique.values() if x["label"] is None)
        substantive = [x for x in reviews[key] if x["kind"] == "SUBSTANTIVE_DISAGREEMENT"]
        formatting = [x for x in reviews[key] if x["kind"] in ("TRAILING_WHITESPACE_ONLY", "WHITESPACE_TOKEN_EQUIVALENT")]
        nondeterministic_disagreements = [x for x in reviews[key] if x["kind"] == "NONDETERMINISTIC_SUBJECT"]
        row.update({
            "build_status": build["status"], "build_record_index": summary["build_record_index"],
            "build_record_file": "c_build_records.jsonl", "build_directory": build["build_dir"],
            "binary_sha256": build["binary_sha256"],
            "historical_compiler_commands": [x["argv"] for x in build["commands"]],
            "compiler_diagnostics_sha256": [x["stderr_sha256"] for x in build["commands"]],
            "probe_case_count": len(unique), "probe_pass_count": labels["PASS"],
            "probe_fail_count": labels["FAIL"], "probe_nonlabel_count": labels[None],
            "probe_outcomes": dict(outcomes), "probe_record_file": "c_case_probe_records.jsonl; c_case_cap_extensions.json; c_heldout_extension_probes.json",
            "probe_stopping_reason": q["stopping_reason"] if q else "COMPILATION_FAILED",
            "comparison_rule": "UTF-8 decoded stdout, universal-newline equality, both exits zero; golden checked against original expected output",
            "repeat_stable": all(q["repeated_representative_stability"].values()) if q else None,
            "golden_expected_substantive_mismatch_count": len(substantive),
            "golden_expected_formatting_mismatch_count": len(formatting),
            "golden_expected_nondeterministic_mismatch_count": len(nondeterministic_disagreements),
            "golden_expected_substantive_input_paths": [x["input_path"] for x in substantive],
            "input_calls_buggy": summary["buggy_input_indicators"]["input_calls"],
            "input_formats_buggy": summary["buggy_input_indicators"]["format_literals"],
            "observed_input_paths_by_label": {lab: [x["input_path"] for x in unique.values() if x["label"] == lab][:4] for lab in ("PASS", "FAIL")},
            "heldout_prefixed_labels": dict(collections.Counter(x["label"] for x in unique.values() if Path(x["input_path"]).name.startswith("heldout-"))),
            "input_serialization": "Original UTF-8 file decoded, trailing LF removed, passed through original GNU echo convention; hashes in per-case probe log",
            "bounded_execution_command_template": ["/usr/bin/gnutimeout", "--kill-after=0.1s", "0.5s", "<build_directory>/<buggy|golden>"],
        })
        if not summary["buggy_input_indicators"]["input_calls"]:
            row["input_type_assessment"] = "NO_INPUT_CONSUMED_VERIFIED"
            status, reason = "INELIGIBLE", "Buggy source does not consume any input; it violates the paper's string-input criterion."
        elif subject == "118-A-bug-18103516-18103560":
            row["input_type_assessment"] = "MIXED_INTEGER_AND_STRING_VERIFIED"
            status, reason = "INELIGIBLE", "Active scanf(%d) consumes an integer before scanf(%s) consumes the string; violates the paper's mixed-input restriction."
        elif subject == "208-A-bug-18102368-18102377":
            row["repeat_stable"] = False
            status, reason = "INELIGIBLE", "Same original input and unchanged binaries produced multiple buggy and golden stdout hashes in five bounded repeats; violates the paper's nondeterminism restriction."
        elif build["status"] != "PASS":
            status, reason = "ENGINEERING_GAP", "Historical compiler flags fail under current GCC; diagnostics and exact command are in c_build_records.jsonl."
        elif q and not all(q["repeated_representative_stability"].values()):
            status, reason = "UNRESOLVED", "Repeated representative output changed; requires bounded nondeterminism investigation."
        elif labels[None] > 0:
            status, reason = "ENGINEERING_GAP", "One or more original tests produced unlabelled timeout, invalid UTF-8, nonzero exit or infrastructure outcome; robust oracle comparison policy is needed."
        elif substantive:
            status, reason = "DATA_GAP", "Golden output contradicts original expected output substantively on sampled tests; reference or labels require independent adjudication."
        elif labels["FAIL"] < 2 or labels["PASS"] < 2:
            status, reason = "DATA_GAP", "Bounded original-suite probes did not establish two independently identifiable PASS and FAIL cases for protected training seed and disjoint two-class validation."
        else:
            status, reason = "READY", "Historical compilation, bounded execution, stable representative repeats and two-class original-test support verified."
    row["technical_feasibility"] = status
    row["technical_reason"] = reason
    row["proposed_cohort"] = status == "READY"
    output.append(row)

assert len(output) == 348
assert all(r["source_fingerprints_rechecked"] for r in output)
assert all(r["technical_feasibility"] in {"READY", "ENGINEERING_GAP", "DATA_GAP", "INELIGIBLE", "UNRESOLVED"} for r in output)
(OUT / "subject_feasibility_inventory.json").write_text(json.dumps(output, indent=2, ensure_ascii=False) + "\n")
fields = list(dict.fromkeys(k for row in output for k in row))
with (OUT / "subject_feasibility_inventory.csv").open("w", newline="", encoding="utf-8") as stream:
    writer = csv.DictWriter(stream, fieldnames=fields)
    writer.writeheader()
    writer.writerows({k: json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else v for k, v in row.items()} for row in output)
with (OUT / "proposed_archive_derived_cohort.csv").open("w", newline="", encoding="utf-8") as stream:
    writer = csv.DictWriter(stream, fieldnames=["benchmark_family", "subject_identifier", "original_paper_membership", "technical_feasibility"])
    writer.writeheader()
    writer.writerows({k: row[k] for k in writer.fieldnames} for row in output if row["proposed_cohort"])
summary = {
    "archived_candidates": len(output),
    "paper_reported_subjects": 329,
    "technical_status_counts": dict(collections.Counter(r["technical_feasibility"] for r in output)),
    "paper_membership_counts": dict(collections.Counter(r["original_paper_membership"] for r in output)),
    "family_status_counts": {family: dict(collections.Counter(r["technical_feasibility"] for r in output if r["benchmark_family"] == family)) for family in sorted({r["benchmark_family"] for r in output})},
    "proposed_cohort_size": sum(r["proposed_cohort"] for r in output),
    "proposed_cohort_provenance": "ARCHIVE_DERIVED",
}
(OUT / "coverage_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
print(json.dumps(summary, indent=2))

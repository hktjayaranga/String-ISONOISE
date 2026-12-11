#!/usr/bin/env python3
"""Read-only consistency check for the assessment artifacts."""

from collections import Counter
import csv
import hashlib
import json
from pathlib import Path

OUT = Path(__file__).resolve().parent
V1 = OUT.parent / "grammar2fix-feasibility-v1-20261103"
rows = json.loads((OUT / "subject_feasibility_inventory.json").read_text())
summary = json.loads((OUT / "coverage_summary.json").read_text())
fingerprints = json.loads((OUT / "v1_fingerprint_recheck.json").read_text())
assert len(rows) == 348
assert len({(r["benchmark_family"], r["subject_identifier"]) for r in rows}) == 348
assert Counter(r["benchmark_family"] for r in rows) == {
    "Codeflaws": 156, "IntroClass Checksum": 52, "IntroClass Syllables": 136, "QuixBugs": 4}
assert Counter(r["technical_feasibility"] for r in rows) == summary["technical_status_counts"]
assert sum(summary["technical_status_counts"].values()) == 348
assert sum(r["proposed_cohort"] for r in rows) == summary["proposed_cohort_size"] == 230
assert sum(r["original_paper_membership"] == "VERIFIED" for r in rows) == 56
assert sum(r["original_paper_membership"] == "POSSIBLE" for r in rows) == 292
assert not fingerprints["mismatches"]
for name, expected in fingerprints["v1_file_sha256"].items():
    assert hashlib.sha256((V1 / name).read_bytes()).hexdigest() == expected, name
with (OUT / "subject_feasibility_inventory.csv").open(newline="") as stream:
    assert len(list(csv.DictReader(stream))) == 348
with (OUT / "proposed_archive_derived_cohort.csv").open(newline="") as stream:
    assert len(list(csv.DictReader(stream))) == 230
for status, name in (("ENGINEERING_GAP", "engineering_gaps.csv"),
                     ("DATA_GAP", "evaluation_data_gaps.csv"),
                     ("INELIGIBLE", "ineligible_subjects.csv"),
                     ("UNRESOLVED", "unresolved_subjects.csv")):
    with (OUT / name).open(newline="") as stream:
        assert len(list(csv.DictReader(stream))) == summary["technical_status_counts"].get(status, 0)
case_commands = [json.loads(line) for line in (OUT / "c_case_command_manifest.jsonl").read_text().splitlines()]
assert len(case_commands) == 4893
assert len({(r["benchmark_family"], r["subject_identifier"], r["input_path"]) for r in case_commands}) == 4893
assert sum(r["probe_case_count"] for r in rows if r["language"] == "C") == 4893
assert len(json.loads((OUT / "quixbugs_original_case_probes.json").read_text())) == 29
result = {
    "result": "PASS", "archived_candidates": 348, "unique_candidates": 348,
    "candidates_technically_assessed": 348, "c_compilation_attempts": 344,
    "c_unique_case_probes": 4893, "quixbugs_original_case_probes": 29,
    "v1_fingerprint_mismatches": 0, "v1_file_hashes_rechecked": len(fingerprints["v1_file_sha256"]),
    "technical_status_counts": summary["technical_status_counts"],
    "paper_membership_counts": summary["paper_membership_counts"],
    "new_final_experiments_executed": 0,
}
(OUT / "v2_consistency_verification.json").write_text(json.dumps(result, indent=2) + "\n")
print(json.dumps(result, indent=2))

#!/usr/bin/env python3
"""Disposable, bounded original-suite oracle recheck; never calls final conditions."""

import importlib.util
import json
from pathlib import Path
import time

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
V2 = OUT.parent / "grammar2fix-feasibility-v2-20261103"
spec = importlib.util.spec_from_file_location("v2_probe", V2 / "probe_all.py")
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)


def main():
    rows = json.loads((V2 / "subject_feasibility_inventory.json").read_text())
    out_file = OUT / "full_original_suite_probes.jsonl"
    summary_file = OUT / "full_original_suite_summaries.jsonl"
    assert not out_file.exists() and not summary_file.exists(), "Create-only assessment outputs"
    for index, row in enumerate(rows):
        if row["language"] != "C":
            continue
        start = time.monotonic()
        if row["build_status"] != "PASS":
            summary = {"benchmark_family": row["benchmark_family"], "subject_identifier": row["subject_identifier"],
                       "status": "BUILD_FAILED", "total_original_cases": row["original_test_case_count"], "probed_cases": 0}
        else:
            binaries = {role: Path(row["build_directory"]) / role for role in ("buggy", "golden")}
            assert all(path.is_file() for path in binaries.values())
            counts = {"PASS": 0, "FAIL": 0, "UNLABELLED": 0}
            outcome_counts = {}
            mismatch_paths = []
            files = probe.test_pairs(row)
            assert len(files) == row["original_test_case_count"]
            sampled = 0
            status = "COMPLETE"
            for inp, expected in files:
                if time.monotonic() - start >= 40:
                    status = "SUBJECT_WALL_BUDGET"
                    break
                record = probe.one_case(row, binaries, inp, expected, 0)
                with out_file.open("a", encoding="utf-8") as stream:
                    stream.write(json.dumps(record, sort_keys=True) + "\n")
                sampled += 1
                counts[record["label"] or "UNLABELLED"] += 1
                if record["label"] is None:
                    outcome = record.get("input_problem") or record.get("buggy", {}).get("outcome", "UNKNOWN")
                    outcome_counts[outcome] = outcome_counts.get(outcome, 0) + 1
                if record.get("golden_matches_expected") is False:
                    mismatch_paths.append(record["input_path"])
            summary = {"benchmark_family": row["benchmark_family"], "subject_identifier": row["subject_identifier"],
                       "status": status, "total_original_cases": len(files), "probed_cases": sampled,
                       "labels": counts, "nonlabel_outcomes": outcome_counts,
                       "golden_expected_mismatch_count": len(mismatch_paths),
                       "golden_expected_mismatch_paths": mismatch_paths,
                       "elapsed_seconds": round(time.monotonic() - start, 3)}
        with summary_file.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(summary, sort_keys=True) + "\n")
        if index % 20 == 0 or summary["status"] != "COMPLETE":
            print(index, row["benchmark_family"], row["subject_identifier"], summary["status"],
                  summary.get("probed_cases"), flush=True)


if __name__ == "__main__":
    main()

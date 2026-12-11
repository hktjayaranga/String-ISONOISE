#!/usr/bin/env python3
"""Full original-suite probes of compiler-gap subjects under disposable legacy flags."""

from collections import Counter
import importlib.util
import json
from pathlib import Path
import time

OUT = Path(__file__).resolve().parent
V2 = OUT.parent / "grammar2fix-feasibility-v2-20261103"
spec = importlib.util.spec_from_file_location("v2_probe", V2 / "probe_all.py")
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)


def main():
    rows = {x["subject_identifier"]: x for x in json.loads((V2 / "subject_feasibility_inventory.json").read_text())}
    builds = json.loads((OUT / "legacy_compiler_compatibility.json").read_text())
    case_path = OUT / "legacy_compiler_case_probes.jsonl"
    summary_path = OUT / "legacy_compiler_suite_summaries.jsonl"
    assert not case_path.exists() and not summary_path.exists()
    for b in builds:
        row = rows[b["subject_identifier"]]
        if b["status"] != "COMPILED":
            continue
        binaries = {role: Path(b["build_dir"]) / role for role in ("buggy", "golden")}
        labels, problems = Counter(), Counter()
        expected_mismatches = []
        start = time.monotonic()
        status = "COMPLETE"
        sampled = 0
        pairs = probe.test_pairs(row)
        for inp, expected in pairs:
            if time.monotonic() - start >= 40:
                status = "SUBJECT_WALL_BUDGET"
                break
            record = probe.one_case(row, binaries, inp, expected, 0)
            with case_path.open("a") as stream:
                stream.write(json.dumps(record, sort_keys=True) + "\n")
            sampled += 1
            labels[record["label"] or "UNLABELLED"] += 1
            if record["label"] is None:
                problems[record.get("input_problem") or record.get("buggy", {}).get("outcome", "UNKNOWN")] += 1
            if record.get("golden_matches_expected") is False:
                expected_mismatches.append(record["input_path"])
        summary = {"benchmark_family": row["benchmark_family"], "subject_identifier": row["subject_identifier"],
                   "status": status, "probed_cases": sampled, "total_original_cases": len(pairs),
                   "labels": dict(labels), "nonlabel_outcomes": dict(problems),
                   "golden_expected_mismatch_paths": expected_mismatches,
                   "elapsed_seconds": round(time.monotonic() - start, 3)}
        with summary_path.open("a") as stream:
            stream.write(json.dumps(summary, sort_keys=True) + "\n")
        print(row["subject_identifier"], status, sampled, dict(labels), flush=True)


if __name__ == "__main__":
    main()

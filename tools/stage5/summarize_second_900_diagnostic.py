#!/usr/bin/env python3
"""Derive a compact, auditable comparison without altering experimental results."""
from collections import Counter, defaultdict
from pathlib import Path
import statistics

from string_isonoise.io import read_json
from string_isonoise.stage4.common import atomic, digest, now

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "results/stage5/g2f600"
FIRST = BASE / "timeout-900-diagnostic"
SECOND = BASE / "timeout-900-diagnostic-2"


def compact(row, campaign):
    result = dict(campaign=campaign, original_id=row["original_id"], subject=row["subject"],
                  N=row["N"], D=row["D"], rate=row["rate"], seed=row["seed"],
                  original_outcome="timeout", outcome=row["outcome"])
    if campaign == "first":
        result["elapsed_seconds"] = row["diagnostic_elapsed_seconds"]
        result["verification"] = "PASS"  # Independently checked in second preparation.
    else:
        result["elapsed_seconds"] = row["elapsed_seconds"]
        result["verification"] = row["verification"]
        result["diagnostic_id"] = row["diagnostic_id"]
        result["result_sha256"] = row["result_sha256"]
        result["receipt_sha256"] = row["receipt_sha256"]
        if row["outcome"] == "completed":
            folder = Path(row["result_path"]).parent
            trace = read_json(folder / "trace.json")
            result["iterations"] = len(trace)
            result["disagreement_trials"] = sum(len(item["scores"]) for item in trace) * row["N"]
            result["corrections"] = len(read_json(folder / "confirmed_noise.json"))
            result["trusted_queries"] = read_json(folder / "result.json")["query"]["SISON"]["trusted_relabelling_queries"]
    return result


def main():
    first = read_json(FIRST / "summary.json")
    second = read_json(SECOND / "independent-audit.json")
    assert second["verdict"] == "PASS" and second["checked"] == 9
    assert first["original"]["outcomes"] == {"completed": 2571,
        "OracleExecutionTimeout": 81, "timeout": 48}
    first_rows = [compact(r, "first") for r in first["diagnostic"]["rows"]]
    second_rows = [compact(r, "second") for r in second["rows"]]
    assert len(first_rows) == 3 and len(second_rows) == 9
    assert len({r["original_id"] for r in first_rows + second_rows}) == 12
    assert all(r["verification"] == "PASS" for r in first_rows + second_rows)
    grouped_subject, grouped_n = defaultdict(list), defaultdict(list)
    for row in first_rows + second_rows:
        grouped_subject[row["subject"]].append(row)
        grouped_n[row["N"]].append(row)
    group = lambda rows: dict(tested=len(rows), outcomes=dict(Counter(r["outcome"] for r in rows)))
    profiles = {}
    for name, folder in [
        ("codeflaws", FIRST / "profile-reference"),
        ("lcs_length", SECOND / "profile-controls/lcs_length"),
        ("longest_common_subsequence", SECOND / "profile-controls/longest_common_subsequence"),
    ]:
        path = folder / "summary.json"
        profiles[name] = dict(path=str(path), sha256=digest(path), summary=read_json(path))
    seconds = [r["elapsed_seconds"] for r in second_rows]
    atomic(SECOND / "summary.json", dict(generated=now(),
        original=dict(outcomes=first["original"]["outcomes"], total=2700,
                      frozen_plan_sha256=digest(BASE / "uncapped-pilot-preparation/experiment-plan.json")),
        first=dict(count=3, outcomes=dict(Counter(r["outcome"] for r in first_rows)), rows=first_rows,
                   first_summary_sha256=digest(FIRST / "summary.json")),
        second=dict(count=9, outcomes=dict(Counter(r["outcome"] for r in second_rows)), rows=second_rows,
                    minimum_seconds=min(seconds), median_seconds=statistics.median(seconds),
                    maximum_seconds=max(seconds), plan_sha256=digest(SECOND / "plan.json"),
                    independent_audit_sha256=digest(SECOND / "independent-audit.json")),
        combined=dict(count=12, outcomes=dict(Counter(r["outcome"] for r in first_rows + second_rows)),
            by_subject={name: group(rows) for name, rows in sorted(grouped_subject.items())},
            by_N={str(n): group(rows) for n, rows in sorted(grouped_n.items())},
            completed_after_600=sum(r["outcome"] == "completed" and r["elapsed_seconds"] > 600
                                    for r in first_rows + second_rows),
            untested_original_whole_timeouts=48-12),
        profiles=profiles, integrity_after_sha256=digest(SECOND / "integrity-after.json")))
    print("WROTE", SECOND / "summary.json", flush=True)


if __name__ == "__main__":
    main()

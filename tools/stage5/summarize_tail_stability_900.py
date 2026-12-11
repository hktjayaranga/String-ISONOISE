#!/usr/bin/env python3
"""Summarize only independently audited 900-second stability evidence."""
from collections import Counter
from pathlib import Path
from statistics import mean

from string_isonoise.io import read_json
from string_isonoise.stage4.common import atomic, digest, now

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "results/stage5/g2f600/timeout-900-tail-stability"


def main():
    plan = read_json(OUTPUT / "plan.json")
    audit = read_json(OUTPUT / "independent-audit.json")
    assert audit["verdict"] == "PASS" and audit["checked"] == 6
    assert audit["plan_sha256"] == digest(OUTPUT / "plan.json")
    attempts = audit["rows"]
    assert len(attempts) == 6 and all(r["verification"] == "PASS" for r in attempts)
    assert Counter(r["outcome"] for r in attempts) == read_json(OUTPUT / "completion.json")["outcomes"]
    units = []
    for chosen in plan["rows"][:3]:
        rows = [r for r in attempts if r["original_id"] == chosen["original_id"]]
        assert [r["repetition"] for r in rows] == [1, 2]
        observed = [chosen["previous_elapsed_seconds"]] + \
                   [r["elapsed_seconds"] for r in rows if r["outcome"] == "completed"]
        assert len(observed) >= 1
        timeouts = [r for r in rows if r["outcome"] == "timeout"]
        units.append(dict(original_id=chosen["original_id"], subject=chosen["subject"],
            N=chosen["N"], D=chosen["D"], rate=chosen["rate"], seed=chosen["seed"],
            previous_elapsed_seconds=chosen["previous_elapsed_seconds"],
            repetition_1=rows[0], repetition_2=rows[1],
            completed_observations=1 + sum(r["outcome"] == "completed" for r in rows),
            successful_min_seconds=min(observed), successful_mean_seconds=mean(observed),
            successful_max_seconds=max(observed),
            margin_from_max_success_seconds=900 - max(observed),
            timeout_count=len(timeouts), timeout_attempt_ids=[r["attempt_id"] for r in timeouts]))
    atomic(OUTPUT / "summary.json", dict(created=now(), plan_sha256=digest(OUTPUT / "plan.json"),
        audit_sha256=digest(OUTPUT / "independent-audit.json"), planned=6,
        outcomes=dict(Counter(r["outcome"] for r in attempts)),
        original_600_outcomes={"completed": 2571, "OracleExecutionTimeout": 81, "timeout": 48},
        first_900_completed=3, second_900_completed=9,
        unique_original_failures_tested=12, original_failures_untested=36,
        units=units))
    for u in units:
        print(u["subject"], u["N"], u["D"],
              round(u["previous_elapsed_seconds"], 3),
              round(u["repetition_1"]["elapsed_seconds"], 3),
              round(u["repetition_2"]["elapsed_seconds"], 3),
              u["repetition_1"]["outcome"], u["repetition_2"]["outcome"], flush=True)


if __name__ == "__main__":
    main()

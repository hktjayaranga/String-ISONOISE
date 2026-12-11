#!/usr/bin/env python3
"""Independent, read-only reconstruction of the six stability attempts."""
from collections import Counter
import importlib.util
from pathlib import Path

from string_isonoise.experiment.audited_unit import verify
from string_isonoise.experiment.runner import fingerprint, source_identity
from string_isonoise.io import read_json
from string_isonoise.stage4.common import atomic, digest, hashes, now

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "results/stage5/g2f600"
ORIGINAL = BASE / "uncapped-pilot-experiment"
FIRST = BASE / "timeout-900-diagnostic"
SECOND = BASE / "timeout-900-diagnostic-2"
OUTPUT = BASE / "timeout-900-tail-stability"


def historical_auditor():
    path = ROOT / "tools/stage5/audit_g2f600_pilot.py"
    spec = importlib.util.spec_from_file_location("stage5_original_independent_auditor_for_stability", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    def diagnostic_verify(folder, settings, requested_timeout):
        assert requested_timeout == 600  # Historical call site's frozen default.
        return verify(folder, settings, 900)

    module.verify = diagnostic_verify
    return module


def main():
    plan = read_json(OUTPUT / "plan.json")
    before = read_json(OUTPUT / "integrity-before.json")["inventories"]
    completion = read_json(OUTPUT / "completion.json")
    assert plan["campaign"] == "stage5-timeout-900-tail-stability-v1"
    assert len(plan["rows"]) == completion["planned"] == 6
    assert plan["timeout_seconds"] == 900 and plan["oracle_timeout_seconds"] == 2
    assert source_identity() == plan["source_sha256"]
    assert digest(SECOND / "plan.json") == plan["previous_second_plan_sha256"]
    assert digest(SECOND / "independent-audit.json") == plan["previous_second_audit_sha256"]
    assert all(hashes(path) == before[key] for key, path in
               (("original", ORIGINAL), ("first", FIRST), ("second", SECOND)))
    assert all(read_json(OUTPUT / "integrity-after.json")[key] for key in
               ("original_unchanged", "first_unchanged", "second_unchanged"))
    assert {p.name for p in (OUTPUT / "raw").iterdir()} == {r["attempt_id"] for r in plan["rows"]}
    second = read_json(SECOND / "plan.json")
    second_audit = read_json(SECOND / "independent-audit.json")
    assert second_audit["verdict"] == "PASS" and second_audit["checked"] == 9
    previous = {r["original_id"]: r for r in second["rows"]}
    audited_previous = {r["original_id"]: r for r in second_audit["rows"]}
    selected = {r["original_id"] for r in plan["rows"]}
    assert len(selected) == 3 and selected <= set(previous)
    ranked = sorted(second_audit["rows"], key=lambda r: r["elapsed_seconds"], reverse=True)[:3]
    assert [r["original_id"] for r in ranked] == [r["original_id"] for r in plan["rows"][:3]]
    assert [(r["repetition"], r["original_id"]) for r in plan["rows"]] == \
           [(i, r["original_id"]) for i in (1, 2) for r in ranked]
    assert all(r["order"] == i for i, r in enumerate(plan["rows"], 1))
    assert len({r["attempt_id"] for r in plan["rows"]}) == 6

    auditor = historical_auditor()
    paired, cache, training = {}, {}, {}
    checked = []
    previous_completed = None
    for row in plan["rows"]:
        old = previous[row["original_id"]]
        old_settings = read_json(ORIGINAL / "raw" / row["original_id"] / "settings.json")
        u = row["settings"]
        folder = OUTPUT / "raw" / row["attempt_id"]
        assert row["attempt_id"] == fingerprint(dict(campaign=plan["campaign"],
            original_id=row["original_id"], repetition=row["repetition"]))
        assert u["unit_output"] == str(folder)
        assert {k: v for k, v in u.items() if k != "unit_output"} == \
               {k: v for k, v in old_settings.items() if k != "unit_output"}
        assert {k: v for k, v in u.items() if k != "unit_output"} == \
               {k: v for k, v in old["settings"].items() if k != "unit_output"}
        assert (u["subject_key"], u["N"], u["D"], u["rate"], u["seed"]) == \
               (row["subject"], row["N"], row["D"], row["rate"], row["seed"])
        assert u["source_sha256"] == plan["source_sha256"] and "B" not in u
        assert u["oracle_execution_timeout_seconds"] == 2
        if u["benchmark_type"] != "QuixBugs":
            assert u["c_kill_grace_seconds"] == 2
        assert digest(row["noise_manifest"]) == row["noise_sha256"]
        assert digest(ORIGINAL / "raw" / row["original_id"] / "receipt.json") == row["original_receipt_sha256"]
        assert digest(ORIGINAL / "raw" / row["original_id"] / "result.json") == row["original_result_sha256"]
        assert verify(Path(old_settings["unit_output"]), old_settings, 600)["outcome"] == "timeout"
        prior_path = SECOND / "raw" / row["previous_diagnostic_id"]
        assert row["previous_diagnostic_id"] == old["diagnostic_id"]
        assert digest(prior_path / "receipt.json") == row["previous_receipt_sha256"]
        assert digest(prior_path / "result.json") == row["previous_result_sha256"]
        assert row["previous_receipt_sha256"] == audited_previous[row["original_id"]]["receipt_sha256"]
        assert verify(prior_path, old["settings"], 900)["outcome"] == "completed"
        result = verify(folder, u, 900)
        receipt = read_json(folder / "receipt.json")
        assert receipt["started"] >= plan["created"]
        if previous_completed:
            assert receipt["started"] >= previous_completed
        previous_completed = receipt["completed"]
        assert receipt["timeout_seconds"] == 900 and receipt["settings_sha256"] == fingerprint(u)
        assert result["outcome"] in {"completed", "timeout", "OracleExecutionTimeout"}
        assert result["configuration_sha256"] == fingerprint(u) and result["settings"] == u
        if result["outcome"] == "timeout":
            assert receipt["worker_exit_code"] == -9 and receipt["elapsed_seconds"] >= 900
            assert not (folder / "trace.json").exists()
        elif result["outcome"] == "completed":
            assert receipt["worker_exit_code"] == 0
        reconstructed = auditor.audit_unit(u, paired, cache, training)
        assert reconstructed["outcome"] == result["outcome"]
        trace = read_json(folder / "trace.json") if result["outcome"] == "completed" else []
        workload = dict(correction_passes=len(trace),
            scored_inputs=sum(len(t["scores"]) for t in trace),
            disagreement_trials=sum(len(t["scores"]) * u["N"] for t in trace),
            suspicious_decisions=sum(len(t["decisions"]) for t in trace),
            trusted_queries=result["query"]["SISON"]["trusted_relabelling_queries"]
                if result["outcome"] == "completed" else None)
        checked.append(dict(order=row["order"], repetition=row["repetition"],
            original_id=row["original_id"], previous_diagnostic_id=row["previous_diagnostic_id"],
            attempt_id=row["attempt_id"], subject=row["subject"], N=row["N"], D=row["D"],
            rate=row["rate"], seed=row["seed"], outcome=result["outcome"],
            elapsed_seconds=receipt["elapsed_seconds"], started=receipt["started"],
            completed=receipt["completed"], previous_elapsed_seconds=row["previous_elapsed_seconds"],
            receipt_path=str(folder / "receipt.json"), result_path=str(folder / "result.json"),
            receipt_sha256=digest(folder / "receipt.json"), result_sha256=digest(folder / "result.json"),
            artifact_hashes=receipt["artifacts"], workload=workload,
            reconstruction=reconstructed, verification="PASS"))
        print("AUDITED", len(checked), "/ 6", row["attempt_id"], result["outcome"], flush=True)
    assert Counter(r["outcome"] for r in checked) == completion["outcomes"]
    assert all(hashes(path) == before[key] for key, path in
               (("original", ORIGINAL), ("first", FIRST), ("second", SECOND)))
    atomic(OUTPUT / "independent-audit.json", dict(verdict="PASS", checked=6,
        completed=now(), outcomes=dict(Counter(r["outcome"] for r in checked)),
        plan_sha256=digest(OUTPUT / "plan.json"), original_unchanged=True,
        first_unchanged=True, second_unchanged=True,
        historical_auditor_sha256=digest(ROOT / "tools/stage5/audit_g2f600_pilot.py"),
        auditor_sha256=digest(__file__), rows=checked,
        scope="Independent six-attempt mapping, fresh sequential receipts, artifact hashes, unchanged source evidence, saved trace/noise/query/metrics/recovery reconstruction for completed units; timeout outcomes retained."))
    print("PASS", dict(Counter(r["outcome"] for r in checked)), flush=True)


if __name__ == "__main__":
    main()

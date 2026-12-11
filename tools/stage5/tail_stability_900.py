#!/usr/bin/env python3
"""Frozen, sequential, resumable six-attempt 900-second stability diagnostic."""
import argparse
from collections import Counter
from contextlib import ExitStack
import fcntl
import os
from pathlib import Path
import shutil
import subprocess

from string_isonoise.experiment.audited_unit import run as run_unit, verify
from string_isonoise.experiment.runner import fingerprint, source_identity
from string_isonoise.io import read_json
from string_isonoise.stage4.common import atomic, digest, hashes, now

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "results/stage5/g2f600"
ORIGINAL = BASE / "uncapped-pilot-experiment"
FIRST = BASE / "timeout-900-diagnostic"
SECOND = BASE / "timeout-900-diagnostic-2"
RETRY = BASE / "uncapped-pilot-retry-once"
OUTPUT = BASE / "timeout-900-tail-stability"
CAMPAIGN = "stage5-timeout-900-tail-stability-v1"
PRIORITY = (("codeflaws:41-C-bug-10643130-10643148", 30, 7),
            ("codeflaws:41-C-bug-10643130-10643148", 25, 18),
            ("quixbugs:lcs_length", 30, 29))


def existing_locks():
    stack = ExitStack()
    try:
        for path in (ORIGINAL / ".workflow.lock", RETRY / ".workflow.lock",
                     FIRST / ".diagnostic.lock", SECOND / ".workflow.lock"):
            handle = stack.enter_context(path.open("r"))
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return stack
    except BaseException:
        stack.close()
        raise


def resources():
    disk = shutil.disk_usage(ROOT)
    return dict(recorded=now(), disk_free_bytes=disk.free,
                load_average=os.getloadavg(),
                memory=subprocess.check_output(["free", "-b"], text=True))


def source_hashes():
    names = ("config/pilot.yaml", "config/subjects_stage5_g2f600_pilot.yaml",
             "src/string_isonoise/core/algorithm.py", "src/string_isonoise/core/disagreement.py",
             "src/string_isonoise/core/detection_oracle.py",
             "src/string_isonoise/core/detection_features.py",
             "src/string_isonoise/core/mutation.py",
             "src/string_isonoise/experiment/audited_unit.py",
             "src/string_isonoise/experiment/runner.py",
             "src/string_isonoise/oracle/trusted_oracle.py",
             "src/string_isonoise/oracle/c_trusted_oracle.py",
             "results/stage5/g2f600/uncapped-pilot-preparation/experiment-plan.json")
    return {name: digest(ROOT / name) for name in names}


def prior_rows():
    second_plan = read_json(SECOND / "plan.json")
    second_audit = read_json(SECOND / "independent-audit.json")
    first_summary = read_json(FIRST / "summary.json")["diagnostic"]
    assert second_audit["verdict"] == "PASS" and second_audit["checked"] == 9
    assert second_audit["outcomes"] == {"completed": 9}
    assert first_summary["count"] == 3 and first_summary["outcomes"] == {"completed": 3}
    assert second_plan["original_outcomes"] == {"completed": 2571, "OracleExecutionTimeout": 81, "timeout": 48}
    assert len(second_plan["original_timeout_ids"]) == 48
    picked = []
    for subject, n, d in PRIORITY:
        matches = [r for r in second_plan["rows"] if (r["subject"], r["N"], r["D"]) == (subject, n, d)]
        assert len(matches) == 1
        row = matches[0]
        old_settings = read_json(ORIGINAL / "raw" / row["original_id"] / "settings.json")
        old_result = verify(Path(old_settings["unit_output"]), old_settings, 600)
        assert old_result["outcome"] == "timeout"
        prior_result = verify(Path(row["settings"]["unit_output"]), row["settings"], 900)
        assert prior_result["outcome"] == "completed"
        assert {k: v for k, v in old_settings.items() if k != "unit_output"} == \
               {k: v for k, v in row["settings"].items() if k != "unit_output"}
        prior_path = SECOND / "raw" / row["diagnostic_id"]
        receipt = read_json(prior_path / "receipt.json")
        audited = [a for a in second_audit["rows"] if a["original_id"] == row["original_id"]]
        assert len(audited) == 1 and audited[0]["verification"] == "PASS"
        assert digest(prior_path / "receipt.json") == audited[0]["receipt_sha256"]
        assert digest(prior_path / "result.json") == audited[0]["result_sha256"]
        assert receipt["elapsed_seconds"] == audited[0]["elapsed_seconds"]
        assert row["settings"]["source_sha256"] == source_identity()
        assert row["settings"]["oracle_execution_timeout_seconds"] == 2
        if row["settings"]["benchmark_type"] != "QuixBugs":
            assert row["settings"]["c_kill_grace_seconds"] == 2
        assert "B" not in row["settings"]
        assert digest(row["noise_manifest"]) == row["noise_sha256"]
        picked.append((row, receipt))
    assert [r[1]["elapsed_seconds"] for r in picked] == sorted(
        [r[1]["elapsed_seconds"] for r in picked], reverse=True)
    all_times = sorted((r["elapsed_seconds"] for r in second_audit["rows"]), reverse=True)
    assert [r[1]["elapsed_seconds"] for r in picked] == all_times[:3]
    return picked


def prepare():
    with existing_locks():
        assert not OUTPUT.exists(), "Stability diagnostic already prepared"
        chosen = prior_rows()
        before = {"original": hashes(ORIGINAL), "first": hashes(FIRST), "second": hashes(SECOND)}
        assert shutil.disk_usage(ROOT).free > 10_000_000_000
        rows = []
        # Round-robin repetitions limit confounding by execution order and host drift.
        for repetition in (1, 2):
            for rank, (prior, receipt) in enumerate(chosen, 1):
                token = fingerprint(dict(campaign=CAMPAIGN, original_id=prior["original_id"],
                                         repetition=repetition))
                target = OUTPUT / "raw" / token
                assert not target.exists()
                rows.append(dict(order=len(rows) + 1, repetition=repetition,
                    rank_in_previous_runtime=rank, original_id=prior["original_id"],
                    previous_diagnostic_id=prior["diagnostic_id"], attempt_id=token,
                    subject=prior["subject"], N=prior["N"], D=prior["D"],
                    rate=prior["rate"], seed=prior["seed"],
                    original_outcome="timeout", previous_outcome="completed",
                    previous_elapsed_seconds=receipt["elapsed_seconds"],
                    previous_receipt_sha256=digest(SECOND / "raw" / prior["diagnostic_id"] / "receipt.json"),
                    previous_result_sha256=digest(SECOND / "raw" / prior["diagnostic_id"] / "result.json"),
                    original_receipt_sha256=digest(ORIGINAL / "raw" / prior["original_id"] / "receipt.json"),
                    original_result_sha256=digest(ORIGINAL / "raw" / prior["original_id"] / "result.json"),
                    noise_manifest=prior["noise_manifest"], noise_sha256=prior["noise_sha256"],
                    settings={**prior["settings"], "unit_output": str(target)}))
        assert len(rows) == len({r["attempt_id"] for r in rows}) == 6
        OUTPUT.mkdir(parents=True)
        atomic(OUTPUT / "integrity-before.json", dict(recorded=now(), inventories=before))
        atomic(OUTPUT / "resources-before.json", resources())
        atomic(OUTPUT / "plan.json", dict(created=now(), campaign=CAMPAIGN,
            purpose="Two additional uninstrumented runs of each of the three slowest second-diagnostic completions",
            selection_rule="Sort the nine independently audited second-diagnostic completions by descending receipt elapsed_seconds; select the first three. Execute repetition 1 for all three in rank order, then repetition 2 in rank order. No outcome-dependent selection.",
            git_head=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
            source_sha256=source_identity(), scientific_file_hashes=source_hashes(),
            previous_second_plan_sha256=digest(SECOND / "plan.json"),
            previous_second_audit_sha256=digest(SECOND / "independent-audit.json"),
            timeout_seconds=900, oracle_timeout_seconds=2,
            kill_grace="Preserved per original unit: Codeflaws C=2 seconds; QuixBugs C setting unused",
            rows=rows))
        assert all(hashes(path) == before[key] for key, path in
                   (("original", ORIGINAL), ("first", FIRST), ("second", SECOND)))
        print("FROZEN six attempts; plan", digest(OUTPUT / "plan.json"), flush=True)
        for r in rows:
            print(r["order"], r["repetition"], r["attempt_id"], r["original_id"],
                  r["subject"], r["N"], r["D"], flush=True)


def run():
    with existing_locks():
        assert OUTPUT.is_dir()
        with (OUTPUT / ".workflow.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            plan = read_json(OUTPUT / "plan.json")
            before = read_json(OUTPUT / "integrity-before.json")["inventories"]
            assert plan["campaign"] == CAMPAIGN and len(plan["rows"]) == 6
            assert source_identity() == plan["source_sha256"]
            assert source_hashes() == plan["scientific_file_hashes"]
            assert digest(SECOND / "plan.json") == plan["previous_second_plan_sha256"]
            assert digest(SECOND / "independent-audit.json") == plan["previous_second_audit_sha256"]
            assert all(hashes(path) == before[key] for key, path in
                       (("original", ORIGINAL), ("first", FIRST), ("second", SECOND)))
            assert not (OUTPUT / "completion.json").exists()
            raw = OUTPUT / "raw"
            if raw.exists():
                assert {p.name for p in raw.iterdir()} <= {r["attempt_id"] for r in plan["rows"]}
            atomic(OUTPUT / ("invocation-" + now().replace(":", "-") + ".json"),
                   dict(started=now(), pid=os.getpid(), plan_sha256=digest(OUTPUT / "plan.json")))
            outcomes = []
            for index, row in enumerate(plan["rows"]):
                settings = row["settings"]
                target = Path(settings["unit_output"])
                assert target == raw / row["attempt_id"] and not target.is_symlink()
                assert settings["source_sha256"] == plan["source_sha256"]
                assert settings["oracle_execution_timeout_seconds"] == 2 and "B" not in settings
                assert digest(row["noise_manifest"]) == row["noise_sha256"]
                existed = (target / "receipt.json").exists()
                if existed:
                    result = verify(target, settings, 900)  # Terminal attempt from interrupted campaign.
                else:
                    assert not target.exists(), "Unreceipted partial attempt: explicit recovery required"
                    atomic(OUTPUT / "progress.json", dict(status="RUNNING", updated=now(),
                        terminal=index, active_attempt_id=row["attempt_id"],
                        active_original_id=row["original_id"], outcomes=dict(Counter(outcomes))))
                    atomic(OUTPUT / ("resource-start-" + row["attempt_id"] + ".json"), resources())
                    result = run_unit(settings, 900)
                    verify(target, settings, 900)
                    atomic(OUTPUT / ("resource-end-" + row["attempt_id"] + ".json"), resources())
                outcomes.append(result["outcome"])
                receipt = read_json(target / "receipt.json")
                print("ATTEMPT", index + 1, "/ 6", row["attempt_id"],
                      result["outcome"], receipt["elapsed_seconds"], flush=True)
                atomic(OUTPUT / "progress.json", dict(status="RUNNING", updated=now(),
                    terminal=index + 1, active_attempt_id=None, active_original_id=None,
                    outcomes=dict(Counter(outcomes))))
            assert all(hashes(path) == before[key] for key, path in
                       (("original", ORIGINAL), ("first", FIRST), ("second", SECOND)))
            atomic(OUTPUT / "integrity-after.json", dict(recorded=now(),
                original_unchanged=True, first_unchanged=True, second_unchanged=True,
                original_file_count=len(before["original"]), first_file_count=len(before["first"]),
                second_file_count=len(before["second"])))
            atomic(OUTPUT / "resources-after.json", resources())
            atomic(OUTPUT / "completion.json", dict(completed=now(), planned=6,
                outcomes=dict(Counter(outcomes)), previous_evidence_unchanged=True))
            atomic(OUTPUT / "progress.json", dict(status="EXECUTION_FINISHED", updated=now(),
                terminal=6, active_attempt_id=None, active_original_id=None,
                outcomes=dict(Counter(outcomes))))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("prepare", "run"))
    {"prepare": prepare, "run": run}[parser.parse_args().action]()

#!/usr/bin/env python3
"""Frozen, resumable second 900-second Stage 5 timeout diagnostic."""
from collections import Counter
from pathlib import Path
import argparse
import fcntl
import os
import shutil
import subprocess
import time

from string_isonoise.experiment.audited_unit import run as run_audited, verify
from string_isonoise.experiment.runner import fingerprint, source_identity
from string_isonoise.io import read_json
from string_isonoise.stage4.common import atomic, digest, hashes, now

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "results/stage5/g2f600"
ORIGINAL = BASE / "uncapped-pilot-experiment"
FIRST = BASE / "timeout-900-diagnostic"
RETRY = BASE / "uncapped-pilot-retry-once"
OUTPUT = BASE / "timeout-900-diagnostic-2"
PLAN = BASE / "uncapped-pilot-preparation/experiment-plan.json"
CAMPAIGN = "stage5-timeout-900-diagnostic-v2"
CODE = "codeflaws:41-C-bug-10643130-10643148"
LCS = "quixbugs:lcs_length"

# Predefined strata: 5 Codeflaws, 4 lcs_length; 2 at N20, 3 at N25, 4 at N30.
# N/D and subject are selected before outcomes. The only LCS-subsequence whole
# timeout was already tested in the first diagnostic and is excluded.
STRATA = (
    (CODE, 20, 15), (CODE, 20, 5), (CODE, 25, 18),
    (CODE, 30, 7), (CODE, 30, 29),
    (LCS, 25, 24), (LCS, 25, 6),
    (LCS, 30, 29), (LCS, 30, 15),
)


def lock_existing():
    """Nonblocking locks on all campaign roots, with no writes to them."""
    import contextlib
    stack = contextlib.ExitStack()
    try:
        for path in (ORIGINAL / ".workflow.lock", RETRY / ".workflow.lock", FIRST / ".diagnostic.lock"):
            handle = stack.enter_context(path.open("r"))
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return stack
    except BaseException:
        stack.close()
        raise


def important_hashes():
    files = [
        "config/pilot.yaml", "config/subjects_stage5_g2f600_pilot.yaml",
        "src/string_isonoise/core/algorithm.py",
        "src/string_isonoise/core/disagreement.py",
        "src/string_isonoise/core/detection_oracle.py",
        "src/string_isonoise/core/detection_features.py",
        "src/string_isonoise/core/mutation.py",
        "src/string_isonoise/experiment/audited_unit.py",
        "src/string_isonoise/experiment/runner.py",
        "src/string_isonoise/oracle/trusted_oracle.py",
        "src/string_isonoise/oracle/c_trusted_oracle.py",
    ]
    result = {name: digest(ROOT / name) for name in files}
    for name in ("uncapped-pilot-preparation/experiment-plan.json",
                 "uncapped-pilot-preparation/protocol-receipt.json",
                 "uncapped-pilot-preparation/noise-preflight.json",
                 "timeout-900-diagnostic/plan.json", "timeout-900-diagnostic/summary.json"):
        result[str(Path("results/stage5/g2f600") / name)] = digest(BASE / name)
    return result


def resource_record():
    disk = shutil.disk_usage(ROOT)
    return dict(recorded=now(), disk_total=disk.total, disk_free=disk.free,
                memory=subprocess.check_output(["free", "-b"], text=True),
                load_average=os.getloadavg())


def frozen_rows():
    plan = read_json(PLAN)
    units = plan["units"]
    assert len(units) == 2700 and len({u["unit_output"] for u in units}) == 2700
    first = read_json(FIRST / "plan.json")
    first_ids = {r["original_id"] for r in first["rows"]}
    assert len(first_ids) == 3
    assert read_json(FIRST / "completion.json")["outcomes"] == {"completed": 3}
    first_summary = read_json(FIRST / "summary.json")["diagnostic"]
    assert first_summary["count"] == 3 and first_summary["outcomes"] == {"completed": 3}
    summary_rows = {r["original_id"]: r for r in first_summary["rows"]}
    assert set(summary_rows) == first_ids
    for row in first["rows"]:
        d = Path(row["settings"]["unit_output"])
        result = verify(d, row["settings"], 900)
        recorded = summary_rows[row["original_id"]]
        receipt = read_json(d / "receipt.json")
        assert result["outcome"] == "completed"
        assert digest(d / "receipt.json") == recorded["receipt_sha256"]
        assert receipt["elapsed_seconds"] == recorded["diagnostic_elapsed_seconds"]
        assert digest(ORIGINAL / "raw" / row["original_id"] / "result.json") == row["original_result_sha256"]
        assert digest(ORIGINAL / "raw" / row["original_id"] / "receipt.json") == row["original_receipt_sha256"]
    outcomes = Counter()
    timed_out = {}
    for u in units:
        path = Path(u["unit_output"])
        assert path.parent == ORIGINAL / "raw"
        outcome = verify(path, u, 600)["outcome"]
        outcomes[outcome] += 1
        if outcome == "timeout":
            timed_out[path.name] = u
    assert outcomes == {"completed": 2571, "OracleExecutionTimeout": 81, "timeout": 48}
    assert first_ids <= set(timed_out)
    return timed_out, first_ids, outcomes


def prepare():
    with lock_existing():
        assert not OUTPUT.exists(), "Second diagnostic already prepared"
        source = source_identity()
        old_hashes, first_hashes = hashes(ORIGINAL), hashes(FIRST)
        timed_out, first_ids, outcomes = frozen_rows()
        assert len(timed_out) == 48 and len(set(timed_out) - first_ids) == 45
        accepted = read_json(BASE / "corpus-report/clean-accepted-subjects.json")["subjects"]
        development = {a["benchmark"] + ":" + a["subject_id"] for a in accepted
                       if a["allocation"] == "development"}
        noise_rows = read_json(BASE / "uncapped-pilot-preparation/noise-preflight.json")["rows"]
        noise_lookup = {(r["subject"], r["rate"], r["seed"]): r for r in noise_rows}
        chosen = []
        seed_counts = Counter()
        for subject, N, D in STRATA:
            candidates = [(unit_id, u) for unit_id, u in timed_out.items()
                          if unit_id not in first_ids and u["subject_key"] == subject
                          and (u["N"], u["D"]) == (N, D)]
            assert candidates, (subject, N, D)
            # Pick the least represented available seed; ties: lower seed, then ID.
            unit_id, u = min(candidates, key=lambda pair: (seed_counts[pair[1]["seed"]],
                                                           pair[1]["seed"], pair[0]))
            assert unit_id not in {r["original_id"] for r in chosen}
            assert u["subject_key"] in development and u["mode"] == "pilot"
            assert u["source_sha256"] == source and "B" not in u
            assert u["oracle_execution_timeout_seconds"] == 2
            if u["benchmark_type"] != "QuixBugs":
                assert u["c_kill_grace_seconds"] == 2
            original = Path(u["unit_output"])
            outcome = verify(original, u, 600)
            receipt = read_json(original / "receipt.json")
            assert outcome["outcome"] == "timeout" and receipt["worker_exit_code"] == -9
            assert receipt["timeout_seconds"] == 600
            token = fingerprint(dict(campaign=CAMPAIGN, original_id=unit_id))
            target = OUTPUT / "raw" / token
            assert not target.exists() and not target.is_symlink()
            noise = noise_lookup[(subject, u["rate"], u["seed"])]
            assert digest(noise["path"]) == noise["sha256"]
            chosen.append(dict(original_id=unit_id, diagnostic_id=token,
                               original_outcome="timeout", original_elapsed_seconds=receipt["elapsed_seconds"],
                               original_result_sha256=digest(original / "result.json"),
                               original_receipt_sha256=digest(original / "receipt.json"),
                               original_settings_sha256=fingerprint(u),
                               noise_manifest=str(noise["path"]), noise_sha256=noise["sha256"],
                               subject=subject, N=N, D=D, rate=u["rate"], seed=u["seed"],
                               settings={**u, "unit_output": str(target)}))
            seed_counts[u["seed"]] += 1
        assert len(chosen) == 9 and len({r["original_id"] for r in chosen}) == 9
        assert all(r["rate"] == 0.20 for r in chosen), "All original whole-unit failures should have rate 0.20"
        OUTPUT.mkdir(parents=True)
        atomic(OUTPUT / "integrity-before.json", dict(recorded=now(), original=old_hashes,
                                                       first_diagnostic=first_hashes))
        atomic(OUTPUT / "resources-before.json", resource_record())
        atomic(OUTPUT / "plan.json", dict(created=now(), campaign=CAMPAIGN,
            purpose="Second stratified diagnostic; original Stage 5 outcomes never replaced",
            git_head=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
            source_sha256=source, configuration_hashes=important_hashes(),
            original_outcomes=dict(outcomes), original_timeout_ids=sorted(timed_out),
            first_diagnostic_ids=sorted(first_ids),
            selection_rule="Nine fixed subject/N/D strata in listed order; among each eligible original timeout not in the first diagnostic, choose the seed currently least represented in this sample, then lowest numeric seed, then lexicographic original ID. All original whole-unit timeouts have rate 0.20.",
            strata=[dict(subject=s, N=n, D=d) for s, n, d in STRATA],
            unit_timeout_seconds=900, oracle_timeout_seconds=2,
            c_kill_grace="Preserve per-unit original setting; Codeflaws=2 seconds, QuixBugs C setting unused",
            rows=chosen))
        assert hashes(ORIGINAL) == old_hashes and hashes(FIRST) == first_hashes
        print("FROZEN", len(chosen), dict(seed_counts), flush=True)
        for row in chosen:
            print(row["diagnostic_id"], row["original_id"], row["subject"],
                  row["N"], row["D"], row["rate"], row["seed"], flush=True)


def run():
    with lock_existing():
        assert OUTPUT.is_dir() and (OUTPUT / "plan.json").is_file()
        with (OUTPUT / ".workflow.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            plan = read_json(OUTPUT / "plan.json")
            before = read_json(OUTPUT / "integrity-before.json")
            assert plan["campaign"] == CAMPAIGN and len(plan["rows"]) == 9
            assert source_identity() == plan["source_sha256"]
            assert important_hashes() == plan["configuration_hashes"]
            assert hashes(ORIGINAL) == before["original"]
            assert hashes(FIRST) == before["first_diagnostic"]
            assert not (OUTPUT / "completion.json").exists(), "Campaign already complete"
            planned_ids = {r["diagnostic_id"] for r in plan["rows"]}
            raw = OUTPUT / "raw"
            if raw.exists():
                assert {p.name for p in raw.iterdir()} <= planned_ids
            invocation = now().replace(":", "-")
            atomic(OUTPUT / f"invocation-{invocation}.json", dict(started=now(), pid=os.getpid(),
                    plan_sha256=digest(OUTPUT / "plan.json")))
            outcomes = []
            for index, row in enumerate(plan["rows"]):
                u = row["settings"]
                assert u["source_sha256"] == plan["source_sha256"] and "B" not in u
                assert u["oracle_execution_timeout_seconds"] == 2
                assert digest(row["noise_manifest"]) == row["noise_sha256"]
                assert digest(ORIGINAL / "raw" / row["original_id"] / "receipt.json") == row["original_receipt_sha256"]
                target = Path(u["unit_output"])
                assert target == raw / row["diagnostic_id"]
                assert not target.is_symlink()
                preexisting = (target / "receipt.json").exists()
                if preexisting:
                    result = verify(target, u, 900)  # Resume verified terminal outcomes only.
                else:
                    assert not target.exists(), "Partial unreceipted attempt: stop for explicit recovery"
                    atomic(OUTPUT / "progress.json", dict(status="RUNNING", updated=now(),
                           terminal=index, active_original_id=row["original_id"],
                           outcomes=dict(Counter(outcomes))))
                    result = run_audited(u, 900)
                    verify(target, u, 900)
                    assert not preexisting  # Fresh execution, not a reused failure receipt.
                outcomes.append(result["outcome"])
                print("DIAGNOSTIC", index + 1, "/", len(plan["rows"]), row["original_id"],
                      result["outcome"], flush=True)
                atomic(OUTPUT / "progress.json", dict(status="RUNNING", updated=now(),
                       terminal=index + 1, active_original_id=None,
                       outcomes=dict(Counter(outcomes))))
            assert hashes(ORIGINAL) == before["original"]
            assert hashes(FIRST) == before["first_diagnostic"]
            atomic(OUTPUT / "integrity-after.json", dict(recorded=now(), original_unchanged=True,
                   first_diagnostic_unchanged=True, original_file_count=len(before["original"]),
                   first_file_count=len(before["first_diagnostic"])))
            atomic(OUTPUT / "resources-after.json", resource_record())
            atomic(OUTPUT / "completion.json", dict(completed=now(), planned=9,
                   outcomes=dict(Counter(outcomes)), original_unchanged=True,
                   first_diagnostic_unchanged=True))
            atomic(OUTPUT / "progress.json", dict(status="EXECUTION_FINISHED", updated=now(),
                   terminal=9, active_original_id=None, outcomes=dict(Counter(outcomes))))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("prepare", "run"))
    args = parser.parse_args()
    {"prepare": prepare, "run": run}[args.action]()

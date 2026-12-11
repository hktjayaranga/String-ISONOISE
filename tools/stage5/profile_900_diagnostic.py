#!/usr/bin/env python3
"""Run three preselected original timeout units in an isolated diagnostic tree."""
from collections import Counter
from pathlib import Path
import fcntl
import json
import time

from string_isonoise.experiment.audited_unit import run, verify
from string_isonoise.experiment.runner import source_identity
from string_isonoise.stage4.common import atomic, digest, hashes, now


ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "results/stage5/g2f600"
ORIGINAL = BASE / "uncapped-pilot-experiment"
RETRY = BASE / "uncapped-pilot-retry-once"
OUTPUT = BASE / "timeout-900-diagnostic"
SELECTED = (
    "e2a162c237081a812974cf9b644d7c6379c4e2bc3212040556aeb3676a6e0c22",  # Codeflaws N20 D0
    "a85b48a80c877dbafd32d69cb9e3623f473c0ba4bee857d0b3765e45d50bceb6",  # lcs_length N25 D0
    "a4a9178f7175e03026fd29bf574099dd69cc58cd18e8b9551aaa29893254779d",  # longest_common_subsequence N30 D0
)


def read(path):
    return json.loads(path.read_text())


def main():
    # Existing campaigns use these locks. Neither source tree is written here.
    with (ORIGINAL / ".workflow.lock").open("r") as old_lock, (RETRY / ".workflow.lock").open("r") as retry_lock:
        fcntl.flock(old_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        fcntl.flock(retry_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if OUTPUT.exists():
            raise RuntimeError(f"Diagnostic output already exists: {OUTPUT}")
        original_hashes = hashes(ORIGINAL)
        source = source_identity()
        rows = []
        for unit_id in SELECTED:
            old = ORIGINAL / "raw" / unit_id
            settings = read(old / "settings.json")
            original_result = verify(old, settings, 600)
            assert original_result["outcome"] == "timeout"
            assert settings["source_sha256"] == source
            assert settings["oracle_execution_timeout_seconds"] == 2
            if settings["benchmark_type"] != "QuixBugs":
                assert settings["c_kill_grace_seconds"] == 2
            assert settings["rate"] == 0.2
            assert not (OUTPUT / "raw" / unit_id).exists()
            diagnostic = {**settings, "unit_output": str(OUTPUT / "raw" / unit_id)}
            rows.append(dict(original_id=unit_id, original_result_sha256=digest(old / "result.json"),
                             original_receipt_sha256=digest(old / "receipt.json"), settings=diagnostic,
                             original_settings=settings))
        assert [(r["settings"]["N"], r["settings"]["D"]) for r in rows] == [(20, 0), (25, 0), (30, 0)]
        assert len({r["settings"]["subject_key"] for r in rows}) == 3
        OUTPUT.mkdir(parents=True)
        with (OUTPUT / ".diagnostic.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            atomic(OUTPUT / "plan.json", dict(created=now(), unit_timeout_seconds=900,
                original_unit_timeout_seconds=600, oracle_timeout_seconds=2,
                c_kill_grace_seconds="Preserved per original settings: 2 for Codeflaws; QuixBugs C setting is unused",
                source_sha256=source, original_tree_sha256=digest(ORIGINAL / "progress.json"),
                selection="One original whole-unit timeout for each affected subject; N=20,25,30; D=0; all rate 0.20",
                rows=rows))
            outcomes = []
            for i, row in enumerate(rows):
                atomic(OUTPUT / "progress.json", dict(updated=now(), status="RUNNING", completed=i,
                    active_original_id=row["original_id"], outcomes=dict(Counter(outcomes))))
                started = time.monotonic()
                result = run(row["settings"], 900)
                elapsed = time.monotonic() - started
                assert verify(Path(row["settings"]["unit_output"]), row["settings"], 900) == result
                outcomes.append(result["outcome"])
                print(i + 1, row["original_id"], result["outcome"], round(elapsed, 3), flush=True)
            assert hashes(ORIGINAL) == original_hashes, "Original experiment changed"
            atomic(OUTPUT / "completion.json", dict(completed=now(), original_unchanged=True,
                original_hash_count=len(original_hashes), outcomes=dict(Counter(outcomes)),
                source_sha256=source))
            atomic(OUTPUT / "progress.json", dict(updated=now(), status="FINISHED", completed=len(rows),
                outcomes=dict(Counter(outcomes))))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Profile one previously successful affected-subject unit in a fresh tree."""
import json
import os
from pathlib import Path
import pstats
import subprocess
import sys
import time

from string_isonoise.experiment.audited_unit import verify
from string_isonoise.experiment.runner import source_identity
from string_isonoise.stage4.common import atomic, digest, now

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "results/stage5/g2f600"
ORIGINAL = BASE / "uncapped-pilot-experiment/raw/f36eeb8503748e5b5d3aea9968e85c4ab331f308d102e3a0a110b747982b0ea1"
OUTPUT = BASE / "timeout-900-diagnostic/profile-reference"


def read(path):
    return json.loads(path.read_text())


def main():
    old = read(ORIGINAL / "settings.json")
    original = verify(ORIGINAL, old, 600)
    assert original["outcome"] == "completed" and old["source_sha256"] == source_identity()
    assert old["subject_key"] == "codeflaws:41-C-bug-10643130-10643148"
    assert (old["N"], old["D"], old["rate"], old["seed"]) == (10, 9, 0.05, 303)
    if OUTPUT.exists():
        raise RuntimeError(f"Profile output already exists: {OUTPUT}")
    OUTPUT.mkdir(parents=True)
    settings = {**old, "unit_output": str(OUTPUT)}
    atomic(OUTPUT / "settings.json", settings)
    atomic(OUTPUT / "provenance.json", dict(created=now(), original=str(ORIGINAL),
        original_result_sha256=digest(ORIGINAL / "result.json"), source_sha256=source_identity(),
        method="cProfile on fresh copy; timing includes profiler overhead and is not a 900-second outcome test"))
    env = dict(os.environ, PYTHONHASHSEED=str(old["seed"]), PYTHONDONTWRITEBYTECODE="1")
    env["PYTHONPATH"] = str(ROOT / "src") + os.pathsep + env.get("PYTHONPATH", "")
    start = time.monotonic()
    with (OUTPUT / "worker.log").open("w") as log:
        subprocess.run([sys.executable, "-m", "cProfile", "-o", str(OUTPUT / "worker.pstats"),
                        "-m", "string_isonoise.cli", "_unit", str(OUTPUT / "settings.json")],
                       cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT, timeout=900, check=True)
    result = read(OUTPUT / "result.json")
    stats = pstats.Stats(str(OUTPUT / "worker.pstats"))
    targets = ["calculate_string_disagreement", "mutate_string", "mutate_component",
               "build_detection_oracle", "fit_transform", "fit", "predict_many", "run", "random_relabelling"]
    measurements = []
    for (filename, line, name), value in stats.stats.items():
        if name in targets and ("string_isonoise" in filename or "sklearn" in filename):
            calls, primitive, self_seconds, cumulative_seconds, _ = value
            measurements.append(dict(file=filename, line=line, function=name, calls=calls,
                                     primitive_calls=primitive, self_seconds=self_seconds,
                                     cumulative_seconds=cumulative_seconds))
    atomic(OUTPUT / "summary.json", dict(completed=now(), result_outcome=result["outcome"],
        original_outcome=original["outcome"], wall_seconds=time.monotonic() - start,
        profiler_total_seconds=stats.total_tt, measurements=measurements))
    assert result["outcome"] == "completed"
    print("Profiled", result["outcome"], round(time.monotonic() - start, 3), flush=True)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""cProfile controls on two previously successful QuixBugs development units."""
from pathlib import Path
import os
import pstats
import subprocess
import sys
import time

from string_isonoise.experiment.audited_unit import verify
from string_isonoise.experiment.runner import source_identity
from string_isonoise.io import read_json
from string_isonoise.stage4.common import atomic, digest, now

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "results/stage5/g2f600"
ORIGINAL = BASE / "uncapped-pilot-experiment/raw"
OUTPUT = BASE / "timeout-900-diagnostic-2/profile-controls"
CONTROLS = (
    ("lcs_length", "808835efa47cf3f375c993661818d4786ef7c46693f9040623eede8e65c3ed0a"),
    ("longest_common_subsequence", "7eb2b76bec889c8596e4b1dd945e76ae618d7b96aa77754e819a8a823d3e2de8"),
)
TARGET_FUNCTIONS = {"calculate_string_disagreement", "build_detection_oracle", "fit_transform",
                    "fit", "predict_many", "mutate_string", "mutate_component", "run",
                    "random_relabelling"}


def main():
    assert read_json(BASE / "timeout-900-diagnostic-2/independent-audit.json")["verdict"] == "PASS"
    source = source_identity()
    if OUTPUT.exists():
        raise RuntimeError(f"Profile controls already exist: {OUTPUT}")
    OUTPUT.mkdir(parents=True)
    for label, unit_id in CONTROLS:
        old_path = ORIGINAL / unit_id
        old_settings = read_json(old_path / "settings.json")
        old_result = verify(old_path, old_settings, 600)
        assert old_result["outcome"] == "completed"
        assert old_settings["subject_key"] == "quixbugs:" + label
        assert old_settings["source_sha256"] == source
        target = OUTPUT / label
        target.mkdir()
        settings = {**old_settings, "unit_output": str(target)}
        atomic(target / "settings.json", settings)
        atomic(target / "provenance.json", dict(created=now(), original_id=unit_id,
            original_result_sha256=digest(old_path / "result.json"), original_receipt_sha256=digest(old_path / "receipt.json"),
            original_worker_seconds=old_result["runtime_seconds"], source_sha256=source,
            method="cProfile on a fresh copy of a previously successful unit; never a 900-second diagnostic outcome"))
        env = dict(os.environ, PYTHONHASHSEED=str(settings["seed"]), PYTHONDONTWRITEBYTECODE="1")
        env["PYTHONPATH"] = str(ROOT / "src") + os.pathsep + env.get("PYTHONPATH", "")
        start = time.monotonic()
        with (target / "worker.log").open("w") as log:
            subprocess.run([sys.executable, "-m", "cProfile", "-o", str(target / "worker.pstats"),
                            "-m", "string_isonoise.cli", "_unit", str(target / "settings.json")],
                           cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT,
                           timeout=900, check=True)
        result = read_json(target / "result.json")
        assert result["outcome"] == old_result["outcome"] == "completed"
        assert all(result[key] == old_result[key] for key in
                   ("algorithm_status", "detection", "query", "recovery"))
        assert (target / "trace.json").read_bytes() == (old_path / "trace.json").read_bytes()
        stats = pstats.Stats(str(target / "worker.pstats"))
        measurements = []
        for (filename, line, name), values in stats.stats.items():
            if name in TARGET_FUNCTIONS and ("string_isonoise" in filename or "sklearn" in filename):
                calls, primitive, self_seconds, cumulative_seconds, _ = values
                measurements.append(dict(file=filename, line=line, function=name,
                    calls=calls, primitive_calls=primitive, self_seconds=self_seconds,
                    cumulative_seconds=cumulative_seconds))
        atomic(target / "summary.json", dict(completed=now(), original_id=unit_id,
            outcome=result["outcome"], original_worker_seconds=old_result["runtime_seconds"],
            profiled_worker_seconds=result["runtime_seconds"], wall_seconds=time.monotonic() - start,
            profiler_total_seconds=stats.total_tt, source_sha256=source,
            original_trace_equal=True, original_metrics_equal=True,
            measurements=measurements))
        print("PROFILED", label, round(result["runtime_seconds"], 3), flush=True)


if __name__ == "__main__":
    main()

"""Reused run-preparation helpers for the single disposable CLEAN integration check.

No benchmark execution is possible with the pending researcher record. The
private host service is mandatory; there is no uncontained fallback.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path

from tools.full_rq1_stage_c3_v1.contract import require, sha
from tools.full_rq1_validation_v4.execution import run_process

from . import contract as c, host


def _new_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as stream:
        json.dump(data, stream, sort_keys=True, indent=2)
        stream.write("\n")


def _save_receipt(path: Path, value: dict) -> None:
    require(not path.exists() and not path.parent.exists(), "Create-only host receipt exists")
    path.parent.mkdir(parents=True, exist_ok=False)
    _new_json(path, value)


def _resource_for_leaf(manifest: dict, policy: dict, name: str) -> dict:
    return {"cgroup_path": manifest["leaf_cgroups"][name],
            "per_call_wall_seconds": policy["source_call_wall_seconds"],
            "compiler_wall_seconds": 120,
            "whole_attempt_seconds": policy["learning_wall_seconds_per_run"],
            "kill_grace_seconds": policy["cleanup_grace_seconds"],
            "address_space_bytes": policy["per_process_address_space_bytes"],
            "output_cap_bytes": policy["output_cap_bytes"],
            "file_cap_bytes": policy["file_cap_bytes"],
            "aggregate_memory_bytes": policy["aggregate_fixture_memory_bytes"],
            "max_pids": policy["aggregate_fixture_max_pids"],
            "call_cpu_soft_seconds": policy["source_call_cpu_soft_seconds"],
            "call_cpu_hard_seconds": policy["source_call_cpu_hard_seconds"],
            "compiler_cpu_soft_seconds": policy["source_call_cpu_soft_seconds"],
            "compiler_cpu_hard_seconds": policy["source_call_cpu_hard_seconds"]}


def _copy_exact(src: Path, dest: Path, expected: str) -> None:
    require(sha(src) == expected and not dest.exists(), "Pinned source copy mismatch")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with src.open("rb") as source, dest.open("xb") as target:
        shutil.copyfileobj(source, target)
    require(sha(dest) == expected, "Copied source changed")


def _prepare_run(run: dict, manifest: dict, policy: dict, split,
                 attempt_root: Path | None = None) -> tuple[Path, Path]:
    run_dir = (attempt_root or c.ATTEMPT) / run["run_id"]
    run_dir.mkdir(exist_ok=False)
    upstream = run_dir / "working_copy"
    upstream.mkdir(exist_ok=False)
    upstream_root = Path(manifest["upstream_root"])
    for name, digest in manifest["upstream_sha256"].items():
        _copy_exact(upstream_root / name, upstream / name, digest)
    mirror = run_dir / "benchmark"
    subject = manifest["subject"]
    for role, folder in (("buggy", "python_programs"), ("golden", "correct_python_programs")):
        _copy_exact(Path(subject[f"{role}_program_path"]),
                    mirror / folder / "is_valid_parenthesization.py", subject[f"{role}_sha256"])
    _copy_exact(Path(manifest["training_suite_path"]),
                mirror / "json_testcases/is_valid_parenthesization.json",
                manifest["training_suite_sha256"])
    source_attempt = run_dir / "source_calls"
    source_attempt.mkdir(exist_ok=False)
    for role in ("buggy", "golden"):
        _copy_exact(Path(subject[f"{role}_program_path"]), source_attempt / f"{role}.py",
                    subject[f"{role}_sha256"])
    worker_output = run_dir / "worker_output"
    worker_output.mkdir(exist_ok=False)
    settings = {"working_copy": str(upstream), "benchmark": str(mirror),
                "output": str(worker_output), "source_attempt": str(source_attempt),
                "source_subject": subject,
                "source_bindings": {
                    "buggy": {"path": str(source_attempt / "buggy.py"), "sha256": subject["buggy_sha256"]},
                    "golden": {"path": str(source_attempt / "golden.py"), "sha256": subject["golden_sha256"]},
                    "training_suite": {"path": str(mirror / "json_testcases/is_valid_parenthesization.json"),
                                       "sha256": manifest["training_suite_sha256"]}},
                "call_resources": _resource_for_leaf(manifest, policy, "call"),
                "worker_split": split.worker_binding(),
                "training_suite_sha256": manifest["training_suite_sha256"],
                "upstream_sha256": manifest["upstream_sha256"],
                "subject": "is_valid_parenthesization", "benchmark_type": "QuixBugs",
                "seed": 101, "online_rate": run["online_rate"],
                "noise_seed": run["noise_seed"], "allowed_characters": "()",
                "f": manifest["protected_seed"],
                "oracle_timeout": policy["source_call_wall_seconds"],
                "run_id": run["run_id"],
                "learning_deadline_monotonic": time.monotonic() + policy["learning_wall_seconds_per_run"]}
    require("validation" not in settings and "accepted_validation_path" not in settings and
            "label" not in settings["worker_split"], "Held-out data leaked into worker settings")
    settings_path = run_dir / "worker_settings.json"
    _new_json(settings_path, settings)
    return run_dir, settings_path


def _successful(record: dict) -> bool:
    return (record.get("returncode") == 0 and record.get("timed_out") is False and
            record.get("output_cap_hit") is False)


def _run_one(run: dict, manifest: dict, policy: dict, split,
             attempt_root: Path | None = None) -> dict:
    run_dir, settings_path = _prepare_run(run, manifest, policy, split, attempt_root)
    python = manifest["python_path"]
    worker = run_process([python, "-m", "tools.full_rq1_ivp_pilot_v3.worker", str(settings_path)],
                         c.ROOT, run_dir / "worker_process",
                         _resource_for_leaf(manifest, policy, "worker"),
                         policy["learning_wall_seconds_per_run"],
                         policy["worker_cpu_soft_seconds"], policy["worker_cpu_hard_seconds"])
    _new_json(run_dir / "worker_process_receipt.json", worker)
    if not _successful(worker):
        return {"run_id": run["run_id"], "status": "INCOMPLETE_LEARNING",
                "worker_returncode": worker["returncode"], "worker_timed_out": worker["timed_out"],
                "metrics": None}
    graph = run_dir / "worker_output/complete_oracle.json"
    require(graph.is_file(), "Completed worker omitted complete grammar/DFA artifact")
    evaluation = run_process([
        python, "-m", "tools.full_rq1_ivp_pilot_v3.evaluation",
        "--dataset", str(c.DATASET), "--graph", str(graph),
        "--output", str(run_dir / "held_out_evaluation")], c.ROOT,
        run_dir / "evaluation_process", _resource_for_leaf(manifest, policy, "evaluation"),
        policy["evaluation_wall_seconds_per_run"],
        policy["evaluation_cpu_soft_seconds"], policy["evaluation_cpu_hard_seconds"])
    _new_json(run_dir / "evaluation_process_receipt.json", evaluation)
    if not _successful(evaluation):
        return {"run_id": run["run_id"], "status": "INCOMPLETE_EVALUATION",
                "evaluation_returncode": evaluation["returncode"],
                "evaluation_timed_out": evaluation["timed_out"], "metrics": None}
    require((run_dir / "held_out_evaluation/metrics.json").is_file(),
            "Completed evaluation omitted metrics")
    return {"run_id": run["run_id"], "status": "COMPLETED_UNVERIFIED",
            "worker_elapsed_seconds": worker["elapsed_seconds"],
            "evaluation_elapsed_seconds": evaluation["elapsed_seconds"],
            "metrics": None}


def _inventory(attempt: Path) -> str:
    files = {str(path.relative_to(attempt)): sha(path) for path in sorted(attempt.rglob("*"))
             if path.is_file() and path.name != "file_inventory.json"}
    _new_json(attempt / "file_inventory.json", files)
    return sha(attempt / "file_inventory.json")


def main(argv: list[str] | None = None) -> int:
    """The only orchestration route is the separately gated one-CLEAN probe."""
    from .probe import main as disposable_main
    return disposable_main(argv)


if __name__ == "__main__":
    raise SystemExit(main())

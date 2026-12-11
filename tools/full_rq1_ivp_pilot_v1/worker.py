"""One isolated full upstream GE run; held-out values and labels are unavailable."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import traceback
from contextlib import contextmanager
from pathlib import Path

from string_isonoise.randomness import derive_seed
from tools.full_rq1_stage_c3_v1.audit import EventLog
from tools.full_rq1_stage_c3_v1.backend import StrictPairBackend
from tools.full_rq1_stage_c3_v1.bridge import worker_hooks
from tools.full_rq1_stage_c3_v1.contract import FrozenSplit, input_identity, require, sha

from .adapter import V4BooleanPair


def _new_json(path: Path, data: dict) -> None:
    with path.open("x", encoding="utf-8") as stream:
        json.dump(data, stream, sort_keys=True, indent=2)
        stream.write("\n")


def _read_training_inputs(path: Path) -> list[tuple[str, ...]]:
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    require(len(rows) == 3 and all(type(row) is list and len(row) == 2 and
            type(row[0]) is list and len(row[0]) == 1 and type(row[0][0]) is str for row in rows),
            "Frozen three-case training suite malformed")
    return [tuple(row[0]) for row in rows]


@contextmanager
def preloader_guard(driver_class, *, subject: str, benchmark_mirror: Path,
                    suite_sha256: str, split: FrozenSplit):
    """Check the on-disk suite *before* upstream loader executes golden cases."""
    old = driver_class.get_test_cases

    def guarded(instance, algo, external_path=None):
        require(algo == subject and external_path is None, "Unapproved pre-scan suite route")
        require(Path(instance._QuixbugsDriver__bug_path).resolve() == benchmark_mirror.resolve(),
                "Driver benchmark mirror changed")
        suite = benchmark_mirror / "json_testcases" / f"{subject}.json"
        require(sha(suite) == suite_sha256, "Training suite changed before upstream loader")
        rows = _read_training_inputs(suite)
        require(tuple(split.guard(row, "before_upstream_loader") for row in rows) ==
                split.training_order, "Pre-loader training identities/order changed")
        return old(instance, algo, external_path)

    driver_class.get_test_cases = guarded
    try:
        yield
    finally:
        driver_class.get_test_cases = old


def run(settings_path: Path) -> None:
    settings = json.loads(settings_path.read_text(encoding="utf-8"))
    expected = {"working_copy", "benchmark", "output", "source_attempt", "source_subject",
                "source_bindings", "call_resources", "worker_split", "training_suite_sha256",
                "upstream_sha256", "subject", "benchmark_type", "seed", "online_rate",
                "noise_seed", "allowed_characters", "f", "oracle_timeout", "run_id",
                "learning_deadline_monotonic"}
    require(set(settings) == expected, "Worker settings contain unexpected or missing fields")
    require(settings["subject"] == "is_valid_parenthesization" and
            settings["benchmark_type"] == "QuixBugs" and settings["seed"] == 101 and
            settings["f"] == ["(("] and settings["allowed_characters"] == "()" and
            settings["online_rate"] in (0.0, 0.05, 0.1, 0.2),
            "Wrong pilot identity, seed, domain or noise rate")
    expected_noise_seed = (None if settings["online_rate"] == 0.0 else
                           derive_seed(101, "rq1-online", "QuixBugs/is_valid_parenthesization",
                                       settings["online_rate"]))
    require(settings["noise_seed"] == expected_noise_seed, "Online-noise seed changed")
    split = FrozenSplit.from_worker_binding(settings["worker_split"])
    require(split.guard(settings["f"], "configured_seed") == split.protected_id,
            "Protected failing seed changed")
    root = Path(settings["working_copy"])
    mirror = Path(settings["benchmark"])
    output = Path(settings["output"])
    source_attempt = Path(settings["source_attempt"])
    require(output.is_dir() and source_attempt.is_dir() and root.is_dir() and mirror.is_dir(),
            "Prepared private run directories missing")
    suite = mirror / "json_testcases/is_valid_parenthesization.json"
    require(sha(suite) == settings["training_suite_sha256"] and
            tuple(input_identity(x) for x in _read_training_inputs(suite)) == split.training_order,
            "Training-only suite is not exact frozen pre-scan suite")
    for name, digest in settings["upstream_sha256"].items():
        require(sha(root / name) == digest, f"Pinned upstream file changed: {name}")
    evaluator = V4BooleanPair(settings["source_subject"], source_attempt,
                              settings["call_resources"], settings["learning_deadline_monotonic"])
    backend = StrictPairBackend(domain=settings["source_subject"]["domain"], split=split,
                                source_bindings=settings["source_bindings"],
                                evaluate_pair=evaluator)
    old_cwd = Path.cwd()
    sys.path[:0] = [str(root), str(root / "DFA_Grammar"), str(root / "Drivers"), str(root / "Utils")]
    from Drivers.QuixbugsDriver import QuixbugsDriver

    log = EventLog(output / "query_events.jsonl")
    try:
        with preloader_guard(QuixbugsDriver, subject=settings["subject"], benchmark_mirror=mirror,
                             suite_sha256=settings["training_suite_sha256"], split=split):
            with worker_hooks(family="QuixBugs", subject=settings["subject"], backend=backend,
                              split=split, log=log, settings=settings, driver_class=QuixbugsDriver):
                from string_isonoise.grammar2fix.baseline_worker import run as run_upstream
                run_upstream(settings)
        _new_json(output / "integration_receipt.json",
                  {"status": "COMPLETE_UPSTREAM_GE", "role_requests": backend.role_requests,
                   "pair_evaluations": backend.pair_evaluations,
                   "logical_events": log.count, "source_call_pairs": evaluator.index,
                   "upstream_complete_oracle": "complete_oracle.json"})
    except BaseException as exc:
        _new_json(output / "integration_failure.json",
                  {"status": "INCOMPLETE", "error_type": type(exc).__name__,
                   "reason": str(exc), "traceback": traceback.format_exc(),
                   "role_requests": backend.role_requests,
                   "pair_evaluations": backend.pair_evaluations,
                   "logical_events": log.count, "source_call_pairs": evaluator.index})
        raise
    finally:
        log.close()
        os.chdir(old_cwd)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("settings", type=Path)
    args = parser.parse_args()
    run(args.settings)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

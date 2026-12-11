"""Process-local hooks for pinned GE workers; upstream learning remains unchanged.

The caller must supply an approved, source-bound, strict physical-execution
backend. This module has no benchmark launcher or authorization fallback.
"""

from __future__ import annotations

from contextlib import contextmanager

from .audit import AuditedRecorder, EventLog, StrictExecutionOracle
from .contract import FrozenSplit, require


@contextmanager
def worker_hooks(*, family: str, subject: str, backend, split: FrozenSplit, log: EventLog,
                 settings: dict, driver_class=None):
    require(family in {"QuixBugs", "Codeflaws", "IntroClass"} and bool(subject), "Unbound worker route")
    require(settings.get("subject") == subject and settings.get("benchmark_type") == family and
            type(settings.get("oracle_timeout")) in (int, float) and settings["oracle_timeout"] > 0,
            "Strict finite oracle route not bound")
    require(tuple(settings.get("f") or ()) and
            split.guard(settings["f"], "configured_seed") == split.protected_id,
            "Protected failing input binding missing")
    if family == "QuixBugs":
        from string_isonoise.grammar2fix import baseline_worker as worker
        oracle_name = "QuixBugsOracle"
    else:
        from string_isonoise.grammar2fix import c_baseline_worker as worker
        oracle_name = "CProgramTrustedOracle"
    old_recorder, old_oracle = worker.QueryRecorder, getattr(worker, oracle_name)
    old_bounded = getattr(worker, "bounded_driver_test", None)
    old_c_cases = getattr(worker, "c_test_cases", None)
    if family == "QuixBugs":
        require(driver_class is not None and hasattr(driver_class, "get_test_cases"),
                "QuixBugs pre-scan suite guard not installed")
        old_get_cases = driver_class.get_test_cases
    else:
        require(callable(old_c_cases), "C pre-scan suite guard not installed")
    state = {"recorder": None}

    def phase():
        recorder = state["recorder"]
        return (recorder.stage if recorder and recorder.active else
                "pre_scan" if recorder is None or recorder.f is None else "post_learning")

    strict = StrictExecutionOracle(backend, split, log, phase)

    class Recorder(AuditedRecorder):
        def __init__(self, selected_subject, *args, **kwargs):
            require(selected_subject == subject, "Worker subject changed")
            super().__init__(selected_subject, *args, split=split, log=log, **kwargs)
            state["recorder"] = self

    class QuixOracle:
        def __init__(self, benchmark, selected_subject, *, timeout_seconds):
            require(selected_subject == subject and timeout_seconds is not None, "Unbound QuixBugs oracle")
            self.subject = subject

        def run(self, role, value):
            return strict.run(role, tuple(value))

    class COracle:
        def __init__(self, spec, *, timeout_seconds):
            require(spec.subject == subject and timeout_seconds is not None, "Unbound C oracle")

        def run(self, role, value):
            return strict.run(role, tuple(value))[1]

    def strict_driver_test(oracle, algo, *args, correct=False):
        require(algo == subject, "QuixBugs driver subject changed")
        return strict.run("golden" if correct else "buggy", tuple(args))[1]

    worker.QueryRecorder = Recorder
    setattr(worker, oracle_name, QuixOracle if family == "QuixBugs" else COracle)
    if family == "QuixBugs":
        worker.bounded_driver_test = strict_driver_test
        def guarded_get_cases(instance, *args, **kwargs):
            return split.guard_loaded_suite(old_get_cases(instance, *args, **kwargs))
        driver_class.get_test_cases = guarded_get_cases
    else:
        def guarded_c_cases(*args, **kwargs):
            return split.guard_loaded_suite(old_c_cases(*args, **kwargs))
        worker.c_test_cases = guarded_c_cases
    try:
        yield worker, strict, state
    finally:
        worker.QueryRecorder = old_recorder
        setattr(worker, oracle_name, old_oracle)
        if family == "QuixBugs":
            worker.bounded_driver_test = old_bounded
            driver_class.get_test_cases = old_get_cases
        else:
            worker.c_test_cases = old_c_cases

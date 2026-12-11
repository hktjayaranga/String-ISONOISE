"""Private isolated-process execution of a temporarily instrumented QuixBugs_GE.py."""

import argparse
from typing import Any
import functools
import os
from pathlib import Path
import random
import sys
import hashlib
import subprocess
import numpy as np
from ..models import Label, TrainingSet
from ..io import read_json, write_json, write_jsonl
from ..exceptions import UpstreamError, InvalidEvidence, OracleExecutionTimeout
from ..oracle.trusted_oracle import QuixBugsOracle
from .query_recorder import QueryRecorder
from .complete_oracle import dump_parsers


def instrument_source(source: str) -> str:
    anchors = {
        "trainer_test_suite=[test_cases[np.random.choice(failing_indexes)]]": "trainer_test_suite=[sison_choose_seed(test_cases, failing_indexes, q_driver)]",
        "q_driver.set_human_labelled_zero()\n\nddmin=": "q_driver.set_human_labelled_zero()\nsison_recorder.begin(trainer_test_suite[0][0])\n\nddmin=",
        "q_driver.set_human_labelled_zero()\n\npredicted_labels=[]": "sison_recorder.active=False\nq_driver.set_human_labelled_zero()\n\npredicted_labels=[]",
    }
    for old, new in anchors.items():
        if source.count(old) != 1:
            raise UpstreamError(f"Pinned instrumentation anchor changed: {old!r}")
        source = source.replace(old, new)
    return source


def bounded_driver_test(oracle, algo, *args, correct=False):
    """Preserve driver's unequal exception results; infrastructure errors propagate."""
    if algo != oracle.subject:
        raise UpstreamError("Bounded driver subject mismatch")
    outcome, value = oracle.run("golden" if correct else "buggy", tuple(args))
    # Upstream returns a fresh sys.exc_info tuple on each exception. A unique
    # sentinel preserves its unequal-comparison semantics without inventing a label.
    return value if outcome == "returned" else object()


def run(settings: dict) -> None:
    root, output = Path(settings["working_copy"]), Path(settings["output"])
    os.chdir(root)
    sys.path[:0] = [str(root), str(root / "DFA_Grammar"), str(root / "Drivers"), str(root / "Utils")]
    from Drivers.QuixbugsDriver import QuixbugsDriver
    from Utils.DeltaMinimize import DeltaMinimize
    from Utils.HSCFuzzer import HSCFuzzer
    from Utils.CharacterFuzz import CharacterFuzz

    if settings.get("oracle_timeout") is not None:
        oracle = QuixBugsOracle(
            Path(settings["benchmark"]),
            settings["subject"],
            timeout_seconds=settings["oracle_timeout"],
        )

        def run_test(driver, algo, *args, correct=False):
            try:
                return bounded_driver_test(oracle, algo, *args, correct=correct)
            except OracleExecutionTimeout as exc:
                stage = (
                    recorder.stage
                    if recorder.active
                    else ("pre_scan" if recorder.f is None else "evaluation")
                )
                write_json(output / "execution_failure.json", dict(exc.as_record(), learning_stage=stage))
                raise

        QuixbugsDriver.run_test = run_test

    random.seed(settings["seed"])
    np.random.seed(settings["seed"])
    recorder = QueryRecorder(
        settings["subject"],
        settings["seed"],
        online_rate=settings["online_rate"],
        noise_seed=settings.get("noise_seed"),
        allowed_characters=settings.get("allowed_characters"),
    )
    original_ask = QuixbugsDriver.ask_human
    truth_cache: TrainingSet = {}

    def ask(driver, test_input, subject):
        raw = original_ask(driver, test_input, subject)
        x = tuple(test_input)
        truth = truth_cache.setdefault(x, Label.PASS if raw else Label.FAIL)
        if not recorder.active:
            return raw
        hit = x in {tuple(e["input"]) for e in recorder.events}
        answer = recorder.record(x, truth, hit)
        # Keep the original driver's cache consistent with the returned noisy answer.
        passing = driver._QuixbugsDriver__human_labelled_passing
        failing = driver._QuixbugsDriver__human_labelled_failing
        desired, other = (passing, failing) if answer is Label.PASS else (failing, passing)
        if test_input in other:
            other.remove(test_input)
        if test_input not in desired:
            desired.append(test_input)
        return answer is Label.PASS

    QuixbugsDriver.ask_human = ask

    original_minimize = DeltaMinimize.find_minimize_input

    def minimize(instance, failure_input):
        recorder.branch_count += 1
        recorder.branch_id = "initial" if recorder.branch_count == 0 else f"secondary-{recorder.branch_count}"
        recorder.branch_fmin = None
        previous = recorder.stage
        recorder.stage = "delta_debugging"
        start = len(recorder.provenance)
        result = original_minimize(instance, failure_input)
        recorder.minimized(result[0], start)
        recorder.stage = previous
        return result

    DeltaMinimize.find_minimize_input = minimize

    def stage_wrapper(original, stage):
        @functools.wraps(original)
        def wrapped(*args, **kwargs):
            previous = recorder.stage
            recorder.stage = stage
            try:
                return original(*args, **kwargs)
            finally:
                recorder.stage = previous

        return wrapped

    for cls, name, stage in [
        (HSCFuzzer, "prefix_fuzz", "handling_special_cases"),
        (HSCFuzzer, "suffix_fuzz", "handling_special_cases"),
        (CharacterFuzz, "get_character_class", "character_class_finding"),
    ]:
        setattr(cls, name, stage_wrapper(getattr(cls, name), stage))

    def choose_seed(cases, failing_indexes, driver):
        fixed = settings.get("f")
        if fixed is None:
            return cases[np.random.choice(failing_indexes)]
        if driver.ask_human(fixed, settings["subject"]):
            raise InvalidEvidence("Configured initial f is not failing")
        for case in cases:
            if case[0] == fixed:
                return case
        return [fixed, driver.run_test(settings["subject"], *fixed, correct=True)]

    source_path = root / "QuixBugs_GE.py"
    original_source = source_path.read_text()
    source = instrument_source(original_source)
    source_path.write_text(source)  # Only the disposable working copy is modified.
    sys.argv = [
        str(source_path),
        "-s",
        settings["subject"],
        "-p",
        settings["benchmark"],
        "-i",
        str(settings["seed"]),
    ]
    namespace: dict[str, Any] = dict(
        __name__="__main__", __file__=str(source_path), sison_choose_seed=choose_seed, sison_recorder=recorder
    )
    exec(compile(source, str(source_path), "exec"), namespace)
    benchmark = Path(settings["benchmark"])
    tracked = {}
    for folder in ["python_programs", "correct_python_programs", "json_testcases"]:
        path = benchmark / folder / (settings["subject"] + (".json" if folder == "json_testcases" else ".py"))
        tracked[str(path.relative_to(benchmark))] = hashlib.sha256(path.read_bytes()).hexdigest()
    rev = subprocess.run(["git", "-C", str(benchmark), "rev-parse", "HEAD"], capture_output=True, text=True)
    identity = dict(commit=rev.stdout.strip() if rev.returncode == 0 else None, sha256=tracked)
    recorder.export(
        output,
        benchmark=str(benchmark),
        benchmark_identity=identity,
        run_id=settings["run_id"],
        settings={k: v for k, v in settings.items() if k != "working_copy"},
    )
    write_json(
        output / "complete_oracle.json", dump_parsers(namespace["parser_list"], namespace["multiple_inputs"])
    )
    write_json(
        output / "instrumentation.json",
        dict(
            source_file="QuixBugs_GE.py",
            original_sha256=hashlib.sha256(original_source.encode()).hexdigest(),
            patched_sha256=hashlib.sha256(source.encode()).hexdigest(),
        ),
    )
    # Predictions from the live upstream objects permit lossless-export verification.
    if recorder.codec is None:
        raise InvalidEvidence("Upstream did not begin learning")
    predictions = []
    for case in namespace["test_cases"]:
        x = tuple(case[0])
        predictions.append(
            dict(
                input=x,
                label="Pass"
                if namespace["evaluate_tcase"](namespace["parser_list"], recorder.codec.serialize(x))
                else "Fail",
            )
        )
    write_jsonl(output / "upstream_predictions.jsonl", predictions)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("settings", type=Path)
    args = parser.parse_args()
    run(read_json(args.settings))


if __name__ == "__main__":
    main()

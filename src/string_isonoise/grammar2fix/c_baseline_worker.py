"""One isolated, temporarily patched IntroClass/Codeflaws Grammar2Fix GE run.

Runs original upstream source (with three audit-only instrumentation anchors)
in a disposable working copy. No changes to the frozen detection algorithm.
"""

from __future__ import annotations

import argparse
import functools
import hashlib
import os
from pathlib import Path
import random
import subprocess
import sys
from typing import Any

import numpy as np

from ..exceptions import InvalidEvidence, UpstreamError, OracleExecutionTimeout
from ..io import read_json, write_json, write_jsonl
from ..models import Label
from ..oracle.c_trusted_oracle import CProgramTrustedOracle, resolve_c_subject, c_test_cases
from .complete_oracle import dump_parsers
from .query_recorder import QueryRecorder


_DRIVERS = {
    "IntroClass": ("Introclass_GE.py", "i_driver", "IntroClassDriver"),
    "Codeflaws": ("Codeflaws_GE.py", "c_driver", "CodeflawsDriver"),
}


def instrument_c_source(source: str, family: str) -> str:
    if family not in _DRIVERS:
        raise UpstreamError(f"Not a C Grammar2Fix driver: {family}")
    _, variable, _ = _DRIVERS[family]
    anchors = {
        "trainer_test_suite=[test_cases[np.random.choice(failing_indexes)]]": "trainer_test_suite=[sison_choose_seed(test_cases, failing_indexes)]",
        f"{variable}.set_human_labelled_zero()\n\nddmin=": f"{variable}.set_human_labelled_zero()\nsison_recorder.begin(trainer_test_suite[0][0])\n\nddmin=",
        f"{variable}.set_human_labelled_zero()\n\npredicted_labels=[]": f"sison_recorder.active=False\n{variable}.set_human_labelled_zero()\n\npredicted_labels=[]",
    }
    for old, new in anchors.items():
        if source.count(old) != 1:
            raise UpstreamError(f"Upstream {family} instrumentation anchor changed: {old!r}")
        source = source.replace(old, new)
    return source


def run(settings: dict) -> None:
    family, subject = settings["benchmark_type"], settings["subject"]
    source_file, variable, cls_name = _DRIVERS[family]
    work, output = Path(settings["working_copy"]), Path(settings["output"])
    spec = resolve_c_subject(
        family, Path(settings["benchmark"]), subject, build_root=settings.get("c_build_root"),
        kill_grace_seconds=settings.get("c_kill_grace_seconds", 0.1)
    )
    oracle = CProgramTrustedOracle(spec, timeout_seconds=settings["oracle_timeout"])
    os.chdir(work)
    sys.path[:0] = [str(work), str(work / "DFA_Grammar"), str(work / "Drivers"), str(work / "Utils")]
    if family == "IntroClass":
        from Drivers.IntroClassDriver import IntroClassDriver as Driver
    else:
        from Drivers.CodeflawsDriver import CodeflawsDriver as Driver
    from Utils.DeltaMinimize import DeltaMinimize
    from Utils.HSCFuzzer import HSCFuzzer
    from Utils.CharacterFuzz import CharacterFuzz

    random.seed(settings["seed"])
    np.random.seed(settings["seed"])
    recorder = QueryRecorder(
        subject,
        settings["seed"],
        online_rate=settings["online_rate"],
        noise_seed=settings.get("noise_seed"),
        allowed_characters=settings.get("allowed_characters"),
    )
    truth_cache: dict[tuple[str, ...], Label] = {}

    def execute(role, x):
        try:
            return oracle.run(role, x)
        except (OracleExecutionTimeout, UpstreamError) as exc:
            record = (
                exc.as_record()
                if isinstance(exc, OracleExecutionTimeout)
                else dict(
                    outcome=type(exc).__name__,
                    reason=str(exc),
                    subject=subject,
                    implementation_role=role,
                    input=x,
                )
            )
            stage = (
                recorder.stage if recorder.active else ("pre_scan" if recorder.f is None else "evaluation")
            )
            write_json(output / "execution_failure.json", dict(record, learning_stage=stage))
            raise

    def trusted_label(x):
        return Label.PASS if execute("buggy", x) == execute("golden", x) else Label.FAIL

    def run_codeflaws(driver, bug_folder, test_input, correct=False):
        if bug_folder != subject:
            raise UpstreamError(f"Unexpected Codeflaws subject {bug_folder}")
        return execute("golden" if correct else "buggy", (test_input,))

    def run_introclass(driver, program, test_input):
        path = Path(program).resolve()
        if path not in {
            spec.buggy_source.with_suffix("").resolve(),
            spec.golden_source.with_suffix("").resolve(),
        }:
            raise UpstreamError(f"Unexpected IntroClass program: {program}")
        return execute(
            "golden" if path == spec.golden_source.with_suffix("").resolve() else "buggy", (test_input,)
        )

    Driver.run_test = run_introclass if family == "IntroClass" else run_codeflaws
    # Preserve original file-selection/content conventions; replace filesystem
    # enumeration order with sorted names so a seed has a reproducible meaning.
    Driver.get_test_cases = lambda driver, *args: c_test_cases(spec)
    private = f"_{cls_name}__"

    def ask(driver, test_input, identifier):
        x = tuple(test_input)
        if identifier not in (
            {subject} if family == "Codeflaws" else {str(spec.buggy_source.with_suffix(""))}
        ):
            raise UpstreamError(f"Unexpected {family} oracle identifier {identifier!r}")
        if x not in truth_cache:
            truth_cache[x] = trusted_label(x)
        truth = truth_cache[x]
        # The original driver counts only cache misses since its most recent
        # set_human_labelled_zero(). Keep that accounting intact even though
        # trusted execution is delegated to the bounded standalone oracle.
        passing = getattr(driver, private + "human_labelled_passing")
        failing = getattr(driver, private + "human_labelled_failing")
        original_cache_hit = list(x) in passing or list(x) in failing
        if not original_cache_hit:
            counter = private + "n_human_labelled"
            setattr(driver, counter, getattr(driver, counter) + 1)
        if recorder.active:
            hit = any(tuple(e["input"]) == x for e in recorder.events)
            answer = recorder.record(x, truth, hit)
        else:
            answer = truth
        # Return the stored potentially noisy answer on repeat learning calls.
        desired, other = (passing, failing) if answer is Label.PASS else (failing, passing)
        if list(x) in other:
            other.remove(list(x))
        if list(x) not in desired:
            desired.append(list(x))
        return answer is Label.PASS

    Driver.ask_human = ask
    original_minimize = DeltaMinimize.find_minimize_input

    def minimize(instance, failing):
        recorder.branch_count += 1
        recorder.branch_id = "initial" if recorder.branch_count == 0 else f"secondary-{recorder.branch_count}"
        recorder.branch_fmin = None
        previous = recorder.stage
        recorder.stage = "delta_debugging"
        start = len(recorder.provenance)
        try:
            result = original_minimize(instance, failing)
        finally:
            recorder.stage = previous
        recorder.minimized(result[0], start)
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

    def choose_seed(cases, failing_indexes):
        fixed = settings.get("f")
        if fixed is None:
            return cases[np.random.choice(failing_indexes)]
        fixed = tuple(fixed)
        if trusted_label(fixed) is not Label.FAIL:
            raise InvalidEvidence("Configured initial f does not fail the trusted C oracle")
        for case in cases:
            if tuple(case[0]) == fixed:
                return case
        return [list(fixed), execute("buggy", fixed)]

    source_path = work / source_file
    original_source = source_path.read_text()
    patched = instrument_c_source(original_source, family)
    source_path.write_text(patched)
    if family == "IntroClass":
        sys.argv = [
            str(source_path),
            "-s",
            str(spec.buggy_source.parent),
            "-g",
            str(spec.golden_source.parent),
            "-i",
            str(settings["seed"]),
        ]
    else:
        sys.argv = [str(source_path), "-s", subject, "-p", str(spec.root), "-i", str(settings["seed"])]
    namespace: dict[str, Any] = dict(
        __name__="__main__", __file__=str(source_path), sison_choose_seed=choose_seed, sison_recorder=recorder
    )
    try:
        exec(compile(patched, str(source_path), "exec"), namespace)
    except (Exception, SystemExit) as exc:
        # Preserve failed learning evidence for audit, never as a complete dataset.
        write_jsonl(output / "partial_queries.jsonl", recorder.events)
        write_jsonl(output / "partial_provenance.jsonl", recorder.provenance)
        write_json(
            output / "failure.json",
            dict(
                outcome=type(exc).__name__,
                reason=str(exc),
                stage=recorder.stage,
                branch_id=recorder.branch_id,
                subject=subject,
            ),
        )
        raise
    if recorder.codec is None:
        raise InvalidEvidence(f"{family} learning stage did not start")
    rev = subprocess.run(["git", "-C", str(spec.root), "rev-parse", "HEAD"], capture_output=True, text=True)
    identity = spec.identity()
    identity["commit"] = rev.stdout.strip() if rev.returncode == 0 else None
    recorder.export(
        output,
        benchmark=str(spec.root),
        benchmark_identity=identity,
        run_id=settings["run_id"],
        settings={k: v for k, v in settings.items() if k != "working_copy"},
    )
    write_json(
        output / "complete_oracle.json", dump_parsers(namespace["parser_list"], namespace["multiple_inputs"])
    )
    write_json(
        output / "instrumentation.json",
        {
            "source_file": source_file,
            "original_sha256": hashlib.sha256(original_source.encode()).hexdigest(),
            "patched_sha256": hashlib.sha256(patched.encode()).hexdigest(),
            "test_order": "sorted_filename",
            "execution_semantics": "GNU echo; UTF-8 stdout equality; execution errors abort; isolated cwd",
        },
    )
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
    run(read_json(parser.parse_args().settings))


if __name__ == "__main__":
    main()

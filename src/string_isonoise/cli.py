"""CLI entry points. Scientific defaults deliberately absent."""

import argparse
import json
import logging
import os
from pathlib import Path
from .configuration import load_config, validate_subjects, benchmark_path
from .exceptions import StringISONOISEError, ConfigurationError
from .io import read_json, write_json, write_jsonl, evidence_rows, json_value


def parser():
    p = argparse.ArgumentParser(description="String-ISONOISE reproducible research tooling")
    sub = p.add_subparsers(dest="command", required=True)
    paths = sub.add_parser("diagnose-lcs-paths", help="Steps 5/6 from saved clean LCS artifacts only")
    paths.add_argument("--source", type=Path, required=True)
    paths.add_argument("--output", type=Path, required=True)
    diagnostic = sub.add_parser(
        "diagnose-clean-detection", help="All four subjects; development evidence only"
    )
    diagnostic.add_argument("--subjects", type=Path, default=Path("config/subjects.yaml"))
    diagnostic.add_argument("--benchmark", type=Path)
    diagnostic.add_argument("--seed", type=int, required=True)
    diagnostic.add_argument("--grammar2fix-timeout", type=float, required=True)
    diagnostic.add_argument("--oracle-timeout", type=float, required=True)
    diagnostic.add_argument("--output", type=Path, required=True)
    export = sub.add_parser("export-evidence", help="One full sequential pinned Grammar2Fix clean run")
    export.add_argument("--subject", required=True)
    export.add_argument(
        "--benchmark-type",
        choices=["QuixBugs", "IntroClass", "Codeflaws"],
        help="Required for C subjects unless provided by --subjects",
    )
    export.add_argument(
        "--oracle-timeout-seconds", type=float, help="Required execution timeout for C program oracle"
    )
    export.add_argument("--build-root", type=Path)
    export.add_argument("--benchmark", type=Path)
    export.add_argument("--output", type=Path, required=True)
    export.add_argument("--seed", type=int, required=True)
    export.add_argument("--run-id", required=True)
    export.add_argument("--timeout-seconds", type=float, required=True)
    export.add_argument(
        "--f-json", help="Explicit initial failing input as a JSON array of string components"
    )
    export.add_argument("--subjects", type=Path, help="Optional subject config for fixed_f/representation")
    build = sub.add_parser(
        "build-c-subject", help="Explicitly compile one existing C subject; never automatic"
    )
    build.add_argument("--benchmark-type", choices=["IntroClass", "Codeflaws"], required=True)
    build.add_argument("--benchmark", type=Path, required=True)
    build.add_argument("--subject", required=True)
    build.add_argument("--compiler", default="gcc")
    build.add_argument("--build-root", type=Path)
    build.add_argument("--compile-timeout-seconds", type=float, default=120)
    inspect = sub.add_parser(
        "check-c-subject", help="Verify C source, binaries and tests without executing code"
    )
    inspect.add_argument("--benchmark-type", choices=["IntroClass", "Codeflaws"], required=True)
    inspect.add_argument("--benchmark", type=Path, required=True)
    inspect.add_argument("--subject", required=True)
    inspect.add_argument("--build-root", type=Path)
    validation = sub.add_parser("validate-clean")
    validation.add_argument("--evidence", type=Path, required=True)
    validation.add_argument("--validation", type=Path)
    validation.add_argument("--benchmark", type=Path)
    validation.add_argument("--build-root", type=Path)
    validation.add_argument("--config", type=Path, default=Path("config/pilot.yaml"))
    validation.add_argument("--subjects", type=Path, default=Path("config/subjects.yaml"))
    validation.add_argument("--mode", choices=["pilot", "final"], default="pilot")
    validation.add_argument("--output", type=Path, required=True)
    for command in [
        "select-parameters",
        "evaluate-detection",
        "evaluate-query-efficiency",
        "evaluate-oracle-recovery",
        "run-all",
        "evaluate-grammar2fix-noise-impact",
    ]:
        c = sub.add_parser(command)
        c.add_argument("--subjects", type=Path, default=Path("config/subjects.yaml"))
        c.add_argument(
            "--config",
            type=Path,
            default=Path("config/pilot.yaml" if command == "select-parameters" else "config/experiment.yaml"),
        )
        if command == "evaluate-grammar2fix-noise-impact":
            c.add_argument("--group", choices=["pilot", "final"], required=True)
    demo = sub.add_parser("demo", help="Synthetic implementation demonstration, never research performance")
    demo.add_argument("--output", type=Path, required=True)
    demo.add_argument("--seed", type=int, required=True)
    demo.add_argument("--N", type=int, required=True)
    demo.add_argument("--D", type=int, required=True)
    worker = sub.add_parser("_unit", help=argparse.SUPPRESS)
    worker.add_argument("settings", type=Path)
    return p


def dispatch(args):
    if args.command == "diagnose-lcs-paths":
        from .evaluation.clean_diagnostics import run_lcs_path_diagnosis

        return run_lcs_path_diagnosis(args.source, args.output)
    if args.command == "diagnose-clean-detection":
        from .evaluation.clean_diagnostics import run_campaign, summary_table

        subjects = validate_subjects(load_config(args.subjects))
        benchmark = args.benchmark or benchmark_path(subjects)
        result = run_campaign(
            subjects, benchmark, args.output, args.seed, args.grammar2fix_timeout, args.oracle_timeout
        )
        print(summary_table(result))
        return dict(
            kind=result["kind"],
            output=str(args.output),
            outcomes={r["subject"]: r["outcome"] for r in result["subjects"]},
        )
    if args.command in {"build-c-subject", "check-c-subject"}:
        from .oracle.c_trusted_oracle import resolve_c_subject, build_c_subject, c_validation_inputs

        spec = resolve_c_subject(
            args.benchmark_type,
            args.benchmark,
            args.subject,
            require_binaries=args.command != "build-c-subject",
            build_root=args.build_root,
        )
        if args.command == "build-c-subject":
            return dict(
                outcome="compiled",
                identity=build_c_subject(
                    spec, compiler=args.compiler, timeout_seconds=args.compile_timeout_seconds
                ),
                validation_inputs=len(c_validation_inputs(spec)),
            )
        return dict(
            outcome="verified", identity=spec.identity(), validation_inputs=len(c_validation_inputs(spec))
        )
    if args.command == "export-evidence":
        from .grammar2fix.baseline import export_evidence

        f = tuple(json.loads(args.f_json)) if args.f_json else None
        benchmark = args.benchmark
        allowed_characters = None
        family = args.benchmark_type
        c_build_root = args.build_root
        if args.subjects:
            config = validate_subjects(load_config(args.subjects))
            if family is not None and family != config["benchmark_type"]:
                raise ConfigurationError("CLI benchmark type and subjects config disagree")
            family = config["benchmark_type"]
            c_build_root = c_build_root or config.get("c_build_root")
            entry = config["candidate_subjects"][args.subject]
            allowed_characters = entry.get("allowed_characters")
            if f is None and entry.get("fixed_f") is not None:
                f = tuple(entry["fixed_f"])
            benchmark = benchmark or benchmark_path(config)
        family = family or "QuixBugs"
        env = {"QuixBugs": "QUIXBUGS_PATH", "IntroClass": "INTROCLASS_PATH", "Codeflaws": "CODEFLAWS_PATH"}[
            family
        ]
        benchmark = benchmark or (Path(os.environ[env]) if env in os.environ else None)
        if benchmark is None:
            raise ConfigurationError(f"Supply --benchmark or {env}")
        output = export_evidence(
            subject=args.subject,
            benchmark=benchmark,
            output=args.output,
            seed=args.seed,
            run_id=args.run_id,
            timeout=args.timeout_seconds,
            f=f,
            allowed_characters=allowed_characters,
            benchmark_type=family,
            c_build_root=c_build_root,
            oracle_timeout=args.oracle_timeout_seconds,
        )
        return dict(outcome="exported", path=str(output))
    if args.command == "validate-clean":
        from .grammar2fix.evidence_loader import load_evidence
        from .evaluation.clean_validation import validate_clean
        from .experiment.runner import validation_suite

        e = load_evidence(args.evidence)
        config = load_config(args.config)
        if args.mode == "final":
            from .configuration import validate_final
            from .experiment.runner import check_frozen

            subjects = validate_subjects(load_config(args.subjects), "final")
            validate_final(config)
            check_frozen(subjects, config)
            if e.metadata["subject"] not in subjects["final_subjects"]:
                raise ConfigurationError("Final validation subject is not in the final allocation")
        family = e.metadata.get("benchmark_type", "QuixBugs")
        env = {"QuixBugs": "QUIXBUGS_PATH", "IntroClass": "INTROCLASS_PATH", "Codeflaws": "CODEFLAWS_PATH"}[
            family
        ]
        benchmark = args.benchmark or Path(os.environ.get(env, e.metadata["benchmark_path"]))
        validation = validation_suite(
            benchmark,
            e.metadata["subject"],
            args.validation,
            execution_timeout=config.get("oracle_execution_timeout_seconds"),
            **(
                {}
                if e.metadata.get("benchmark_type", "QuixBugs") == "QuixBugs"
                else {
                    "benchmark_type": e.metadata["benchmark_type"],
                    "c_build_root": args.build_root
                    or config.get("c_build_root")
                    or e.manifest.get("settings", {}).get("c_build_root"),
                }
            ),
        )
        result, suite = validate_clean(
            e.T, e.context, validation, config.get("clean_acceptance"), final=args.mode == "final"
        )
        result.update(seed=e.metadata["run_seed"], subject=e.metadata["subject"], run_id=e.metadata["run_id"])
        write_json(args.output, result)
        write_jsonl(args.output.with_suffix(".validation.jsonl"), evidence_rows(suite))
        return result
    if args.command == "demo":
        from random import Random
        from .core.context import Grammar2FixContext
        from .models import Label, LabelledTest
        from .core.algorithm import string_isonoise

        clean = {("aa",): Label.FAIL, ("a",): Label.FAIL, ("b",): Label.PASS, ("c",): Label.PASS}
        noisy = {**clean, ("b",): Label.FAIL}
        context = Grammar2FixContext.from_input(("aa",), "a")
        run = string_isonoise(
            noisy,
            LabelledTest(context.f, Label.FAIL),
            args.D,
            args.N,
            clean.__getitem__,
            context,
            Random(args.seed),
        )
        result = dict(
            kind="synthetic_implementation_demo_not_research_result",
            seed=args.seed,
            N=args.N,
            D=args.D,
            T=evidence_rows(run.T),
            C=run.C,
            QR=run.QR,
            status=run.status,
            trace=run.trace,
        )
        write_json(args.output, result)
        return dict(outcome="synthetic_demo_saved", path=str(args.output), QR=run.QR, status=run.status)
    if args.command == "_unit":
        from .experiment.runner import execute_unit

        return execute_unit(read_json(args.settings))
    subjects = load_config(args.subjects)
    config = load_config(args.config)
    if args.command == "select-parameters":
        from .experiment.runner import run_pilot

        return run_pilot(subjects, config)
    if args.command == "evaluate-grammar2fix-noise-impact":
        from .experiment.rq1 import run_rq1

        results = run_rq1(subjects, config, args.group)
    else:
        from .experiment.runner import run_final

        # The three metric views share the identical cached unit execution/artifacts.
        results = run_final(subjects, config)
    return dict(
        units=len(results),
        outcomes=[r["outcome"] for r in results],
        output=config["output"]
        if args.command != "evaluate-grammar2fix-noise-impact"
        else config["rq1"]["output"],
    )


def main(argv=None):
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parser().parse_args(argv)
    try:
        value = dispatch(args)
    except (StringISONOISEError, FileNotFoundError, ValueError, KeyError) as exc:
        logging.error("%s: %s", type(exc).__name__, exc)
        raise SystemExit(2) from exc
    print(json.dumps(json_value(value), indent=2))


if __name__ == "__main__":
    main()

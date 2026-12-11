"""RQ1 full OG experiment, independent of Algorithms 1/2 and detection learner."""

from random import Random
from ..configuration import validate_subjects, benchmark_path, required, resolve_path, validate_rq1_timeouts
from ..exceptions import ConfigurationError, UpstreamError, UnsuitableValidation, OracleExecutionTimeout
from ..io import read_json, write_json, read_labels, write_jsonl, evidence_rows
from ..models import Label
from ..randomness import derive_seed
from ..grammar2fix.baseline import export_evidence
from ..grammar2fix.evidence_loader import load_evidence
from ..grammar2fix.complete_oracle import CompleteOracle
from ..grammar2fix.serialization import Serialization
from ..evaluation.clean_validation import held_out
from ..evaluation.recovery_metrics import evaluate_oracle
from .runner import validation_suite, experiment_manifest, prepare_output

SAMPLING = "bernoulli_first_unique_learning_input_cached"


def run_rq1(subjects, config, group):
    validate_subjects(subjects, group)
    spec = required(config, "rq1")
    if required(spec, "online_sampling") != SAMPLING:
        raise ConfigurationError(f"Supported explicitly selected RQ1 sampling: {SAMPLING}")
    seeds = required(spec, "seeds")
    rates = required(spec, "rates")
    timeout, oracle_timeout = validate_rq1_timeouts(spec)
    if any(type(s) is not int or not 0 <= s < 2**32 for s in seeds) or len(set(seeds)) != len(seeds):
        raise ConfigurationError("RQ1 seeds must be distinct uint32 values")
    if any(not 0 < r <= 1 for r in rates) or timeout <= 0:
        raise ConfigurationError("RQ1 requires rates in (0,1] and positive timeout")
    benchmark = benchmark_path(subjects)
    output = resolve_path(spec["output"])
    prepare_output(output, experiment_manifest(subjects, config, "RQ1-" + group))
    results = []
    extra_validation = (
        {}
        if subjects["benchmark_type"] == "QuixBugs"
        else {"benchmark_type": subjects["benchmark_type"], "c_build_root": subjects.get("c_build_root")}
    )
    extra_export = (
        {}
        if subjects["benchmark_type"] == "QuixBugs"
        else {
            "benchmark_type": subjects["benchmark_type"],
            "oracle_timeout": oracle_timeout,
            "c_build_root": subjects.get("c_build_root"),
        }
    )
    for subject in subjects[group + "_subjects"]:
        representation = subjects["candidate_subjects"][subject]
        codec = Serialization(representation["arity"], representation.get("allowed_characters"))
        try:
            benchmark_labels = validation_suite(
                benchmark, subject, execution_timeout=oracle_timeout, **extra_validation
            )
        except (OracleExecutionTimeout, UpstreamError, ConfigurationError) as exc:
            for seed in seeds:
                for rate in rates:
                    failure = (
                        exc.as_record()
                        if isinstance(exc, OracleExecutionTimeout)
                        else dict(outcome=type(exc).__name__, reason=str(exc), subject=subject)
                    )
                    result = dict(seed=seed, rate=rate, stage="initial_failing_discovery", **failure)
                    write_json(output / subject / str(seed) / str(rate) / "failure.json", result)
                    results.append(result)
            continue
        known_failing = sorted(x for x, y in benchmark_labels.items() if y is Label.FAIL)
        validation_labels = None
        for seed in seeds:
            fixed = representation.get("fixed_f")
            if fixed is None and not known_failing:
                raise ConfigurationError(f"No known failing initial input for {subject}")
            f = tuple(fixed) if fixed is not None else Random(seed).choice(known_failing)
            codec.serialize(f)
            root = output / subject / str(seed)
            try:
                clean_dir = export_evidence(
                    subject=subject,
                    **extra_export,
                    benchmark=benchmark,
                    output=root / "clean",
                    seed=seed,
                    run_id=f"rq1-{seed}-clean",
                    timeout=timeout,
                    allowed_characters=representation.get("allowed_characters"),
                    f=f,
                )
            except UpstreamError as exc:
                result = dict(
                    subject=subject, seed=seed, f=f, outcome="clean_upstream_failure", reason=str(exc)
                )
                write_json(root / "failure.json", result)
                results.append(result)
                continue
            clean = load_evidence(clean_dir)
            clean_OG = CompleteOracle(read_json(clean_dir / "complete_oracle.json"), codec)
            for rate in rates:
                noise_seed = derive_seed(seed, "rq1-online", subject, rate)
                pair = root / str(rate)
                result = dict(
                    subject=subject,
                    seed=seed,
                    noise_seed=noise_seed,
                    rate=rate,
                    f=f,
                    oracle_kind="OG_complete_Grammar2Fix",
                    online_sampling=SAMPLING,
                )
                try:
                    noisy_dir = export_evidence(
                        subject=subject,
                        **extra_export,
                        benchmark=benchmark,
                        output=pair / "noisy",
                        seed=seed,
                        run_id=f"rq1-{seed}-{rate}",
                        timeout=timeout,
                        allowed_characters=representation.get("allowed_characters"),
                        f=f,
                        online_rate=rate,
                        noise_seed=noise_seed,
                    )
                    noisy_meta = read_json(noisy_dir / "context.json")
                    if tuple(noisy_meta["f"]) != clean.context.f:
                        raise AssertionError("RQ1 initial f differs across conditions")
                    noisy_T = read_labels(noisy_dir / "evidence.jsonl")
                    if validation_labels is None:
                        validation_labels = validation_suite(
                            benchmark,
                            subject,
                            representation.get("validation"),
                            execution_timeout=oracle_timeout,
                            **extra_validation,
                        )
                    suite = held_out(validation_labels, set(clean.T) | set(noisy_T))
                    write_jsonl(pair / "validation.jsonl", evidence_rows(suite))
                    noisy_OG = CompleteOracle(read_json(noisy_dir / "complete_oracle.json"), codec)
                    result.update(
                        outcome="completed",
                        clean=evaluate_oracle(clean_OG, suite),
                        noisy=evaluate_oracle(noisy_OG, suite),
                        online_noise=read_json(noisy_dir / "manifest.json"),
                    )
                except (UpstreamError, UnsuitableValidation, OracleExecutionTimeout) as exc:
                    result.update(outcome=type(exc).__name__, reason=str(exc))
                    if isinstance(exc, OracleExecutionTimeout):
                        result.update(exc.as_record())
                if result["outcome"] == "OracleExecutionTimeout":
                    result["stage"] = "held_out_validation"
                write_json(pair / "comparison.json", result)
                results.append(result)
    write_json(output / "summaries" / "comparisons.json", results)
    return results

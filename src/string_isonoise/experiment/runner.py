from __future__ import annotations
from pathlib import Path
import hashlib
import itertools
import json
import logging
import os
import subprocess
import sys
import time
from .. import GRAMMAR2FIX_COMMIT, ISONOISE_COMMIT
from .. import runtime_environment
from ..configuration import (
    load_config,
    validate_subjects,
    validate_final,
    validate_pilot,
    benchmark_path,
    resolve_path,
    required,
)
from ..exceptions import (
    ConfigurationError,
    InfeasibleNoise,
    MutationSpaceExhausted,
    UnsuitableValidation,
    OracleExecutionTimeout,
    UpstreamError,
)
from ..io import read_json, write_json, read_labels, write_jsonl, evidence_rows, evidence_digest, json_value
from ..models import Label, LabelledTest, training_set, TrainingSet
from ..randomness import derive_seed, rng_for
from ..grammar2fix.evidence_loader import load_evidence
from ..grammar2fix.dfa_adapter import verify_upstream
from ..core.context import Grammar2FixContext
from ..core.algorithm import string_isonoise
from ..core.detection_oracle import build_detection_oracle, detection_learner_metadata
from ..oracle.trusted_oracle import (
    QuixBugsOracle, UnitDeadline, UnitDeadlineExceeded, validate_execution_timeout,
)
from ..oracle.c_trusted_oracle import CProgramTrustedOracle, resolve_c_subject, c_validation_inputs
from ..evaluation.clean_validation import validate_clean
from ..evaluation.recovery_metrics import evaluate_oracle
from ..evaluation.detection_metrics import precision_recall_f1, predicted_noisy_set
from ..evaluation.query_metrics import query_metrics
from .noise_injection import plan_noise, apply_manifest, load_manifest, save_manifest
from .random_relabelling import random_relabelling
from .full_relabelling import full_relabelling
from .no_correction import no_correction

log = logging.getLogger(__name__)

REVISED_TIMEOUT_EXECUTION_IDENTITY = "stage5-revised-benchmark-timeout-900-v2"
REVISED_TIMEOUT_PROTOCOL_VERSION = "uncapped-query-matched-benchmark-timeout-v2"
REVISED_ORACLE_TIMEOUT_SECONDS = {"QuixBugs": None, "IntroClass": 2, "Codeflaws": 2}
_STAGE5_ROOT = Path(__file__).resolve().parents[3]
_STAGE5_SUBJECTS = _STAGE5_ROOT / "config/subjects_stage5_g2f600_pilot.yaml"
_STAGE5_HANDOFF = _STAGE5_ROOT / "results/stage4/final-audit-g2f600/corpus/stage5-handoff.json"
_HISTORICAL_C_WATCHDOG = {
    "watchdog_path": "/usr/bin/timeout",
    "watchdog_sha256": "f84e76ea4da1e0c4e92254bd0d7dccdabe2c8b3098e734f27997dae3ee5d8e02",
}


def unit_oracle_timeout(settings):
    """Enforce revised family limits even for a direct unit-worker invocation."""
    value = settings["oracle_execution_timeout_seconds"]
    revised = (settings.get("execution_identity") == REVISED_TIMEOUT_EXECUTION_IDENTITY or
               settings.get("protocol_version") == REVISED_TIMEOUT_PROTOCOL_VERSION)
    if revised:
        if not (
            settings.get("execution_identity") == REVISED_TIMEOUT_EXECUTION_IDENTITY
            and settings.get("protocol_version") == REVISED_TIMEOUT_PROTOCOL_VERSION
            and settings.get("whole_unit_timeout_seconds") == 900
            and settings.get("audited_unit") is True
        ):
            raise ConfigurationError("No individual oracle timeout requires the revised audited QuixBugs protocol")
        family = settings.get("benchmark_type")
        if family not in REVISED_ORACLE_TIMEOUT_SECONDS or (
            (value is not None) if family == "QuixBugs" else
            (type(value) is not int or value != REVISED_ORACLE_TIMEOUT_SECONDS[family])
        ):
            raise ConfigurationError("Revised individual executable timeout differs from benchmark policy")
        if family != "QuixBugs" and (type(settings.get("c_kill_grace_seconds")) is not int or
                                     settings["c_kill_grace_seconds"] != 2):
            raise ConfigurationError("Revised C kill grace must remain 2 seconds")
        return None if value is None else validate_execution_timeout(value)
    return validate_execution_timeout(value)


def fingerprint(value):
    return hashlib.sha256(json.dumps(json_value(value), sort_keys=True).encode()).hexdigest()


def source_identity():
    root = Path(__file__).resolve().parents[1]
    return fingerprint(
        {
            str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob("*.py"))
        }
    )


def validation_suite(
    benchmark: Path,
    subject: str,
    path: str | Path | None = None,
    *,
    execution_timeout: float | None = None,
    benchmark_type: str = "QuixBugs",
    c_build_root: Path | str | None = None,
    c_kill_grace_seconds: float = 0.1,
    allow_no_quixbugs_timeout: bool = False,
    unit_deadline: UnitDeadline | None = None,
) -> TrainingSet:
    if path:
        return read_labels(resolve_path(path))
    timeout = (None if allow_no_quixbugs_timeout and benchmark_type == "QuixBugs"
               and execution_timeout is None else validate_execution_timeout(execution_timeout))
    if benchmark_type == "QuixBugs":
        deadline_arg = {} if unit_deadline is None else {"unit_deadline": unit_deadline}
        HR = QuixBugsOracle(benchmark, subject, timeout_seconds=timeout, **deadline_arg)
        inputs = []
        for line in (benchmark / "json_testcases" / f"{subject}.json").read_text().splitlines():
            args, _ = json.loads(line)
            inputs.append(tuple(args) if isinstance(args, list) else (args,))
    else:
        spec = resolve_c_subject(benchmark_type, benchmark, subject, build_root=c_build_root,
                                 kill_grace_seconds=c_kill_grace_seconds)
        HR = CProgramTrustedOracle(spec, timeout_seconds=timeout)
        inputs = c_validation_inputs(spec)
    return training_set([LabelledTest(x, HR(x)) for x in inputs])


def _verify_frozen_stage5_c_evidence(settings, evidence, spec):
    """Bind the ten development C records to their original audited uutils runs."""
    from ..stage4.common import digest

    def require(value, reason):
        if not value:
            raise ConfigurationError(reason)

    subjects = load_config(_STAGE5_SUBJECTS)
    handoff_sha = digest(_STAGE5_HANDOFF)
    key = settings.get("subject_key")
    require(key in subjects["pilot_subjects"] and key not in subjects["final_subjects"] and
            key.startswith(("codeflaws:", "introclass:")), "C evidence is outside revised Stage 5 development")
    require(Path(subjects["stage4_handoff"]).resolve() == _STAGE5_HANDOFF and
            subjects["stage4_handoff_sha256"] == settings.get("stage4_handoff_sha256") == handoff_sha,
            "Frozen Stage 4 handoff identity differs")
    entries = read_json(_STAGE5_HANDOFF)
    matches = [entry for entry in entries
               if entry["benchmark"] + ":" + entry["subject_id"] == key]
    require(len(matches) == 1, "Frozen C evidence subject is missing or duplicated")
    entry = matches[0]
    require(entry["settings"] == subjects["subject_bindings"][key] and
            settings.get("subject") == entry["subject_id"] and
            settings.get("benchmark_type") == entry["settings"]["benchmark_type"] and
            Path(settings["evidence"]).resolve() == Path(entry["evidence"]).resolve() and
            Path(settings["benchmark"]).resolve() == Path(entry["settings"]["benchmark"]).resolve() and
            settings.get("c_build_root") == entry["settings"]["c_build_root"] and
            settings.get("c_kill_grace_seconds") == entry["settings"]["c_kill_grace_seconds"],
            "Frozen C evidence subject, path, or build binding differs")
    require(evidence.metadata["benchmark_identity"] == entry["source_reference_identity"] and
            Path(evidence.metadata["benchmark_path"]).resolve() == spec.root,
            "Historical C source/reference identity differs from audited handoff")
    saved_execution = evidence.metadata["benchmark_identity"].get("execution")
    require(isinstance(saved_execution, dict) and
            {name: saved_execution.get(name) for name in _HISTORICAL_C_WATCHDOG} ==
            _HISTORICAL_C_WATCHDOG, "Historical C uutils watchdog identity differs")
    completion_path = Path(entry["completion_manifest"])
    require(completion_path.resolve() == Path(entry["evidence"]).parent / "completion.json" and
            digest(completion_path) == entry["completion_sha256"],
            "Historical C completion identity differs")
    completion = read_json(completion_path)
    frozen_files = {name.removeprefix("evidence/"): value
                    for name, value in completion["artifacts"].items()
                    if name.startswith("evidence/")}
    evidence_path = Path(entry["evidence"])
    require(bool(frozen_files) and all(digest(evidence_path / name) == value
                                       for name, value in frozen_files.items()),
            "Historical C evidence file differs from completion manifest")
    expected_artifacts = {name: value for name, value in frozen_files.items()
                          if name.endswith((".json", ".jsonl"))}
    require(settings.get("evidence_artifacts") == expected_artifacts,
            "Historical C evidence manifest differs from frozen unit")
    audit_path = Path(entry["independent_audit"])
    audit = read_json(audit_path)
    receipt = read_json(audit_path.parent / "receipt.json")
    require(audit["outcome"] == "PASS" and
            audit["details"]["handoff"] == {k: v for k, v in entry.items() if k != "independent_audit"} and
            digest(audit_path) == receipt["result_sha256"] and
            digest(audit_path.parent / "execution.log") == receipt["log_sha256"],
            "Historical C independent audit identity differs")
    return saved_execution


def _load_training(settings, *, frozen_stage5_preflight=False):
    """Validate frozen evidence/build identities without querying validation labels."""
    evidence = load_evidence(Path(settings["evidence"]))
    if evidence.metadata["subject"] != settings["subject"]:
        raise ConfigurationError("Evidence subject differs from assigned subject")
    if evidence.metadata.get("benchmark_type", "QuixBugs") != settings.get("benchmark_type", "QuixBugs"):
        raise ConfigurationError("Evidence benchmark family differs from assigned family")
    benchmark = Path(settings["benchmark"])
    if settings.get("benchmark_type", "QuixBugs") != "QuixBugs":
        spec = resolve_c_subject(
            settings["benchmark_type"],
            benchmark,
            settings["subject"],
            build_root=settings.get("c_build_root"),
            kill_grace_seconds=settings.get("c_kill_grace_seconds", 0.1),
        )
        saved_build = evidence.metadata["benchmark_identity"].get("build")
        if saved_build != read_json(spec.build_dir / "build.json"):
            raise ConfigurationError("C build differs from the evidence build")
        revised = (settings.get("execution_identity") == REVISED_TIMEOUT_EXECUTION_IDENTITY or
                   settings.get("protocol_version") == REVISED_TIMEOUT_PROTOCOL_VERSION or
                   str(settings.get("unit_output", "")).startswith(
                       str(_STAGE5_ROOT / "results/stage5/g2f600/revised-benchmark-timeout-pilot")))
        if frozen_stage5_preflight or revised:
            historical_execution = _verify_frozen_stage5_c_evidence(settings, evidence, spec)
            if revised:
                if frozen_stage5_preflight:
                    raise ConfigurationError("Revised C execution cannot use historical preflight mode")
                revised_output = _STAGE5_ROOT / "results/stage5/g2f600/revised-benchmark-timeout-pilot"
                if (settings.get("execution_identity") != REVISED_TIMEOUT_EXECUTION_IDENTITY or
                    settings.get("protocol_version") != REVISED_TIMEOUT_PROTOCOL_VERSION or
                    settings.get("audited_unit") is not True or
                    settings.get("whole_unit_timeout_seconds") != 900 or
                    settings.get("source_sha256") != source_identity() or
                    not Path(settings.get("unit_output", "/")).resolve().is_relative_to(revised_output)):
                    raise ConfigurationError("Historical/live C exception is outside approved revised Stage 5 scope")
                from tools.stage5 import revised_timeout_900 as revised_timeout
                revised_timeout.require_p2_approval()
                revised_timeout.check_revised_settings(settings, revised_timeout.load_policy())
                live_execution = spec.identity()["execution"]
                from ..oracle.c_trusted_oracle import GNU_WATCHDOG, GNU_WATCHDOG_SHA256
                if (live_execution.get("watchdog_path") != str(GNU_WATCHDOG) or
                    live_execution.get("watchdog_sha256") != GNU_WATCHDOG_SHA256):
                    raise ConfigurationError("Live C watchdog is not the approved GNU executable")
                unrelated_fields = lambda execution: {
                    key: value for key, value in execution.items()
                    if key not in ("watchdog_path", "watchdog_sha256")
                }
                if unrelated_fields(historical_execution) != unrelated_fields(live_execution):
                    raise ConfigurationError("Unapproved C execution-environment difference")
        elif evidence.metadata["benchmark_identity"].get("execution") != spec.identity()["execution"]:
            raise ConfigurationError("C execution environment differs from evidence generation")
    for relative, digest in evidence.metadata["benchmark_identity"].get("sha256", {}).items():
        if hashlib.sha256((benchmark / relative).read_bytes()).hexdigest() != digest:
            raise ConfigurationError(f"Benchmark changed since evidence generation: {relative}")
    restriction = settings.get("representation", {})
    if len(evidence.context.f) != restriction.get("arity", len(evidence.context.f)):
        raise ConfigurationError("Evidence input arity differs from subject configuration")
    fixed = restriction.get("fixed_f")
    if fixed is not None and tuple(fixed) != evidence.context.f:
        raise ConfigurationError("Frozen f differs from configured fixed_f")
    context = Grammar2FixContext.from_input(
        evidence.context.f,
        evidence.context.fmin,
        restriction.get("allowed_characters")
        if restriction.get("allowed_characters") is not None
        else evidence.metadata.get("allowed_characters"),
    )
    for x in evidence.T:
        context.serialize(x)
    return evidence, context


def load_training(settings):
    return _load_training(settings)


def load_frozen_stage5_training_for_preflight(settings):
    """Read only the audited development evidence; never authorize live calls."""
    return _load_training(settings, frozen_stage5_preflight=True)


def load_unit(settings, *, unit_deadline: UnitDeadline | None = None):
    evidence, context = load_training(settings)
    benchmark = Path(settings["benchmark"])
    timeout = unit_oracle_timeout(settings)
    validation = validation_suite(
        benchmark,
        settings["subject"],
        settings.get("validation"),
        execution_timeout=timeout,
        benchmark_type=settings.get("benchmark_type", "QuixBugs"),
        c_build_root=settings.get("c_build_root"),
        c_kill_grace_seconds=settings.get("c_kill_grace_seconds", 0.1),
        allow_no_quixbugs_timeout=timeout is None,
        unit_deadline=unit_deadline,
    )
    for x in validation:
        context.serialize(x)
    return evidence, context, validation


def execute_unit(settings):
    """One fixed-input-set unit. Manifest truth goes only to metrics/baselines."""
    from ..stage5.noise_policy import check_if_revised
    check_if_revised(settings)
    if "B" in settings:
        raise ConfigurationError("Superseded capped unit cannot run under the uncapped protocol")
    oracle_timeout = unit_oracle_timeout(settings)
    unit_deadline = None
    if oracle_timeout is None:
        from .audited_unit import worker_deadline
        unit_deadline = worker_deadline()
    elif settings.get('audited_unit'):
        from .audited_unit import worker_supervisor
        worker_supervisor()
    started = time.perf_counter()
    output = Path(settings["unit_output"])
    seed = settings["seed"]
    manifest_subject = settings.get("subject_key", settings["subject"])
    result = dict(
        schema_version=1,
        seed=seed,
        settings=settings,
        configuration_sha256=fingerprint(settings),
        grammar2fix_commit=GRAMMAR2FIX_COMMIT,
        isonoise_reference_commit=ISONOISE_COMMIT,
        predicted_set_semantics=settings["predicted_set"],
    )
    try:
        evidence, context, validation = (load_unit(settings) if unit_deadline is None else
                                         load_unit(settings, unit_deadline=unit_deadline))
        gate, validation = validate_clean(
            evidence.T,
            context,
            validation,
            settings.get("clean_acceptance"),
            final=settings["mode"] == "final",
        )
        result["clean_validation"] = gate
        write_jsonl(output / "validation.jsonl", evidence_rows(validation))
        if not gate["accepted"]:
            result["outcome"] = "clean_validation_rejected"
            return result
        noise_seed = derive_seed(seed, "noise", evidence_digest(evidence.T), settings["rate"])
        noise_path = Path(settings["noise_manifests"]) / (
            fingerprint(
                [
                    manifest_subject,
                    evidence.metadata["run_id"],
                    evidence_digest(evidence.T),
                    settings["rate"],
                    noise_seed,
                ]
            )
            + ".json"
        )
        if noise_path.exists():
            manifest = load_manifest(noise_path)
            if (
                manifest.subject != manifest_subject
                or manifest.run_id != evidence.metadata["run_id"]
                or manifest.rate != settings["rate"]
                or manifest.seed != noise_seed
            ):
                raise InfeasibleNoise("Persisted manifest belongs to a different unit")
            noisy = apply_manifest(evidence.T, context, manifest)
        else:
            if settings.get("noise_rate_policy_sha256") is not None:
                raise InfeasibleNoise("Revised unit requires the preflighted saved noise manifest")
            manifest = plan_noise(
                evidence.T,
                context,
                subject=manifest_subject,
                run_id=evidence.metadata["run_id"],
                rate=settings["rate"],
                seed=noise_seed,
            )
            try:
                noisy = apply_manifest(evidence.T, context, manifest)
            except InfeasibleNoise as exc:
                attempted = json_value(manifest)
                attempted["number_applied"] = 0
                write_json(
                    output / "infeasible_noise.json",
                    dict(outcome="InfeasibleNoise", reason=str(exc), manifest=attempted),
                )
                raise
            save_manifest(noise_path, manifest)
        # Audit manifest persisted separately; it is never an Algorithm 1 argument.
        result.update(noise_manifest=str(noise_path), noise_seed=noise_seed)
        if settings.get("benchmark_type", "QuixBugs") == "QuixBugs":
            HR = QuixBugsOracle(
                Path(settings["benchmark"]),
                settings["subject"],
                timeout_seconds=oracle_timeout,
                **({} if unit_deadline is None else {"unit_deadline": unit_deadline}),
            )
        else:
            spec = resolve_c_subject(
                settings["benchmark_type"],
                Path(settings["benchmark"]),
                settings["subject"],
                build_root=settings.get("c_build_root"),
                kill_grace_seconds=settings.get("c_kill_grace_seconds", 0.1),
            )
            HR = CProgramTrustedOracle(spec, timeout_seconds=oracle_timeout)
        sison = string_isonoise(
            dict(noisy),
            LabelledTest(context.f, Label.FAIL),
            settings["D"],
            settings["N"],
            HR,
            context,
            rng_for(seed, "sison"),
        )
        random = random_relabelling(noisy, context, HR, sison.QR, rng_for(seed, "random"))
        if random.QR != sison.QR:
            raise AssertionError("Random query matching failed")
        suites = dict(
            NC=no_correction(noisy), RND=random.T, SISON=sison.T, FULL=full_relabelling(evidence.T, noisy)
        )
        if any(set(T) != set(evidence.T) for T in suites.values()):
            raise AssertionError("Fixed-T invariant violated")
        for name, T in suites.items():
            write_jsonl(output / (name + ".jsonl"), evidence_rows(T))
        write_json(output / "trace.json", sison.trace)
        write_json(output / "confirmed_noise.json", sison.C)
        write_json(output / "verified_cache.json", evidence_rows(sison.V))
        write_json(output / "random_selected.json", random.selected)
        predicted = predicted_noisy_set(sison, settings["predicted_set"])
        result.update(
            outcome="completed",
            algorithm_status=sison.status,
            detection=precision_recall_f1(predicted, {c.input for c in manifest.selected}),
            predicted_noisy_inputs=sorted(predicted),
            query=dict(
                SISON=query_metrics(sison.QR, len(sison.C)),
                RND=query_metrics(random.QR, len(random.C)),
            ),
            recovery={
                name: evaluate_oracle(build_detection_oracle(T, context), validation)
                for name, T in suites.items()
            },
            additional_grammar2fix_queries=0,
            full_reference_new_queries=0,
        )
        return result
    except (
        InfeasibleNoise,
        MutationSpaceExhausted,
        UnsuitableValidation,
        OracleExecutionTimeout,
        UnitDeadlineExceeded,
        UpstreamError,
    ) as exc:
        result.update(outcome="timeout" if isinstance(exc, UnitDeadlineExceeded)
                      else type(exc).__name__, reason=str(exc))
        if isinstance(exc, OracleExecutionTimeout):
            result.update(exc.as_record())
        if isinstance(exc, MutationSpaceExhausted) and exc.audit is not None:
            write_jsonl(output / "partial_T.jsonl", evidence_rows(exc.audit["T"]))
            write_jsonl(output / "partial_verified_cache.jsonl", evidence_rows(exc.audit["V"]))
            write_json(output / "trace.json", exc.audit["trace"])
            write_json(output / "confirmed_noise.json", exc.audit["C"])
            result["QR_before_exception"] = exc.audit["QR"]
        return result
    finally:
        result.setdefault("outcome", "unexpected_failure")
        result["runtime_seconds"] = time.perf_counter() - started
        write_json(output / "result.json", result)


def run_unit(settings, timeout):
    from ..stage5.noise_policy import check_if_revised
    check_if_revised(settings)
    if settings.get("audited_unit"):
        from .audited_unit import run
        return run(settings, timeout)
    output = Path(settings["unit_output"])
    existing = output / "result.json"
    if existing.exists():
        value = read_json(existing)
        if value.get("configuration_sha256") != fingerprint(settings):
            raise ConfigurationError("Refusing to reuse mismatched unit artifact")
        if value.get("outcome"):
            return value
        raise ConfigurationError(
            f"Incomplete unit artifact at {output}; inspect log and use a fresh output root"
        )
    write_json(output / "settings.json", settings)
    environment = dict(os.environ, PYTHONHASHSEED=str(settings["seed"]), PYTHONDONTWRITEBYTECODE="1")
    environment["PYTHONPATH"] = (
        str(Path(__file__).resolve().parents[2]) + os.pathsep + environment.get("PYTHONPATH", "")
    )
    with (output / "worker.log").open("w") as stream:
        try:
            worker = subprocess.run(
                [sys.executable, "-m", "string_isonoise.cli", "_unit", str(output / "settings.json")],
                stdout=stream,
                stderr=subprocess.STDOUT,
                env=environment,
                timeout=timeout,
            )
        except subprocess.TimeoutExpired:
            value = dict(
                outcome="timeout",
                seed=settings["seed"],
                settings=settings,
                configuration_sha256=fingerprint(settings),
            )
            write_json(existing, value)
            return value
    if worker.returncode:
        raise ConfigurationError(f"Unit failed; inspect {output / 'worker.log'}")
    return read_json(existing)


def _units(subjects, config, group, parameters):
    mixed = subjects.get("benchmark_type") == "Mixed"
    if mixed:
        validate_subjects(subjects, group)
    benchmark = None if mixed else benchmark_path(subjects)
    output = resolve_path(config["output"])
    source = source_identity()
    for subject in subjects[group + "_subjects"]:
        binding = subjects["subject_bindings"][subject] if mixed else {}
        runs = subjects.get("runs", {}).get(subject)
        if not runs:
            raise ConfigurationError(f"Configure frozen evidence runs for {subject}")
        for run in runs:
            evidence = resolve_path(required(run, "evidence"))
            identity = {
                p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(evidence.glob("*.json*"))
            }
            validation = run.get("validation")
            if validation:
                identity["validation"] = hashlib.sha256(resolve_path(validation).read_bytes()).hexdigest()
            for N, D in parameters:
                for seed, rate in itertools.product(config["seeds"], config["noise_rates"]):
                    settings = dict(
                        subject=binding.get("subject", subject),
                        benchmark_type=binding.get("benchmark_type", subjects.get("benchmark_type", "QuixBugs")),
                        c_build_root=binding.get("c_build_root", subjects.get("c_build_root")),
                        c_kill_grace_seconds=binding.get("c_kill_grace_seconds", subjects.get("c_kill_grace_seconds", 0.1)),
                        benchmark=binding.get("benchmark", str(benchmark)),
                        oracle_execution_timeout_seconds=binding.get(
                            "oracle_execution_timeout_seconds", config["oracle_execution_timeout_seconds"]),
                        evidence=str(evidence),
                        validation=validation,
                        representation=subjects["candidate_subjects"][subject],
                        protocol_version="uncapped-query-matched-v1",
                        N=N,
                        D=D,
                        seed=seed,
                        rate=rate,
                        clean_acceptance=config.get("clean_acceptance"),
                        predicted_set=config["predicted_set"],
                        mode=group,
                        source_sha256=source,
                        evidence_artifacts=identity,
                        noise_manifests=str(
                            resolve_path(config.get("noise_manifests", "data/noise_manifests"))
                        ),
                    )
                    if mixed:
                        settings["subject_key"] = subject
                        settings["stage4_handoff_sha256"] = subjects["stage4_handoff_sha256"]
                    if config.get("audited_units"):
                        settings["audited_unit"] = True
                    token = fingerprint(settings)
                    settings["unit_output"] = str(output / "raw" / token)
                    yield settings


def experiment_manifest(subjects, config, mode):
    environment = runtime_environment.current_environment()
    dependencies = {
        "PyYAML": runtime_environment.package_version("PyYAML"),
        **{name: environment[name] for name in runtime_environment.ENVIRONMENT_PACKAGES},
    }
    return dict(
        mode=mode,
        subjects=subjects,
        config=config,
        source_sha256=source_identity(),
        grammar2fix_commit=GRAMMAR2FIX_COMMIT,
        isonoise_reference_commit=ISONOISE_COMMIT,
        python=environment["python"],
        dependencies=dependencies,
        detection_learner=detection_learner_metadata(environment=environment),
    )


def prepare_output(output: Path, manifest: dict) -> None:
    path = output / "manifest.json"
    if path.exists() and read_json(path) != manifest:
        raise ConfigurationError(
            "Output root belongs to a different configuration/environment; use a fresh output root"
        )
    write_json(path, manifest)


def check_frozen(subjects, config):
    frozen_path = resolve_path(config["frozen_parameters"])
    frozen = read_json(frozen_path)
    expected = {k: config[k] for k in ["N", "D", "clean_acceptance", "predicted_set"]}
    if frozen.get("status") != "frozen_unique_pilot_winner" or frozen.get("parameters") != expected:
        raise ConfigurationError("Final settings must exactly match a unique frozen pilot selection")
    if not frozen.get("pilot_subjects") or set(frozen["pilot_subjects"]) & set(subjects["final_subjects"]):
        raise ConfigurationError("Frozen pilot subjects overlap final allocation or are missing")
    if frozen.get("source_sha256") != source_identity():
        raise ConfigurationError(
            "Implementation changed after pilot selection; rerun pilot before final evaluation"
        )
    summary = read_json(frozen_path.parent / "summaries" / "parameters.json")
    manifest = read_json(frozen_path.parent / "manifest.json")
    if (
        fingerprint(summary) != frozen.get("summary_sha256")
        or fingerprint(manifest) != frozen.get("manifest_sha256")
        or summary.get("selection", {}).get("status") != "unique_winner"
        or summary.get("pilot_subjects") != frozen["pilot_subjects"]
    ):
        raise ConfigurationError("Frozen pilot audit artifacts are missing, changed or inconsistent")
    runtime_environment.validate_frozen_environment(manifest)


def run_final(subjects, config):
    validate_subjects(subjects, "final")
    validate_final(config)
    runtime_environment.validate_runtime_environment()
    verify_upstream()
    check_frozen(subjects, config)
    output = resolve_path(config["output"])
    prepare_output(output, experiment_manifest(subjects, config, "final"))
    results = []
    for settings in _units(subjects, config, "final", [(config["N"], config["D"])]):
        log.info("Final unit %s seed=%s rate=%s", settings["subject"], settings["seed"], settings["rate"])
        results.append(run_unit(settings, config["timeout_seconds"]))
    write_json(output / "summaries" / "units.json", results)
    return results


def choose_parameters(rows, selection):
    """Performance within explicit absolute tolerance; then minimum mean HR queries."""
    if not rows:
        return dict(status="no_feasible_candidates", tied=[])
    best = max(row["score"] for row in rows)
    tied = [row for row in rows if best - row["score"] <= selection["effective_tie_tolerance"]]
    fewest = min(row["queries"] for row in tied)
    tied = [row for row in tied if row["queries"] == fewest]
    return dict(status="unique_winner" if len(tied) == 1 else "unresolved_tie", tied=tied)


def run_pilot(subjects, config):
    validate_subjects(subjects, "pilot")
    validate_pilot(config)
    runtime_environment.validate_runtime_environment()
    verify_upstream()
    output = resolve_path(config["output"])
    prepare_output(output, experiment_manifest(subjects, config, "pilot"))
    parameters = [tuple(pair) for pair in config["ND_candidates"]]
    grouped = {p: [] for p in parameters}
    for settings in _units(subjects, config, "pilot", parameters):
        log.info(
            "Pilot unit %s N=%s D=%s seed=%s",
            settings["subject"],
            settings["N"],
            settings["D"],
            settings["seed"],
        )
        grouped[(settings["N"], settings["D"])].append(
            run_unit(settings, config["timeout_seconds"])
        )
    rows, excluded = [], []
    metric = config["selection"]["metric"]
    for (N, D), results in grouped.items():
        if not results or any(v["outcome"] != "completed" for v in results):
            excluded.append(dict(N=N, D=D, outcomes=[v["outcome"] for v in results]))
            continue
        rows.append(
            dict(
                N=N,
                D=D,
                score=sum(v["detection"][metric] for v in results) / len(results),
                queries=sum(v["query"]["SISON"]["trusted_relabelling_queries"] for v in results)
                / len(results),
                units=len(results),
            )
        )
    selection = choose_parameters(rows, config["selection"])
    summary = dict(
        selection=selection,
        candidates=rows,
        excluded=excluded,
        protocol=config["selection"],
        pilot_subjects=subjects["pilot_subjects"],
    )
    write_json(output / "summaries" / "parameters.json", summary)
    if selection["status"] == "unique_winner" and config.get("clean_acceptance") is not None:
        chosen = selection["tied"][0]
        frozen = dict(
            status="provisional_unique_pilot_winner",
            pilot_subjects=subjects["pilot_subjects"],
            parameters={
                **{k: chosen[k] for k in ["N", "D"]},
                "clean_acceptance": config["clean_acceptance"],
                "predicted_set": config["predicted_set"],
            },
            summary_sha256=fingerprint(summary),
            manifest_sha256=fingerprint(read_json(output / "manifest.json")),
            source_sha256=source_identity(),
        )
        write_json(output / "candidate_parameters.json", frozen)
    return summary

#!/usr/bin/env python3
"""One real subject integration smoke test; no population or scientific defaults.

Build, run full GE twice, verify genuine labels and OG round trip, and exercise
existing fixed-T controls. N/D/B/rate below are explicit smoke settings only.
"""

import argparse
from pathlib import Path

from string_isonoise.exceptions import StringISONOISEError
from string_isonoise.experiment.runner import execute_unit
from string_isonoise.grammar2fix.baseline import export_evidence
from string_isonoise.grammar2fix.complete_oracle import CompleteOracle
from string_isonoise.grammar2fix.evidence_loader import load_evidence
from string_isonoise.grammar2fix.serialization import Serialization
from string_isonoise.io import read_json, read_labels, write_json
from string_isonoise.oracle.c_trusted_oracle import (
    CProgramTrustedOracle,
    resolve_c_subject,
    build_c_subject,
    c_validation_inputs,
)


def verify(
    *,
    family,
    benchmark,
    subject,
    output,
    build_root=None,
    seed=17,
    timeout=180,
    oracle_timeout=2,
    evidence=None,
):
    if output.exists():
        raise ValueError(f"Use a fresh verification output: {output}")
    output.mkdir(parents=True)
    report = dict(
        subject=subject, benchmark_type=family, seed=seed, scope="integration_smoke_not_research_evaluation"
    )
    try:
        spec = resolve_c_subject(family, benchmark, subject, require_binaries=False, build_root=build_root)
        report["identity"] = build_c_subject(spec)
        oracle = CProgramTrustedOracle(spec, timeout_seconds=oracle_timeout)
        first = evidence or output / "baseline"
        if evidence is None:
            export_evidence(
                subject=subject,
                benchmark=benchmark,
                benchmark_type=family,
                output=first,
                seed=seed,
                run_id="real-smoke-17",
                timeout=timeout,
                oracle_timeout=oracle_timeout,
                c_build_root=build_root,
            )
        clean = load_evidence(first)
        if clean.metadata["subject"] != subject or clean.metadata["benchmark_type"] != family:
            raise AssertionError("Evidence identity mismatch")
        # Independent raw stdout comparisons, bypassing all driver caches.
        for x, label in clean.T.items():
            raw = [(oracle.run("buggy", x), oracle.run("golden", x)) for _ in range(2)]
            if raw[0] != raw[1] or oracle(x) != label:
                raise AssertionError(f"Nonrepeatable output or incorrect trusted evidence label: {x!r}")
        report["trusted_labels_verified"] = len(clean.T)
        report["f"] = clean.context.f
        report["fmin"] = clean.context.fmin
        report["stages"] = sorted({p.stage for p in clean.provenance})
        report["branches"] = sorted({p.branch_id for p in clean.provenance})
        complete = CompleteOracle(read_json(first / "complete_oracle.json"), Serialization(1))
        predictions = read_labels(first / "upstream_predictions.jsonl")
        assert all(complete(x) == y for x, y in predictions.items()), "Complete OG export mismatch"
        report["complete_oracle_predictions_verified"] = len(predictions)
        second = output / "repeat"
        export_evidence(
            subject=subject,
            benchmark=benchmark,
            benchmark_type=family,
            output=second,
            seed=seed,
            run_id="real-smoke-17",
            timeout=timeout,
            oracle_timeout=oracle_timeout,
            c_build_root=build_root,
        )
        for filename in [
            "evidence.jsonl",
            "provenance.jsonl",
            "online_noise.jsonl",
            "complete_oracle.json",
            "upstream_predictions.jsonl",
        ]:
            assert (first / filename).read_bytes() == (second / filename).read_bytes(), filename
        report["seeded_replay"] = "identical"
        report["benchmark_validation_inputs"] = len(c_validation_inputs(spec))
        result = execute_unit(
            dict(
                subject=subject,
                benchmark_type=family,
                benchmark=str(benchmark),
                c_build_root=str(build_root) if build_root else None,
                evidence=str(first.resolve()),
                seed=seed,
                rate=0.10,
                N=2,
                D=0,
                B=2,
                oracle_execution_timeout_seconds=oracle_timeout,
                clean_acceptance={"policy": "noncollapse_only"},
                predicted_set="confirmed_corrections",
                mode="pilot",
                representation={"arity": 1},
                unit_output=str(output / "experiment"),
                noise_manifests=str(output / "noise"),
            )
        )
        report["experiment_outcome"] = result["outcome"]
        report["clean_validation"] = result.get("clean_validation")
        if result["outcome"] == "completed":
            assert all(
                set(read_labels(output / "experiment" / (name + ".jsonl"))) == set(clean.T)
                for name in ["NC", "RND", "SISON", "FULL"]
            )
            assert result["query"]["SISON"]["trusted_relabelling_queries"] <= 2
            report["experiment_queries"] = result["query"]
        report["outcome"] = "verified"
        return report
    except (StringISONOISEError, AssertionError, OSError, ValueError) as exc:
        report.update(outcome=type(exc).__name__, reason=str(exc))
        raise
    finally:
        write_json(output / "verification.json", report)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--benchmark-type", required=True, choices=["IntroClass", "Codeflaws"])
    parser.add_argument("--benchmark", required=True, type=Path)
    parser.add_argument("--subject", required=True)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--build-root", type=Path)
    parser.add_argument("--seed", type=int, default=17)
    parser.add_argument("--timeout-seconds", type=float, default=180)
    parser.add_argument("--oracle-timeout-seconds", type=float, default=2)
    parser.add_argument("--evidence", type=Path, help="Previously exported clean run with the same seed")
    args = parser.parse_args()
    report = verify(
        family=args.benchmark_type,
        benchmark=args.benchmark,
        subject=args.subject,
        output=args.output,
        build_root=args.build_root,
        seed=args.seed,
        timeout=args.timeout_seconds,
        oracle_timeout=args.oracle_timeout_seconds,
        evidence=args.evidence,
    )
    print(report["outcome"], report["subject"], report["experiment_outcome"])


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Inspect candidate Grammar2Fix benchmark identities without inventing the 329-subject list.

Reads the supplied original Grammar2Fix zip or a checkout. GI result CSVs are used
as an *observed candidate inventory*, not as a verified population or subject selection.
No benchmark is executed and no data is modified.
"""

from __future__ import annotations
import argparse
import csv
import hashlib
import io
import json
import re
from pathlib import Path

from string_isonoise.oracle.c_trusted_oracle import resolve_c_subject, c_test_files, discover_c_subjects, codeflaws_metadata
from string_isonoise.exceptions import ConfigurationError
import zipfile

PAPER_COUNTS = {"quixbugs": 4, "introclass_checksum": 52, "introclass_syllables": 121, "codeflaws": 152}


def read_from_source(source: Path, relative: str) -> bytes:
    if source.is_file() and zipfile.is_zipfile(source):
        with zipfile.ZipFile(source) as z:
            matches = [n for n in z.namelist() if n.endswith("/" + relative)]
            if len(matches) != 1:
                raise RuntimeError(f"Expected exactly one {relative}, found {len(matches)}")
            return z.read(matches[0])
    path = source / relative
    if not path.is_file():
        raise FileNotFoundError(path)
    return path.read_bytes()


def extract_candidates(data: bytes, kind: str) -> list[dict]:
    rows = csv.reader(io.StringIO(data.decode("utf-8-sig")))
    candidates = set()
    for row in rows:
        if kind == "introclass":
            if len(row) < 3 or row[0] not in {"checksum", "syllables"}:
                continue
            candidates.add((row[0], row[1], row[2]))
        else:
            if row and row[0].strip():
                candidates.add((row[0],))
    if kind == "introclass":
        return [
            dict(
                benchmark="introclass",
                assignment=a,
                student_id=h,
                version=v,
                subject_id=f"{a}/{h}/{v}",
                provenance="GI archived result (candidate only)",
            )
            for a, h, v in sorted(candidates)
        ]
    return [
        dict(benchmark=kind, subject_id=parts[0], provenance="GI archived result (candidate only)")
        for parts in sorted(candidates)
    ]


def check_paths(row: dict, *, quixbugs: Path | None, introclass: Path | None, codeflaws: Path | None) -> dict:
    kind, sid = row["benchmark"], row["subject_id"]
    if kind == "quixbugs":
        base = quixbugs
        rel = [f"python_programs/{sid}.py", f"correct_python_programs/{sid}.py", f"json_testcases/{sid}.json"]
    elif kind == "codeflaws":
        base = codeflaws
        fields = sid.split("-")
        if len(fields) != 5:
            return dict(benchmark_path_check="ambiguous_subject_id", missing=[])
        buggy = "-".join((fields[0], fields[1], fields[3]))
        golden = "-".join((fields[0], fields[1], fields[4]))
        rel = [f"{sid}/{buggy}.c", f"{sid}/{golden}.c"]
    else:
        base = introclass
        rel = [f"{sid}/{row['assignment']}.c"]
    if base is None:
        return dict(benchmark_path_check="not_supplied", missing=[])
    missing = [r for r in rel if not (base / r).is_file()]
    result = dict(
        benchmark_path_check="basic_files_present_not_validated" if not missing else "missing_basic_files",
        missing=missing,
        published_membership="unresolved",
        eligibility="not_execution_validated",
        compilation="not_checked",
        execution="not_run",
        exclusion_reason=None,
    )
    if kind != "quixbugs":
        family = "IntroClass" if kind == "introclass" else "Codeflaws"
        try:
            spec = resolve_c_subject(family, base, sid, require_binaries=False)
            pairs = c_test_files(spec)
            result["source_sha256"] = spec.source_identity()
            result["input_files"] = len(pairs)
            result["reference_source"] = str(spec.golden_source.relative_to(base))
            result["test_files_sha256"] = {
                str(p.relative_to(base)): hashlib.sha256(p.read_bytes()).hexdigest()
                for pair in pairs
                for p in pair
            }
            try:
                spec.verify()
                result["compilation"] = "verified_existing_isolated_build"
            except ConfigurationError as exc:
                result["compilation"] = "missing_or_invalid_isolated_build"
                result["compilation_detail"] = str(exc)
                failure = spec.build_dir / "failure.json"
                if failure.is_file():
                    result["compilation"] = "failed_build_recorded"
                    result["compilation_failure"] = json.loads(failure.read_text())
            if family == "Codeflaws":
                metadata = codeflaws_metadata(base)
                matches = [line for line in metadata.read_text().splitlines() if line.split() and line.split()[0] == sid]
                result["metadata_rows"] = matches
                result["metadata_sha256"] = hashlib.sha256(metadata.read_bytes()).hexdigest()
                contents = [p.read_bytes() for p, _ in pairs]
                filters = dict(
                    wrong_answer=any("WRONG_ANSWER" in line for line in matches),
                    no_multiline_inputs=all(data.count(b"\n") <= 1 for data in contents),
                    any_alphabetic_line=any(
                        re.fullmatch(rb"[a-zA-Z]*", line) is not None
                        for data in contents
                        for line in data.splitlines()
                    ),
                )
                result["upstream_shell_filters"] = filters
                result["eligibility"] = (
                    "shell_candidate_requires_execution_and_domain_review"
                    if all(filters.values())
                    else "excluded_by_upstream_shell_filters"
                )
                if not all(filters.values()):
                    result["exclusion_reason"] = [name for name, ok in filters.items() if not ok]
        except (ConfigurationError, OSError, UnicodeError) as exc:
            result.update(
                benchmark_path_check="invalid_or_missing_subject_data",
                eligibility="unavailable",
                exclusion_reason=str(exc),
            )
    return result


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--grammar2fix", required=True, type=Path, help="Original grammar2fix.zip or extracted repo root"
    )
    p.add_argument("--quixbugs", type=Path)
    p.add_argument("--introclass", type=Path)
    p.add_argument("--codeflaws", type=Path)
    p.add_argument(
        "--verification",
        type=Path,
        action="append",
        default=[],
        help="Actual per-subject verification.json, including failures",
    )
    p.add_argument("--out", required=True, type=Path, help="Output JSON")
    args = p.parse_args()
    if args.out.exists():
        p.error("Use a fresh inventory output; existing research artifacts are never overwritten")
    lists = {}
    digests = {}
    for b in ("quixbugs", "introclass", "codeflaws"):
        rel = f"results/GI/results_{b}.csv"
        raw = read_from_source(args.grammar2fix, rel)
        lists[b] = extract_candidates(raw, b)
        digests[rel] = hashlib.sha256(raw).hexdigest()
    # The supplied archived GE Codeflaws CSV has actually been overwritten by
    # the repair result. Report this by checking *contents* instead of assuming.
    ge = read_from_source(args.grammar2fix, "results/GE/results_codeflaws.csv")
    repair = read_from_source(args.grammar2fix, "results/codeflaws_repair/results_codeflaws.csv")
    candidates = [
        c | check_paths(c, quixbugs=args.quixbugs, introclass=args.introclass, codeflaws=args.codeflaws)
        for b in ("quixbugs", "introclass", "codeflaws")
        for c in lists[b]
    ]
    verification_reports = [json.loads(path.read_text()) for path in args.verification]
    for candidate in candidates:
        verified = [report for report in verification_reports if report["subject"] == candidate["subject_id"]]
        if verified:
            candidate["smoke_verifications"] = [
                {k: v for k, v in report.items() if k != "identity"} for report in verified
            ]
            candidate["execution"] = verified[-1]["outcome"]
    observed = {
        "quixbugs": len(lists["quixbugs"]),
        "introclass_checksum": sum(c["assignment"] == "checksum" for c in lists["introclass"]),
        "introclass_syllables": sum(c["assignment"] == "syllables" for c in lists["introclass"]),
        "codeflaws": len(lists["codeflaws"]),
    }
    stage_counts = {}
    for stage in ("GI", "BG", "HSC", "CCF", "GE"):
        stage_counts[stage] = {}
        for kind in ("quixbugs", "introclass", "codeflaws"):
            entries = extract_candidates(
                read_from_source(args.grammar2fix, f"results/{stage}/results_{kind}.csv"), kind
            )
            if kind == "introclass":
                for assignment in ("checksum", "syllables"):
                    stage_counts[stage][assignment] = sum(e["assignment"] == assignment for e in entries)
            else:
                stage_counts[stage][kind] = len(entries)
    local_discovery = {}
    for family, root in [("IntroClass", args.introclass), ("Codeflaws", args.codeflaws)]:
        if root is not None and root.is_dir():
            local_discovery[family] = discover_c_subjects(family, root)
    report = {
        "report_kind": "archived_GI_candidates_not_verified_329_subject_list",
        "publication_counts": PAPER_COUNTS,
        "archived_stage_counts": stage_counts,
        "locally_discovered_ids_not_publication_membership": local_discovery,
        "selection_semantics": "Paper §4.2: string-only input, semantic defect, reference, labelled suite, failing seed; exclude flaky/no-failure IntroClass. Shell filters are necessary historical evidence, not proof of these criteria.",
        "observed_unique_GI_identifiers": observed,
        "archived_GE_codeflaws_csv_equals_repair_csv": ge == repair,
        "GI_csv_sha256": digests,
        "limitations": [
            "GI archived results contain extra observed subject IDs beyond the paper's selected 329.",
            "No authoritative exactly-329 subject selection is provided by this candidate inventory.",
            "File presence does not prove a valid failing seed or program execution correctness.",
            "Availability is checked against supplied local benchmark roots; no benchmark execution is performed by inventory.",
            "The C adapter is now implemented, but candidates are not validated research subjects and no published 329-member list is established.",
        ],
        "candidates": candidates,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2) + "\n")
    print(
        json.dumps(
            {
                k: report[k]
                for k in [
                    "report_kind",
                    "publication_counts",
                    "observed_unique_GI_identifiers",
                    "archived_GE_codeflaws_csv_equals_repair_csv",
                ]
            },
            indent=2,
        )
    )
    print(f"Wrote candidate inventory: {args.out}")


if __name__ == "__main__":
    main()

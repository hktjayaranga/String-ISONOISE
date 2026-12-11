#!/usr/bin/env python3
"""Bounded archive-candidate feasibility probes; no final experiment code is invoked.

Run from the string-isonoise repository root with PYTHONDONTWRITEBYTECODE=1:
    python -B assessments/grammar2fix-feasibility-v2-20261103/probe_all.py

Writes only to its v2 directory and a disposable /tmp build root. The original
benchmark repositories and frozen scientific outputs are read-only inputs.
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
from collections import Counter

ROOT = Path(__file__).resolve().parents[2]
V1 = ROOT / "assessments/grammar2fix-feasibility-v1-20261103"
OUT = Path(__file__).resolve().parent
BUILD = Path("/tmp/string-isonoise-g2f-feasibility-v2-build")
sys.path.insert(0, str(ROOT / "src"))
from string_isonoise.oracle.c_trusted_oracle import bounded_run  # noqa: E402

PROGRAM_TIMEOUT = 0.5
MAX_SUBJECT_SECONDS = 15.0
MAX_CODE_CASES = 120
COMPILER_TIMEOUT = 8.0


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def file_digest(path: Path) -> str:
    return digest(path.read_bytes())


def append_jsonl(path: Path, value: dict) -> None:
    with path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(value, sort_keys=True, ensure_ascii=False) + "\n")


def test_pairs(row: dict) -> list[tuple[Path, Path]]:
    directory = Path(row["original_test_suite_path"])
    if row["benchmark_family"].startswith("IntroClass"):
        inputs = [p for p in directory.iterdir() if p.is_file() and p.name.endswith("in") and "_" not in p.name]
        return sorted((p, p.with_name(p.name.replace("in", "out"))) for p in inputs)
    if row["benchmark_family"] == "Codeflaws":
        inputs = [p for p in directory.iterdir() if p.is_file() and "input-" in p.name]
        pairs = [(p, p.with_name(p.name.replace("input", "output"))) for p in inputs]
        return sorted(pairs, key=lambda x: (x[0].name.startswith("heldout-"), x[0].name))
    raise ValueError(row["benchmark_family"])


def source_input_indicators(path: Path) -> dict:
    text = path.read_text(errors="replace")
    # Indicators guide review; these strings alone do not prove mixed input.
    calls = re.findall(r"\b(?:scanf|fscanf|sscanf|gets|fgets|getchar|read|cin)\s*\(", text)
    formats = re.findall(r'\b(?:scanf|fscanf|sscanf)\s*\(\s*"([^"\\]*(?:\\.[^"\\]*)*)"', text)
    return {"input_calls": sorted(set(calls)), "format_literals": formats[:30],
            "contains_numeric_format": any(re.search(r"%[-+ #0-9.*]*[diuoxXfFeEgGaA]", f) for f in formats)}


def compile_one(command: list[str], *, cwd: Path) -> dict:
    started = time.monotonic()
    try:
        result = subprocess.run(command, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                timeout=COMPILER_TIMEOUT, check=False)
        return {"argv": command, "cwd": str(cwd), "timeout_seconds": COMPILER_TIMEOUT,
                "returncode": result.returncode, "stdout_sha256": digest(result.stdout),
                "stderr_sha256": digest(result.stderr), "stderr_text": result.stderr.decode("utf-8", "replace"),
                "elapsed_seconds": round(time.monotonic() - started, 6)}
    except subprocess.TimeoutExpired as exc:
        return {"argv": command, "cwd": str(cwd), "timeout_seconds": COMPILER_TIMEOUT,
                "returncode": None, "outcome": "COMPILER_TIMEOUT", "stdout_sha256": digest(exc.stdout or b""),
                "stderr_sha256": digest(exc.stderr or b""),
                "stderr_text": (exc.stderr or b"").decode("utf-8", "replace"),
                "elapsed_seconds": round(time.monotonic() - started, 6)}


def compile_subject(row: dict) -> tuple[dict, dict[str, Path]]:
    family, sid = row["benchmark_family"], row["subject_identifier"]
    slug = digest((family + "/" + sid).encode())[:24]
    directory = BUILD / slug
    directory.mkdir(parents=True, exist_ok=True)
    cc = shutil.which("gcc")
    result = {"benchmark_family": family, "subject_identifier": sid, "compiler": cc,
              "compiler_version": subprocess.run([cc, "--version"], capture_output=True, text=True).stdout.splitlines()[0],
              "build_dir": str(directory), "source_sha256": {
                  "buggy": file_digest(Path(row["buggy_program_path"])),
                  "golden": file_digest(Path(row["golden_program_path"]))},
              "commands": [], "binary_sha256": {}}
    paths = {}
    for role, source_key in (("buggy", "buggy_program_path"), ("golden", "golden_program_path")):
        source = Path(row[source_key])
        target = directory / role
        if family.startswith("IntroClass"):
            commands = [[cc, "-Wall", "-fno-stack-protector", str(source), "-o", str(target)]]
        else:
            obj = directory / (role + ".o")
            commands = [
                [cc, "-fno-optimize-sibling-calls", "-fno-strict-aliasing", "-fno-asm", "-std=c99",
                 "-c", str(source), "-o", str(obj)],
                [cc, str(obj), "-o", str(target), "-lm", "-s", "-O2"],
            ]
        for command in commands:
            record = compile_one(command, cwd=directory)
            record["role"] = role
            result["commands"].append(record)
            if record["returncode"] != 0:
                result["status"] = "FAILED"
                return result, paths
        result["binary_sha256"][role] = file_digest(target)
        paths[role] = target
    result["status"] = "PASS"
    return result, paths


def run_program(binary: Path, stdin_bytes: bytes) -> dict:
    started = time.monotonic()
    try:
        with tempfile.TemporaryDirectory(prefix="g2f-feas-v2-exec-") as cwd:
            result = bounded_run([str(binary)], input=stdin_bytes, cwd=cwd,
                                 timeout=PROGRAM_TIMEOUT, program=True, kill_grace_seconds=0.1)
        stdout, stderr = result.stdout, result.stderr
        record = {"outcome": "RETURNED" if result.returncode == 0 else "NONZERO_EXIT",
                  "returncode": result.returncode, "stdout_sha256": digest(stdout),
                  "stdout_length": len(stdout), "stderr_sha256": digest(stderr),
                  "stderr_length": len(stderr), "elapsed_seconds": round(time.monotonic() - started, 6)}
        try:
            record["normalized_stdout"] = stdout.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
        except UnicodeDecodeError:
            record["outcome"] = "INVALID_UTF8_OUTPUT" if result.returncode == 0 else "NONZERO_EXIT_INVALID_UTF8"
        return record
    except subprocess.TimeoutExpired:
        return {"outcome": "TIMEOUT", "returncode": None, "elapsed_seconds": round(time.monotonic() - started, 6)}
    except Exception as exc:
        return {"outcome": "INFRASTRUCTURE_ERROR", "exception_type": type(exc).__name__,
                "exception": str(exc), "elapsed_seconds": round(time.monotonic() - started, 6)}


def one_case(row: dict, binaries: dict[str, Path], inp: Path, expected: Path, repeat: int) -> dict:
    result = {"benchmark_family": row["benchmark_family"], "subject_identifier": row["subject_identifier"],
              "input_path": str(inp), "input_sha256": file_digest(inp), "expected_path": str(expected),
              "expected_sha256": file_digest(expected), "repeat_index": repeat,
              "execution_command": ["/usr/bin/gnutimeout", "--kill-after=0.1s", "0.5s", "<verified binary>"],
              "working_directory": "disposable /tmp directory", "comparison_rule": "UTF-8 universal-newline stdout equality; nonzero, timeout and invalid UTF-8 are not semantic labels"}
    raw = inp.read_bytes()
    try:
        input_string = raw.decode("utf-8").rstrip("\n")
        if "\0" in input_string:
            raise ValueError("NUL in original input")
        echo = bounded_run(["echo", input_string], timeout=PROGRAM_TIMEOUT)
        if echo.returncode:
            raise RuntimeError("GNU echo returned nonzero")
        result["serialized_stdin_sha256"] = digest(echo.stdout)
        result["serialized_stdin_length"] = len(echo.stdout)
    except (UnicodeError, ValueError, OSError, RuntimeError, subprocess.TimeoutExpired) as exc:
        result["label"] = None
        result["input_problem"] = type(exc).__name__ + ": " + str(exc)
        return result
    for role in ("buggy", "golden"):
        data = run_program(binaries[role], echo.stdout)
        result[role] = data
    b, g = result["buggy"], result["golden"]
    if b["outcome"] == g["outcome"] == "RETURNED":
        result["label"] = "PASS" if b["normalized_stdout"] == g["normalized_stdout"] else "FAIL"
        try:
            expected_text = expected.read_text(encoding="utf-8")
            if row["benchmark_family"] == "Codeflaws":
                result["golden_matches_expected"] = g["normalized_stdout"].rstrip("\n") == expected_text.rstrip("\n")
            else:
                result["golden_matches_expected"] = g["normalized_stdout"] == expected_text
        except UnicodeError:
            result["golden_matches_expected"] = None
            result["expected_problem"] = "INVALID_UTF8_EXPECTED"
    else:
        result["label"] = None
    # Keep only hashes/lengths, not potentially large output strings.
    b.pop("normalized_stdout", None)
    g.pop("normalized_stdout", None)
    return result


def probe_subject(row: dict, binaries: dict[str, Path], path: Path) -> dict:
    pairs = test_pairs(row)
    assert len(pairs) == row["original_test_case_count"]
    start = time.monotonic()
    counts = Counter()
    outcomes = Counter()
    examples = {"PASS": [], "FAIL": []}
    first_by_label = {}
    sampled = 0
    expected_mismatches = []
    records = []
    stop = "EXHAUSTED_SUITE"
    limit = len(pairs) if row["benchmark_family"].startswith("IntroClass") else min(len(pairs), MAX_CODE_CASES)
    for inp, expected in pairs[:limit]:
        if time.monotonic() - start > MAX_SUBJECT_SECONDS:
            stop = "SUBJECT_WALL_BUDGET"
            break
        record = one_case(row, binaries, inp, expected, 0)
        append_jsonl(path, record)
        records.append(record)
        sampled += 1
        lab = record.get("label")
        if lab:
            counts[lab] += 1
            if len(examples[lab]) < 3:
                examples[lab].append(str(inp))
            first_by_label.setdefault(lab, (inp, expected, record))
        else:
            outcomes[record.get("input_problem") or record.get("buggy", {}).get("outcome", "UNKNOWN")] += 1
            if "golden" in record:
                outcomes["golden:" + record["golden"]["outcome"]] += 1
        if record.get("golden_matches_expected") is False:
            expected_mismatches.append(str(inp))
        if row["benchmark_family"] == "Codeflaws" and counts["FAIL"] >= 2 and counts["PASS"] >= 2:
            stop = "TWO_CLASSES_ESTABLISHED"
            break
    if stop == "EXHAUSTED_SUITE" and sampled < len(pairs):
        stop = "CASE_CAP"
    stability = {}
    for lab, (inp, expected, original) in first_by_label.items():
        repeats = [one_case(row, binaries, inp, expected, rep) for rep in (1, 2)]
        for rec in repeats:
            append_jsonl(path, rec)
        stability[lab] = all(
            r.get("label") == lab and r.get("buggy", {}).get("stdout_sha256") == original.get("buggy", {}).get("stdout_sha256")
            and r.get("golden", {}).get("stdout_sha256") == original.get("golden", {}).get("stdout_sha256")
            and r.get("buggy", {}).get("outcome") == original.get("buggy", {}).get("outcome")
            and r.get("golden", {}).get("outcome") == original.get("golden", {}).get("outcome")
            for r in repeats
        )
    return {"test_case_total": len(pairs), "sampled_unique_cases": sampled, "stopping_reason": stop,
            "observed_labels": dict(counts), "observed_nonlabels": dict(outcomes),
            "example_input_paths": examples, "repeated_representative_stability": stability,
            "golden_expected_mismatch_paths": expected_mismatches[:10],
            "golden_expected_mismatch_count": len(expected_mismatches),
            "elapsed_seconds": round(time.monotonic() - start, 6)}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    rows = json.loads((V1 / "candidate_identity_inventory.json").read_text())
    assert len(rows) == 348
    compiler = shutil.which("gcc")
    environment = {"compiler_path": compiler, "compiler_realpath": str(Path(compiler).resolve()),
                   "compiler_sha256": file_digest(Path(compiler).resolve()),
                   "watchdog_path": "/usr/bin/gnutimeout", "watchdog_sha256": file_digest(Path('/usr/bin/gnutimeout')),
                   "echo_path": shutil.which("echo"), "echo_sha256": file_digest(Path(shutil.which('echo'))),
                   "program_timeout_seconds": PROGRAM_TIMEOUT, "compiler_timeout_seconds": COMPILER_TIMEOUT,
                   "max_subject_seconds": MAX_SUBJECT_SECONDS, "max_code_cases": MAX_CODE_CASES,
                   "python_version": sys.version, "build_root": str(BUILD)}
    (OUT / "probe_environment.json").write_text(json.dumps(environment, indent=2) + "\n")
    crows = [row for row in rows if row["language"] == "C"]
    done = set()
    if (OUT / "c_subject_summaries.jsonl").exists():
        for line in (OUT / "c_subject_summaries.jsonl").read_text().splitlines():
            d = json.loads(line)
            done.add((d["benchmark_family"], d["subject_identifier"]))
    for i, row in enumerate(crows):
        key = (row["benchmark_family"], row["subject_identifier"])
        if key in done:
            continue
        source_match = (file_digest(Path(row["buggy_program_path"])) == row["buggy_sha256"]
                        and file_digest(Path(row["golden_program_path"])) == row["golden_sha256"])
        summary = {"benchmark_family": key[0], "subject_identifier": key[1],
                   "v1_source_fingerprints_match": source_match,
                   "buggy_input_indicators": source_input_indicators(Path(row["buggy_program_path"])),
                   "golden_input_indicators": source_input_indicators(Path(row["golden_program_path"]))}
        try:
            build, binaries = compile_subject(row)
            append_jsonl(OUT / "c_build_records.jsonl", build)
            summary["build_status"] = build["status"]
            summary["build_record_index"] = i
            if build["status"] == "PASS":
                summary["probe"] = probe_subject(row, binaries, OUT / "c_case_probe_records.jsonl")
            else:
                summary["probe"] = None
        except BaseException as exc:
            summary["build_status"] = "ASSESSMENT_ERROR"
            summary["assessment_exception"] = type(exc).__name__ + ": " + str(exc)
            summary["probe"] = None
        append_jsonl(OUT / "c_subject_summaries.jsonl", summary)
        done.add(key)
        if len(done) % 20 == 0:
            print(f"C subjects {len(done)}/{len(crows)}", flush=True)
    print(f"C subjects complete: {len(done)}/{len(crows)}", flush=True)


if __name__ == "__main__":
    main()

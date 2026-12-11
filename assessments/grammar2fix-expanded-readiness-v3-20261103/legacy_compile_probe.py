#!/usr/bin/env python3
"""Disposable compiler-compatibility probe for the 25 v2 compile gaps."""

import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
V2 = OUT.parent / "grammar2fix-feasibility-v2-20261103"
BUILD = Path("/tmp/string-isonoise-g2f-v3-legacy-build")
FLAGS = ["-Wno-error=implicit-function-declaration", "-Wno-error=implicit-int"]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    rows = json.loads((V2 / "subject_feasibility_inventory.json").read_text())
    original = {x["subject_identifier"]: x for x in (json.loads(y) for y in (V2 / "c_build_records.jsonl").read_text().splitlines())}
    output = []
    for row in rows:
        if row["build_status"] != "FAILED":
            continue
        sid = row["subject_identifier"]
        source_record = original[sid]
        slug = hashlib.sha256((row["benchmark_family"] + "/" + sid).encode()).hexdigest()[:24]
        directory = BUILD / slug
        directory.mkdir(parents=True, exist_ok=True)
        commands = []
        binary_hashes = {}
        for role, source_key in (("buggy", "buggy_program_path"), ("golden", "golden_program_path")):
            source = Path(row[source_key])
            target = directory / role
            if row["benchmark_family"].startswith("IntroClass"):
                argvs = [["/usr/bin/gcc", "-Wall", "-fno-stack-protector", *FLAGS, str(source), "-o", str(target)]]
            else:
                obj = directory / (role + ".o")
                argvs = [["/usr/bin/gcc", "-fno-optimize-sibling-calls", "-fno-strict-aliasing", "-fno-asm",
                          "-std=c99", *FLAGS, "-c", str(source), "-o", str(obj)],
                         ["/usr/bin/gcc", str(obj), "-o", str(target), "-lm", "-s", "-O2"]]
            for argv in argvs:
                try:
                    result = subprocess.run(argv, cwd=directory, capture_output=True, timeout=8)
                    record = {"role": role, "argv": argv, "returncode": result.returncode,
                              "stdout_sha256": hashlib.sha256(result.stdout).hexdigest(),
                              "stderr_sha256": hashlib.sha256(result.stderr).hexdigest(),
                              "stderr_text": result.stderr.decode("utf-8", "replace")}
                except subprocess.TimeoutExpired as exc:
                    record = {"role": role, "argv": argv, "returncode": None,
                              "error": "COMPILER_TIMEOUT", "stderr_text": str(exc)}
                commands.append(record)
                if record["returncode"] != 0:
                    break
            if commands[-1]["returncode"] != 0:
                break
            binary_hashes[role] = sha(target)
        output.append({"benchmark_family": row["benchmark_family"], "subject_identifier": sid,
                       "original_build_status": source_record["status"], "compatibility_flags": FLAGS,
                       "source_sha256": {"buggy": row["buggy_sha256"], "golden": row["golden_sha256"]},
                       "build_dir": str(directory), "commands": commands, "binary_sha256": binary_hashes,
                       "status": "COMPILED" if len(binary_hashes) == 2 else "FAILED"})
    (OUT / "legacy_compiler_compatibility.json").write_text(json.dumps(output, indent=2) + "\n")
    print("compile gaps", len(output), "resolved technically", sum(x["status"] == "COMPILED" for x in output))


if __name__ == "__main__":
    main()

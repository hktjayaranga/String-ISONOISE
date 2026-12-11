#!/usr/bin/env python3
"""Bounded repeat probes of nonlabels; no timeout/crash is converted to FAIL."""

import importlib.util
import json
from pathlib import Path

OUT = Path(__file__).resolve().parent
V2 = OUT.parent / "grammar2fix-feasibility-v2-20261103"
spec = importlib.util.spec_from_file_location("v2_probe", V2 / "probe_all.py")
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)


def main():
    rows = json.loads((V2 / "subject_feasibility_inventory.json").read_text())
    build_dirs = {x["subject_identifier"]: x["build_directory"] for x in rows if x["language"] == "C"}
    files = [OUT / "full_original_suite_probes.jsonl", OUT / "legacy_compiler_case_probes.jsonl"]
    cases = [json.loads(line) for file in files for line in file.read_text().splitlines()]
    target = [x for x in cases if x["label"] is None]
    output = []
    for x in target:
        raw = Path(x["input_path"]).read_bytes()
        input_string = raw.decode("utf-8").rstrip("\n")
        echo = probe.bounded_run(["echo", input_string], timeout=0.5)
        directory = Path(build_dirs[x["subject_identifier"]])
        roles = {}
        for role in ("buggy", "golden"):
            roles[role] = [probe.run_program(directory / role, echo.stdout) for _ in range(3)]
        output.append({"benchmark_family": x["benchmark_family"], "subject_identifier": x["subject_identifier"],
                       "input_path": x["input_path"], "input_sha256": x["input_sha256"],
                       "original_outcome_buggy": x["buggy"]["outcome"],
                       "original_outcome_golden": x["golden"]["outcome"],
                       "expected_sha256": x["expected_sha256"],
                       "repeat_results": roles,
                       "buggy_stable": len({(z["outcome"], z.get("stdout_sha256")) for z in roles["buggy"]}) == 1,
                       "golden_stable": len({(z["outcome"], z.get("stdout_sha256")) for z in roles["golden"]}) == 1})
    (OUT / "nonlabel_repeat_review.json").write_text(json.dumps(output, indent=2) + "\n")
    print("nonlabels", len(output), "subjects", len({x["subject_identifier"] for x in output}),
          "unstable", len({x["subject_identifier"] for x in output if not x["buggy_stable"] or not x["golden_stable"]}))


if __name__ == "__main__":
    main()

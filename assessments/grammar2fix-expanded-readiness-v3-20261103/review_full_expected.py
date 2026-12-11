#!/usr/bin/env python3
"""Review all full-suite reference/expected discrepancies with bounded reexecution."""

from collections import Counter
import hashlib
import importlib.util
import json
from pathlib import Path

OUT = Path(__file__).resolve().parent
V2 = OUT.parent / "grammar2fix-feasibility-v2-20261103"
spec = importlib.util.spec_from_file_location("v2_probe", V2 / "probe_all.py")
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)


def review(case, directory):
    input_path = Path(case["input_path"])
    raw = input_path.read_bytes()
    text = raw.decode("utf-8").rstrip("\n")
    echo = probe.bounded_run(["echo", text], timeout=0.5)
    golden = Path(directory) / "golden"
    runs = [probe.run_program(golden, echo.stdout) for _ in range(2)]
    # run_program keeps normalized text in this direct call.
    expected = Path(case["expected_path"]).read_text(encoding="utf-8").replace("\r\n", "\n").replace("\r", "\n")
    hashes = [r.get("stdout_sha256") for r in runs]
    stable = hashes[0] == hashes[1] == case["golden"]["stdout_sha256"]
    if not all(r["outcome"] == "RETURNED" for r in runs):
        kind = "NONRETURNED_RECHECK"
    elif not stable:
        kind = "UNSTABLE_GOLDEN_RECHECK"
    else:
        got = runs[0]["normalized_stdout"]
        kind = ("TRAILING_WHITESPACE_ONLY" if got.rstrip() == expected.rstrip() else
                "WHITESPACE_TOKEN_EQUIVALENT" if got.split() == expected.split() else
                "SUBSTANTIVE_DISAGREEMENT")
    return {"benchmark_family": case["benchmark_family"], "subject_identifier": case["subject_identifier"],
            "input_path": case["input_path"], "input_sha256": case["input_sha256"],
            "original_golden_stdout_sha256": case["golden"]["stdout_sha256"],
            "review_golden_stdout_sha256": hashes, "expected_sha256": case["expected_sha256"],
            "stable_across_three": stable, "kind": kind}


def main():
    rows = json.loads((V2 / "subject_feasibility_inventory.json").read_text())
    build_dirs = {x["subject_identifier"]: x["build_directory"] for x in rows if x["language"] == "C"}
    legacy = json.loads((OUT / "legacy_compiler_compatibility.json").read_text())
    build_dirs.update({x["subject_identifier"]: x["build_dir"] for x in legacy if x["status"] == "COMPILED"})
    cases = [json.loads(line) for line in (OUT / "full_original_suite_probes.jsonl").read_text().splitlines()]
    cases += [json.loads(line) for line in (OUT / "legacy_compiler_case_probes.jsonl").read_text().splitlines()]
    mismatches = [x for x in cases if x.get("golden_matches_expected") is False]
    output = []
    for case in mismatches:
        output.append(review(case, build_dirs[case["subject_identifier"]]))
    (OUT / "full_expected_disagreement_review.json").write_text(json.dumps(output, indent=2) + "\n")
    print("disagreements", len(output), Counter(x["kind"] for x in output),
          "subjects", len({x["subject_identifier"] for x in output}))


if __name__ == "__main__":
    main()

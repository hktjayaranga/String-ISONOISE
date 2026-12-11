#!/usr/bin/env python3
"""Recheck only the two original Levenshtein timeout inputs with a 2 s watchdog."""

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from string_isonoise.oracle.trusted_oracle import QuixBugsOracle  # noqa: E402


def main():
    cases = json.loads((OUT / "quixbugs_original_case_probes.json").read_text())
    results = []
    oracle = QuixBugsOracle(Path("/home/thilina-jayaranga/Documents/QuixBugs"), "levenshtein", timeout_seconds=2)
    for case in cases:
        if case["subject_identifier"] != "levenshtein" or case["label"] is not None:
            continue
        record = {"input_index": case["input_index"], "input_identity_sha256": case["input_identity_sha256"],
                  "timeout_seconds": 2, "outcomes": {}}
        for role in ("buggy", "golden"):
            try:
                record["outcomes"][role] = {"outcome": "returned", "value": oracle.run(role, tuple(case["input_components"]))}
            except Exception as exc:
                record["outcomes"][role] = {"outcome": type(exc).__name__, "message": str(exc)}
        results.append(record)
    (OUT / "quixbugs_levenshtein_2s_timeout_recheck.json").write_text(json.dumps(results, indent=2) + "\n")
    print([(r["input_index"], r["outcomes"]["buggy"]["outcome"], r["outcomes"]["golden"]["outcome"]) for r in results])


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Predeclared QuixBugs validation strengthening; no final conditions."""
from __future__ import annotations

from collections import Counter
import hashlib
import json
from pathlib import Path
import sys
import time

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
V3 = OUT.parent / "grammar2fix-expanded-readiness-v3-20261103"
sys.path[:0] = [str(OUT), str(ROOT / "src")]
from v4_assess import probe_one, sha
from string_isonoise.oracle.trusted_oracle import QuixBugsOracle


def dump(name, value):
    path = OUT / name
    assert not path.exists()
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def freeze_candidates():
    originals = json.loads((V3 / "quix_original_full_recheck.json").read_text())
    lev = next(x for x in originals if x["subject_identifier"] == "levenshtein" and x["input_index"] == 2)
    assert all(z["label"] == "FAIL" and z["golden_matches_expected"] for z in lev["repeats"])
    candidates = [
        {"subject_identifier": "is_valid_parenthesization", "candidate_id": "open-13",
         "input_components": ["(" * 13], "independent_expected_value": False,
         "generation_rule": "one unmatched opening parenthesis appended to the predeclared 12-opening assessment case"},
        {"subject_identifier": "is_valid_parenthesization", "candidate_id": "balanced-4",
         "input_components": ["(())"], "independent_expected_value": True,
         "generation_rule": "fixed nested balanced parenthesis pair"},
        {"subject_identifier": "levenshtein", "candidate_id": "original-index-2",
         "input_components": lev["input_components"], "independent_expected_value": lev["expected_value"],
         "generation_rule": "original QuixBugs test index 2, retained after full-suite two-repeat 2-second label verification",
         "original_input_path": "/home/thilina-jayaranga/Documents/QuixBugs/json_testcases/levenshtein.json#2",
         "original_input_line_sha256": lev["input_line_sha256"],
         "original_serialized_sha256": lev["serialized_sha256"]},
    ]
    dump("quix_v4_candidate_generation_freeze.json", {
        "status": "ASSESSMENT_ONLY_BEFORE_NEW_LABEL_PROBES", "selection_uses_model_outcomes": False,
        "oracle_timeout_seconds": 2, "repeats": 3, "candidates": candidates})
    print("candidate identities frozen", len(candidates))


def verify_candidates():
    plan = json.loads((OUT / "quix_v4_candidate_generation_freeze.json").read_text())
    originals = Path("/home/thilina-jayaranga/Documents/QuixBugs")
    results = []
    for item in plan["candidates"]:
        sid = item["subject_identifier"]
        oracle = QuixBugsOracle(originals, sid, timeout_seconds=2)
        records = []
        for _ in range(plan["repeats"]):
            start = time.monotonic()
            try:
                b = oracle.run("buggy", tuple(item["input_components"]))
                g = oracle.run("golden", tuple(item["input_components"]))
                label = "PASS" if b == g else "FAIL" if b[0] == g[0] == "returned" else None
                records.append({"buggy": list(b), "golden": list(g), "label": label,
                                "elapsed_seconds": round(time.monotonic() - start, 4)})
            except Exception as exc:
                records.append({"label": None, "exception_type": type(exc).__name__,
                                "exception": str(exc), "elapsed_seconds": round(time.monotonic() - start, 4)})
        stable = all(r.get("golden") == ["returned", item["independent_expected_value"]]
                     and r.get("label") in {"PASS", "FAIL"} for r in records)
        stable = stable and all(r.get("buggy") == records[0].get("buggy")
                                and r.get("golden") == records[0].get("golden") for r in records)
        results.append({**item, "buggy_sha256": sha(originals / "python_programs" / (sid + ".py")),
                        "golden_sha256": sha(originals / "correct_python_programs" / (sid + ".py")),
                        "records": records, "stable_independently_expected": stable})
    dump("quix_v4_candidate_label_verification.json", results)
    print("candidate labels verified", sum(x["stable_independently_expected"] for x in results), "/", len(results))


def freeze_amended_splits():
    labels = json.loads((OUT / "quix_v4_candidate_label_verification.json").read_text())
    assert len(labels) == 3 and all(x["stable_independently_expected"] for x in labels)
    base = {x["subject_identifier"]: x for x in json.loads((OUT / "prospective_validation_split_freeze.json").read_text())["subjects"]
            if x["benchmark_family"] == "QuixBugs"}
    amended = []
    for sid in ("is_valid_parenthesization", "levenshtein"):
        subject = dict(base[sid])
        new = []
        for case in labels:
            if case["subject_identifier"] != sid:
                continue
            x = tuple(case["input_components"])
            assert x not in {tuple(v["input_components"]) for v in subject["training"] + subject["validation"]}
            identity = hashlib.sha256(json.dumps(case["input_components"], separators=(",", ":")).encode()).hexdigest()
            path = case.get("original_input_path", str(OUT / "quix_v4_candidate_generation_freeze.json") + "#" + case["candidate_id"])
            new.append({"input_path": path, "input_components": case["input_components"],
                        "input_sha256": case.get("original_input_line_sha256", identity),
                        "canonical_input_sha256": case.get("original_serialized_sha256", identity),
                        "label": case["records"][0]["label"],
                        "golden_matches_original_expected": True if sid == "levenshtein" else None,
                        "provenance": "original QuixBugs test" if sid == "levenshtein" else "prospectively generated assessment case; requires researcher approval"})
        subject["validation"] = subject["validation"] + new
        subject["validation_labels"] = dict(Counter(x["label"] for x in subject["validation"]))
        subject["quix_v4_new_validation"] = new
        subject["quix_v4_generation_freeze_sha256"] = sha(OUT / "quix_v4_candidate_generation_freeze.json")
        subject["quix_v4_label_verification_sha256"] = sha(OUT / "quix_v4_candidate_label_verification.json")
        amended.append(subject)
    dump("prospective_quix_validation_amendment_before_clean_rerun.json", {
        "status": "DRAFT_NOT_APPROVED", "selection_uses_model_outcomes": False,
        "basis_v4_split_sha256": sha(OUT / "prospective_validation_split_freeze.json"),
        "subjects": amended})
    print("Quix validation amendments frozen", [(x["subject_identifier"], x["validation_labels"]) for x in amended])


def clean_reruns():
    path = OUT / "prospective_quix_validation_amendment_before_clean_rerun.json"
    results = []
    for subject in json.loads(path.read_text())["subjects"]:
        result = probe_one(subject, sha(path), "-quix-validation-amended")
        results.append(result)
        print(subject["subject_identifier"], result["result"], result.get("validation_overlap_count"),
              result["elapsed_seconds"], flush=True)
    dump("quix_v4_amended_clean_preflight_results.json", results)


if __name__ == "__main__":
    action = sys.argv[1]
    {"freeze-candidates": freeze_candidates, "verify-candidates": verify_candidates,
     "freeze-splits": freeze_amended_splits, "clean-reruns": clean_reruns}[action]()

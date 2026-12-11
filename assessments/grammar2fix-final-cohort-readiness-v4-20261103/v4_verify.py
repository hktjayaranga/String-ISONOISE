#!/usr/bin/env python3
"""Read-only v4 provenance and bounded validation-label verification."""
from __future__ import annotations

from collections import Counter, defaultdict
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
V3 = OUT.parent / "grammar2fix-expanded-readiness-v3-20261103"
sys.path.insert(0, str(ROOT / "src"))
from string_isonoise.oracle.c_trusted_oracle import resolve_c_subject, CProgramTrustedOracle
from string_isonoise.oracle.trusted_oracle import QuixBugsOracle


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def key(row):
    return row["benchmark_family"], row["subject_identifier"]


def value(row):
    return tuple(row["input_components"]) if "input_components" in row else (Path(row["input_path"]).read_text(encoding="utf-8").rstrip("\n"),)


def digest_value(x):
    return hashlib.sha256(repr(x).encode()).hexdigest()


def original_records():
    mapped = {}
    for name in ("full_original_suite_probes.jsonl", "legacy_compiler_case_probes.jsonl"):
        for line in (V3 / name).read_text().splitlines():
            row = json.loads(line)
            mapped[key(row) + (row["input_path"],)] = row
    quix = {}
    for row in json.loads((V3 / "quix_original_full_recheck.json").read_text()):
        quix[(row["subject_identifier"], row["input_index"])] = row
    return mapped, quix


def check_original(row, family, sid, c_records, q_records):
    if row.get("input_path") is None:
        return {"source": "assessment-derived", "matches": None}
    path = row["input_path"]
    if "#" in path:
        source, index = path.rsplit("#", 1)
        if not index.isdigit():
            return {"source": "assessment-derived", "matches": None, "provenance_path": path}
        if Path(source).name.endswith(".json") and index.isdigit():
            original = q_records.get((Path(source).stem, int(index)))
            if original is None:
                return {"source": "missing_original_quix_probe", "matches": False}
            labels = [x["label"] for x in original["repeats"]]
            return {"source": "v3_full_original_quix_recheck", "matches": labels == [row["label"]] * len(labels)
                    and all(x["golden_matches_expected"] for x in original["repeats"]),
                    "input_sha256": sha(source), "repeat_labels": labels}
    original = c_records.get((family, sid, path))
    if original is None:
        return {"source": "missing_original_c_probe", "matches": False}
    return {"source": "v3_full_original_c_suite", "matches": original["label"] == row["label"]
            and bool(original.get("golden_matches_expected"))
            and sha(path) == row["input_sha256"],
            "recorded_label": original["label"], "golden_matches_expected": original.get("golden_matches_expected"),
            "input_sha256": sha(path)}


def run_representative(subject, probe):
    family, sid = key(subject)
    rows = subject["validation"]
    reps = []
    for label in ("FAIL", "PASS"):
        matches = sorted((x for x in rows if x["label"] == label),
                         key=lambda x: x.get("canonical_input_sha256") or repr(value(x)))
        reps.append(matches[0])
    # All newly allocated original holdouts, and all small QuixBugs holdouts, get repeated checks.
    ids = {repr(value(x)) for x in reps}
    for row in subject["new_validation_from_original_train"] + subject.get("quix_v4_new_validation", []) + (rows if family == "QuixBugs" else []):
        if repr(value(row)) not in ids:
            reps.append(row)
            ids.add(repr(value(row)))
    if family == "QuixBugs":
        oracle = QuixBugsOracle(Path(probe["mirror_root"]), sid, timeout_seconds=2)
    else:
        typ = "Codeflaws" if family == "Codeflaws" else "IntroClass"
        spec = resolve_c_subject(typ, Path(probe["mirror_root"]), sid,
                                 build_root=OUT / "disposable_c_builds", require_binaries=True)
        oracle = CProgramTrustedOracle(spec, timeout_seconds=2)
    checks = []
    for row in reps:
        x = value(row)
        repeats = []
        for _ in range(2):
            start = time.monotonic()
            try:
                if family == "QuixBugs":
                    b = oracle.run("buggy", x)
                    g = oracle.run("golden", x)
                    valid = b[0] == "returned" and g[0] == "returned"
                    label = ("PASS" if b[1] == g[1] else "FAIL") if valid else None
                    b_hash, g_hash = digest_value(b), digest_value(g)
                    b_value, g_value = b[1], g[1]
                else:
                    b_value = oracle.run("buggy", x)
                    g_value = oracle.run("golden", x)
                    label = "PASS" if b_value == g_value else "FAIL"
                    b_hash = hashlib.sha256(b_value.encode()).hexdigest()
                    g_hash = hashlib.sha256(g_value.encode()).hexdigest()
                repeats.append({"outcome": "LABELLED" if label else "UNLABELLED", "label": label,
                                "buggy_output_sha256": b_hash, "golden_output_sha256": g_hash,
                                "buggy_value": b_value if family == "QuixBugs" else None,
                                "golden_value": g_value if family == "QuixBugs" else None,
                                "elapsed_seconds": round(time.monotonic() - start, 4)})
            except Exception as exc:
                repeats.append({"outcome": "UNLABELLED", "exception_type": type(exc).__name__,
                                "exception": str(exc), "elapsed_seconds": round(time.monotonic() - start, 4)})
        checks.append({"input_path": row.get("input_path"), "input_components": list(x),
                       "input_identity": row.get("canonical_input_sha256") or digest_value(x),
                       "expected_label": row["label"], "repeats": repeats,
                       "stable_and_matches_expected": all(z.get("label") == row["label"] for z in repeats)
                       and repeats[0].get("buggy_output_sha256") == repeats[1].get("buggy_output_sha256")
                       and repeats[0].get("golden_output_sha256") == repeats[1].get("golden_output_sha256")})
    return checks


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--alias-only", action="store_true")
    parser.add_argument("--quix-amended", action="store_true")
    args = parser.parse_args()
    split_file = ("prospective_quix_validation_amendment_before_clean_rerun.json" if args.quix_amended
                  else "prospective_rate_alias_extension_freeze.json" if args.alias_only
                  else "prospective_validation_split_freeze.json")
    split = json.loads((OUT / split_file).read_text())["subjects"]
    probes = {key(x): x for x in (json.loads(line) for line in (OUT / "bounded_clean_preflight_results.jsonl").read_text().splitlines())}
    if args.alias_only:
        probes.update({key(x): x for x in (json.loads(line) for line in (OUT / "rate_alias_clean_preflight_results.jsonl").read_text().splitlines())})
    if args.quix_amended:
        probes.update({key(x): x for x in json.loads((OUT / "quix_v4_amended_clean_preflight_results.json").read_text())})
    amendments = {key(x): x for x in json.loads((OUT / "prospective_identity_amendments_before_rerun.json").read_text())["subjects"]}
    amended_probes = {key(x): x for x in (json.loads(line) for line in (OUT / "amended_clean_preflight_results.jsonl").read_text().splitlines())}
    c_records, q_records = original_records()
    result = []
    for original_subject in split:
        subject = amendments.get(key(original_subject), original_subject)
        family, sid = key(subject)
        probe = amended_probes.get((family, sid), probes.get((family, sid)))
        train = {value(x) for x in subject["training"]}
        val = {value(x) for x in subject["validation"]}
        originals = [check_original(x, family, sid, c_records, q_records) for x in subject["validation"]]
        copied_match = bool(probe) and all(
            sha(Path(probe["original_root"]) / relative) == expected
            and (relative.startswith("json_testcases/") or sha(Path(probe["mirror_root"]) / relative) == expected)
            for relative, expected in probe.get("copied_input_and_source_hashes", {}).items())
        checks = run_representative(subject, probe) if probe and probe["result"] == "EVIDENCE_LOADED" else []
        record = {"benchmark_family": family, "subject_identifier": sid,
                  "prospective_train_original_count": len(subject["training"]),
                  "prospective_validation_distinct_count": len(val),
                  "validation_labels": dict(Counter(x["label"] for x in subject["validation"])),
                  "train_validation_identity_disjoint": not train & val,
                  "all_original_validation_records_verified": all(x["matches"] is True for x in originals if x["source"] != "assessment-derived"),
                  "original_record_failures": [x for x in originals if x["matches"] is False],
                  "assessment_derived_validation_count": sum(x["source"] == "assessment-derived" for x in originals),
                  "copied_source_and_training_hashes_match": copied_match,
                  "clean_probe_outcome": probe["result"] if probe else None,
                  "clean_probe_validation_overlap_count": probe.get("validation_overlap_count") if probe else None,
                  "uses_prospective_identity_amendment": (family, sid) in amendments,
                  "representative_rechecks": checks,
                  "rechecks_all_stable_and_matching": bool(checks) and all(x["stable_and_matches_expected"] for x in checks)}
        result.append(record)
        print(family, sid, len(checks), record["rechecks_all_stable_and_matching"], flush=True)
    path = OUT / ("validation_label_and_provenance_rechecks_quix_amended.json" if args.quix_amended
                  else "validation_label_and_provenance_rechecks_aliases.json" if args.alias_only
                  else "validation_label_and_provenance_rechecks.json")
    assert not path.exists()
    path.write_text(json.dumps(result, indent=2) + "\n")
    print("verified", len(result), "all stable", sum(x["rechecks_all_stable_and_matching"] for x in result))


if __name__ == "__main__":
    main()

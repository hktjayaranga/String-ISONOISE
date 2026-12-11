#!/usr/bin/env python3
"""Freeze candidate input-identity splits before any new v3 clean evidence run."""

from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path

OUT = Path(__file__).resolve().parent
V2 = OUT.parent / "grammar2fix-feasibility-v2-20261103"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def case_identity(record):
    return record["serialized_stdin_sha256"]


def compact(record):
    return {"input_path": record["input_path"], "input_sha256": record["input_sha256"],
            "canonical_input_sha256": case_identity(record), "label": record["label"],
            "golden_matches_original_expected": record.get("golden_matches_expected")}


def main():
    path = OUT / "prospective_train_validation_splits.json"
    assert not path.exists(), "Create-only split freeze"
    identities = json.loads((V2 / "subject_feasibility_inventory.json").read_text())
    all_c = defaultdict(list)
    for file in (OUT / "full_original_suite_probes.jsonl", OUT / "legacy_compiler_case_probes.jsonl"):
        for line in file.read_text().splitlines():
            record = json.loads(line)
            all_c[(record["benchmark_family"], record["subject_identifier"])].append(record)
    all_q = defaultdict(list)
    for record in json.loads((V2 / "quixbugs_original_case_probes.json").read_text()):
        all_q[record["subject_identifier"]].append(record)
    output = []
    for subject in identities:
        family, sid = subject["benchmark_family"], subject["subject_identifier"]
        if family == "QuixBugs":
            records = []
            for case in all_q[sid]:
                records.append({"input_path": case["input_source"] + "#" + str(case["input_index"]),
                                "input_sha256": case["input_identity_sha256"],
                                "canonical_input_sha256": case["serialized_sha256"],
                                "input_components": case["input_components"], "label": case["label"],
                                "golden_matches_original_expected": case["golden_matches_expected"]})
            dedup = {x["canonical_input_sha256"]: x for x in records if x["label"]}
            vals = list(dedup.values())
            fail = sorted((x for x in vals if x["label"] == "FAIL"), key=lambda x: x["canonical_input_sha256"])
            passed = sorted((x for x in vals if x["label"] == "PASS"), key=lambda x: x["canonical_input_sha256"])
            validation = [x for x in (fail[-1:] + passed[-1:]) if x]
            validation_ids = {x["canonical_input_sha256"] for x in validation}
            training = [x for x in vals if x["canonical_input_sha256"] not in validation_ids]
            split_rule = "Hold out lexicographically greatest canonical original FAIL and PASS; retain remaining original cases for training."
        else:
            records = [compact(x) for x in all_c.get((family, sid), []) if x["label"]]
            if family == "Codeflaws":
                train_raw = [x for x in records if not Path(x["input_path"]).name.startswith("heldout-")]
                validation_raw = [x for x in records if Path(x["input_path"]).name.startswith("heldout-")]
                training = list({x["canonical_input_sha256"]: x for x in train_raw}.values())
                train_ids = {x["canonical_input_sha256"] for x in training}
                validation = list({x["canonical_input_sha256"]: x for x in validation_raw
                                   if x["canonical_input_sha256"] not in train_ids}.values())
                split_rule = "Original input-* for training; original heldout-input-* for validation after canonical serialized-input deduplication."
            else:
                vals = list({x["canonical_input_sha256"]: x for x in records}.values())
                fail = sorted((x for x in vals if x["label"] == "FAIL"), key=lambda x: x["canonical_input_sha256"])
                passed = sorted((x for x in vals if x["label"] == "PASS"), key=lambda x: x["canonical_input_sha256"])
                validation = [x for x in (fail[-1:] + passed[-1:]) if x]
                val_ids = {x["canonical_input_sha256"] for x in validation}
                training = [x for x in vals if x["canonical_input_sha256"] not in val_ids]
                split_rule = "Hold out lexicographically greatest canonical original FAIL and PASS; retain remaining original cases for training."
        train_ids = {x["canonical_input_sha256"] for x in training}
        val_ids = {x["canonical_input_sha256"] for x in validation}
        assert not train_ids & val_ids
        labels_train = dict(Counter(x["label"] for x in training))
        labels_validation = dict(Counter(x["label"] for x in validation))
        protected = sorted((x for x in training if x["label"] == "FAIL"), key=lambda x: x["canonical_input_sha256"])
        output.append({"benchmark_family": family, "subject_identifier": sid,
                       "split_rule": split_rule, "original_test_suite_sha256": subject["original_test_suite_sha256"],
                       "training": training, "validation": validation,
                       "training_labels": labels_train, "validation_labels": labels_validation,
                       "protected_failing_input": protected[0] if protected else None,
                       "canonical_overlap_count": len(train_ids & val_ids),
                       "validation_fail_f1_support": labels_validation.get("FAIL", 0),
                       "two_class_validation": labels_validation.get("FAIL", 0) > 0 and labels_validation.get("PASS", 0) > 0})
    assert len(output) == 348
    body = {"schema_version": 1, "purpose": "prospective assessment-only split, not final protocol approval",
            "source_v2_inventory_sha256": digest((V2 / "subject_feasibility_inventory.json").read_bytes()),
            "subjects": output}
    path.write_text(json.dumps(body, indent=2) + "\n")
    (OUT / "prospective_split_sha256.txt").write_text(digest(path.read_bytes()) + "\n")
    print("split subjects", len(output), "two-class validation", sum(x["two_class_validation"] for x in output),
          "training FAIL", sum(x["protected_failing_input"] is not None for x in output))


if __name__ == "__main__":
    main()

"""Read-only reconstruction and separate personal acceptance of envelope validation."""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path

from tools.full_rq1_stage_c3_v1.contract import input_identity, require, sha
from tools.full_rq1_validation_envelope_v1.verifier import verify_attempt
from tools.full_rq1_validation_envelope_host_v1.verifier import verify as verify_host
from tools.full_rq1_collision_v2.envelope import derive_exclusions

ROOT = Path(__file__).resolve().parents[2]
ASSESSMENT = ROOT / "assessments/full-rq1-envelope-freeze-clean-003-v1-20261110"
DATASET = ASSESSMENT / "IVP_ENVELOPE_001_VERIFIED_FROZEN_DATASET_v1.json"
DATASET_SHA = "ee8cb4c02c3836a9cfc6aa93acf4e363dacb60cf6b394255d60d1190cb02a0f4"
ACCEPTANCE = ASSESSMENT / "DATASET_RESEARCHER_ACCEPTANCE_PENDING_v1.json"
ACCEPTANCE_CONFIRMATION = (
    "I accept the exact 64-input prospective query-envelope validation dataset for "
    "QuixBugs/is_valid_parenthesization with SHA-256 " + DATASET_SHA +
    ", containing 52 PASS and 12 FAIL inputs, for separately authorized RQ1 "
    "integration preparation only; this acceptance does not authorize learning execution.")


def load(path: Path) -> dict:
    require(path.is_file() and not path.is_symlink(), f"Missing or linked evidence: {path}")
    result = json.loads(path.read_text(encoding="utf-8"))
    require(type(result) is dict, "Expected JSON object")
    return result


def validate_rows(dataset: dict, summary: dict, config: dict, preview: dict,
                  exclusions: dict) -> dict:
    """Verify exact ordered identities, domains, defined labels and envelope separation."""
    rows = dataset["validation"]
    require(len(rows) == dataset["validation_count"] == 64 and
            len(summary["retained"]) == 64 and summary["proposals_recorded"] == 500,
            "Validation size or prospective proposal denominator changed")
    forbidden = {input_identity(value) for name in
                 ("original_suite_inputs", "training_inputs", "prescan_inputs", "protected_inputs")
                 for value in exclusions[name]}
    seen = set()
    counts = Counter()
    for row, raw, planned in zip(rows, summary["retained"],
                                 preview["planned_eligible_executions"], strict=True):
        value = row["input"]
        require(type(value) is list and len(value) == 1 and type(value[0]) is str and
                0 <= len(value[0]) <= 20 and set(value[0]) <= set("()"),
                "Validation input is outside the source-defined domain")
        key = input_identity(value)
        require(key == row["input_sha256"] == raw["input_sha256"] == planned["input_sha256"] and
                value == raw["input"] == planned["input"] and
                row["proposal_index"] == raw["proposal_index"] == planned["proposal_index"],
                "Frozen input, order or proposal identity changed")
        require(key not in seen and key not in forbidden, "Duplicate or forbidden validation identity")
        require(raw["outcome"] in {"DEFINED_PASS", "DEFINED_FAIL"} and
                row["label"] == raw["outcome"].removeprefix("DEFINED_"),
                "Frozen label is not supported by a defined raw outcome")
        seen.add(key)
        counts[row["label"]] += 1
    envelope = derive_exclusions(config, [row["input"] for row in rows])
    require(not envelope["excluded"], "Prospective validation intersects the query envelope")
    require(len(rows) >= 20 and counts["PASS"] >= 5 and counts["FAIL"] >= 5 and
            dict(counts) == dataset["label_counts"] == {"PASS": 52, "FAIL": 12},
            "Validation class support changed or is inadequate")
    return {"validation_count": len(rows), "label_counts": dict(counts),
            "forbidden_overlap": 0, "query_envelope_overlap": 0}


def verify_dataset() -> tuple[dict, dict]:
    require(sha(DATASET) == DATASET_SHA, "Frozen prospective dataset changed")
    dataset = load(DATASET)
    require(dataset.get("status") == "VERIFIED_FROZEN_PENDING_RESEARCHER_ACCEPTANCE" and
            dataset.get("canonical_identity") == "QuixBugs/is_valid_parenthesization" and
            dataset.get("methodology_version") == "full-rq1-collision-policy-1.0.1" and
            dataset.get("methodology_revision_provenance") ==
            "Prospective envelope amendment adopted after disposable attempt 002 collision" and
            dataset.get("output_contract") == "PYTHON_BOOL" and
            dataset.get("prescan_executed") is False,
            "Dataset scope or prospective methodology changed")
    for value in dataset["evidence_files"].values():
        require(sha(Path(value["path"])) == value["sha256"], "Dataset evidence fingerprint changed")
    attempt = Path(dataset["attempt_path"])
    source = verify_attempt(attempt)
    source_receipt = Path(dataset["envelope_receipt_path"])
    host = verify_host(source_receipt)
    require(source == load(source_receipt) and source["result"] == "PASS" and
            host == load(Path(dataset["host_verification_receipt_path"])) and
            host["result"] == "HOST_AND_ENVELOPE_RECONCILED" and
            source["file_inventory_sha256"] == dataset["attempt_inventory_sha256"],
            "Raw-source or host evidence no longer reconstructs")
    for role in ("buggy", "golden"):
        require(sha(Path(dataset["source_paths"][role])) == dataset["source_sha256"][role],
                "Subject source fingerprint changed")
    require(sha(Path(dataset["training_suite_path"])) == dataset["training_suite_sha256"],
            "Frozen training-only suite changed")
    config, preview = load(Path(dataset["envelope_config_path"])), load(Path(dataset["envelope_preview_path"]))
    result = validate_rows(dataset, load(attempt / "summary.json"), config, preview,
                           load(attempt / "bindings/exclusions.json"))
    return dataset, {"result": "VERIFIED_FROZEN_DATASET_RECONSTRUCTED",
                     "dataset_sha256": DATASET_SHA, **result,
                     "source_result": source["result"], "host_result": host["result"],
                     "researcher_acceptance_status": load(ACCEPTANCE)["status"],
                     "source_programs_executed": False, "learning_executed": False}


def validate_acceptance(record: dict) -> None:
    require(record.get("decision") == "RQ1_ENVELOPE_VALIDATION_DATASET_ACCEPTANCE" and
            record.get("status") == "APPROVED_VALIDATION_DATASET_ACCEPTANCE" and
            record.get("dataset_path") == str(DATASET) and
            record.get("dataset_sha256") == DATASET_SHA and
            record.get("confirmation") == ACCEPTANCE_CONFIRMATION and
            record.get("execution_authorized") is False and
            type(record.get("researcher_name")) is str and record["researcher_name"].strip() and
            type(record.get("review_date")) is str and
            re.fullmatch(r"\d{4}-\d{2}-\d{2}", record["review_date"]),
            "Separate researcher dataset acceptance is pending or changed")


def require_acceptance() -> None:
    validate_acceptance(load(ACCEPTANCE))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args()
    require(not args.receipt.exists() and not args.receipt.is_relative_to(Path(load(DATASET)["attempt_path"])),
            "Dataset verification receipt must be create-only outside raw collection")
    _, result = verify_dataset()
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    with args.receipt.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, sort_keys=True, indent=2)
        stream.write("\n")
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

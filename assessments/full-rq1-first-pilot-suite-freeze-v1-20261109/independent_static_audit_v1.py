"""Read-only source/suite audit. Never imports or executes subject programs.

Writes one create-only static audit receipt in this assessment directory.
This is not an executable-collection precheck and cannot authorize a pre-scan.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
QUIX = Path("/home/thilina-jayaranga/Documents/QuixBugs")
SUBJECT = "is_valid_parenthesization"
EXPECTED_SUITE_SHA = "f1a1baef1f3c7709b7326abc5949eb73e1442756fb68e06b48a360151a13b771"
EXPECTED_BUGGY_SHA = "2340cddfce49b055a5a7a70c3341351bf130702512278bafaed5d5b345d0ba60"
EXPECTED_GOLDEN_SHA = "77d7131ce9cadd9876621835bbf18f8299ee52882a1860593409260e41cbb559"
EXPECTED_LIST_SHA = "8a12e7a8d5f09d88971d01ab67827365d232568cf47798944e1cb255f4f29fc5"
EXPECTED_DOMAIN_SHA = "18598f3d369a0d7d3883eaa00d6a55615a603ea18d6c865aa04634b65fb3dd58"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(ok: bool, description: str, checks: dict[str, bool]) -> None:
    checks[description] = bool(ok)
    if not ok:
        raise ValueError(description)


def canonical_input(value: list[str]) -> tuple[str, str]:
    encoded = json.dumps(value, ensure_ascii=True, separators=(",", ":")).encode("utf-8")
    return encoded.decode("utf-8"), hashlib.sha256(encoded).hexdigest()


def main() -> None:
    checks: dict[str, bool] = {}
    stage_a = json.loads((ROOT / "assessments/full-rq1-stage-a-v2-approval-20261107/FULL_RQ1_STAGE_A_V2_RESEARCHER_APPROVAL.json").read_text())
    require(stage_a["decision_status"] == "APPROVED_STAGE_A_ONLY", "stage_a_approval_scope", checks)
    for bound in stage_a["approved_document_bindings"]:
        require(sha(ROOT / bound["path"]) == bound["sha256"], "stage_a_document_" + Path(bound["path"]).name, checks)

    inventory = json.loads((ROOT / "assessments/full-rq1-stage-b-collector-correction-v3-20261109/STAGE_B_V3_IMPLEMENTATION_SHA256.json").read_text())
    source_hashes = {name: sha(ROOT / "tools/full_rq1_validation_v3" / name) for name in inventory["implementation_sha256"]}
    require(source_hashes == inventory["implementation_sha256"], "stage_b_v3_all_seven_source_hashes", checks)
    compact = json.dumps(source_hashes, sort_keys=True, separators=(",", ":")).encode("utf-8")
    require(hashlib.sha256(compact).hexdigest() == EXPECTED_LIST_SHA, "stage_b_v3_implementation_list", checks)

    original = QUIX / "json_testcases" / (SUBJECT + ".json")
    snapshot = HERE / "training_only_suite_snapshot/json_testcases" / (SUBJECT + ".json")
    require(original.is_file() and snapshot.is_file() and original.read_bytes() == snapshot.read_bytes(), "snapshot_byte_equal_original", checks)
    require(sha(original) == EXPECTED_SUITE_SHA and sha(snapshot) == EXPECTED_SUITE_SHA, "suite_sha256", checks)
    buggy = QUIX / "python_programs" / (SUBJECT + ".py")
    golden = QUIX / "correct_python_programs" / (SUBJECT + ".py")
    require(sha(buggy) == EXPECTED_BUGGY_SHA and sha(golden) == EXPECTED_GOLDEN_SHA, "buggy_and_reference_sha256", checks)

    rows = [json.loads(line) for line in snapshot.read_text(encoding="utf-8").splitlines() if line.strip()]
    require(len(rows) == 3, "exact_three_suite_cases", checks)
    require(all(type(row) is list and len(row) == 2 and type(row[0]) is list and len(row[0]) == 1
                and type(row[0][0]) is str and type(row[1]) is bool for row in rows), "one_string_and_boolean_suite_metadata", checks)
    expected_order = ["((()()))()", ")()(", "(("]
    require([row[0][0] for row in rows] == expected_order, "exact_original_case_order", checks)
    require(all(0 <= len(s) <= 20 and set(s) <= {"(", ")"} for s in expected_order), "original_cases_inside_proposed_domain", checks)
    serializations = [canonical_input(row[0]) for row in rows]
    ids = [digest for _, digest in serializations]
    require(len(set(ids)) == 3, "three_distinct_canonical_input_identities", checks)

    suite_inventory_path = HERE / "TRAINING_ONLY_SUITE_IDENTITY_INVENTORY_v1.json"
    suite_inventory = json.loads(suite_inventory_path.read_text(encoding="utf-8"))
    require(suite_inventory["case_count"] == 3 and suite_inventory["original_suite_sha256"] == EXPECTED_SUITE_SHA
            and suite_inventory["training_only_snapshot_sha256"] == EXPECTED_SUITE_SHA, "inventory_suite_binding", checks)
    require(all(row["index"] == i and row["input"] == rows[i][0] and row["serialized_input"] == serializations[i][0]
                and row["input_sha256"] == ids[i] and row["original_suite_expected_output"] is rows[i][1]
                for i, row in enumerate(suite_inventory["case_order"])), "inventory_exact_cases_and_serialization", checks)
    require(suite_inventory["protected_failing_input"] == ["(("] and
            suite_inventory["protected_failing_input_sha256"] == ids[2], "inventory_protected_seed", checks)

    exclusions_path = HERE / "PROPOSED_EXCLUSION_UNION_v1.json"
    exclusions = json.loads(exclusions_path.read_text(encoding="utf-8"))
    require(exclusions["canonical_identity"] == "QuixBugs/" + SUBJECT, "exclusion_identity", checks)
    for key in ("original_suite_inputs", "training_inputs", "prescan_inputs"):
        require(exclusions[key] == [row[0] for row in rows], "exclusion_" + key + "_ordered", checks)
    require(exclusions["protected_inputs"] == [["(("]], "exclusion_protected_exact", checks)
    union = {canonical_input(value)[1] for key in ("original_suite_inputs", "training_inputs", "prescan_inputs", "protected_inputs")
             for value in exclusions[key]}
    require(exclusions["union_input_sha256_sorted"] == sorted(union) and len(union) == 3
            and exclusions["union_distinct_count"] == 3, "complete_distinct_exclusion_union", checks)
    require(exclusions["training_only_snapshot_sha256"] == EXPECTED_SUITE_SHA, "exclusion_snapshot_binding", checks)

    runner = ROOT / "external/grammar2fix/QuixBugs_GE.py"
    driver = ROOT / "external/grammar2fix/Drivers/QuixbugsDriver.py"
    require(sha(runner) == "f7e18d855ed5ce66b67d78d0c7da1f5f10767cd342a07edcd2c37fb11f7b1bb0"
            and sha(driver) == "e0ca5cce9350d7bca5311af4752b3dabb3fe69b047c4e735a2e5bbc3be756096", "upstream_source_hashes", checks)
    require("test_cases=q_driver.get_test_cases(prog_name)" in runner.read_text()
            and 'self.__bug_path+"/json_testcases/"+algo+".json"' in driver.read_text(), "static_upstream_default_suite_route", checks)

    receipt_path = HERE / "PRESCAN_CONFIGURATION_ONLY_RECEIPT_v1.json"
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    require(receipt["status"] == "VERIFIED" and receipt["receipt_type"] == "PRE_COLLECTION_TRAINING_ONLY_CONFIGURATION_VERIFICATION"
            and receipt["canonical_identity"] == "QuixBugs/" + SUBJECT and receipt["training_only_prescan"] is True,
            "receipt_configuration_scope", checks)
    require(receipt["actual_prescan_executed"] is False and receipt["subject_program_executed_for_this_receipt"] is False
            and receipt["validation_inputs_generated_for_this_receipt"] is False and receipt["learning_executed_for_this_receipt"] is False
            and receipt["live_c3_worker_route_verified"] is False, "receipt_no_executed_claim", checks)
    require(receipt["training_only_suite_snapshot_sha256"] == sha(snapshot)
            and receipt["training_only_identity_inventory_sha256"] == sha(suite_inventory_path)
            and receipt["exclusions_sha256"] == sha(exclusions_path)
            and receipt["ordered_training_and_prescan_input_sha256"] == ids
            and receipt["protected_failing_input_sha256"] == ids[2], "receipt_exact_identity_bindings", checks)
    require(receipt["upstream_runner_sha256"] == sha(runner) and receipt["upstream_driver_sha256"] == sha(driver),
            "receipt_upstream_source_bindings", checks)

    domain = {"components": [{"min_length": 0, "max_length": 20, "alphabet": "()", "first_alphabet": "()"}],
              "transport": "PYTHON_TYPED_JSON"}
    domain_digest = hashlib.sha256(json.dumps(domain, ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    require(domain_digest == EXPECTED_DOMAIN_SHA, "proposed_domain_digest", checks)
    result = {
        "schema_version": "1.0",
        "status": "PASS_STATIC_CONFIGURATION_ONLY",
        "canonical_identity": "QuixBugs/" + SUBJECT,
        "checks": checks,
        "check_count": len(checks),
        "original_suite_sha256": sha(original),
        "training_only_snapshot_sha256": sha(snapshot),
        "suite_inventory_sha256": sha(suite_inventory_path),
        "exclusions_sha256": sha(exclusions_path),
        "configuration_only_receipt_sha256": sha(receipt_path),
        "stage_b_v3_implementation_list_sha256": EXPECTED_LIST_SHA,
        "ordered_input_sha256": ids,
        "excluded_distinct_identities": sorted(union),
        "actual_prescan_executed_by_this_audit": False,
        "subject_program_executed_by_this_audit": False,
        "validation_inputs_generated_by_this_audit": False,
        "live_c3_worker_route_verified": False,
        "researcher_executable_collection_approval": "NOT_GRANTED",
        "rq1_eligibility": "PENDING_EVIDENCE",
    }
    output = HERE / "INDEPENDENT_STATIC_CONFIGURATION_AUDIT_v1.json"
    with output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(json.dumps({"status": result["status"], "checks": len(checks), "receipt_sha256": result["configuration_only_receipt_sha256"]}))


if __name__ == "__main__":
    main()

"""Standalone read-only audit. It never imports a benchmark source or creates output."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
MANIFEST = HERE / "IVP_VALIDATION_001_EXECUTABLE_MANIFEST_PENDING_v1.json"
AUTH = HERE / "IVP_VALIDATION_001_RESEARCHER_AUTHORIZATION_PENDING_v1.json"
INVENTORY = HERE / "IVP_VALIDATION_001_IMPLEMENTATION_SHA256_v1.json"
DECISION = HERE / "SOURCE_DECISION_CLEARED_FOR_COLLECTION_v1.json"


def sha(path: Path | str) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for part in iter(lambda: stream.read(1 << 20), b""):
            h.update(part)
    return h.hexdigest()


def load(path: Path) -> dict:
    result = json.loads(path.read_text(encoding="utf-8"))
    assert type(result) is dict
    return result


def audit() -> dict:
    m, a, i, d = (load(path) for path in (MANIFEST, AUTH, INVENTORY, DECISION))
    row = m["subjects"][0]
    assert len(m["subjects"]) == 1
    assert m["campaign"] == a["campaign"] == "FULL_RQ1_VALIDATION_COLLECTION_V1"
    assert row["canonical_identity"] == "QuixBugs/is_valid_parenthesization"
    assert row["attempt_id"] == a["attempt_id"] == "ivp-validation-001"
    assert a["status"] == "PENDING_RESEARCHER_EXECUTABLE_COLLECTION_APPROVAL"
    assert a["confirmation"] is a["researcher_name"] is a["review_date"] is None
    assert i["pending_authorization_sha256"] == sha(AUTH)
    assert a["manifest_sha256"] == i["manifest_sha256"] == sha(MANIFEST)
    assert a["resource_policy_sha256"] == i["resource_policy_sha256"] == sha(m["resource_policy_path"])
    assert m["resources"] == load(Path(m["resource_policy_path"]))
    assert m["resources"]["per_call_wall_seconds"] == 2
    assert m["resources"]["whole_attempt_seconds"] == 3600
    assert m["resources"]["aggregate_memory_bytes"] == 2147483648
    assert m["resources"]["max_pids"] == 32
    assert m["fixture_swap_max_bytes"] == a["fixture_swap_max_bytes"] == 0
    assert m["resources"]["cgroup_path"] == m["fixture_cgroup"]
    assert a["output_root"] == m["output_root"]
    assert a["permitted_subjects"] == [row["canonical_identity"]]
    assert a["maximum_proposals"] == 500 and a["maximum_retained"] == 64
    assert row["python_return_type"] == d["python_return_type"] == "bool"
    assert d["status"] == "CLEARED_FOR_COLLECTION"
    assert d["validation_adequacy_status"] == "NOT_YET_DETERMINED"
    assert row["source_decision_sha256"] == i["source_decision_sha256"] == sha(DECISION)
    domain_sha = hashlib.sha256(json.dumps(row["domain"], sort_keys=True,
                                           ensure_ascii=True, separators=(",", ":")).encode()).hexdigest()
    assert d["domain_sha256"] == domain_sha
    receipt = load(Path(d["rq1_real_source_receipt_path"]))
    assert sha(d["rq1_real_source_receipt_path"]) == i["protected_seed_verification_sha256"]
    assert receipt["result"] == "VERIFIED_DEFINED_FAIL" and receipt["role_calls"] == 2
    assert receipt["buggy_value"] is True and receipt["golden_value"] is False
    assert receipt["verified_file_inventory_sha256"] == d["rq1_raw_attempt_inventory_sha256"]
    for role in ("buggy", "golden"):
        assert sha(row[f"{role}_program_path"]) == row[f"{role}_sha256"] == d[f"{role}_sha256"]
    for key in ("original_test_suite", "exclusions", "frontier", "prescan_isolation_receipt"):
        assert sha(row[key + "_path"]) == row[key + "_sha256"]
    assert sha(m["training_only_suite_snapshot_path"]) == m["training_only_suite_snapshot_sha256"]
    assert sha(row["python_execution"]["interpreter_path"]) == row["python_execution"]["interpreter_sha256"]
    for name, digest in i["v4_implementation_sha256"].items():
        assert sha(ROOT / "tools/full_rq1_validation_v4" / name) == digest
    for name, digest in i["wrapper_files"].items():
        assert sha(ROOT / "tools/full_rq1_validation_host_v1" / name) == digest
    assert a["host_wrapper_implementation_list_sha256"] == i["wrapper_implementation_list_sha256"]
    assert sha(ROOT / "tests/unit/test_full_rq1_validation_host_v1.py") == i["test_file_sha256"]
    assert not (Path(m["output_root"]) / row["attempt_id"]).exists()
    assert not Path(m["host_readiness_receipt_path"]).exists()
    assert not Path(m["host_run_receipt_path"]).exists()
    return {"result": "PASS_STATIC_PENDING_NO_COLLECTION",
            "manifest_sha256": sha(MANIFEST),
            "resource_policy_sha256": i["resource_policy_sha256"],
            "source_decision_sha256": sha(DECISION),
            "wrapper_implementation_list_sha256": i["wrapper_implementation_list_sha256"],
            "v4_implementation_list_sha256": i["v4_implementation_list_sha256"],
            "source_clearance_verification_sha256": i["protected_seed_verification_sha256"],
            "collection_authorization": "PENDING", "attempt_output_absent": True}


if __name__ == "__main__":
    print(json.dumps(audit(), indent=2, sort_keys=True))

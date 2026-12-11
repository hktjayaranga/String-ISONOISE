"""Read-only replay of the frozen first RQ1 validation dataset."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from tools.full_rq1_validation_v4.contract import input_sha256
from tools.full_rq1_validation_v4.verifier import verify_attempt
from tools.full_rq1_validation_host_v1.verifier import verify as verify_host

DATASET = Path(__file__).with_name("IVP_VALIDATION_001_ACCEPTED_FROZEN_DATASET_v1.json")
EXPECTED_SHA = "5580cc869ab240671b849bd3eea13f380390341014b52aef88fcf00e27d21b01"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check() -> dict:
    assert sha(DATASET) == EXPECTED_SHA
    d = json.loads(DATASET.read_text())
    raw = Path(d["attempt_path"])
    v4 = verify_attempt(raw)
    host = verify_host(Path(d["v4_receipt_path"]))
    assert v4 == json.loads(Path(d["v4_receipt_path"]).read_text())
    assert host == json.loads(Path(d["host_verification_receipt_path"]).read_text())
    assert sha(Path(d["v4_receipt_path"])) == d["v4_receipt_sha256"]
    assert sha(Path(d["host_verification_receipt_path"])) == d["host_verification_receipt_sha256"]
    assert sha(Path(d["host_run_receipt_path"])) == d["host_run_receipt_sha256"]
    assert sha(Path(d["host_readiness_receipt_path"])) == d["host_readiness_receipt_sha256"]
    assert v4["file_inventory_sha256"] == d["attempt_inventory_sha256"]
    assert v4["verified_proposals"] == d["proposal_count"] == 500
    assert v4["verified_retained_inputs"] == d["validation_count"] == 64
    assert d["label_counts"] == {"PASS": 48, "FAIL": 16}
    summary = json.loads((raw / "summary.json").read_text())
    exclusion = json.loads((raw / "bindings/exclusions.json").read_text())
    forbidden = {input_sha256(x) for field in ("original_suite_inputs", "training_inputs",
                                               "prescan_inputs", "protected_inputs")
                 for x in exclusion[field]}
    ids = set()
    for frozen, saved in zip(d["validation"], summary["retained"], strict=True):
        value = frozen["input"]
        assert type(value) is list and len(value) == 1 and type(value[0]) is str
        assert len(value[0]) <= 20 and set(value[0]) <= set("()")
        identity = input_sha256(value)
        assert identity == frozen["input_sha256"] == saved["input_sha256"]
        assert identity not in forbidden and identity not in ids
        assert frozen["label"] == saved["outcome"].removeprefix("DEFINED_")
        assert frozen["proposal_index"] == saved["proposal_index"]
        ids.add(identity)
    assert len(ids) == 64 and d["prescan_executed"] is False
    for role in ("buggy", "golden"):
        assert sha(Path(d["source_paths"][role])) == d["source_sha256"][role]
    assert sha(Path(d["training_suite_path"])) == d["training_suite_sha256"]
    assert sha(Path(d["exclusions_path"])) == d["exclusions_sha256"]
    assert sha(Path(d["prescan_isolation_receipt_path"])) == d["prescan_isolation_receipt_sha256"]
    return {"result": "ACCEPTED_DATASET_RECONSTRUCTED", "dataset_sha256": EXPECTED_SHA,
            "validation_count": 64, "label_counts": d["label_counts"],
            "forbidden_overlap": 0, "v4_result": v4["result"], "host_result": host["result"]}


if __name__ == "__main__":
    print(json.dumps(check(), sort_keys=True, indent=2))

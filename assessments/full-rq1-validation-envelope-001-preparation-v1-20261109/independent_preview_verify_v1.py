"""Read-only independent replay of the prospective input plan; no source calls."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.full_rq1_collision_v2.verifier import _minimizer_possible
from tools.full_rq1_validation_v4.verifier import _replay

HERE = Path(__file__).resolve().parent
CONFIG = HERE / "IVP_ENVELOPE_001_SUBJECT_CONFIG_v1.json"
PREVIEW = HERE / "IVP_ENVELOPE_001_CLASS_BLIND_PREVIEW_v1.json"
CONFIG_SHA = "9a54d092c8da16e7f792dcfe651e116c6ef94cf863584f5db1a7aa22d5369dd5"
PREVIEW_SHA = "1b496654c934ff928f74a80285ebce8e651cf2c965e99736112adb88834d301f"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def input_id(value: list[str]) -> str:
    return hashlib.sha256(json.dumps(value, ensure_ascii=True,
                                   separators=(",", ":")).encode()).hexdigest()


def verify() -> dict:
    assert sha(CONFIG) == CONFIG_SHA and sha(PREVIEW) == PREVIEW_SHA
    config = json.loads(CONFIG.read_text())
    preview = json.loads(PREVIEW.read_text())
    assert config["canonical_subject"] == "QuixBugs/is_valid_parenthesization"
    assert config["output_contract"] == "PYTHON_BOOL"
    assert config["domain"] == {"components": [{"min_length": 0, "max_length": 20,
                                                "alphabet": "()", "first_alphabet": "()"}],
                                "transport": "PYTHON_TYPED_JSON"}
    for role in ("buggy", "golden"):
        assert sha(Path(config["source_paths"][role])) == config["source_sha256"][role]
    suite = Path(config["training_suite_path"])
    assert sha(suite) == config["training_suite_sha256"]
    actual_suite = [json.loads(line)[0] for line in suite.read_text().splitlines() if line.strip()]
    assert actual_suite == config["original_suite_inputs"] == config["training_inputs"]
    assert actual_suite == config["protected_seed_candidates"] == config["planned_prescan_inputs"]
    assert sha(Path(config["upstream_delta_path"])) == config["upstream_delta_sha256"]
    assert len(preview["proposals"]) == 500 and preview["source_execution_authorized"] is False
    seen = set()
    selected = []
    expected = []
    exclusions = {input_id(x) for x in actual_suite}
    for index in range(500):
        value = _replay(config["canonical_subject"], index, config["domain"])
        key = input_id(value)
        if key in seen:
            disposition = "DUPLICATE_PROPOSAL"
        else:
            seen.add(key)
            if key in exclusions or any(_minimizer_possible(value, seed)
                                        for seed in actual_suite):
                disposition = "EXCLUDED_QUERY_ENVELOPE_OR_SUITE"
            elif len(selected) == 64:
                disposition = "NOT_EXECUTED_RETENTION_FULL"
            else:
                disposition = "PLANNED_ELIGIBLE_EXECUTION"
                selected.append({"proposal_index": index, "input": value, "input_sha256": key})
        expected.append({"proposal_index": index, "input": value,
                         "input_sha256": key, "disposition": disposition})
    assert preview["proposals"] == expected
    assert preview["planned_eligible_executions"] == selected
    assert len(selected) == 64
    assert _minimizer_possible(["("], ["(("])
    assert input_id(["("]) == "0ce700ccfb45cc201db39ad73a3b2d2c1e67808df731bd4ff5d26f94386bec75"
    counts = dict(Counter(x["disposition"] for x in expected))
    return {"result": "INDEPENDENT_PREVIEW_PASS", "config_sha256": CONFIG_SHA,
            "preview_sha256": PREVIEW_SHA, "proposal_count": 500,
            "disposition_counts": counts, "planned_eligible_executions": 64,
            "observed_disposable_002_collision_excluded": True,
            "source_programs_executed": False, "learning_executed": False}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args()
    result = verify()
    assert args.receipt.resolve().parent == HERE and not args.receipt.exists()
    with args.receipt.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, sort_keys=True, indent=2)
        stream.write("\n")
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

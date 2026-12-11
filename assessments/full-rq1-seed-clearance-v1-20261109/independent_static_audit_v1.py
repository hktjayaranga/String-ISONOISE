"""Read-only, stdlib-only audit of the pending two-call package; no source import."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
MANIFEST = HERE / "PROTECTED_SEED_CLEARANCE_MANIFEST_PENDING_v1.json"
POLICY = HERE / "PROTECTED_SEED_RESOURCE_POLICY_PENDING_v1.json"
HOST_AUTH = HERE / "HOST_READINESS_AUTHORIZATION_PENDING_v1.json"
RUN_AUTH = HERE / "TWO_CALL_CLEARANCE_AUTHORIZATION_PENDING_v1.json"
IMPLEMENTATION = ROOT / "tools/full_rq1_seed_clearance_v1"
EXPECTED_SOURCE = {
    "buggy": "2340cddfce49b055a5a7a70c3341351bf130702512278bafaed5d5b345d0ba60",
    "golden": "77d7131ce9cadd9876621835bbf18f8299ee52882a1860593409260e41cbb559",
}


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for part in iter(lambda: stream.read(1 << 20), b""):
            h.update(part)
    return h.hexdigest()


def load(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    assert type(data) is dict
    return data


def audit() -> dict:
    m, p, ha, ra = (load(path) for path in (MANIFEST, POLICY, HOST_AUTH, RUN_AUTH))
    assert m["subject"] == "QuixBugs/is_valid_parenthesization"
    assert m["benchmark_family"] == "QuixBugs" and m["family_rank"] == 1
    assert m["domain"] == {"components": [{"alphabet": "()", "first_alphabet": "()",
                                           "min_length": 0, "max_length": 20}],
                           "transport": "PYTHON_TYPED_JSON", "return_type": "bool"}
    assert m["protected_input"] == ["(("]
    assert m["source_sha256"] == EXPECTED_SOURCE
    assert m["resource_policy_sha256"] == digest(POLICY)
    assert p["cgroup_path"] == m["fixture_cgroup"]
    assert p["per_call_wall_seconds"] == 2
    assert p["aggregate_memory_bytes"] == 2147483648
    assert p["max_pids"] == 32
    assert p["whole_attempt_seconds"] == 3600
    assert m["clearance_wall_seconds"] == 15 and m["maximum_role_calls"] == 2
    for role, path in m["source_paths"].items():
        assert digest(Path(path)) == EXPECTED_SOURCE[role]
    for key in ("suite", "original_suite", "frontier", "exclusions", "prescan", "stage_a"):
        assert digest(Path(m[key + "_path"])) == m[key + "_sha256"]
    assert digest(Path(m["interpreter_path"])) == m["interpreter_sha256"]
    for name, expected in m["implementation_sha256"].items():
        assert digest(IMPLEMENTATION / name) == expected
    for name, expected in m["v4_implementation_sha256"].items():
        assert digest(ROOT / "tools/full_rq1_validation_v4" / name) == expected
    list_sha = hashlib.sha256(json.dumps(m["implementation_sha256"], sort_keys=True,
                                         separators=(",", ":")).encode()).hexdigest()
    assert list_sha == m["implementation_list_sha256"]
    assert ha["status"] == "PENDING_RESEARCHER_HOST_READINESS"
    assert ra["status"] == "PENDING_RESEARCHER_TWO_CALL_CLEARANCE"
    assert ha["manifest_sha256"] == ra["manifest_sha256"] == digest(MANIFEST)
    assert ha["resource_policy_sha256"] == ra["resource_policy_sha256"] == digest(POLICY)
    assert ha["implementation_list_sha256"] == ra["implementation_list_sha256"] == list_sha
    assert ha["confirmation"] is None and ra["confirmation"] is None
    assert not Path(m["output_path"]).exists()
    assert not Path(m["host_readiness_receipt_path"]).exists()
    return {
        "result": "PASS_STATIC_PENDING_NO_EXECUTION",
        "manifest_sha256": digest(MANIFEST),
        "resource_policy_sha256": digest(POLICY),
        "implementation_list_sha256": list_sha,
        "source_sha256": EXPECTED_SOURCE,
        "host_readiness_pending": True,
        "two_call_execution_pending": True,
        "output_absent": True,
    }


if __name__ == "__main__":
    print(json.dumps(audit(), indent=2, sort_keys=True))

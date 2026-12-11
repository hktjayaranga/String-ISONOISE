"""Static and researcher gates for one envelope collection in a private service."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from tools.full_rq1_validation_v4 import contract as v4
from tools.full_rq1_validation_envelope_v1 import contract as envelope
from tools.full_rq1_seed_clearance_v1.verifier import verify as verify_seed

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = Path(__file__).resolve().parent
FILES = ("__init__.py", "contract.py", "host.py", "bootstrap.py", "verifier.py")
ASSESSMENT = ROOT / "assessments/full-rq1-validation-envelope-001-preparation-v1-20261109"
MANIFEST = ASSESSMENT / "IVP_ENVELOPE_001_EXECUTABLE_MANIFEST_PENDING_v1.json"
MANIFEST_SHA = "0ce9bdf9e0a3950de9c50498424fa63aaeff5a887586f1c58efba637b3c0b524"
AUTH = ASSESSMENT / "IVP_ENVELOPE_001_RESEARCHER_AUTHORIZATION_PENDING_v1.json"
POLICY = ASSESSMENT / "IVP_ENVELOPE_001_RESOURCE_POLICY_PENDING_v1.json"
POLICY_SHA = "364dcbaff9d715a3394d41349c2c336517ce59f989632d12d3e0f781c717ad06"
SOURCE_DECISION = ROOT / "assessments/full-rq1-first-validation-collection-v1-20261109/SOURCE_DECISION_CLEARED_FOR_COLLECTION_v1.json"
SOURCE_DECISION_SHA = "ddc4d01920e32427dbc7e431e6423ac00225f181dd25a09bc94c362a42b320ec"
SEED_RECEIPT = ROOT / "data/full-rq1-ivp-protected-seed-clearance-verification-v1-20261109/ivp-protected-seed-clearance-001-verification.json"
SEED_RECEIPT_SHA = "b8e838c60a9e539018ed7813f2f5efb2d1b1f233763ddb3f5946723b323619af"
SEED_ATTEMPT = ROOT / "data/full-rq1-ivp-protected-seed-clearance-v1-20261109/ivp-protected-seed-clearance-001"
SUBJECT = "QuixBugs/is_valid_parenthesization"
ATTEMPT_ID = "ivp-validation-envelope-001"
SERVICE_UNIT = "string-isonoise-rq1-validation-envelope-001.service"
CONTROL_GROUP = "/system.slice/" + SERVICE_UNIT
CGROUP_ROOT = Path("/sys/fs/cgroup") / CONTROL_GROUP.lstrip("/")
CONTROLLER = CGROUP_ROOT / "controller"
FIXTURE = CGROUP_ROOT / "fixture"
OUTPUT_ROOT = ROOT / "data/full-rq1-validation-envelope-v1-20261109"
READINESS = ROOT / "data/full-rq1-validation-envelope-host-readiness-v1-20261109/ivp-validation-envelope-001.json"
RUN_RECEIPT = ROOT / "data/full-rq1-validation-envelope-host-run-v1-20261109/ivp-validation-envelope-001.json"


class GateError(RuntimeError):
    pass


def require(ok: bool, reason: str) -> None:
    if not ok:
        raise GateError(reason)


def sha(path: Path | str) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def load(path: Path | str) -> dict:
    path = Path(path)
    require(path.is_file() and not path.is_symlink(), f"Missing or linked JSON: {path}")
    result = json.loads(path.read_text(encoding="utf-8"))
    require(type(result) is dict, "JSON object required")
    return result


def implementation_hashes() -> dict[str, str]:
    return {name: sha(PACKAGE / name) for name in FILES}


def implementation_list_sha() -> str:
    return hashlib.sha256(json.dumps(implementation_hashes(), sort_keys=True,
                                     separators=(",", ":")).encode()).hexdigest()


def static(manifest_path: Path | str = MANIFEST) -> tuple[dict, dict]:
    """Never creates a cgroup or executes a benchmark program."""
    require(Path(manifest_path) == MANIFEST and sha(MANIFEST) == MANIFEST_SHA,
            "Exact envelope manifest path or SHA-256 changed")
    m = load(MANIFEST)
    require(m.get("campaign") == v4.CAMPAIGN and
            m.get("status") == "APPROVED_FOR_EXECUTABLE_COLLECTION" and
            m.get("researcher_authorization_gate") == "REQUIRES_SEPARATE_BOUND_APPROVAL_RECORD" and
            m.get("resource_policy_authorization_gate") == "REQUIRES_SEPARATE_BOUND_APPROVAL_RECORD" and
            len(m.get("subjects", [])) == 1 and
            m["subjects"][0].get("canonical_identity") == SUBJECT and
            m["subjects"][0].get("attempt_id") == ATTEMPT_ID and
            m.get("output_root") == str(OUTPUT_ROOT) and
            m.get("concurrency") == 1 and
            m.get("service_unit") == SERVICE_UNIT and m.get("service_uid") == 1000 and
            m.get("control_group") == CONTROL_GROUP and
            m.get("controller_cgroup") == str(CONTROLLER) and
            m.get("fixture_cgroup") == str(FIXTURE) and
            m.get("fixture_swap_max_bytes") == 0 and
            m.get("host_readiness_receipt_path") == str(READINESS) and
            m.get("host_run_receipt_path") == str(RUN_RECEIPT),
            "Campaign, subject, service or output scope changed")
    require(sha(POLICY) == POLICY_SHA and
            m.get("resource_policy_path") == str(POLICY) and
            m.get("resource_policy_sha256") == POLICY_SHA,
            "Resource-policy binding changed")
    policy = load(POLICY)
    v4.validate_resources(policy)
    require(m.get("resources") == policy and policy["cgroup_path"] == str(FIXTURE) and
            policy["per_call_wall_seconds"] == 2 and
            policy["whole_attempt_seconds"] == 3600 and
            policy["aggregate_memory_bytes"] == 2147483648 and
            policy["max_pids"] == 32,
            "Exact proposed resource limits changed")
    envelope.envelope_binding(m)
    require(sha(SOURCE_DECISION) == SOURCE_DECISION_SHA and
            m["subjects"][0].get("source_decision_path") == str(SOURCE_DECISION) and
            m["subjects"][0].get("source_decision_sha256") == SOURCE_DECISION_SHA and
            sha(SEED_RECEIPT) == SEED_RECEIPT_SHA and
            m.get("source_clearance_verification_sha256") == SEED_RECEIPT_SHA,
            "Protected-seed clearance binding changed")
    decision, receipt = load(SOURCE_DECISION), load(SEED_RECEIPT)
    require(decision.get("status") == "CLEARED_FOR_COLLECTION" and
            decision.get("canonical_identity") == SUBJECT and
            decision.get("python_return_type") == "bool" and
            decision.get("rq1_real_source_receipt_sha256") == SEED_RECEIPT_SHA and
            receipt.get("result") == "VERIFIED_DEFINED_FAIL" and
            receipt.get("buggy_value") is True and receipt.get("golden_value") is False and
            receipt.get("role_calls") == 2 and
            verify_seed(SEED_ATTEMPT) == receipt,
            "Protected-seed raw evidence failed reconstruction")
    subject = m["subjects"][0]
    for role in ("buggy", "golden"):
        require(sha(subject[f"{role}_program_path"]) == subject[f"{role}_sha256"],
                f"{role} source changed")
    for key in ("original_test_suite", "training_only_suite_snapshot"):
        path = subject[key + "_path"] if key == "original_test_suite" else m[key + "_path"]
        digest = subject[key + "_sha256"] if key == "original_test_suite" else m[key + "_sha256"]
        require(sha(path) == digest, f"{key} changed")
    for key in ("exclusions", "frontier", "prescan_isolation_receipt"):
        require(sha(subject[key + "_path"]) == subject[key + "_sha256"], f"{key} changed")
    require(sha(subject["python_execution"]["interpreter_path"]) ==
            subject["python_execution"]["interpreter_sha256"], "Interpreter changed")
    require(set(m.get("implementation_sha256", {})) == set(v4.IMPLEMENTATION_FILES) and
            all(sha(v4.PACKAGE / name) == digest for name, digest in
                m["implementation_sha256"].items()), "V4 implementation changed")
    require(not (OUTPUT_ROOT / ATTEMPT_ID).exists() and not READINESS.is_symlink() and
            not RUN_RECEIPT.exists(), "Create-only attempt or host receipt already exists")
    return m, policy


def approved(manifest_path: Path | str, auth_path: Path | str) -> tuple[dict, dict, dict]:
    m, p = static(manifest_path)
    require(Path(auth_path) == AUTH, "Wrong researcher authorization record")
    auth = load(auth_path)
    v4_list_sha = hashlib.sha256(json.dumps(m["implementation_sha256"], sort_keys=True,
                                            separators=(",", ":")).encode()).hexdigest()
    require(auth.get("schema_version") == "1.0" and auth.get("campaign") == v4.CAMPAIGN and
            auth.get("status") == "APPROVED_EXECUTABLE_COLLECTION" and
            auth.get("manifest_sha256") == MANIFEST_SHA and
            auth.get("resource_policy_sha256") == POLICY_SHA and
            auth.get("source_clearance_verification_sha256") == SEED_RECEIPT_SHA and
            auth.get("source_decision_sha256") == SOURCE_DECISION_SHA and
            auth.get("v4_implementation_list_sha256") == v4_list_sha and
            auth.get("host_wrapper_implementation_list_sha256") == implementation_list_sha() and
            auth.get("envelope_adapter_implementation_list_sha256") == envelope.implementation_list_sha() and
            auth.get("collision_policy_implementation_list_sha256") == envelope.COLLISION_SHA and
            auth.get("envelope_config_sha256") == envelope.CONFIG_SHA and
            auth.get("envelope_preview_sha256") == envelope.PREVIEW_SHA and
            auth.get("envelope_methodology_acknowledgement") == "Prospective envelope amendment adopted after disposable attempt 002 collision" and
            auth.get("no_automatic_retry") is True and
            auth.get("training_only_suite_sha256") == m["training_only_suite_snapshot_sha256"] and
            auth.get("exclusions_sha256") == m["subjects"][0]["exclusions_sha256"] and
            auth.get("prescan_receipt_sha256") == m["subjects"][0]["prescan_isolation_receipt_sha256"] and
            auth.get("protected_seed_input_sha256") == m["subjects"][0]["protected_failing_input_sha256"] and
            auth.get("attempt_id") == ATTEMPT_ID and
            auth.get("maximum_proposals") == 500 and auth.get("maximum_retained") == 64 and
            auth.get("per_call_wall_seconds") == 2 and auth.get("whole_attempt_seconds") == 3600 and
            auth.get("fixture_swap_max_bytes") == 0 and
            auth.get("output_root") == str(OUTPUT_ROOT) and
            auth.get("service_unit") == SERVICE_UNIT and
            auth.get("host_readiness_receipt_path") == str(READINESS) and
            auth.get("host_run_receipt_path") == str(RUN_RECEIPT) and
            auth.get("permitted_subjects") == [SUBJECT] and
            auth.get("confirmation") == m["required_researcher_confirmation"] and
            type(auth.get("researcher_name")) is str and auth["researcher_name"].strip() and
            type(auth.get("review_date")) is str and
            re.fullmatch(r"\d{4}-\d{2}-\d{2}", auth["review_date"]),
            "Researcher authorization, subject or implementation binding missing")
    return m, p, auth

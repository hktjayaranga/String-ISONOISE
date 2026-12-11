"""Exact, fail-closed bindings for the first protected-seed source check."""

from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import Path

from tools.full_rq1_validation_v4.contract import validate_resources

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = Path(__file__).resolve().parent
FILES = ("__init__.py", "contract.py", "host.py", "controller.py", "verifier.py", "host_bootstrap.py")
CAMPAIGN = "FULL_RQ1_IVP_PROTECTED_SEED_CLEARANCE_V1"
SUBJECT = "QuixBugs/is_valid_parenthesization"
ATTEMPT = "ivp-protected-seed-clearance-001"
SERVICE_UNIT = "string-isonoise-rq1-ivp-clearance-001.service"
CONTROL_GROUP = "/system.slice/" + SERVICE_UNIT
CGROUP_ROOT = Path("/sys/fs/cgroup") / CONTROL_GROUP.lstrip("/")
CONTROLLER = CGROUP_ROOT / "controller"
FIXTURE = CGROUP_ROOT / "fixture"
INPUT = ["(("]
INPUT_SHA256 = "3949de33ab7ed844364a63ead3dff7519070dee72f763ae6b555133132023855"
BUGGY = Path("/home/thilina-jayaranga/Documents/QuixBugs/python_programs/is_valid_parenthesization.py")
GOLDEN = Path("/home/thilina-jayaranga/Documents/QuixBugs/correct_python_programs/is_valid_parenthesization.py")
SOURCE_HASHES = {"buggy": "2340cddfce49b055a5a7a70c3341351bf130702512278bafaed5d5b345d0ba60",
                 "golden": "77d7131ce9cadd9876621835bbf18f8299ee52882a1860593409260e41cbb559"}
SUITE = ROOT / "assessments/full-rq1-first-pilot-suite-freeze-v1-20261109/training_only_suite_snapshot/json_testcases/is_valid_parenthesization.json"
SUITE_SHA = "f1a1baef1f3c7709b7326abc5949eb73e1442756fb68e06b48a360151a13b771"
ORIGINAL_SUITE = Path("/home/thilina-jayaranga/Documents/QuixBugs/json_testcases/is_valid_parenthesization.json")
FRONTIER = ROOT / "assessments/full-rq1-first-executable-validation-preparation-v1-20261109/RANK_ONE_FRONTIER_CONFIGURATION_v1.json"
FRONTIER_SHA = "9925de17f6f27d615e9169ed183bfd7202c1fba65a438b90275b5490dc2059a2"
DOMAIN = {"components": [{"alphabet": "()", "first_alphabet": "()", "min_length": 0,
                          "max_length": 20}], "transport": "PYTHON_TYPED_JSON",
          "return_type": "bool"}
EXCLUSIONS = ROOT / "assessments/full-rq1-first-pilot-suite-freeze-v1-20261109/PROPOSED_EXCLUSION_UNION_v1.json"
EXCLUSIONS_SHA = "8c3401582eb723c53a731544d4221c882b23746fda78392fa0f70a406cecb998"
PRESCAN = ROOT / "assessments/full-rq1-first-pilot-suite-freeze-v1-20261109/PRESCAN_CONFIGURATION_ONLY_RECEIPT_v1.json"
PRESCAN_SHA = "5d7e083adb41ab7f6fd9bc551f8505a546002d6bb000476170cc82fc5fcbed9c"
STAGE_A = ROOT / "assessments/full-rq1-stage-a-v2-approval-20261107/FULL_RQ1_STAGE_A_V2_RESEARCHER_APPROVAL.json"
STAGE_A_SHA = "eb82c6b7323b1610e6e42281cb0c841af35c40fed829f1db94d10c07b89e3846"
OUTPUT = ROOT / "data/full-rq1-ivp-protected-seed-clearance-v1-20261109" / ATTEMPT
HOST_RECEIPT = ROOT / "data/full-rq1-ivp-host-readiness-v1-20261109/host-readiness-001.json"
HOST_AUTH = ROOT / "assessments/full-rq1-seed-clearance-v1-20261109/HOST_READINESS_AUTHORIZATION_PENDING_v1.json"
RUN_AUTH = ROOT / "assessments/full-rq1-seed-clearance-v1-20261109/TWO_CALL_CLEARANCE_AUTHORIZATION_PENDING_v1.json"
HOST_CONFIRMATION = ("I authorize one host-only readiness precheck for the dedicated "
                     "string-isonoise-rq1-ivp-clearance-001.service, with no benchmark or "
                     "scientific execution.")
CONFIRMATION = ("I authorize exactly one protected-seed RQ1 source-clearance attempt "
                "ivp-protected-seed-clearance-001 for QuixBugs/is_valid_parenthesization, "
                "with only one buggy and one reference call on ((, under the bound private "
                "service and resource policy; no validation collection or Grammar2Fix learning.")


class GateError(RuntimeError):
    pass


def require(ok: bool, reason: str) -> None:
    if not ok:
        raise GateError(reason)


def sha(path: Path | str) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load(path: Path | str) -> dict:
    path = Path(path)
    require(path.is_file() and not path.is_symlink(), f"Missing or linked JSON: {path}")
    value = json.loads(path.read_text(encoding="utf-8"))
    require(type(value) is dict, f"JSON object required: {path}")
    return value


def _same_file(path: Path, expected: str, label: str) -> None:
    require(path.is_file() and not path.is_symlink() and sha(path) == expected,
            f"{label} SHA-256 mismatch")


def static(manifest_path: Path | str) -> tuple[dict, dict]:
    """Read-only binding check. It never creates a cgroup or executes a source."""
    manifest = load(manifest_path)
    require(manifest.get("schema_version") == "1.0" and manifest.get("campaign") == CAMPAIGN and
            manifest.get("status") == "PREPARED_PENDING_RESEARCHER_AUTHORIZATION" and
            manifest.get("subject") == SUBJECT and manifest.get("attempt_id") == ATTEMPT and
            manifest.get("benchmark_family") == "QuixBugs" and manifest.get("family_rank") == 1 and
            manifest.get("domain") == DOMAIN and
            manifest.get("protected_input") == INPUT and
            manifest.get("protected_input_sha256") == INPUT_SHA256,
            "Campaign, attempt or protected input changed")
    require(manifest.get("service_unit") == SERVICE_UNIT and manifest.get("control_group") == CONTROL_GROUP and
            manifest.get("controller_cgroup") == str(CONTROLLER) and
            manifest.get("fixture_cgroup") == str(FIXTURE) and
            manifest.get("service_uid") == 1000, "Private service identity changed")
    require(manifest.get("output_path") == str(OUTPUT) and
            manifest.get("host_readiness_receipt_path") == str(HOST_RECEIPT) and
            manifest.get("host_authorization_path") == str(HOST_AUTH) and
            manifest.get("required_host_confirmation") == HOST_CONFIRMATION and
            manifest.get("required_confirmation") == CONFIRMATION,
            "Output or researcher confirmation binding changed")
    for role, path in (("buggy", BUGGY), ("golden", GOLDEN)):
        require(manifest.get("source_paths", {}).get(role) == str(path) and
                manifest.get("source_sha256", {}).get(role) == SOURCE_HASHES[role],
                f"{role} source identity changed")
        _same_file(path, SOURCE_HASHES[role], role)
    for name, path, expected in (("suite", SUITE, SUITE_SHA),
                                 ("original_suite", ORIGINAL_SUITE, SUITE_SHA),
                                 ("frontier", FRONTIER, FRONTIER_SHA),
                                 ("exclusions", EXCLUSIONS, EXCLUSIONS_SHA),
                                 ("prescan", PRESCAN, PRESCAN_SHA),
                                 ("stage_a", STAGE_A, STAGE_A_SHA)):
        require(manifest.get(name + "_path") == str(path) and
                manifest.get(name + "_sha256") == expected, f"{name} binding changed")
        _same_file(path, expected, name)
    exclusions = load(EXCLUSIONS)
    ordered = [["((()()))()"], [")()("], ["(("]]
    require(all(exclusions.get(key) == ordered for key in
                ("original_suite_inputs", "training_inputs", "prescan_inputs")) and
            exclusions.get("protected_inputs") == [INPUT], "Frozen exclusion identities changed")
    prescan = load(PRESCAN)
    require(prescan.get("status") == "VERIFIED" and
            prescan.get("actual_prescan_executed") is False and
            prescan.get("exclusions_sha256") == EXCLUSIONS_SHA and
            prescan.get("training_only_suite_snapshot_sha256") == SUITE_SHA,
            "Configuration-only pre-scan receipt changed")
    interpreter = Path(manifest.get("interpreter_path", ""))
    require(interpreter.is_absolute() and interpreter.is_file() and
            sha(interpreter) == manifest.get("interpreter_sha256"),
            "Python interpreter changed")
    v4 = ROOT / "tools/full_rq1_validation_v4"
    v4_hashes = manifest.get("v4_implementation_sha256")
    require(type(v4_hashes) is dict and set(v4_hashes) ==
            {"__init__.py", "contract.py", "execution.py", "python_worker.py",
             "collector.py", "verifier.py", "cli.py"}, "V4 implementation list changed")
    require(all(sha(v4 / name) == digest for name, digest in v4_hashes.items()),
            "V4 implementation changed")
    own = manifest.get("implementation_sha256")
    require(type(own) is dict and set(own) == set(FILES) and
            all(sha(PACKAGE / name) == digest for name, digest in own.items()),
            "Clearance implementation changed")
    list_sha = hashlib.sha256(json.dumps(own, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    require(manifest.get("implementation_list_sha256") == list_sha,
            "Clearance implementation-list fingerprint changed")
    policy_path = Path(manifest.get("resource_policy_path", ""))
    require(policy_path.is_absolute() and policy_path.is_file() and
            sha(policy_path) == manifest.get("resource_policy_sha256"),
            "Resource policy fingerprint changed")
    policy = load(policy_path)
    validate_resources(policy)
    require(policy.get("cgroup_path") == str(FIXTURE) and
            policy.get("per_call_wall_seconds") == 2 and
            policy.get("aggregate_memory_bytes") == 2147483648 and
            policy.get("max_pids") == 32 and
            policy.get("whole_attempt_seconds") == 3600,
            "Protected-seed resource envelope changed")
    require(manifest.get("clearance_wall_seconds") == 15 and
            manifest.get("maximum_role_calls") == 2 and
            manifest.get("concurrency") == 1,
            "Finite two-call envelope changed")
    require(not OUTPUT.exists() and not OUTPUT.is_symlink(), "Create-only clearance output already exists")
    return manifest, policy


def host_authorized(manifest_path: Path | str, host_auth_path: Path | str) -> tuple[dict, dict, dict]:
    manifest, policy = static(manifest_path)
    require(Path(host_auth_path) == HOST_AUTH and not HOST_RECEIPT.exists(),
            "Wrong host authorization path or existing readiness receipt")
    auth = load(host_auth_path)
    require(auth.get("schema_version") == "1.0" and auth.get("campaign") == CAMPAIGN and
            auth.get("status") == "APPROVED_HOST_READINESS_ONLY" and
            auth.get("manifest_sha256") == sha(manifest_path) and
            auth.get("resource_policy_sha256") == manifest["resource_policy_sha256"] and
            auth.get("implementation_list_sha256") == manifest["implementation_list_sha256"] and
            auth.get("service_unit") == SERVICE_UNIT and
            auth.get("host_readiness_receipt_path") == str(HOST_RECEIPT) and
            type(auth.get("researcher_name")) is str and auth["researcher_name"].strip() and
            type(auth.get("review_date")) is str and
            re.fullmatch(r"\d{4}-\d{2}-\d{2}", auth["review_date"]) and
            auth.get("confirmation") == HOST_CONFIRMATION,
            "Host-only researcher authorization missing or changed")
    return manifest, policy, auth


def approved(manifest_path: Path | str, authorization_path: Path | str) -> tuple[dict, dict, dict]:
    manifest, policy = static(manifest_path)
    require(Path(authorization_path) == RUN_AUTH, "Wrong two-call authorization record path")
    auth = load(authorization_path)
    require(auth.get("schema_version") == "1.0" and auth.get("campaign") == CAMPAIGN and
            auth.get("status") == "APPROVED_TWO_CALL_SOURCE_CLEARANCE" and
            auth.get("manifest_sha256") == sha(manifest_path) and
            auth.get("resource_policy_sha256") == manifest["resource_policy_sha256"] and
            auth.get("implementation_list_sha256") == manifest["implementation_list_sha256"] and
            auth.get("subject") == SUBJECT and auth.get("attempt_id") == ATTEMPT and
            auth.get("output_path") == str(OUTPUT) and auth.get("service_unit") == SERVICE_UNIT and
            auth.get("maximum_role_calls") == 2,
            "Researcher authorization scope or fingerprint mismatch")
    require(type(auth.get("researcher_name")) is str and auth["researcher_name"].strip() and
            type(auth.get("review_date")) is str and
            re.fullmatch(r"\d{4}-\d{2}-\d{2}", auth["review_date"]) and
            auth.get("confirmation") == CONFIRMATION,
            "Exact researcher attestation missing")
    receipt = load(HOST_RECEIPT)
    host_auth = load(HOST_AUTH)
    require(auth.get("host_readiness_receipt_sha256") == sha(HOST_RECEIPT) and
            receipt.get("host_authorization_sha256") == sha(HOST_AUTH) and
            host_auth.get("status") == "APPROVED_HOST_READINESS_ONLY" and
            host_auth.get("manifest_sha256") == sha(manifest_path) and
            host_auth.get("resource_policy_sha256") == manifest["resource_policy_sha256"] and
            host_auth.get("implementation_list_sha256") == manifest["implementation_list_sha256"] and
            host_auth.get("confirmation") == HOST_CONFIRMATION and
            type(host_auth.get("researcher_name")) is str and host_auth["researcher_name"].strip() and
            type(host_auth.get("review_date")) is str and
            re.fullmatch(r"\d{4}-\d{2}-\d{2}", host_auth["review_date"]) and
            receipt.get("result") == "HOST_READY_ONLY" and
            receipt.get("manifest_sha256") == sha(manifest_path) and
            receipt.get("resource_policy_sha256") == manifest["resource_policy_sha256"] and
            receipt.get("implementation_list_sha256") == manifest["implementation_list_sha256"] and
            receipt.get("service_unit") == SERVICE_UNIT and
            receipt.get("fixture_cgroup") == str(FIXTURE) and
            receipt.get("subject_programs_executed") is False,
            "Host-only readiness receipt missing or changed")
    return manifest, policy, auth

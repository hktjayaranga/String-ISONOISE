"""Exact single-CLEAN bindings with separate dataset acceptance and execution gates."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from tools.full_rq1_stage_c3_v1.contract import FrozenSplit, input_identity, require, sha
from tools.full_rq1_validation_envelope_v1.contract import envelope_binding
from . import dataset as frozen

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = Path(__file__).resolve().parent
FILES = ("__init__.py", "adapter.py", "worker.py", "evaluation.py", "host.py",
         "contract.py", "controller.py", "verifier.py", "probe.py", "dataset.py")
ASSESSMENT = frozen.ASSESSMENT
MANIFEST = ASSESSMENT / "DISPOSABLE_CLEAN_MANIFEST_PENDING_v3.json"
MANIFEST_SHA = "ef1bf71b901f81327fbe80a31994fd4d8d20028a617dbc761549f2aa3f1c12ba"
POLICY = ROOT / "assessments/full-rq1-ivp-pilot-integration-v1-20261109/PILOT_RESOURCE_POLICY_PENDING_v1.json"
POLICY_SHA = "ba8cf14dd8da7dc8d671300049eeb5d24e406d3dd498183f36c12e464a978549"
AUTH = ASSESSMENT / "DISPOSABLE_CLEAN_AUTHORIZATION_PENDING_v3.json"
DATASET, DATASET_SHA = frozen.DATASET, frozen.DATASET_SHA
ATTEMPT = ROOT / "data/full-rq1-ivp-disposable-v3-20261110/ivp-grammar2fix-disposable-003"
READINESS = ROOT / "data/full-rq1-ivp-disposable-host-readiness-v3-20261110/ivp-grammar2fix-disposable-003.json"
RUN_RECEIPT = ROOT / "data/full-rq1-ivp-disposable-host-run-v3-20261110/ivp-grammar2fix-disposable-003.json"
SERVICE = "string-isonoise-rq1-ivp-disposable-003.service"
CONFIRMATION = ("I authorize one disposable CLEAN full Grammar2Fix integration check for "
                "QuixBugs/is_valid_parenthesization, base seed 101, using the accepted "
                "prospective query-envelope validation dataset in the exact private "
                "create-only attempt ivp-grammar2fix-disposable-003 only; it is not a "
                "scientific RQ1 result.")
load = frozen.load


def implementation_hashes() -> dict[str, str]:
    return {name: sha(PACKAGE / name) for name in FILES}


def implementation_list_sha() -> str:
    return hashlib.sha256(json.dumps(implementation_hashes(), sort_keys=True,
                                     separators=(",", ":")).encode()).hexdigest()


def bindings(manifest_path: Path = MANIFEST) -> tuple[dict, dict, dict, FrozenSplit]:
    """Read-only scientific reconstruction, independent of approval and attempt state."""
    require(manifest_path == MANIFEST and sha(MANIFEST) == MANIFEST_SHA, "Disposable manifest changed")
    m = load(MANIFEST)
    require(m.get("campaign") == "FULL_GRAMMAR2FIX_RQ1_IVP_DISPOSABLE_V3" and
            m.get("status") == "PENDING_DISPOSABLE_REAL_SOURCE_AUTHORIZATION" and
            m.get("canonical_identity") == "QuixBugs/is_valid_parenthesization" and
            m.get("attempt_id") == ATTEMPT.name and m.get("output_root") == str(ATTEMPT.parent) and
            m.get("host_readiness_path") == str(READINESS) and
            m.get("host_run_receipt_path") == str(RUN_RECEIPT) and
            m.get("service_unit") == SERVICE and
            m.get("control_group") == "/system.slice/" + SERVICE and
            m.get("required_researcher_confirmation") == CONFIRMATION and
            m.get("dataset_acceptance_record_path") == str(frozen.ACCEPTANCE),
            "Single CLEAN scope, service or output binding changed")
    require(sha(POLICY) == POLICY_SHA and m.get("resource_policy_path") == str(POLICY) and
            m.get("resource_policy_sha256") == POLICY_SHA, "Resource policy changed")
    policy = load(POLICY)
    # Hash binds every numerical value; these checks document the key unchanged limits.
    require(policy["source_call_wall_seconds"] == 2 and
            policy["learning_wall_seconds_per_run"] == 900 and
            policy["evaluation_wall_seconds_per_run"] == 120 and
            policy["campaign_wall_seconds"] == 4500 and
            policy["per_process_address_space_bytes"] == 1610612736 and
            policy["aggregate_fixture_memory_bytes"] == 2147483648 and
            policy["aggregate_fixture_swap_bytes"] == 0 and
            policy["aggregate_fixture_max_pids"] == 32 and policy["concurrency"] == 1,
            "Disposable resource limits changed")
    require(m.get("accepted_validation_path") == str(DATASET) and
            m.get("accepted_validation_sha256") == DATASET_SHA, "Validation dataset binding changed")
    dataset, _ = frozen.verify_dataset()
    source_path = Path(m["source_manifest_path"])
    require(sha(source_path) == m["source_manifest_sha256"] == dataset["source_manifest_sha256"],
            "Prospective collection manifest changed")
    source = load(source_path)
    config, preview, _ = envelope_binding(source)
    require(m["subject"] == source["subjects"][0] and
            m["envelope_config_sha256"] == source["envelope_config_sha256"] and
            m["envelope_preview_sha256"] == source["envelope_preview_sha256"] and
            m["collision_policy_version"] == source["envelope_protocol_version"],
            "Prospective subject/envelope binding changed")
    for role in ("buggy", "golden"):
        require(sha(Path(m["subject"][f"{role}_program_path"])) == m["subject"][f"{role}_sha256"],
                "Subject source changed")
    suite = Path(m["training_suite_path"])
    require(sha(suite) == m["training_suite_sha256"] == dataset["training_suite_sha256"] and
            sha(Path(m["exclusions_path"])) == m["exclusions_sha256"] == dataset["exclusions_sha256"],
            "Frozen training-only suite or exclusions changed")
    training = [tuple(json.loads(line)[0]) for line in suite.read_text().splitlines() if line.strip()]
    split = FrozenSplit(dataset["validation"], training, tuple(m["protected_seed"]))
    require(len(training) == 3 and m["protected_seed"] == ["(("] and
            m["protected_seed_sha256"] == input_identity(m["protected_seed"]),
            "Training identities or protected input changed")
    for folder, dependencies in ((Path(m["upstream_root"]), m["upstream_sha256"]),
                                 (ROOT, m["core_sha256"]),
                                 (ROOT / "tools/full_rq1_stage_c3_v1", m["c3_sha256"]),
                                 (ROOT / "tools/full_rq1_validation_v4", m["v4_sha256"])):
        for name, digest in dependencies.items():
            require(sha(folder / name) == digest, f"Pinned learning/execution dependency changed: {name}")
    require(sha(Path(m["python_path"])) == m["python_sha256"], "Python interpreter changed")
    require(m["runs"] == [{"base_seed": 101, "mode": "CLEAN", "noise_seed": None,
                            "online_rate": 0.0, "run_id": "clean-101"}],
            "Only one CLEAN seed-101 run is permitted")
    return m, policy, dataset, split


def static(manifest_path: Path = MANIFEST, *, allow_readiness: bool = False):
    bound = bindings(manifest_path)
    require(not ATTEMPT.exists() and not ATTEMPT.parent.exists() and
            (allow_readiness or (not READINESS.exists() and not READINESS.parent.exists())) and
            not RUN_RECEIPT.exists() and not RUN_RECEIPT.parent.exists(),
            "Create-only disposable namespace or receipt already exists")
    return bound


def verify_approval(m: dict, authorization_path: Path = AUTH) -> None:
    frozen.require_acceptance()
    require(authorization_path == AUTH, "Wrong disposable researcher authorization path")
    a = load(AUTH)
    require(a.get("status") == "APPROVED_DISPOSABLE_CLEAN_ONLY" and
            a.get("campaign") == m["campaign"] and a.get("manifest_sha256") == MANIFEST_SHA and
            a.get("resource_policy_sha256") == POLICY_SHA and
            a.get("accepted_validation_sha256") == DATASET_SHA and
            a.get("dataset_acceptance_record_sha256") == sha(frozen.ACCEPTANCE) and
            a.get("implementation_list_sha256") == implementation_list_sha() and
            a.get("attempt_id") == ATTEMPT.name and a.get("service_unit") == SERVICE and
            a.get("permitted_run_ids") == ["clean-101"] and a.get("confirmation") == CONFIRMATION and
            a.get("no_automatic_retry") is True and
            type(a.get("researcher_name")) is str and a["researcher_name"].strip() and
            type(a.get("review_date")) is str and re.fullmatch(r"\d{4}-\d{2}-\d{2}", a["review_date"]),
            "Separate disposable CLEAN execution approval is pending or changed")


def authorized(manifest_path: Path = MANIFEST, authorization_path: Path = AUTH, *,
               allow_readiness: bool = False):
    bound = static(manifest_path, allow_readiness=allow_readiness)
    verify_approval(bound[0], authorization_path)
    return bound

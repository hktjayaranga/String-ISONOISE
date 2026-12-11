"""Exact static and researcher gates for one prospective four-run RQ1 pilot."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from string_isonoise.randomness import derive_seed
from tools.full_rq1_stage_c3_v1.contract import FrozenSplit, input_identity, require, sha
from tools.full_rq1_validation_v4.verifier import verify_attempt
from tools.full_rq1_validation_host_v1.verifier import verify as verify_host_collection

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = Path(__file__).resolve().parent
FILES = ("__init__.py", "adapter.py", "worker.py", "evaluation.py", "host.py",
         "contract.py", "controller.py", "verifier.py", "probe.py")
ASSESSMENT = ROOT / "assessments/full-rq1-ivp-pilot-integration-v1-20261109"
MANIFEST = ASSESSMENT / "PILOT_MANIFEST_PENDING_v1.json"
MANIFEST_SHA = "11d64a9b188595463542363e962aad6cd79a81375d81453b922888e6d53f432a"
POLICY = ASSESSMENT / "PILOT_RESOURCE_POLICY_PENDING_v1.json"
POLICY_SHA = "ba8cf14dd8da7dc8d671300049eeb5d24e406d3dd498183f36c12e464a978549"
AUTH = ASSESSMENT / "PILOT_RESEARCHER_AUTHORIZATION_PENDING_v1.json"
DATASET = ROOT / "assessments/full-rq1-first-validation-acceptance-v1-20261109/IVP_VALIDATION_001_ACCEPTED_FROZEN_DATASET_v1.json"
DATASET_SHA = "5580cc869ab240671b849bd3eea13f380390341014b52aef88fcf00e27d21b01"
ATTEMPT = ROOT / "data/full-rq1-ivp-pilot-v1-20261109/ivp-grammar2fix-pilot-001"
READINESS = ROOT / "data/full-rq1-ivp-pilot-host-readiness-v1-20261109/ivp-grammar2fix-pilot-001.json"
RUN_RECEIPT = ROOT / "data/full-rq1-ivp-pilot-host-run-v1-20261109/ivp-grammar2fix-pilot-001.json"


def load(path: Path) -> dict:
    require(path.is_file() and not path.is_symlink(), f"Missing or linked JSON: {path}")
    result = json.loads(path.read_text(encoding="utf-8"))
    require(type(result) is dict, f"Expected JSON object: {path}")
    return result


def implementation_hashes() -> dict[str, str]:
    return {name: sha(PACKAGE / name) for name in FILES}


def implementation_list_sha() -> str:
    return hashlib.sha256(json.dumps(implementation_hashes(), sort_keys=True,
                                     separators=(",", ":")).encode()).hexdigest()


def static(manifest_path: Path = MANIFEST, *, allow_readiness: bool = False) -> tuple[dict, dict, dict, FrozenSplit]:
    require(manifest_path == MANIFEST and sha(MANIFEST) == MANIFEST_SHA, "Pilot manifest changed")
    manifest = load(MANIFEST)
    require(manifest.get("campaign") == "FULL_GRAMMAR2FIX_RQ1_IVP_PILOT_V1" and
            manifest.get("status") == "PENDING_SEPARATE_RQ1_PILOT_APPROVAL" and
            manifest.get("canonical_identity") == "QuixBugs/is_valid_parenthesization" and
            manifest.get("attempt_id") == ATTEMPT.name and
            manifest.get("output_root") == str(ATTEMPT.parent) and
            manifest.get("host_readiness_path") == str(READINESS) and
            manifest.get("host_run_receipt_path") == str(RUN_RECEIPT),
            "Pilot identity or output scope changed")
    require(sha(POLICY) == POLICY_SHA and manifest.get("resource_policy_path") == str(POLICY) and
            manifest.get("resource_policy_sha256") == POLICY_SHA, "Pilot resource policy changed")
    policy = load(POLICY)
    require(policy.get("status") == "PROPOSED_NOT_APPROVED" and
            policy.get("source_call_wall_seconds") == 2 and
            policy.get("learning_wall_seconds_per_run") == 900 and
            policy.get("evaluation_wall_seconds_per_run") == 120 and
            policy.get("campaign_wall_seconds") == 4500 and
            policy.get("aggregate_fixture_memory_bytes") == 2147483648 and
            policy.get("aggregate_fixture_swap_bytes") == 0 and
            policy.get("aggregate_fixture_max_pids") == 32 and
            policy.get("concurrency") == 1, "Provisional resource values changed")
    require(manifest.get("accepted_validation_path") == str(DATASET) and
            manifest.get("accepted_validation_sha256") == DATASET_SHA and
            sha(DATASET) == DATASET_SHA, "Accepted validation dataset changed")
    dataset = load(DATASET)
    require(dataset.get("status") == "ACCEPTED_FROZEN_VALIDATION_ONLY" and
            dataset.get("validation_count") == 64 and
            dataset.get("label_counts") == {"PASS": 48, "FAIL": 16},
            "Frozen validation adequacy changed")
    source_manifest = ROOT / "assessments/full-rq1-first-validation-collection-v1-20261109/IVP_VALIDATION_001_EXECUTABLE_MANIFEST_PENDING_v1.json"
    require(sha(source_manifest) == manifest["source_manifest_sha256"] and
            manifest["subject"] == load(source_manifest)["subjects"][0],
            "Collection source binding changed")
    subject = manifest["subject"]
    for role in ("buggy", "golden"):
        require(sha(Path(subject[f"{role}_program_path"])) == subject[f"{role}_sha256"],
                f"{role} source changed")
    suite = Path(manifest["training_suite_path"])
    require(sha(suite) == manifest["training_suite_sha256"] == dataset["training_suite_sha256"],
            "Training-only suite changed")
    require(sha(Path(manifest["exclusions_path"])) == manifest["exclusions_sha256"] ==
            dataset["exclusions_sha256"], "Exclusion union changed")
    training = [tuple(json.loads(line)[0]) for line in suite.read_text().splitlines() if line.strip()]
    split = FrozenSplit(dataset["validation"], training, tuple(manifest["protected_seed"]))
    require(manifest["protected_seed_sha256"] == input_identity(manifest["protected_seed"]) and
            len(training) == 3, "Protected seed or suite changed")
    for folder, bindings in ((Path(manifest["upstream_root"]), manifest["upstream_sha256"]),
                             (ROOT, manifest["core_sha256"]),
                             (ROOT / "tools/full_rq1_stage_c3_v1", manifest["c3_sha256"]),
                             (ROOT / "tools/full_rq1_validation_v4", manifest["v4_sha256"])):
        for name, digest in bindings.items():
            require(sha(folder / name) == digest, f"Scientific or execution dependency changed: {name}")
    require(sha(Path(manifest["python_path"])) == manifest["python_sha256"],
            "Python interpreter changed")
    expected_runs = [("clean-101", 0.0, None)] + [
        (f"noisy-{int(rate*100):02d}-101", rate,
         derive_seed(101, "rq1-online", manifest["canonical_identity"], rate))
        for rate in (0.05, 0.1, 0.2)]
    require([(r["run_id"], r["online_rate"], r["noise_seed"]) for r in manifest["runs"]] ==
            expected_runs and all(r["base_seed"] == 101 for r in manifest["runs"]),
            "Four-run schedule or noise seeds changed")
    v4_attempt = Path(dataset["attempt_path"])
    require(verify_attempt(v4_attempt) == load(Path(dataset["v4_receipt_path"])) and
            verify_host_collection(Path(dataset["v4_receipt_path"])) ==
            load(Path(dataset["host_verification_receipt_path"])),
            "Accepted raw validation evidence no longer reconstructs")
    require(not ATTEMPT.parent.exists() and not ATTEMPT.exists() and
            (allow_readiness or not READINESS.exists()) and
            not RUN_RECEIPT.exists(),
            "Create-only pilot output already exists")
    return manifest, policy, dataset, split


def authorized(manifest_path: Path, authorization_path: Path, *,
               allow_readiness: bool = False) -> tuple[dict, dict, dict, FrozenSplit]:
    manifest, policy, dataset, split = static(manifest_path, allow_readiness=allow_readiness)
    require(authorization_path == AUTH, "Wrong researcher authorization path")
    approval = load(AUTH)
    require(approval.get("campaign") == manifest["campaign"] and
            approval.get("status") == "APPROVED_FOUR_RUN_RQ1_PILOT" and
            approval.get("manifest_sha256") == MANIFEST_SHA and
            approval.get("resource_policy_sha256") == POLICY_SHA and
            approval.get("accepted_validation_sha256") == DATASET_SHA and
            approval.get("implementation_list_sha256") == implementation_list_sha() and
            approval.get("attempt_id") == manifest["attempt_id"] and
            approval.get("service_unit") == manifest["service_unit"] and
            approval.get("permitted_run_ids") == [r["run_id"] for r in manifest["runs"]] and
            approval.get("confirmation") == manifest["required_researcher_confirmation"] and
            type(approval.get("researcher_name")) is str and approval["researcher_name"].strip() and
            type(approval.get("review_date")) is str and
            re.fullmatch(r"\d{4}-\d{2}-\d{2}", approval["review_date"]),
            "Separate four-run researcher authorization absent or changed")
    return manifest, policy, dataset, split

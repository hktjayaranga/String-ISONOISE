"""Exact additive envelope binding over Stage B V4's fail-closed contract."""

from __future__ import annotations

import hashlib
import json
from dataclasses import replace
from pathlib import Path

from tools.full_rq1_collision_v2.envelope import identity
from tools.full_rq1_collision_v2.proposals import plan_proposals
from tools.full_rq1_validation_v4 import contract as v4
from tools.full_rq1_validation_v4.contract import (BOUND_SHA256, IMPLEMENTATION_FILES, PACKAGE,
    STATIC_REVIEW, STRICT_BOOLEAN_SUBJECT, TRANCHE, domain_for, input_sha256,
    json_bytes, original_inputs, require, sha256, suite_sha256)

ROOT = Path(__file__).resolve().parents[2]
OWN_PACKAGE = Path(__file__).resolve().parent
OWN_FILES = ("__init__.py", "contract.py", "collector.py", "verifier.py")
PREP = ROOT / "assessments/full-rq1-validation-envelope-001-preparation-v1-20261109"
CONFIG = PREP / "IVP_ENVELOPE_001_SUBJECT_CONFIG_v1.json"
CONFIG_SHA = "9a54d092c8da16e7f792dcfe651e116c6ef94cf863584f5db1a7aa22d5369dd5"
PREVIEW = PREP / "IVP_ENVELOPE_001_CLASS_BLIND_PREVIEW_v1.json"
PREVIEW_SHA = "1b496654c934ff928f74a80285ebce8e651cf2c965e99736112adb88834d301f"
SUBJECT = "QuixBugs/is_valid_parenthesization"
ATTEMPT_ID = "ivp-validation-envelope-001"
OUTPUT_ROOT = ROOT / "data/full-rq1-validation-envelope-v1-20261109"
MANIFEST = PREP / "IVP_ENVELOPE_001_EXECUTABLE_MANIFEST_PENDING_v1.json"
MANIFEST_SHA = "0ce9bdf9e0a3950de9c50498424fa63aaeff5a887586f1c58efba637b3c0b524"
POLICY = PREP / "IVP_ENVELOPE_001_RESOURCE_POLICY_PENDING_v1.json"
POLICY_SHA = "364dcbaff9d715a3394d41349c2c336517ce59f989632d12d3e0f781c717ad06"
SERVICE_UNIT = "string-isonoise-rq1-validation-envelope-001.service"
COLLISION_PACKAGE = ROOT / "tools/full_rq1_collision_v2"
COLLISION_FILES = ("__init__.py", "bindings.py", "envelope.py", "freeze.py",
                   "proposals.py", "verifier.py")
COLLISION_SHA = "eaf289d21812ce6dcd25a30f71a91e631e4a496560cf8d9e5e068761fc9b3e06"


def implementation_hashes() -> dict[str, str]:
    return {name: sha256(OWN_PACKAGE / name) for name in OWN_FILES}


def implementation_list_sha() -> str:
    return hashlib.sha256(json.dumps(implementation_hashes(), sort_keys=True,
                                     separators=(",", ":")).encode()).hexdigest()


def collision_list_sha() -> str:
    values = {name: sha256(COLLISION_PACKAGE / name) for name in COLLISION_FILES}
    return hashlib.sha256(json.dumps(values, sort_keys=True,
                                     separators=(",", ":")).encode()).hexdigest()


def envelope_binding(manifest: dict) -> tuple[dict, dict, frozenset[str]]:
    require(collision_list_sha() == COLLISION_SHA,
            "Additive collision-policy implementation changed")
    require(manifest.get("envelope_protocol_version") == "full-rq1-collision-policy-1.0.1" and
            manifest.get("envelope_config_path") == str(CONFIG) and
            manifest.get("envelope_config_sha256") == CONFIG_SHA and
            manifest.get("envelope_preview_path") == str(PREVIEW) and
            manifest.get("envelope_preview_sha256") == PREVIEW_SHA and
            manifest.get("output_root") == str(OUTPUT_ROOT) and
            len(manifest.get("subjects", [])) == 1 and
            manifest["subjects"][0].get("canonical_identity") == SUBJECT and
            manifest["subjects"][0].get("attempt_id") == ATTEMPT_ID,
            "Wrong prospective envelope campaign binding")
    require(sha256(POLICY) == POLICY_SHA and
            manifest.get("resource_policy_path") == str(POLICY) and
            manifest.get("resource_policy_sha256") == POLICY_SHA and
            manifest.get("resources") == json.loads(POLICY.read_text(encoding="utf-8")) and
            manifest.get("service_unit") == SERVICE_UNIT and
            manifest.get("resources", {}).get("cgroup_path") ==
            f"/sys/fs/cgroup/system.slice/{SERVICE_UNIT}/fixture",
            "Exact private resource policy or service changed")
    require(sha256(CONFIG) == CONFIG_SHA and sha256(PREVIEW) == PREVIEW_SHA,
            "Envelope configuration or preview changed")
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    preview = json.loads(PREVIEW.read_text(encoding="utf-8"))
    require(config["canonical_subject"] == SUBJECT and
            config["source_sha256"] == {
                "buggy": manifest["subjects"][0]["buggy_sha256"],
                "golden": manifest["subjects"][0]["golden_sha256"]} and
            config["domain"] == manifest["subjects"][0]["domain"] and
            config["output_contract"] == "PYTHON_BOOL" and
            config["training_suite_sha256"] == manifest["training_only_suite_snapshot_sha256"],
            "Envelope subject, source, suite or strict Boolean binding changed")
    require(preview == plan_proposals(config), "Class-blind preview no longer replays")
    selected = preview["planned_eligible_executions"]
    require(len(selected) == 64 and len(preview["proposals"]) == 500,
            "Finite proposal/retention plan changed")
    excluded = frozenset(row["input_sha256"] for row in preview["proposals"]
                         if row["disposition"] == "EXCLUDED_QUERY_ENVELOPE_OR_SUITE")
    require(identity(["("]) not in {row["input_sha256"] for row in selected},
            "Observed collision entered planned validation execution")
    return config, preview, excluded


def authorize_context(manifest_path: Path, authorization_path: Path) -> v4.AuthorizedContext:
    require(Path(manifest_path) == MANIFEST and sha256(MANIFEST) == MANIFEST_SHA,
            "Exact prospective manifest changed")
    base = v4.authorize(manifest_path, authorization_path, SUBJECT, ATTEMPT_ID)
    _, _, extra = envelope_binding(base.manifest)
    auth = base.authorization
    require(auth.get("envelope_config_sha256") == CONFIG_SHA and
            auth.get("envelope_preview_sha256") == PREVIEW_SHA and
            auth.get("collision_policy_implementation_list_sha256") == COLLISION_SHA and
            auth.get("resource_policy_sha256") == POLICY_SHA and
            auth.get("envelope_adapter_implementation_list_sha256") == implementation_list_sha() and
            auth.get("envelope_methodology_acknowledgement") ==
            "Prospective envelope amendment adopted after disposable attempt 002 collision" and
            auth.get("no_automatic_retry") is True,
            "Separate envelope integration authorization absent")
    return replace(base, exclusion_hashes=frozenset(base.exclusion_hashes | extra))

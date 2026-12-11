"""Synthetic and read-only checks for the prospective envelope adapter."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tools.full_rq1_collision_v2.freeze import _raw_label
from tools.full_rq1_collision_v2.envelope import CollisionPolicyError, derive_exclusions, identity
from tools.full_rq1_validation_v4 import collector as v4
from tools.full_rq1_validation_v4.contract import AuthorizedContext, ContractError
from tools.full_rq1_validation_envelope_v1 import collector, contract
from tools.full_rq1_validation_envelope_host_v1 import contract as host
from tools.full_rq1_validation_envelope_host_v1 import bootstrap
from tools.full_rq1_validation_envelope_v1 import verifier as independent
from tools.full_rq1_validation_v4 import execution as v4_execution
from tests.unit import test_full_rq1_validation_v4_generic_regression as synthetic_v4


def test_exact_preview_and_envelope_are_replayable_without_source_execution():
    manifest, _ = host.static()
    config, preview, excluded = contract.envelope_binding(manifest)
    assert len(preview["proposals"]) == 500
    assert len(preview["planned_eligible_executions"]) == 64
    assert len(excluded) == 50
    assert identity(["("]) in {row["input_sha256"] for row in
                                derive_exclusions(config, [["("]])["excluded"]}
    assert identity(["("]) not in {row["input_sha256"] for row in preview["planned_eligible_executions"]}


def test_strict_bool_and_other_family_output_contracts():
    config = json.loads(contract.CONFIG.read_text())
    raw = {"canonical_subject": config["canonical_subject"], "input": ["()"],
           "source_sha256": config["source_sha256"],
           "buggy": {"outcome": "DEFINED_OUTPUT", "output": 1},
           "golden": {"outcome": "DEFINED_OUTPUT", "output": True}}
    with pytest.raises(CollisionPolicyError, match="Strict Boolean"):
        _raw_label(raw, config, ["()"])
    raw["buggy"]["output"] = True
    assert _raw_label(raw, config, ["()"] ) == "PASS"
    other = dict(config, output_contract="PYTHON_TYPED_JSON")
    raw["buggy"]["output"] = 1
    assert _raw_label(raw, other, ["()"] ) == "FAIL"
    raw["buggy"]["output"] = "stdout"
    raw["golden"]["output"] = "stdout"
    assert _raw_label(raw, dict(config, output_contract="C_FULL_STDOUT"), ["()"] ) == "PASS"


def test_create_only_adapter_copies_bound_plan_and_rejects_second_attempt(tmp_path, monkeypatch):
    manifest = json.loads(host.MANIFEST.read_text())
    subject = manifest["subjects"][0]
    output = tmp_path / "full-rq1-validation-synthetic"
    context = AuthorizedContext(host.MANIFEST, host.AUTH, manifest, {}, subject,
                                frozenset(), output / contract.ATTEMPT_ID)
    monkeypatch.setattr(collector, "authorize_context", lambda *_: context)

    def synthetic_created(ctx, attempt):
        assert ctx.exclusion_hashes == frozenset()
        v4.create_json(attempt / "summary.json", {"status": "SYNTHETIC_ONLY"})
        v4.create_json(attempt / "file_inventory.json", v4._file_inventory(attempt))
        return attempt

    monkeypatch.setattr(v4, "_collect_created", synthetic_created)
    attempt = collector.collect(host.MANIFEST, host.AUTH)
    assert (attempt / "envelope_bindings/subject_config.json").read_bytes() == contract.CONFIG.read_bytes()
    assert (attempt / "envelope_bindings/class_blind_preview.json").read_bytes() == contract.PREVIEW.read_bytes()
    inventory = (attempt / "file_inventory.json").read_bytes()
    with pytest.raises(FileExistsError):
        collector.collect(host.MANIFEST, host.AUTH)
    assert (attempt / "file_inventory.json").read_bytes() == inventory


def test_wrong_attempt_fails_before_output(tmp_path):
    with pytest.raises(ValueError, match="bound envelope"):
        collector.collect(host.MANIFEST, host.AUTH, attempt_id="wrong-attempt")
    assert list(tmp_path.iterdir()) == []


def test_pending_approval_fails_closed_without_host_mutation():
    with pytest.raises(host.GateError, match="Researcher authorization"):
        host.approved(host.MANIFEST, host.AUTH)


def test_private_resource_or_preview_binding_cannot_be_changed():
    manifest = json.loads(host.MANIFEST.read_text())
    manifest["resources"]["aggregate_memory_bytes"] += 1
    with pytest.raises(ContractError, match="private resource policy"):
        contract.envelope_binding(manifest)
    manifest = json.loads(host.MANIFEST.read_text())
    manifest["envelope_preview_sha256"] = "0" * 64
    with pytest.raises(ContractError, match="envelope campaign"):
        contract.envelope_binding(manifest)


def test_host_execution_dispatch_uses_envelope_collector_and_verifier():
    assert bootstrap.collect is collector.collect
    assert bootstrap.authorize_context is contract.authorize_context
    source = (host.PACKAGE / "verifier.py").read_text()
    assert "from tools.full_rq1_validation_envelope_v1.verifier import verify_attempt" in source


def test_independent_verifier_reconstructs_synthetic_raw_evidence(tmp_path, monkeypatch):
    manifest_path, auth_path, subject_id, attempt_id = synthetic_v4.fixture(tmp_path, monkeypatch)
    manifest = json.loads(manifest_path.read_text())
    subject = manifest["subjects"][0]
    excluded = {contract.input_sha256(x) for x in
                json.loads(Path(subject["exclusions_path"]).read_text())["original_suite_inputs"]}
    excluded.add(contract.input_sha256(list(contract.v4.generate(subject_id, 0, subject["domain"]))))
    rows, selected, seen = [], [], set()
    for index in range(500):
        value = list(contract.v4.generate(subject_id, index, subject["domain"]))
        digest = contract.input_sha256(value)
        if digest in seen:
            disposition = "DUPLICATE_PROPOSAL"
        elif digest in excluded:
            disposition = "EXCLUDED_QUERY_ENVELOPE_OR_SUITE"
        elif len(selected) == 64:
            disposition = "NOT_EXECUTED_RETENTION_FULL"
        else:
            disposition = "PLANNED_ELIGIBLE_EXECUTION"
            selected.append({"input_sha256": digest})
        seen.add(digest)
        rows.append({"input_sha256": digest, "disposition": disposition})
    config_path, preview_path = tmp_path / "synthetic_config.json", tmp_path / "synthetic_preview.json"
    synthetic_v4.save(config_path, {"synthetic": True})
    preview = {"proposals": rows, "planned_eligible_executions": selected}
    synthetic_v4.save(preview_path, preview)
    auth = json.loads(auth_path.read_text())
    auth.update({"envelope_config_sha256": synthetic_v4.digest(config_path),
                 "envelope_preview_sha256": synthetic_v4.digest(preview_path),
                 "envelope_adapter_implementation_list_sha256": contract.implementation_list_sha(),
                 "collision_policy_implementation_list_sha256": contract.COLLISION_SHA,
                 "envelope_methodology_acknowledgement":
                 "Prospective envelope amendment adopted after disposable attempt 002 collision",
                 "no_automatic_retry": True})
    synthetic_v4.save(auth_path, auth)
    monkeypatch.setattr(v4_execution, "run_process", synthetic_v4.fake_process)
    attempt = v4.collect(manifest_path, auth_path, subject_id, attempt_id)
    binding = attempt / "envelope_bindings"
    binding.mkdir()
    (binding / "subject_config.json").write_bytes(config_path.read_bytes())
    (binding / "class_blind_preview.json").write_bytes(preview_path.read_bytes())
    synthetic_v4.save(attempt / "file_inventory.json", v4._file_inventory(attempt))
    monkeypatch.setattr(independent, "CONFIG_SHA", synthetic_v4.digest(config_path))
    monkeypatch.setattr(independent, "PREVIEW_SHA", synthetic_v4.digest(preview_path))
    monkeypatch.setattr(independent, "envelope_binding", lambda m: ({}, preview, frozenset()))
    monkeypatch.setattr(independent, "BOUND_SHA256", contract.v4.BOUND_SHA256)
    monkeypatch.setattr(independent, "TRANCHE", contract.v4.TRANCHE)
    monkeypatch.setattr(independent, "STATIC_REVIEW", contract.v4.STATIC_REVIEW)
    result = independent.verify_attempt(attempt)
    assert result["result"] == "PASS" and result["verified_retained_inputs"] == 64

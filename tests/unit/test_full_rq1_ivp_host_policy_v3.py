"""Synthetic cgroup files only; no service, source program or GE execution."""

from __future__ import annotations

import ast
import json
from pathlib import Path

import pytest

from tools.full_rq1_ivp_pilot_v3 import contract as c, controller, host, probe, verifier
from tools.full_rq1_stage_c3_v1.contract import IntegrationError


def _synthetic_cgroup(tmp_path: Path, monkeypatch) -> tuple[dict, dict, Path, dict[str, Path]]:
    manifest, policy, _, _ = probe.static()
    service = tmp_path / "private.service"
    controller = service / "controller"
    fixture = service / "fixture"
    controller.mkdir(parents=True)
    (service / "cgroup.subtree_control").write_text("cpu memory pids\n")
    leaves = {name: fixture / name for name in ("worker", "call", "evaluation")}
    identity = {"ControlGroup": manifest["control_group"], "Delegate": "yes",
                "DelegateSubgroup": "controller", "MainPID": "synthetic"}
    monkeypatch.setattr(host, "_service_only",
                        lambda _: (service, controller, fixture, leaves, identity))
    original_mkdir = Path.mkdir

    def synthetic_mkdir(path, *args, **kwargs):
        original_mkdir(path, *args, **kwargs)
        if path == fixture or path in leaves.values():
            for name in ("memory.max", "memory.swap.max", "pids.max"):
                (path / name).write_text("max\n")
            (path / "cgroup.procs").write_text("")
            (path / "cgroup.kill").write_text("")
            (path / "memory.events").write_text("oom 0\noom_kill 0\n")
            (path / "pids.events").write_text("max 0\n")
            (path / "cgroup.controllers").write_text("cpu memory pids\n")
            (path / "cgroup.subtree_control").write_text("cpu memory pids\n")

    monkeypatch.setattr(Path, "mkdir", synthetic_mkdir)
    original_write_text = Path.write_text

    def synthetic_write_text(path, data, *args, **kwargs):
        # A real cgroup turns +controller writes into enabled-controller readbacks.
        if path.name == "cgroup.subtree_control" and data == "+cpu +memory +pids":
            data = "cpu memory pids\n"
        return original_write_text(path, data, *args, **kwargs)

    monkeypatch.setattr(Path, "write_text", synthetic_write_text)
    return manifest, policy, fixture, leaves


def test_prepare_and_readback_use_approved_policy_schema(tmp_path: Path, monkeypatch) -> None:
    manifest, policy, fixture, leaves = _synthetic_cgroup(tmp_path, monkeypatch)
    assert "aggregate_memory_bytes" not in policy and "aggregate_max_pids" not in policy
    first = host.prepare(manifest, policy)
    second = host.readback(manifest, policy, require_empty=True)
    assert first == second
    assert first["fixture_memory_max"] == policy["aggregate_fixture_memory_bytes"] == 2147483648
    assert first["fixture_memory_swap_max"] == policy["aggregate_fixture_swap_bytes"] == 0
    assert first["fixture_pids_max"] == policy["aggregate_fixture_max_pids"] == 32
    for leaf in leaves.values():
        assert (leaf / "memory.max").read_text() == "2147483648"
        assert (leaf / "memory.swap.max").read_text() == "0"
        assert (leaf / "pids.max").read_text() == "32"
    assert (fixture / "memory.swap.max").read_text() == "0"


def test_readback_rejects_changed_fixture_swap(tmp_path: Path, monkeypatch) -> None:
    manifest, policy, fixture, _ = _synthetic_cgroup(tmp_path, monkeypatch)
    host.prepare(manifest, policy)
    (fixture / "memory.swap.max").write_text("1")
    with pytest.raises(IntegrationError, match="Aggregate fixture limit changed"):
        host.readback(manifest, policy, require_empty=True)


def test_readback_rejects_changed_leaf_memory_and_pids(tmp_path: Path, monkeypatch) -> None:
    manifest, policy, _, leaves = _synthetic_cgroup(tmp_path, monkeypatch)
    host.prepare(manifest, policy)
    (leaves["call"] / "memory.max").write_text("1048576")
    with pytest.raises(IntegrationError, match="Private call leaf control changed"):
        host.readback(manifest, policy, require_empty=True)
    (leaves["call"] / "memory.max").write_text("2147483648")
    (leaves["worker"] / "pids.max").write_text("33")
    with pytest.raises(IntegrationError, match="Private worker leaf control changed"):
        host.readback(manifest, policy, require_empty=True)


def test_host_source_has_only_approved_policy_field_names() -> None:
    path = Path(host.__file__)
    source = path.read_text()
    tree = ast.parse(source)
    keys = set()
    for node in ast.walk(tree):
        if (isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name) and
                node.value.id == "policy" and isinstance(node.slice, ast.Constant)):
            keys.add(node.slice.value)
    assert keys == {"aggregate_fixture_memory_bytes", "aggregate_fixture_swap_bytes",
                    "aggregate_fixture_max_pids"}
    assert "aggregate_memory_bytes" not in source
    assert "aggregate_max_pids" not in source
    assert keys.issubset(c.load(c.POLICY))


def test_v3_manifest_is_new_create_only_scope_with_pending_gate(monkeypatch) -> None:
    manifest, policy, dataset, split = probe.static()
    assert manifest["attempt_id"] == "ivp-grammar2fix-disposable-003"
    assert manifest["service_unit"] == "string-isonoise-rq1-ivp-disposable-003.service"
    assert [arm["run_id"] for arm in manifest["runs"]] == ["clean-101"]
    assert policy["aggregate_fixture_swap_bytes"] == 0 and len(dataset["validation"]) == 64
    assert not probe.ATTEMPT.exists() and not probe.READINESS.exists()
    observed = []
    monkeypatch.setattr(probe.host, "prepare", lambda *args: observed.append(True))
    assert probe.main(["host-check"]) == 2
    assert observed == []


def test_v3_worker_and_independent_verifier_bind_same_module_paths(tmp_path: Path, monkeypatch) -> None:
    manifest, policy, dataset, split = probe.static()
    assert "tools.full_rq1_ivp_pilot_v3.worker" in Path(controller.__file__).read_text()
    assert "tools.full_rq1_ivp_pilot_v3.evaluation" in Path(controller.__file__).read_text()
    assert "tools.full_rq1_ivp_pilot_v3.worker" in Path(verifier.__file__).read_text()
    assert "tools.full_rq1_ivp_pilot_v3.evaluation" in Path(verifier.__file__).read_text()
    assert "tools.full_rq1_ivp_pilot_v2.worker" not in Path(controller.__file__).read_text()
    assert "tools.full_rq1_ivp_pilot_v2.worker" not in Path(verifier.__file__).read_text()
    root = tmp_path / "attempt"
    root.mkdir()
    run_dir, settings = controller._prepare_run(manifest["runs"][0], manifest, policy, split, root)
    assert settings.is_file() and run_dir.name == "clean-101"


def test_synthetic_host_precheck_records_proposed_policy_readback(tmp_path: Path, monkeypatch) -> None:
    manifest, policy, fixture, leaves = _synthetic_cgroup(tmp_path, monkeypatch)
    _, _, dataset, split = probe.static()
    readiness = tmp_path / "host_receipt/receipt.json"
    monkeypatch.setattr(probe, "READINESS", readiness)
    monkeypatch.setattr(probe, "authorized", lambda **kwargs: (manifest, policy, dataset, split))
    result = probe.host_check()
    receipt = json.loads(readiness.read_text())
    assert result["result"] == receipt["result"] == "HOST_READY_ONLY"
    assert receipt["subject_programs_executed"] is False
    assert receipt["snapshot"]["fixture_memory_max"] == 2147483648
    assert receipt["snapshot"]["fixture_memory_swap_max"] == 0
    assert receipt["snapshot"]["fixture_pids_max"] == 32
    assert all(row["procs"] == [] for row in receipt["snapshot"]["leaves"].values())

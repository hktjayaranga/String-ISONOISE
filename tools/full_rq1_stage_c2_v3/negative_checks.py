"""Synthetic negative gates; copies bindings only, never touches real controls."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

from . import contract


def _rejected(label: str, fn, expected: str) -> dict:
    try:
        fn()
    except contract.GateError as exc:
        contract.require(expected in str(exc), f"Negative gate {label} failed for wrong reason: {exc}")
        return {"gate": label, "status": "REJECTED_AS_REQUIRED", "reason": str(exc)}
    raise contract.GateError(f"Negative gate accepted: {label}")


def preflight(manifest_path: Path, approval_path: Path, policy: dict) -> list[dict]:
    manifest = contract.load(manifest_path)
    approval = contract.load(approval_path)
    results = []
    with tempfile.TemporaryDirectory(prefix="full-rq1-c2-negative-") as dirname:
        root = Path(dirname)
        m, a = root / "manifest.json", root / "approval.json"

        def save(new_manifest: dict, new_approval: dict) -> None:
            m.write_text(json.dumps(new_manifest, sort_keys=True))
            copy = dict(new_approval, manifest_sha256=contract.sha(m))
            a.write_text(json.dumps(copy, sort_keys=True))

        results.append(_rejected("missing_approval", lambda: contract.authorize(manifest_path, root / "missing.json"),
                                 "Missing or linked binding"))
        bad = dict(approval, status="PENDING")
        save(manifest, bad)
        results.append(_rejected("pending_approval", lambda: contract.authorize(m, a), "Researcher approval absent"))
        bad_manifest = dict(manifest, implementation_sha256=dict(manifest["implementation_sha256"]))
        bad_manifest["implementation_sha256"]["probe_child.py"] = "0" * 64
        save(bad_manifest, approval)
        results.append(_rejected("modified_fixture_hash", lambda: contract.authorize(m, a), "Fixture implementation changed"))
        bad_manifest = dict(manifest, output_path=str(root / "outside"))
        save(bad_manifest, approval)
        results.append(_rejected("outside_output", lambda: contract.authorize(m, a), "Output/attempt binding mismatch"))

    target = Path(policy["cgroup_path"])
    results.append(_rejected("missing_cgroup", lambda: contract.cgroup_snapshot(target / "missing-child", policy, require_empty=True),
                             "Missing or linked dedicated cgroup"))
    changed = dict(policy, aggregate_memory_bytes=policy["aggregate_memory_bytes"] - 1)
    results.append(_rejected("altered_memory_control", lambda: contract.cgroup_snapshot(target, changed, require_empty=True),
                             "Aggregate memory control mismatch"))
    changed_probe = dict(policy, memory_probe_swap_max_bytes=1)
    results.append(_rejected("altered_memory_probe_policy",
                             lambda: contract.validate_policy(changed_probe),
                             "V3 memory-only wall or swap control changed"))
    return results


def post_create(manifest_path: Path, approval_path: Path) -> dict:
    return _rejected("create_only_output", lambda: contract.authorize(manifest_path, approval_path),
                     "Create-only output namespace already exists")

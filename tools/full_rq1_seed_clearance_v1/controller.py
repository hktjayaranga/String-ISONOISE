"""Create-only, maximum two-call protected-seed clearance attempt."""

from __future__ import annotations

import json
import shutil
import time
from datetime import datetime, timezone
from pathlib import Path

from tools.full_rq1_validation_v4.execution import evaluate_python

from . import contract as c
from .host import readback


def _json_new(path: Path, value: object) -> None:
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, ensure_ascii=True)
        stream.write("\n")
        stream.flush()


def _copy_new(source: Path, target: Path, expected: str) -> None:
    with source.open("rb") as inp, target.open("xb") as out:
        shutil.copyfileobj(inp, out)
    c.require(c.sha(target) == expected, f"Copied binding changed: {target}")


def _inventory(attempt: Path) -> dict[str, str]:
    return {str(path.relative_to(attempt)): c.sha(path) for path in sorted(attempt.rglob("*"))
            if path.is_file() and path.name != "file_inventory.json"}


def run(manifest_path: Path, auth_path: Path, manifest: dict,
        policy: dict, auth: dict) -> tuple[Path, str]:
    """Execute the exact V4 adapter only after fresh host and approval gates."""
    c.require(not c.OUTPUT.exists() and not c.OUTPUT.is_symlink(),
              "Create-only attempt already exists")
    bound_manifest, bound_policy, bound_auth = c.approved(manifest_path, auth_path)
    c.require((manifest, policy, auth) == (bound_manifest, bound_policy, bound_auth),
              "Controller arguments differ from authorized bindings")
    readback(manifest, policy, require_empty=True)
    c.require(c.sha(manifest_path) == auth["manifest_sha256"], "Manifest changed after host gate")
    c.OUTPUT.mkdir(parents=True, exist_ok=False)
    attempt = c.OUTPUT
    started = datetime.now(timezone.utc).isoformat()
    begun = time.monotonic()
    outcome = None
    failure = None
    try:
        bindings = attempt / "bindings"
        bindings.mkdir(exist_ok=False)
        for name, source, digest in (
            ("manifest.json", manifest_path, c.sha(manifest_path)),
            ("authorization.json", auth_path, c.sha(auth_path)),
            ("policy.json", Path(manifest["resource_policy_path"]), manifest["resource_policy_sha256"]),
            ("host_authorization.json", c.HOST_AUTH, c.sha(c.HOST_AUTH)),
            ("host_readiness.json", c.HOST_RECEIPT, c.sha(c.HOST_RECEIPT)),
        ):
            _copy_new(source, bindings / name, digest)
        _copy_new(c.BUGGY, attempt / "buggy.py", c.SOURCE_HASHES["buggy"])
        _copy_new(c.GOLDEN, attempt / "golden.py", c.SOURCE_HASHES["golden"])
        _json_new(attempt / "host_before.json", readback(manifest, policy, require_empty=True))
        (attempt / "calls").mkdir(exist_ok=False)
        subject = {"canonical_identity": c.SUBJECT,
                   "python_function": "is_valid_parenthesization",
                   "python_return_type": "bool",
                   "python_execution": {"interpreter_path": manifest["interpreter_path"]}}
        result = evaluate_python(subject, tuple(c.INPUT), attempt, 0, policy,
                                 begun + manifest["clearance_wall_seconds"])
        _json_new(attempt / "execution.json", result)
        outcome = result["outcome"]
        c.require(len(result.get("records", {})) <= 2, "More than two role calls recorded")
        if outcome in ("DEFINED_PASS", "DEFINED_FAIL"):
            c.require(set(result["records"]) == {"buggy", "golden"},
                      "Defined outcome lacks both role calls")
        _json_new(attempt / "host_after.json", readback(manifest, policy, require_empty=True))
        c.require(time.monotonic() - begun <= manifest["clearance_wall_seconds"],
                  "Whole-clearance wall deadline exceeded")
    except BaseException as exc:
        failure = {"type": type(exc).__name__, "reason": str(exc)}
        if not (attempt / "terminal_failure.json").exists():
            _json_new(attempt / "terminal_failure.json", failure)
        try:
            if not (attempt / "host_after.json").exists():
                _json_new(attempt / "host_after.json", readback(manifest, policy, require_empty=True))
        except BaseException as cleanup_exc:
            _json_new(attempt / "cleanup_failure.json", {
                "type": type(cleanup_exc).__name__, "reason": str(cleanup_exc)})
    status = ("PROVISIONAL_DEFINED_FAIL_AWAITING_INDEPENDENT_VERIFICATION"
              if outcome == "DEFINED_FAIL" and failure is None else
              "INCOMPLETE_UNLABELLED" if failure or outcome not in ("DEFINED_PASS", "DEFINED_FAIL") else
              "DEFINED_PASS_NOT_A_FAILING_SEED")
    _json_new(attempt / "summary.json", {
        "status": status, "outcome": outcome, "failure": failure,
        "subject": c.SUBJECT, "attempt_id": c.ATTEMPT,
        "protected_input": c.INPUT, "protected_input_sha256": c.INPUT_SHA256,
        "source_sha256": c.SOURCE_HASHES, "started_at_utc": started,
        "finished_at_utc": datetime.now(timezone.utc).isoformat(),
        "elapsed_seconds": time.monotonic() - begun,
        "role_calls_recorded": len(result.get("records", {})) if outcome is not None else 0,
        "rq1_subject_eligibility": "NOT_DETERMINED",
    })
    _json_new(attempt / "file_inventory.json", _inventory(attempt))
    return attempt, status

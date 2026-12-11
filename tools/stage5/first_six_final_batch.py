"""One-shot sequential controller for six prospectively approved final units.

The dry run is read-only. The real path cannot start without a separate approval.
An existing or interrupted ledger blocks all subsequent invocations; it never
serves as permission to retry. No test path or alternate unit list is exposed by
the production CLI.
"""
from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys

from tools.stage5 import first_six_final_authorization as approval
from tools.stage5 import revised_final_execution_foundation as foundation
from tools.stage5 import revised_final_output_store as output_store
from tools.stage5 import recover_revised_final_pilot_audit as recovery


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _read_record(path: Path) -> dict:
    recovery._no_symlink_ancestors(path)
    raw = foundation._regular_bytes(path)
    return approval.strict_json(raw)


def _create_record(directory: Path, name: str, record: dict) -> str:
    """Create one durable, never-replaced ledger file."""
    approval.require(name == "start.json" or name == "terminal.json" or
                     (name.split(".")[0] in approval.UNIT_IDS and
                      name.split(".")[1:] in (["start", "json"], ["terminal", "json"])),
                     "Unknown first-six attempt record")
    raw = recovery._record_bytes(record)
    recovery._no_symlink_ancestors(directory)
    parent = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW |
                     os.O_CLOEXEC, 0o400, dir_fd=parent)
        try:
            with os.fdopen(fd, "wb") as stream:
                fd = -1
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
        finally:
            if fd != -1:
                os.close(fd)
        os.fsync(parent)
    finally:
        os.close(parent)
    approval.require(foundation._regular_bytes(directory / name) == raw,
                     "Attempt record changed after durable write")
    return approval.digest(raw)


def _create_ledger(approval_sha: str, bindings: dict) -> str:
    approval.require(not approval.LEDGER.exists() and not approval.LEDGER.is_symlink(),
                     "Prior first-six attempt blocks automatic retry")
    recovery._no_symlink_ancestors(approval.LEDGER.parent)
    parent = os.open(approval.LEDGER.parent, os.O_RDONLY | os.O_DIRECTORY |
                     os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        os.mkdir(approval.LEDGER.name, mode=0o700, dir_fd=parent)
        os.fsync(parent)
    finally:
        os.close(parent)
    return _create_record(approval.LEDGER, "start.json", {
        "schema_version": 1, "state": "STARTED", "started": _now(),
        "approval_sha256": approval_sha,
        "bindings_sha256": approval.digest(json.dumps(bindings, sort_keys=True,
            separators=(",", ":"), allow_nan=False).encode()),
        "unit_ids_in_order": list(approval.UNIT_IDS), "policy": approval.SCOPE,
        "automatic_retry_authorized": False,
        "additional_units_authorized": False,
    })


def _unit_start_name(unit_id: str) -> str:
    return unit_id + ".start.json"


def _unit_terminal_name(unit_id: str) -> str:
    return unit_id + ".terminal.json"


def require_started_unit(unit_id: str, approval_sha: str) -> None:
    """Child and parent both require the exact active, ordered ledger state."""
    approval.require(unit_id in approval.UNIT_IDS and
                     approval.LEDGER.is_dir() and not approval.LEDGER.is_symlink(),
                     "No durable first-six attempt for this unit")
    index = approval.UNIT_IDS.index(unit_id)
    expected_names = {"start.json", _unit_start_name(unit_id)}
    for previous in approval.UNIT_IDS[:index]:
        expected_names.update({_unit_start_name(previous), _unit_terminal_name(previous)})
    approval.require({p.name for p in approval.LEDGER.iterdir()} == expected_names,
                     "First-six attempt order or state differs")
    batch_start = _read_record(approval.LEDGER / "start.json")
    unit_start = _read_record(approval.LEDGER / _unit_start_name(unit_id))
    approval.require(batch_start.get("state") == unit_start.get("state") == "STARTED" and
                     batch_start.get("approval_sha256") ==
                     unit_start.get("approval_sha256") == approval_sha and
                     batch_start.get("unit_ids_in_order") == list(approval.UNIT_IDS) and
                     batch_start.get("automatic_retry_authorized") is False and
                     unit_start.get("batch_start_sha256") ==
                     approval.file_hash(approval.LEDGER / "start.json") and
                     unit_start.get("unit_id") == unit_id and
                     unit_start.get("position") == index + 1,
                     "Prospective unit start is not bound to active approval")
    for previous in approval.UNIT_IDS[:index]:
        terminal = _read_record(approval.LEDGER / _unit_terminal_name(previous))
        approval.require(terminal.get("state") == "PASS" and
                         terminal.get("unit_id") == previous and
                         terminal.get("approval_sha256") == approval_sha and
                         terminal.get("unit_start_sha256") == approval.file_hash(
                             approval.LEDGER / _unit_start_name(previous)) and
                         terminal.get("receipt_sha256") == approval.file_hash(
                             approval.OUTPUT / "raw" / previous / "receipt.json") and
                         terminal.get("audit_sha256") == approval.file_hash(
                             approval.OUTPUT / "raw" / previous / "independent-audit.json"),
                         "Prior unit is not durably audited and completed")
        canonical = approval.OUTPUT / "raw" / previous
        receipt = _read_record(canonical / "receipt.json")
        approval.require(receipt.get("unit_id") == previous and
                         receipt.get("terminal_status") == "completed" and
                         type(receipt.get("artifacts")) is dict,
                         "Prior scientific receipt is not a completed unit")
        inventory = {**receipt["artifacts"],
                     "receipt.json": terminal["receipt_sha256"],
                     "independent-audit.json": terminal["audit_sha256"]}
        recovery._read_exact_directory(canonical, inventory)


def _check_empty_slots() -> None:
    approval.require(not approval.LEDGER.exists() and not approval.LEDGER.is_symlink(),
                     "Existing batch attempt or interruption blocks retry")
    with output_store.FinalOutputStore(approval.ROOT, approval.OUTPUT) as store:
        store.require_current()
        for unit_id in approval.UNIT_IDS:
            approval.require(store._entry(unit_id) is None and
                             store._entry("." + unit_id + ".stage") is None and
                             not any(name.startswith("." + unit_id + ".publish-")
                                     for name in os.listdir(store.raw_fd)),
                             "Existing canonical or staged evidence blocks first-six attempt")


def _verify_canonical(unit_id: str, approval_sha: str, outcome: str) -> tuple[str, str | None]:
    """Rehash the entire published unit before recording a terminal state."""
    canonical = approval.OUTPUT / "raw" / unit_id
    receipt_raw = foundation._regular_bytes(canonical / "receipt.json")
    receipt = approval.strict_json(receipt_raw)
    approval.require(receipt.get("unit_id") == unit_id and
                     receipt.get("execution_approval_sha256") == approval_sha and
                     receipt.get("terminal_status") == outcome and
                     type(receipt.get("artifacts")) is dict,
                     "Canonical receipt differs from the authorized unit")
    expected_files = {**receipt["artifacts"], "receipt.json": approval.digest(receipt_raw)}
    if outcome == "completed":
        required = ((set(foundation.REQUIRED_TERMINAL_ARTIFACTS) - {"receipt.json"}) |
                    set(foundation.REQUIRED_COMPLETED_ARTIFACTS))
        approval.require(set(receipt["artifacts"]) == required,
                         "Completed unit lacks a frozen scientific artifact")
        expected_files["independent-audit.json"] = approval.file_hash(
            canonical / "independent-audit.json")
    data, _ = recovery._read_exact_directory(canonical, expected_files)
    result = approval.strict_json(data["result.json"])
    approval.require(result.get("unit_id") == unit_id and
                     result.get("outcome") == outcome and
                     result.get("execution_approval_sha256") == approval_sha,
                     "Canonical result differs from the authorized receipt")
    audit_sha = None
    if outcome == "completed":
        audit = approval.strict_json(data["independent-audit.json"])
        approval.require(audit.get("verdict") == "PASS" and
                         audit.get("unit_id") == unit_id and
                         audit.get("receipt_sha256") == expected_files["receipt.json"] and
                         audit.get("result_sha256") == expected_files["result.json"],
                         "Canonical independent audit sidecar differs")
        audit_sha = expected_files["independent-audit.json"]
    return expected_files["receipt.json"], audit_sha


def dry_run() -> dict:
    """Read-only selection and manifest check; never claims execution approval."""
    package = foundation.verify_prepared_package()
    rows = approval.selected_rows(package)
    _check_empty_slots()
    return {"status": "DRY_RUN_NOT_AUTHORIZED_TO_EXECUTE",
            "unit_ids_in_order": list(approval.UNIT_IDS),
            "units": [{"unit_id": row["unit_id"],
                       "manifest_sha256": row["manifest_sha256"],
                       "canonical_output": str(approval.OUTPUT / row["unit_output"])}
                      for row in rows],
            "scientific_executions": 0,
            "full_grid_primary_status": "INCONCLUSIVE"}


def run_batch() -> dict:
    """Production entry: one invocation, one unit at a time, no resume/retry."""
    from tools.stage5 import first_six_final_worker as worker
    package = foundation.verify_prepared_package()
    approval_sha, bindings = approval.require_approval(package)
    _check_empty_slots()
    batch_start_sha = _create_ledger(approval_sha, bindings)
    completed = []
    for position, unit_id in enumerate(approval.UNIT_IDS, 1):
        unit_start_sha = _create_record(approval.LEDGER, _unit_start_name(unit_id), {
            "schema_version": 1, "state": "STARTED", "unit_id": unit_id,
            "position": position, "started": _now(), "approval_sha256": approval_sha,
            "batch_start_sha256": batch_start_sha})
        try:
            require_started_unit(unit_id, approval_sha)
            outcome = worker.run_unit(unit_id)
            approval.require(outcome["unit_id"] == unit_id and
                             outcome["audit_verdict"] == "PASS",
                             "Worker returned no independent audit")
            receipt_sha, audit_sha = _verify_canonical(unit_id, approval_sha,
                                                        outcome["outcome"])
            approval.require(outcome["receipt_sha256"] == receipt_sha,
                             "Worker-reported receipt differs from canonical evidence")
            state = "PASS" if outcome["outcome"] == "completed" else "UNSUCCESSFUL"
            terminal = {"schema_version": 1, "state": state, "unit_id": unit_id,
                        "position": position, "completed": _now(),
                        "approval_sha256": approval_sha,
                        "unit_start_sha256": unit_start_sha,
                        "scientific_outcome": outcome["outcome"],
                        "independent_audit_verdict": outcome["audit_verdict"],
                        "receipt_sha256": receipt_sha}
            if state == "PASS":
                terminal["audit_sha256"] = audit_sha
            _create_record(approval.LEDGER, _unit_terminal_name(unit_id), terminal)
            if state != "PASS":
                _create_record(approval.LEDGER, "terminal.json", {
                    "schema_version": 1, "state": "STOPPED", "unit_id": unit_id,
                    "reason": "Scientifically unsuccessful audited unit",
                    "batch_start_sha256": batch_start_sha, "completed": _now()})
                return {"state": "STOPPED", "completed": completed,
                        "stopped_at": unit_id, "unattempted": list(approval.UNIT_IDS[position:])}
            completed.append(unit_id)
        except BaseException as exc:
            # If persistence also fails, the durable STARTED record remains PENDING.
            try:
                _create_record(approval.LEDGER, _unit_terminal_name(unit_id), {
                    "schema_version": 1, "state": "FAIL", "unit_id": unit_id,
                    "position": position, "completed": _now(),
                    "approval_sha256": approval_sha,
                    "unit_start_sha256": unit_start_sha,
                    "exception_type": type(exc).__name__, "reason": str(exc)[:500]})
                _create_record(approval.LEDGER, "terminal.json", {
                    "schema_version": 1, "state": "FAIL", "unit_id": unit_id,
                    "batch_start_sha256": batch_start_sha, "completed": _now()})
            except BaseException:
                pass
            raise
    for unit_id in approval.UNIT_IDS:
        previous = _read_record(approval.LEDGER / _unit_terminal_name(unit_id))
        receipt_sha, audit_sha = _verify_canonical(unit_id, approval_sha, "completed")
        approval.require(previous.get("state") == "PASS" and
                         previous.get("receipt_sha256") == receipt_sha and
                         previous.get("audit_sha256") == audit_sha,
                         "Completed batch evidence changed before terminal PASS")
    _create_record(approval.LEDGER, "terminal.json", {
        "schema_version": 1, "state": "PASS", "completed": _now(),
        "unit_ids_in_order": list(approval.UNIT_IDS),
        "batch_start_sha256": batch_start_sha})
    return {"state": "PASS", "completed": completed, "unattempted": []}


def main(argv=None):
    import argparse
    parser = argparse.ArgumentParser(description="Prospective six-unit final controller")
    parser.add_argument("mode", choices=["dry-run", "run"])
    args = parser.parse_args(argv)
    result = dry_run() if args.mode == "dry-run" else run_batch()
    print(json.dumps(result, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()

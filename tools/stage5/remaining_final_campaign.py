"""Prospective, one-shot execution of approved remaining reserved-final units.

Selection uses only frozen plan fields and prior attempt identities. ``preview``
and ``progress`` are read-only; ``run`` requires a separate exact batch approval.
Canonical directories are evidence, while terminal PASS records establish batch
completion. This module never retries or resumes a started batch.
"""
from __future__ import annotations

from datetime import datetime, timezone
from contextlib import contextmanager
import fcntl
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sys

from string_isonoise.exceptions import ConfigurationError
from string_isonoise.experiment.runner import source_identity
from string_isonoise.grammar2fix.evidence_loader import load_evidence
from string_isonoise.io import evidence_digest
from string_isonoise.runtime_environment import validate_runtime_environment
from tools.stage5 import first_six_final_authorization as six
from tools.stage5 import first_six_final_batch as six_batch
from tools.stage5 import revised_final_execution_authorization as pilot_execution
from tools.stage5 import revised_final_execution_foundation as foundation
from tools.stage5 import revised_final_protocol_gate as gate
from tools.stage5 import revised_final_output_store as output_store
from tools.stage5 import recover_revised_final_pilot_audit as recovery
from tools.stage5 import read_recovered_final_pilot as pilot_consumer


ROOT = foundation.ROOT
OUTPUT = six.OUTPUT
BASE = ROOT / "results/stage5/g2f600"
APPROVALS = ROOT / "docs/protocol-records/stage5-revised-final-campaign-batches"
ATTEMPTS = BASE / "revised-reserved-final-campaign-attempts"
INITIAL_INVENTORY = BASE / "revised-reserved-final-campaign-readiness/initial-seven-inventory.json"
INITIAL_INVENTORY_SHA256 = "615c0080f7bc6efe03da72dfb839d6d887ac8248cfdddb783fa792ef949ad37e"
POLICIES = frozenset({"cross_subject_v1", "next_plan_v1"})
RATES = (0.05, 0.10, 0.20)
ID_RE = re.compile(r"[0-9a-f]{64}\Z")


def require(ok: bool, message: str) -> None:
    if not ok:
        raise ConfigurationError(message)


def canonical(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode("utf-8")


def digest(raw: bytes) -> str:
    return sha256(raw).hexdigest()


def file_hash(path: Path) -> str:
    recovery._no_symlink_ancestors(path)
    return digest(gate._regular_bytes(path))


def read_json(path: Path) -> dict:
    recovery._no_symlink_ancestors(path)
    return recovery.strict_json(gate._regular_bytes(path))


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def approval_path(batch_id: str) -> Path:
    require(type(batch_id) is str and ID_RE.fullmatch(batch_id) is not None,
            "Invalid remaining-final batch identity")
    return APPROVALS / (batch_id + ".json")


def ledger_path(batch_id: str) -> Path:
    approval_path(batch_id)
    return ATTEMPTS / batch_id


def _expected_files(path: Path) -> dict[str, str]:
    receipt = read_json(path / "receipt.json")
    require(type(receipt.get("artifacts")) is dict, "Missing scientific artifact map")
    expected = {**receipt["artifacts"], "receipt.json": file_hash(path / "receipt.json")}
    if receipt.get("terminal_status") == "completed":
        expected["independent-audit.json"] = file_hash(path / "independent-audit.json")
    recovery._read_exact_directory(path, expected)
    return expected


def verify_initial_seven() -> dict:
    """Rehash the immutable pilot and first-six baseline, never trust its file alone."""
    require(file_hash(INITIAL_INVENTORY) == INITIAL_INVENTORY_SHA256,
            "Initial seven-unit inventory changed")
    inventory = read_json(INITIAL_INVENTORY)
    require(inventory.get("diagnostic_only") is True and
            inventory.get("completed_units") == 7 and
            inventory.get("remaining_prepared_units") == 3940 and
            inventory.get("plan_sha256") == foundation.PINNED_SHA256["plan"] and
            inventory.get("package_index_sha256") == foundation.PINNED_SHA256["index"] and
            inventory.get("scientific_source_identity") ==
            foundation.DEVELOPMENT_SOURCE_IDENTITY,
            "Initial completed-unit baseline differs")
    require(pilot_consumer.load_verified_recovered_pilot(recovery.UNIT_ID)[
        "publication_state"] == "COMMITTED", "Published pilot is not COMMITTED")
    pilot = inventory["pilot"]
    require(pilot["unit_id"] == recovery.UNIT_ID and
            pilot["original_stage_files_sha256"] == recovery.ORIGINAL_FILES and
            pilot["canonical_path"] == str(OUTPUT / "raw" / recovery.UNIT_ID) and
            pilot["execution_approval_sha256"] == file_hash(pilot_execution.APPROVAL) and
            pilot["recovery_approval_sha256"] == file_hash(recovery.RECOVERY_APPROVAL) and
            pilot["recovery_start_sha256"] == file_hash(recovery.START_RECORD) and
            pilot["recovery_terminal_sha256"] == file_hash(recovery.TERMINAL_RECORD) and
            pilot["recovery_audit_sha256"] == file_hash(recovery.AUDIT_OUTPUT),
            "Original pilot provenance differs")
    require({p.name for p in recovery.STAGE.iterdir()} == set(recovery.ORIGINAL_FILES) and
            all(file_hash(recovery.STAGE / name) == expected
                for name, expected in recovery.ORIGINAL_FILES.items()) and
            _expected_files(OUTPUT / "raw" / recovery.UNIT_ID) ==
            pilot["canonical_files_sha256"],
            "Original pilot evidence changed")
    prior = inventory["first_six"]
    require(prior["unit_ids_in_order"] == list(six.UNIT_IDS) and
            prior["approval_sha256"] == file_hash(six.APPROVAL) and
            prior["batch_start_sha256"] == file_hash(six.LEDGER / "start.json") and
            prior["batch_terminal_sha256"] == file_hash(six.LEDGER / "terminal.json") and
            read_json(six.LEDGER / "terminal.json").get("state") == "PASS",
            "First-six execution provenance differs")
    require([row["unit_id"] for row in prior["units"]] == list(six.UNIT_IDS),
            "First-six inventory order differs")
    for row in prior["units"]:
        uid = row["unit_id"]
        path = OUTPUT / "raw" / uid
        terminal = read_json(six.LEDGER / (uid + ".terminal.json"))
        require(row["canonical_path"] == str(path) and
                row["canonical_files_sha256"] == _expected_files(path) and
                row["start_record_sha256"] == file_hash(six.LEDGER / (uid + ".start.json")) and
                row["terminal_record_sha256"] == file_hash(six.LEDGER / (uid + ".terminal.json")) and
                terminal.get("state") == "PASS" and
                terminal.get("receipt_sha256") == row["canonical_files_sha256"]["receipt.json"] and
                terminal.get("audit_sha256") == row["canonical_files_sha256"]["independent-audit.json"],
                "A first-six completed unit changed")
    return inventory


def _planned_row(package: foundation.VerifiedPackage, uid: str) -> dict:
    matches = [row for row in package.plan["units"] if row.get("unit_id") == uid]
    require(len(matches) == 1, "Batch unit is missing or duplicated in frozen plan")
    row = matches[0]
    require(row.get("manifest_status") == "PREPARED" and
            row.get("execution_eligible") is True and
            uid not in {recovery.UNIT_ID, *six.UNIT_IDS} and
            row.get("unit_output") == "raw/" + uid,
            "Batch unit is completed, infeasible or outside frozen preparation")
    contract = foundation.unit_contract(package, uid)
    require(contract["status"] == "RUNNABLE_CONTRACT_ONLY" and
            contract["provenance"] == row and
            file_hash(Path(contract["manifest_path"])) == row["manifest_sha256"] and
            package.index["manifest_sha256"].get(row["manifest_path"]) ==
            row["manifest_sha256"], "Batch frozen manifest or unit changed")
    return row


def _batch_id(policy: str, rows: tuple[dict, ...]) -> str:
    return digest(canonical({"policy": policy,
                             "plan_sha256": foundation.PINNED_SHA256["plan"],
                             "units": [(r["unit_id"], r["manifest_sha256"]) for r in rows]}))


def select_rows(package: foundation.VerifiedPackage, snapshot: dict,
                policy: str, size: int) -> tuple[dict, ...]:
    """Use frozen identities and attempted membership; never read metric values."""
    require(policy in POLICIES and type(size) is int and 1 <= size <= 100 and
            not snapshot["blocked"], "Batch selection is invalid or prior attempt pending")
    unavailable = set(snapshot["attempted_ids"]) | {recovery.UNIT_ID, *six.UNIT_IDS}
    eligible = [r for r in package.plan["units"] if r.get("manifest_status") == "PREPARED"
                and r.get("execution_eligible") is True and r["unit_id"] not in unavailable]
    if policy == "next_plan_v1":
        chosen = sorted(eligible, key=lambda r: (r["subject_key"], r["requested_rate"],
                    r["repetition_index"], r["base_seed"], r["unit_id"]))[:size]
    else:
        require(size == 12, "Cross-subject readiness batch is exactly 12 units")
        chosen = []
        for family in ("codeflaws", "introclass"):
            keys = sorted({r["subject_key"] for r in eligible
                           if r["subject_key"].startswith(family + ":")})
            complete = [key for key in keys if all(any(r["subject_key"] == key and
                        r["requested_rate"] == rate for r in eligible) for rate in RATES)]
            require(len(complete) >= 2, "Frozen population cannot cover two subjects per family")
            for key in complete[:2]:
                for rate in RATES:
                    chosen.append(min((r for r in eligible if r["subject_key"] == key and
                                       r["requested_rate"] == rate),
                                      key=lambda r: (r["repetition_index"],
                                                     r["base_seed"], r["unit_id"])))
    require(len(chosen) == size and len({r["unit_id"] for r in chosen}) == size,
            "Not enough unique frozen prepared units for batch")
    return tuple(_planned_row(package, r["unit_id"]) for r in chosen)


def _static_bindings(package: foundation.VerifiedPackage, policy: str,
                     rows: tuple[dict, ...], prior_progress_sha256: str) -> dict:
    from tools.stage5 import remaining_final_unit as worker
    from tools.stage5 import audit_revised_final_results as scientific_auditor
    from tools.stage5 import revised_final_execution_worker as scientific_worker
    require(sys.flags.optimize == 0 and ROOT == foundation.ROOT and
            OUTPUT == pilot_execution.OUTPUT and
            source_identity() == foundation.DEVELOPMENT_SOURCE_IDENTITY and
            file_hash(Path(scientific_auditor.__file__)) == recovery.CORRECTED_AUDITOR_SHA256 and
            file_hash(Path(scientific_worker.__file__)) == recovery.ORIGINAL_WORKER_SHA256,
            "Protected scientific source or code differs")
    require(policy in POLICIES and 1 <= len(rows) <= 100 and
            len({r["unit_id"] for r in rows}) == len(rows) and
            type(prior_progress_sha256) is str and ID_RE.fullmatch(prior_progress_sha256),
            "Invalid static batch specification")
    subjects = {}
    for row in rows:
        _planned_row(package, row["unit_id"])
        binding = package.subject_bindings[row["subject_key"]]
        record = load_evidence(Path(binding["evidence"]))
        require(record.metadata["run_id"] == row["run_id"] and
                evidence_digest(record.T) == row["evidence_sha256"],
                "Frozen C baseline differs")
        subjects[row["subject_key"]] = {"subject_binding": binding,
            "historical_reference_identity": record.metadata["benchmark_identity"]}
    batch_id = _batch_id(policy, rows)
    return {"schema_version": 1, "policy": policy, "batch_id": batch_id,
            "unit_ids_in_order": [r["unit_id"] for r in rows],
            "units": [{"unit_id": r["unit_id"], "subject_key": r["subject_key"],
                       "requested_rate": r["requested_rate"],
                       "repetition_index": r["repetition_index"],
                       "base_seed": r["base_seed"],
                       "manifest_path": r["manifest_path"],
                       "manifest_sha256": r["manifest_sha256"],
                       "canonical_output": str(OUTPUT / r["unit_output"]),
                       "unit_provenance_sha256": foundation.unit_contract(
                           package, r["unit_id"])["unit_provenance_sha256"]}
                      for r in rows],
            "approved_c_subjects": subjects,
            "prior_progress_sha256": prior_progress_sha256,
            "initial_seven_inventory_sha256": INITIAL_INVENTORY_SHA256,
            "scientific_source_identity": foundation.DEVELOPMENT_SOURCE_IDENTITY,
            "approved_protocol_sha256": foundation.PINNED_SHA256["protocol"],
            "experiment_plan_sha256": foundation.PINNED_SHA256["plan"],
            "package_index_sha256": foundation.PINNED_SHA256["index"],
            "corrected_auditor_sha256": file_hash(Path(scientific_auditor.__file__)),
            "frozen_scientific_worker_sha256": file_hash(Path(scientific_worker.__file__)),
            "generic_unit_worker_sha256": file_hash(Path(worker.__file__)),
            "generic_campaign_controller_sha256": file_hash(Path(__file__)),
            "first_six_verifier_sha256": file_hash(Path(six_batch.__file__)),
            "output_store_sha256": file_hash(Path(output_store.__file__)),
            "runtime_dependencies": validate_runtime_environment(),
            "approval_path": str(approval_path(batch_id)),
            "attempt_ledger": str(ledger_path(batch_id)),
            "output_namespace": str(OUTPUT),
            "conditions": list(foundation.CONDITIONS), "N": 30, "D": 22,
            "whole_unit_timeout_seconds": 900, "oracle_timeout_seconds": 2,
            "c_kill_grace_seconds": 2,
            "permissions": {"create_only_scientific_execution": True,
                            "independent_result_audit": True,
                            "create_only_publication_after_audit": True,
                            "automatic_retry": False, "additional_units": False,
                            "pilot_or_first_six_reexecution": False,
                            "sequential_execution": True}}


def progress(package: foundation.VerifiedPackage | None = None) -> dict:
    """Read-only verified accounting across the initial seven and later batches."""
    if package is None:
        package = foundation.verify_prepared_package()
    verify_initial_seven()
    require(len(package.plan["units"]) == 3960 and
            sum(r.get("manifest_status") == "INFEASIBLE_NOISE"
                for r in package.plan["units"]) == 13,
            "Frozen final population differs")
    attempted: dict[str, str] = {}
    batches = []
    allowed_raw = {recovery.STAGE.name, recovery.UNIT_ID, *six.UNIT_IDS}
    blocked = False
    if ATTEMPTS.exists():
        recovery._no_symlink_ancestors(ATTEMPTS)
        require(ATTEMPTS.is_dir() and not ATTEMPTS.is_symlink(),
                "Campaign attempts namespace redirected")
        for directory in sorted(ATTEMPTS.iterdir()):
            require(directory.is_dir() and not directory.is_symlink() and
                    ID_RE.fullmatch(directory.name) is not None,
                    "Unknown campaign attempt entry")
            bid = directory.name
            start_path = directory / "start.json"
            approval_sha, bindings = require_approval(package, bid, check_selection=False)
            if not start_path.exists():
                require(not start_path.is_symlink() and not any(directory.iterdir()),
                        "Interrupted batch directory contains unexpected evidence")
                blocked = True
                batches.append({"batch_id": bid, "state": "PENDING_UNSTARTED",
                                "approval_sha256": approval_sha,
                                "start_sha256": None, "terminal_sha256": None,
                                "unit_states": {}})
                continue
            start = read_json(start_path)
            require(start.get("state") == "STARTED" and
                    start.get("batch_id") == bid and
                    start.get("approval_sha256") == approval_sha and
                    start.get("bindings_sha256") == digest(canonical(bindings)),
                    "Campaign batch start differs from approval")
            names = {"start.json"}
            states = []
            terminal_hashes = {}
            no_more = False
            for position, uid in enumerate(bindings["unit_ids_in_order"], 1):
                unit_start = directory / (uid + ".start.json")
                unit_terminal = directory / (uid + ".terminal.json")
                if not unit_start.exists():
                    no_more = True
                    require(not unit_terminal.exists(), "Terminal without unit start")
                    continue
                require(not no_more and uid not in attempted,
                        "Campaign unit repeated or attempted out of order")
                names.add(unit_start.name)
                unit_record = read_json(unit_start)
                require(unit_record.get("state") == "STARTED" and
                        unit_record.get("unit_id") == uid and
                        unit_record.get("position") == position and
                        unit_record.get("batch_start_sha256") == file_hash(start_path),
                        "Campaign unit start differs")
                state = "PENDING"
                if unit_terminal.exists():
                    names.add(unit_terminal.name)
                    terminal_hashes[uid] = file_hash(unit_terminal)
                    unit_end = read_json(unit_terminal)
                    state = unit_end.get("state")
                    require(state in {"PASS", "UNSUCCESSFUL", "FAIL"} and
                            unit_end.get("unit_id") == uid and
                            unit_end.get("unit_start_sha256") == file_hash(unit_start),
                            "Campaign unit terminal differs")
                    if state in {"PASS", "UNSUCCESSFUL"}:
                        require(unit_end.get("independent_audit_verdict") == "PASS" and
                                (unit_end.get("scientific_outcome") == "completed") ==
                                (state == "PASS"),
                                "Campaign audited outcome differs")
                        outcome = "completed" if state == "PASS" else unit_end.get("scientific_outcome")
                        receipt_sha, audit_sha = six_batch._verify_canonical(uid, approval_sha,
                                                                              outcome)
                        require(unit_end.get("receipt_sha256") == receipt_sha and
                                (state != "PASS" or unit_end.get("audit_sha256") == audit_sha),
                                "Campaign completed evidence differs")
                    if state != "PASS":
                        no_more = True
                else:
                    no_more = True
                attempted[uid] = state
                states.append(state)
                path = OUTPUT / "raw" / uid
                stage = OUTPUT / "raw" / ("." + uid + ".stage")
                if path.exists():
                    allowed_raw.add(uid)
                if stage.exists():
                    allowed_raw.add(stage.name)
            batch_terminal = directory / "terminal.json"
            terminal_state = None
            if batch_terminal.exists():
                names.add("terminal.json")
                batch_end = read_json(batch_terminal)
                terminal_state = batch_end.get("state")
                require(terminal_state in {"PASS", "STOPPED", "FAIL"} and
                        batch_end.get("batch_start_sha256") == file_hash(start_path) and
                        batch_end.get("unit_terminal_sha256") == terminal_hashes and
                        (terminal_state != "PASS" or states ==
                         ["PASS"] * len(bindings["unit_ids_in_order"])) and
                        (terminal_state != "STOPPED" or
                         (states and states[-1] == "UNSUCCESSFUL")),
                        "Campaign batch terminal differs")
            else:
                blocked = True
            if "PENDING" in states:
                blocked = True
            require({p.name for p in directory.iterdir()} == names,
                    "Unexpected campaign attempt record")
            batches.append({"batch_id": bid, "state": terminal_state or "PENDING",
                            "approval_sha256": approval_sha,
                            "start_sha256": file_hash(start_path),
                            "terminal_sha256": file_hash(batch_terminal)
                            if batch_terminal.exists() else None,
                            "unit_states": {uid: attempted[uid] for uid in
                                            bindings["unit_ids_in_order"] if uid in attempted}})
    recovery._no_symlink_ancestors(OUTPUT / "raw")
    require({p.name for p in (OUTPUT / "raw").iterdir()} == allowed_raw,
            "Unaccounted canonical or staged final evidence")
    remaining = 3940 - len(attempted)
    require(remaining >= 0, "Campaign attempted count exceeds frozen population")
    summary = {"completed": 7 + sum(s == "PASS" for s in attempted.values()),
               "unsuccessful": sum(s == "UNSUCCESSFUL" for s in attempted.values()),
               "failed": sum(s == "FAIL" for s in attempted.values()),
               "pending": sum(s == "PENDING" for s in attempted.values()),
               "unattempted_prepared": remaining, "infeasible": 13,
               "attempted_ids": sorted(attempted), "batches": batches,
               "blocked": blocked,
               "full_grid_primary_status": "INCONCLUSIVE"}
    summary["progress_sha256"] = digest(canonical({k: v for k, v in summary.items()
                                                   if k != "progress_sha256"}))
    return summary


def expected_bindings(package: foundation.VerifiedPackage, policy: str,
                      size: int, snapshot: dict | None = None) -> dict:
    if snapshot is None:
        snapshot = progress(package)
    rows = select_rows(package, snapshot, policy, size)
    return _static_bindings(package, policy, rows, snapshot["progress_sha256"])


def approval_statement(bindings: dict) -> str:
    return ("I approve one sequential String-ISONOISE reserved-final batch "
            + bindings["batch_id"] + " under bindings SHA-256 " +
            digest(canonical(bindings)) + ". Only the listed PREPARED units, "
            "in the listed order, may be attempted once. Independent audit is "
            "required before create-only publication. An unresolved failure "
            "stops this batch. No automatic retry, pilot or first-six rerun, "
            "or additional unit is authorized.")


def require_approval(package: foundation.VerifiedPackage, batch_id: str,
                     *, check_selection: bool = True) -> tuple[str, dict]:
    path = approval_path(batch_id)
    recovery._no_symlink_ancestors(path)
    raw = gate._regular_bytes(path)
    record = recovery.strict_json(raw)
    require(set(record) == {"schema_version", "status", "approved_by", "source",
                            "statement", "bindings"} and
            record.get("schema_version") == 1 and
            record.get("status") == "APPROVED_REMAINING_FINAL_BATCH_ONLY" and
            record.get("approved_by") == "researcher" and
            record.get("source") == "direct user message in this chat" and
            type(record.get("bindings")) is dict,
            "Missing or malformed separate campaign approval")
    saved = record["bindings"]
    require(saved.get("batch_id") == batch_id and
            type(saved.get("unit_ids_in_order")) is list and
            len(saved["unit_ids_in_order"]) <= 100 and
            len(saved["unit_ids_in_order"]) >= 1,
            "Campaign approval batch identity differs")
    rows = tuple(_planned_row(package, uid) for uid in saved["unit_ids_in_order"])
    expected = _static_bindings(package, saved.get("policy"), rows,
                                saved.get("prior_progress_sha256"))
    require(saved == expected and record.get("statement") == approval_statement(expected),
            "Stale campaign approval or code identity")
    if check_selection:
        snapshot = progress(package)
        require(expected == expected_bindings(package, expected["policy"],
                                             len(rows), snapshot),
                "Approved batch no longer matches deterministic unattempted selection")
    return digest(raw), expected


def require_started_unit(package: foundation.VerifiedPackage, batch_id: str,
                         unit_id: str, approval_sha: str) -> dict:
    checked_sha, bindings = require_approval(package, batch_id, check_selection=False)
    ids = bindings["unit_ids_in_order"]
    require(checked_sha == approval_sha and unit_id in ids,
            "Unit lacks its exact prospective approval")
    directory = ledger_path(batch_id)
    require(directory.is_dir() and not directory.is_symlink(),
            "Campaign batch has no durable STARTED ledger")
    position = ids.index(unit_id)
    names = {"start.json", unit_id + ".start.json"}
    for uid in ids[:position]:
        names.update({uid + ".start.json", uid + ".terminal.json"})
    require({p.name for p in directory.iterdir()} == names,
            "Campaign unit is not the unique active unit")
    batch_start = read_json(directory / "start.json")
    unit_start = read_json(directory / (unit_id + ".start.json"))
    require(batch_start.get("state") == unit_start.get("state") == "STARTED" and
            batch_start.get("batch_id") == batch_id and
            batch_start.get("approval_sha256") == approval_sha and
            unit_start.get("unit_id") == unit_id and
            unit_start.get("position") == position + 1 and
            unit_start.get("batch_start_sha256") == file_hash(directory / "start.json"),
            "Campaign STARTED provenance differs")
    for uid in ids[:position]:
        end = read_json(directory / (uid + ".terminal.json"))
        receipt_sha, audit_sha = six_batch._verify_canonical(uid, approval_sha, "completed")
        require(end.get("state") == "PASS" and
                end.get("unit_start_sha256") == file_hash(directory / (uid + ".start.json")) and
                end.get("receipt_sha256") == receipt_sha and
                end.get("audit_sha256") == audit_sha,
                "Prior campaign unit is not durably audited")
    return next(row for row in package.plan["units"] if row["unit_id"] == unit_id)


def _create_record(directory: Path, name: str, record: dict) -> str:
    require(name in {"start.json", "terminal.json"} or
            (len(name.split(".")) == 3 and ID_RE.fullmatch(name.split(".")[0]) and
             name.split(".")[1:] in (["start", "json"], ["terminal", "json"])),
            "Unsafe campaign record name")
    recovery._no_symlink_ancestors(directory)
    raw = canonical(record) + b"\n"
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
    require(file_hash(directory / name) == digest(raw), "Campaign record changed")
    return digest(raw)


def _create_ledger(batch_id: str, approval_sha: str, bindings: dict) -> str:
    require(not ledger_path(batch_id).exists() and not ledger_path(batch_id).is_symlink(),
            "Existing campaign attempt blocks retry")
    recovery._no_symlink_ancestors(ATTEMPTS.parent)
    if not ATTEMPTS.exists():
        os.mkdir(ATTEMPTS, 0o700)
        parent = os.open(ATTEMPTS.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            os.fsync(parent)
        finally:
            os.close(parent)
    recovery._no_symlink_ancestors(ATTEMPTS)
    parent = os.open(ATTEMPTS, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        os.mkdir(batch_id, 0o700, dir_fd=parent)
        os.fsync(parent)
    finally:
        os.close(parent)
    return _create_record(ledger_path(batch_id), "start.json", {
        "schema_version": 1, "state": "STARTED", "batch_id": batch_id,
        "started": _now(), "approval_sha256": approval_sha,
        "bindings_sha256": digest(canonical(bindings)),
        "unit_ids_in_order": bindings["unit_ids_in_order"],
        "prior_progress_sha256": bindings["prior_progress_sha256"],
        "automatic_retry_authorized": False})


@contextmanager
def _campaign_lock():
    """Serialize all prospective batches; durable ledgers handle crash recovery."""
    recovery._no_symlink_ancestors(ATTEMPTS.parent)
    if not ATTEMPTS.exists():
        try:
            os.mkdir(ATTEMPTS, 0o700)
        except FileExistsError:
            pass
        parent = os.open(ATTEMPTS.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            os.fsync(parent)
        finally:
            os.close(parent)
    recovery._no_symlink_ancestors(ATTEMPTS)
    fd = os.open(ATTEMPTS, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise ConfigurationError("Another prospective final batch is active") from exc
        yield
    finally:
        os.close(fd)


def preview(policy: str = "cross_subject_v1", size: int = 12) -> dict:
    package = foundation.verify_prepared_package()
    snapshot = progress(package)
    bindings = expected_bindings(package, policy, size, snapshot)
    return {"status": "DRY_RUN_NOT_AUTHORIZED_TO_EXECUTE",
            "batch_id": bindings["batch_id"], "policy": policy,
            "bindings_sha256": digest(canonical(bindings)),
            "units": bindings["units"], "scientific_executions": 0,
            "full_grid_primary_status": "INCONCLUSIVE"}


def proposal(policy: str = "cross_subject_v1", size: int = 12) -> dict:
    """Read-only exact prospective bindings and statement; creates no approval."""
    package = foundation.verify_prepared_package()
    bindings = expected_bindings(package, policy, size)
    return {"status": "PROPOSAL_ONLY_NOT_APPROVED",
            "bindings": bindings,
            "bindings_sha256": digest(canonical(bindings)),
            "statement": approval_statement(bindings),
            "approval_record_schema": {
                "schema_version": 1,
                "status": "APPROVED_REMAINING_FINAL_BATCH_ONLY",
                "approved_by": "researcher",
                "source": "direct user message in this chat",
                "statement": approval_statement(bindings),
                "bindings": bindings}}


def run_batch(batch_id: str) -> dict:
    """Only production execution entry; one invocation, one shot, sequential."""
    package = foundation.verify_prepared_package()
    _, bindings = require_approval(package, batch_id)
    with output_store.FinalOutputStore(ROOT, OUTPUT) as store:
        for uid in bindings["unit_ids_in_order"]:
            require(store._entry(uid) is None and
                    store._entry("." + uid + ".stage") is None,
                    "Existing canonical or staged unit blocks campaign")
    with _campaign_lock():
        return _run_locked(package, batch_id)


def _run_locked(package: foundation.VerifiedPackage, batch_id: str) -> dict:
    from tools.stage5 import remaining_final_unit as worker
    # A concurrent invocation may have changed progress before this lock.
    approval_sha, bindings = require_approval(package, batch_id)
    ids = bindings["unit_ids_in_order"]
    require(not ledger_path(batch_id).exists() and not ledger_path(batch_id).is_symlink(),
            "Prior campaign attempt blocks automatic retry")
    with output_store.FinalOutputStore(ROOT, OUTPUT) as store:
        for uid in ids:
            require(store._entry(uid) is None and
                    store._entry("." + uid + ".stage") is None,
                    "Existing canonical or staged unit blocks campaign")
    batch_start_sha = _create_ledger(batch_id, approval_sha, bindings)
    completed = []
    for position, uid in enumerate(ids, 1):
        unit_start_sha = _create_record(ledger_path(batch_id), uid + ".start.json", {
            "schema_version": 1, "state": "STARTED", "batch_id": batch_id,
            "unit_id": uid, "position": position, "started": _now(),
            "approval_sha256": approval_sha, "batch_start_sha256": batch_start_sha})
        try:
            require_started_unit(package, batch_id, uid, approval_sha)
            outcome = worker.run_unit(package, batch_id, uid, approval_sha)
            require(outcome.get("unit_id") == uid and outcome.get("audit_verdict") == "PASS",
                    "Generic worker returned no independent audit PASS")
            receipt_sha, audit_sha = six_batch._verify_canonical(
                uid, approval_sha, outcome["outcome"])
            require(outcome.get("receipt_sha256") == receipt_sha,
                    "Generic worker receipt differs from canonical evidence")
            state = "PASS" if outcome["outcome"] == "completed" else "UNSUCCESSFUL"
            terminal = {"schema_version": 1, "state": state, "batch_id": batch_id,
                        "unit_id": uid, "position": position, "completed": _now(),
                        "approval_sha256": approval_sha,
                        "unit_start_sha256": unit_start_sha,
                        "scientific_outcome": outcome["outcome"],
                        "independent_audit_verdict": outcome["audit_verdict"],
                        "receipt_sha256": receipt_sha}
            if state == "PASS":
                terminal["audit_sha256"] = audit_sha
            _create_record(ledger_path(batch_id), uid + ".terminal.json", terminal)
            if state != "PASS":
                _create_record(ledger_path(batch_id), "terminal.json", {
                    "schema_version": 1, "state": "STOPPED", "batch_id": batch_id,
                    "unit_id": uid, "batch_start_sha256": batch_start_sha,
                    "unit_terminal_sha256": {prior: file_hash(ledger_path(batch_id) /
                                               (prior + ".terminal.json"))
                                             for prior in ids[:position]},
                    "completed": _now()})
                return {"state": "STOPPED", "completed": completed,
                        "unattempted": ids[position:]}
            completed.append(uid)
        except BaseException as exc:
            try:
                _create_record(ledger_path(batch_id), uid + ".terminal.json", {
                    "schema_version": 1, "state": "FAIL", "batch_id": batch_id,
                    "unit_id": uid, "position": position, "completed": _now(),
                    "approval_sha256": approval_sha,
                    "unit_start_sha256": unit_start_sha,
                    "exception_type": type(exc).__name__, "reason": str(exc)[:500]})
                _create_record(ledger_path(batch_id), "terminal.json", {
                    "schema_version": 1, "state": "FAIL", "batch_id": batch_id,
                    "unit_id": uid, "batch_start_sha256": batch_start_sha,
                    "unit_terminal_sha256": {prior: file_hash(ledger_path(batch_id) /
                                               (prior + ".terminal.json"))
                                             for prior in ids[:position]},
                    "completed": _now()})
            except BaseException:
                pass  # STARTED remains durable and blocks reuse.
            raise
    for uid in ids:
        end = read_json(ledger_path(batch_id) / (uid + ".terminal.json"))
        receipt_sha, audit_sha = six_batch._verify_canonical(uid, approval_sha, "completed")
        require(end.get("state") == "PASS" and end.get("receipt_sha256") == receipt_sha
                and end.get("audit_sha256") == audit_sha,
                "Completed campaign evidence changed before batch PASS")
    _create_record(ledger_path(batch_id), "terminal.json", {
        "schema_version": 1, "state": "PASS", "batch_id": batch_id,
        "completed": _now(), "unit_ids_in_order": ids,
        "unit_terminal_sha256": {uid: file_hash(ledger_path(batch_id) /
                                             (uid + ".terminal.json")) for uid in ids},
        "batch_start_sha256": batch_start_sha})
    return {"state": "PASS", "completed": completed, "unattempted": []}


def main(argv=None):
    import argparse
    parser = argparse.ArgumentParser(description="Prospective remaining-final campaign")
    sub = parser.add_subparsers(dest="mode", required=True)
    pre = sub.add_parser("preview")
    pre.add_argument("--policy", choices=sorted(POLICIES), default="cross_subject_v1")
    pre.add_argument("--size", type=int, default=12)
    proposed = sub.add_parser("proposal")
    proposed.add_argument("--policy", choices=sorted(POLICIES), default="cross_subject_v1")
    proposed.add_argument("--size", type=int, default=12)
    sub.add_parser("progress")
    run = sub.add_parser("run")
    run.add_argument("batch_id")
    args = parser.parse_args(argv)
    result = (preview(args.policy, args.size) if args.mode == "preview" else
              proposal(args.policy, args.size) if args.mode == "proposal" else
              progress() if args.mode == "progress" else run_batch(args.batch_id))
    print(json.dumps(result, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()

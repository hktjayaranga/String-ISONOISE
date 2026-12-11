"""Separately authorized, create-only publication of the one recovered pilot.

This module has no C reference or scientific worker entry point. A complete
publication requires matching STARTED, PREPARED and COMMITTED provenance records
as well as the canonical directory. A crash can leave a blocked, uncommitted
attempt; it never grants an automatic retry. The repository/output ancestry is
assumed protected from hostile same-user renames, as in revised_final_output_store.
"""
from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import secrets
import sys

from string_isonoise.exceptions import ConfigurationError
from string_isonoise.experiment.runner import source_identity
from tools.stage5 import recover_revised_final_pilot_audit as recovery
from tools.stage5 import revised_final_execution_authorization as execution
from tools.stage5 import revised_final_execution_foundation as foundation
from tools.stage5 import revised_final_output_store as output_store
from tools.stage5 import revised_final_protocol_gate as gate


ROOT = Path(__file__).resolve().parents[2]
UNIT_ID = recovery.UNIT_ID
STAGE = recovery.STAGE
CANONICAL = execution.OUTPUT / "raw" / UNIT_ID
PUBLICATION_APPROVAL = ROOT / "docs/protocol-records/stage5-revised-final-pilot-publication-approval.json"
PROVENANCE = ROOT / "results/stage5/g2f600/revised-reserved-final-publication" / UNIT_ID
RECOVERY_APPROVAL_SHA256 = "fe63038570ca19cd591fad038bf90ece9a8fc93310e8a4b93596a37fe5935088"
START_SHA256 = "26ca92e70c1408def6d29c86847f7dcfc40d04f95b9ed4d3eea24bfb4ebe1284"
TERMINAL_SHA256 = "6367a5082e2f1b6df99b166a7fabfd36e6f9af92f557547e871358aedeb126f0"
RECOVERY_AUDIT_SHA256 = "0ef519f035c1cd670dbc9e8dc6a3cb177e74385c8b6baee6db148ce7baa08691"
ATTEMPT_ID = "f2b87c0b63e1aa2e4ce1ade595823682e55ce1521154dbbca962a095362366d6"
RECOVERY_WRAPPER_SHA256 = "172c2abd86b80b98ddfd83e6944b8c07b9197d12b6037e97687b11e86eccdf9c"
ORIGINAL_RECEIPT_SHA256 = recovery.ORIGINAL_FILES["receipt.json"]
ORIGINAL_FILES = dict(recovery.ORIGINAL_FILES)
SIDECAR_NAME = "independent-audit.json"
POLICY = ("One create-only publication attempt for the verified original pilot. "
          "An incomplete or failed attempt blocks automatic retry. No C truth query, "
          "scientific child re-execution, or additional reserved-final unit is authorized.")


def require(ok, message):
    if not ok:
        raise ConfigurationError(message)


def _now():
    return datetime.now(timezone.utc).isoformat()


def _read_pinned(path, wanted):
    recovery._no_symlink_ancestors(path)
    raw = gate._regular_bytes(path)
    require(recovery.digest(raw) == wanted, f"Pinned publication evidence changed: {path}")
    return raw


def _production_inputs():
    """Only production source of paths; public entry accepts no alternate paths."""
    require(ROOT == recovery.ROOT and STAGE == recovery.STAGE and
            CANONICAL == execution.OUTPUT / "raw" / UNIT_ID and
            PROVENANCE == ROOT / "results/stage5/g2f600/revised-reserved-final-publication" / UNIT_ID,
            "Publication locations differ from the pinned pilot")
    return {
        "root": ROOT, "output": execution.OUTPUT,
        "stage": STAGE, "canonical": CANONICAL, "provenance": PROVENANCE,
        "approval": PUBLICATION_APPROVAL,
        "recovery_approval": recovery.RECOVERY_APPROVAL,
        "recovery_start": recovery.START_RECORD,
        "recovery_terminal": recovery.TERMINAL_RECORD,
        "recovery_audit": recovery.AUDIT_OUTPUT,
        "manifest": Path(recovery.strict_json(_read_pinned(
            STAGE / "receipt.json", ORIGINAL_RECEIPT_SHA256))["noise_manifest"]),
    }


def _verify_frozen():
    require(recovery.digest(gate._regular_bytes(execution.APPROVAL)) ==
            recovery.ORIGINAL_APPROVAL_SHA256 and
            recovery.digest(gate._regular_bytes(execution.WORKER)) ==
            recovery.ORIGINAL_WORKER_SHA256 and
            recovery.digest(gate._regular_bytes(execution.AUDITOR)) ==
            recovery.CORRECTED_AUDITOR_SHA256 and
            recovery.digest(gate._regular_bytes(Path(recovery.__file__))) ==
            RECOVERY_WRAPPER_SHA256 and
            source_identity() == foundation.DEVELOPMENT_SOURCE_IDENTITY,
            "Execution, auditor, recovery wrapper or scientific source changed")
    original = recovery.strict_json(gate._regular_bytes(execution.APPROVAL))
    execution.validate_approval(original, original["bindings"])
    require(original["bindings"]["worker_sha256"] == recovery.ORIGINAL_WORKER_SHA256 and
            original["bindings"]["independent_results_auditor_sha256"] ==
            recovery.HISTORICAL_AUDITOR_SHA256,
            "Historical execution approval identity differs")
    for path, key in ((foundation.PROTOCOL, "protocol"),
                      (foundation.PACKAGE / "experiment-plan.json", "plan"),
                      (foundation.PACKAGE / "package-index.json", "index")):
        _read_pinned(path, foundation.PINNED_SHA256[key])


def _verify_chain(paths):
    """Verify immutable science and the complete, terminal recovery provenance."""
    _verify_frozen()
    stage, stage_identity = recovery.verify_original_stage_at(paths["stage"], ORIGINAL_FILES)
    receipt = recovery.strict_json(stage["receipt.json"])
    require(ORIGINAL_FILES["receipt.json"] == ORIGINAL_RECEIPT_SHA256 and
            receipt.get("execution_approval_sha256") == recovery.ORIGINAL_APPROVAL_SHA256 and
            receipt.get("terminal_status") == "completed" and
            receipt.get("worker_exit_code") == 0 and
            receipt.get("scientific_source_identity") == foundation.DEVELOPMENT_SOURCE_IDENTITY and
            receipt.get("plan_sha256") == foundation.PINNED_SHA256["plan"] and
            receipt.get("package_index_sha256") == foundation.PINNED_SHA256["index"] and
            receipt.get("noise_sha256") == recovery.PILOT_MANIFEST_SHA256 and
            recovery.digest(_read_pinned(paths["manifest"], recovery.PILOT_MANIFEST_SHA256)) ==
            recovery.PILOT_MANIFEST_SHA256,
            "Original scientific receipt or manifest differs")
    require(recovery.strict_json(stage["independent-audit-failure.json"]).get("reason") ==
            "Held-out validation suite differs", "Original audit failure differs")
    approval = recovery.strict_json(_read_pinned(paths["recovery_approval"],
                                                RECOVERY_APPROVAL_SHA256))
    require(type(approval) is dict and type(approval.get("bindings")) is dict,
            "Recovery authorization is malformed")
    recovery.validate_recovery_approval(approval, approval["bindings"])
    bindings = approval["bindings"]
    require(bindings.get("pilot_unit_id") == UNIT_ID and
            bindings.get("original_execution_approval_sha256") == recovery.ORIGINAL_APPROVAL_SHA256 and
            bindings.get("original_worker_sha256") == recovery.ORIGINAL_WORKER_SHA256 and
            bindings.get("historical_auditor_sha256_from_original_approval") ==
            recovery.HISTORICAL_AUDITOR_SHA256 and
            bindings.get("corrected_auditor_sha256") == recovery.CORRECTED_AUDITOR_SHA256 and
            bindings.get("recovery_wrapper_sha256") == RECOVERY_WRAPPER_SHA256 and
            bindings.get("original_stage_files_sha256") == ORIGINAL_FILES and
            bindings.get("approved_protocol_sha256") == foundation.PINNED_SHA256["protocol"] and
            bindings.get("experiment_plan_sha256") == foundation.PINNED_SHA256["plan"] and
            bindings.get("package_index_sha256") == foundation.PINNED_SHA256["index"] and
            bindings.get("pilot_manifest_sha256") == recovery.PILOT_MANIFEST_SHA256 and
            bindings.get("scientific_source_identity") == foundation.DEVELOPMENT_SOURCE_IDENTITY and
            bindings.get("original_stage") == str(paths["stage"]) and
            bindings.get("recovery_audit_output") == str(paths["recovery_audit"]) and
            bindings.get("attempt_start_record") == str(paths["recovery_start"]) and
            bindings.get("attempt_terminal_record") == str(paths["recovery_terminal"]) and
            bindings.get("approved_reference_subject_key") == execution.PILOT["subject_key"] and
            bindings.get("original_reference_identity_sha256") == recovery.digest(
                json.dumps(receipt["environment"], sort_keys=True,
                           separators=(",", ":"), allow_nan=False).encode()) and
            bindings.get("oracle_execution_timeout_seconds") == 2 and
            bindings.get("c_kill_grace_seconds") == 2 and
            bindings.get("one_shot_attempt_policy") == recovery.ONE_SHOT_POLICY and
            bindings.get("permissions") == {
                "independent_truth_verification_only": True,
                "scientific_child_reexecution": False,
                "new_paired_experiment_execution": False,
                "canonical_publication": False,
                "bulk_or_subsequent_unit_execution": False,
                "automatic_recovery_audit_retry": False},
            "Recovery approval is outside the original pilot scope")
    require(paths["recovery_start"].parent == paths["recovery_terminal"].parent,
            "Recovery attempt records are separated")
    attempt_data, _ = recovery._read_exact_directory(paths["recovery_start"].parent,
        {"start.json": START_SHA256, "terminal.json": TERMINAL_SHA256})
    start = recovery.strict_json(attempt_data["start.json"])
    terminal = recovery.strict_json(attempt_data["terminal.json"])
    require(start.get("state") == "STARTED" and terminal.get("state") == "PASS" and
            start.get("unit_id") == terminal.get("unit_id") == UNIT_ID and
            start.get("attempt_id") == terminal.get("attempt_id") == ATTEMPT_ID and
            terminal.get("start_sha256") == START_SHA256 and
            start.get("recovery_approval_sha256") ==
            terminal.get("recovery_approval_sha256") == RECOVERY_APPROVAL_SHA256 and
            terminal.get("started") == start.get("started") and
            start.get("original_execution_approval_sha256") == recovery.ORIGINAL_APPROVAL_SHA256 and
            start.get("corrected_auditor_sha256") == recovery.CORRECTED_AUDITOR_SHA256 and
            start.get("recovery_wrapper_sha256") == RECOVERY_WRAPPER_SHA256 and
            start.get("scientific_source_identity") == foundation.DEVELOPMENT_SOURCE_IDENTITY and
            start.get("approved_protocol_sha256") == foundation.PINNED_SHA256["protocol"] and
            start.get("experiment_plan_sha256") == foundation.PINNED_SHA256["plan"] and
            start.get("package_index_sha256") == foundation.PINNED_SHA256["index"] and
            start.get("pilot_manifest_sha256") == recovery.PILOT_MANIFEST_SHA256 and
            start.get("one_shot_policy") == recovery.ONE_SHOT_POLICY and
            start.get("scientific_child_execution_authorized") is False and
            start.get("canonical_publication_authorized") is False and
            start.get("original_stage_files_sha256") ==
            terminal.get("original_stage_files_sha256") == ORIGINAL_FILES and
            terminal.get("details", {}).get("audit_output_sha256") == RECOVERY_AUDIT_SHA256 and
            terminal.get("details", {}).get("independent_audit_verdict") == "PASS" and
            terminal.get("details", {}).get("receipt_sha256") == ORIGINAL_RECEIPT_SHA256 and
            terminal.get("scientific_child_reexecuted") is False and
            terminal.get("canonical_publication_performed") is False,
            "Recovery attempt did not terminate in a linked PASS")
    envelope = recovery.strict_json(_read_pinned(paths["recovery_audit"],
                                                  RECOVERY_AUDIT_SHA256))
    finding = envelope.get("independent_audit")
    require(envelope.get("verdict") == "PASS" and envelope.get("unit_id") == UNIT_ID and
            envelope.get("publication_authorized") is False and
            envelope.get("recovery_approval_sha256") == RECOVERY_APPROVAL_SHA256 and
            envelope.get("original_execution_approval_sha256") == recovery.ORIGINAL_APPROVAL_SHA256 and
            envelope.get("original_stage_files_sha256") == ORIGINAL_FILES and
            envelope.get("scientific_elapsed_seconds") == receipt.get("scientific_elapsed_seconds") and
            type(finding) is dict and finding.get("verdict") == "PASS" and
            finding.get("unit_id") == UNIT_ID and finding.get("condition_count") == 4 and
            finding.get("full_grid_primary_status") == "INCONCLUSIVE",
            "Independent recovery audit envelope differs")
    sidecar = finding.get("audit_evidence")
    require(type(sidecar) is dict and set(sidecar) == {
        "schema_version", "verdict", "unit_id", "reference_identity",
        "heldout_inputs_sha256", "verified_labels", "result_sha256", "receipt_sha256",
        "audit_started", "audit_completed", "audit_elapsed_seconds"} and
        sidecar.get("schema_version") == 1 and sidecar.get("verdict") == "PASS" and
        sidecar.get("unit_id") == UNIT_ID and
        sidecar.get("reference_identity") == receipt.get("environment") and
        sidecar.get("result_sha256") == ORIGINAL_FILES["result.json"] and
        sidecar.get("receipt_sha256") == ORIGINAL_RECEIPT_SHA256 and
        type(sidecar.get("verified_labels")) is list,
        "Independent audit sidecar schema or receipt link differs")
    labels_raw = b"\n".join(json.dumps(row, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode()
        for row in sidecar["verified_labels"])
    settings = recovery.strict_json(stage["settings.json"])
    require(sidecar.get("heldout_inputs_sha256") ==
            settings.get("heldout_validation_inputs_sha256") and
            len(sidecar["verified_labels"]) == settings.get("heldout_validation_count") and
            recovery.auditor._labels(stage["validation.jsonl"]) ==
            recovery.auditor._labels(labels_raw),
            "Independently verified labels differ from original saved validation")
    # The saved sidecar is the exact nested independent evidence object. Its
    # complete parent envelope is pinned above; no oracle is queried here.
    sidecar_raw = json.dumps(sidecar, sort_keys=True, separators=(",", ":"),
                             allow_nan=False).encode() + b"\n"
    return {"stage": stage, "stage_identity": stage_identity, "receipt": receipt,
            "sidecar": sidecar, "sidecar_raw": sidecar_raw,
            "canonical_hashes": {**{name: ORIGINAL_FILES[name]
                                     for name in recovery.AUDIT_FILES},
                                 SIDECAR_NAME: recovery.digest(sidecar_raw)}}


def expected_publication_bindings(paths, chain):
    return {
        "pilot_unit_id": UNIT_ID, "canonical_target": str(paths["canonical"]),
        "publication_provenance": str(paths["provenance"]),
        "publication_tool_sha256": recovery.digest(gate._regular_bytes(Path(__file__))),
        "original_execution_approval_sha256": recovery.ORIGINAL_APPROVAL_SHA256,
        "original_scientific_receipt_sha256": ORIGINAL_RECEIPT_SHA256,
        "original_stage_files_sha256": dict(ORIGINAL_FILES),
        "original_failure_diagnostic_sha256": ORIGINAL_FILES["independent-audit-failure.json"],
        "recovery_approval_sha256": RECOVERY_APPROVAL_SHA256,
        "recovery_start_sha256": START_SHA256,
        "recovery_terminal_pass_sha256": TERMINAL_SHA256,
        "recovery_attempt_id": ATTEMPT_ID,
        "independent_recovery_audit_sha256": RECOVERY_AUDIT_SHA256,
        "canonical_independent_audit_sha256": chain["canonical_hashes"][SIDECAR_NAME],
        "canonical_files_sha256": dict(chain["canonical_hashes"]),
        "corrected_auditor_sha256": recovery.CORRECTED_AUDITOR_SHA256,
        "recovery_wrapper_sha256": RECOVERY_WRAPPER_SHA256,
        "scientific_source_identity": foundation.DEVELOPMENT_SOURCE_IDENTITY,
        "approved_protocol_sha256": foundation.PINNED_SHA256["protocol"],
        "experiment_plan_sha256": foundation.PINNED_SHA256["plan"],
        "package_index_sha256": foundation.PINNED_SHA256["index"],
        "pilot_manifest_sha256": recovery.PILOT_MANIFEST_SHA256,
        "policy": POLICY,
        "permissions": {"create_only_publication": True, "c_truth_queries": False,
                        "scientific_child_reexecution": False,
                        "automatic_publication_retry": False,
                        "additional_reserved_final_units": False},
    }


def approval_statement(bindings):
    digest = recovery.digest(json.dumps(bindings, sort_keys=True,
                                        separators=(",", ":"), allow_nan=False).encode())
    return ("I approve one create-only canonical publication of the independently "
            "verified String-ISONOISE pilot " + UNIT_ID + " under publication "
            "bindings SHA-256 " + digest + ". This approval grants no C truth "
            "query, scientific child execution, additional final unit, or automatic "
            "publication retry. A completed publication requires matching canonical "
            "evidence and a durable COMMITTED provenance record.")


def validate_publication_approval(record, bindings):
    require(type(record) is dict and set(record) == {
        "schema_version", "status", "approved_by", "source", "statement", "bindings"} and
        record.get("schema_version") == 1 and
        record.get("status") == "APPROVED_SINGLE_RECOVERED_PILOT_CANONICAL_PUBLICATION" and
        record.get("approved_by") == "researcher" and
        record.get("source") == "direct user message in this chat" and
        record.get("statement") == approval_statement(bindings) and
        record.get("bindings") == bindings,
        "Missing, stale or malformed separate publication approval")


def require_publication_approval(paths, bindings):
    require(sys.flags.optimize == 0, "Optimized Python disables publication verification")
    recovery._no_symlink_ancestors(paths["approval"])
    raw = gate._regular_bytes(paths["approval"])
    validate_publication_approval(recovery.strict_json(raw), bindings)
    return recovery.digest(raw)


def _create_record(directory, name, value):
    require(name in {"start.json", "prepared.json", "committed.json"},
            "Unrecognized publication record")
    raw = recovery._record_bytes(value)
    directory_fd = recovery._open_directory_nofollow(directory)
    temporary = "." + name + "-" + secrets.token_hex(16) + ".tmp"
    try:
        fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL |
                     os.O_NOFOLLOW | os.O_CLOEXEC, 0o400, dir_fd=directory_fd)
        try:
            with os.fdopen(os.dup(fd), "wb") as stream:
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
        finally:
            os.close(fd)
        os.link(temporary, name, src_dir_fd=directory_fd,
                dst_dir_fd=directory_fd, follow_symlinks=False)
        os.fsync(directory_fd)
        os.unlink(temporary, dir_fd=directory_fd)
        os.fsync(directory_fd)
        check = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC,
                        dir_fd=directory_fd)
        try:
            with os.fdopen(os.dup(check), "rb") as stream:
                require(stream.read() == raw, "Publication record changed after write")
        finally:
            os.close(check)
        return recovery.digest(raw)
    finally:
        os.close(directory_fd)


def _begin_provenance(paths, bindings, approval_sha):
    recovery._ensure_durable_directory(paths["provenance"].parent)
    parent = recovery._open_directory_nofollow(paths["provenance"].parent)
    try:
        os.mkdir(paths["provenance"].name, mode=0o700, dir_fd=parent)
        os.fsync(parent)
    finally:
        os.close(parent)
    start = {"schema_version": 1, "state": "STARTED", "unit_id": UNIT_ID,
             "started": _now(), "publication_approval_sha256": approval_sha,
             "publication_tool_sha256": bindings["publication_tool_sha256"],
             "bindings": dict(bindings),
             "bindings_sha256": recovery.digest(json.dumps(bindings, sort_keys=True,
                separators=(",", ":"), allow_nan=False).encode()),
             "original_execution_approval_sha256": recovery.ORIGINAL_APPROVAL_SHA256,
             "recovery_terminal_pass_sha256": TERMINAL_SHA256,
             "policy": POLICY}
    start_sha = _create_record(paths["provenance"], "start.json", start)
    recovery._read_exact_directory(paths["provenance"], {"start.json": start_sha})
    return start_sha


def _copy_verified(directory_fd, name, raw):
    fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL |
                 os.O_NOFOLLOW | os.O_CLOEXEC, 0o400, dir_fd=directory_fd)
    try:
        with os.fdopen(os.dup(fd), "wb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
    finally:
        os.close(fd)


def _verify_published(paths, bindings, approval_sha):
    chain = _verify_chain(paths)
    require(expected_publication_bindings(paths, chain) == bindings and
            require_publication_approval(paths, bindings) == approval_sha,
            "Publication approval or source evidence changed")
    canonical_data, canonical_identity = recovery._read_exact_directory(
        paths["canonical"], bindings["canonical_files_sha256"])
    require(all(canonical_data[name] == chain["stage"][name]
                for name in recovery.AUDIT_FILES) and
            canonical_data[SIDECAR_NAME] == chain["sidecar_raw"],
            "Canonical evidence is not byte-identical to verified source")
    directory = paths["provenance"]
    record_names = {"start.json", "prepared.json", "committed.json"}
    raw_hashes = {name: recovery.digest(gate._regular_bytes(directory / name))
                  for name in record_names}
    records, _ = recovery._read_exact_directory(directory, raw_hashes)
    start_raw, prepared_raw, committed_raw = (records[name] for name in
        ("start.json", "prepared.json", "committed.json"))
    start, prepared, committed = map(recovery.strict_json,
                                    (start_raw, prepared_raw, committed_raw))
    binding_sha = recovery.digest(json.dumps(bindings, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode())
    require(start.get("state") == "STARTED" and prepared.get("state") == "PREPARED" and
            committed.get("state") == "COMMITTED" and
            start.get("unit_id") == prepared.get("unit_id") ==
            committed.get("unit_id") == UNIT_ID and
            start.get("publication_approval_sha256") == approval_sha and
            start.get("publication_tool_sha256") == bindings["publication_tool_sha256"] and
            start.get("bindings") == bindings and
            start.get("bindings_sha256") == binding_sha and
            start.get("original_execution_approval_sha256") ==
            recovery.ORIGINAL_APPROVAL_SHA256 and
            start.get("recovery_terminal_pass_sha256") == TERMINAL_SHA256 and
            start.get("policy") == POLICY and
            prepared.get("start_sha256") == recovery.digest(start_raw) and
            committed.get("prepared_sha256") == recovery.digest(prepared_raw) and
            prepared.get("canonical_files_sha256") ==
            committed.get("canonical_files_sha256") == bindings["canonical_files_sha256"] and
            prepared.get("private_directory_identity") == list(canonical_identity[:2]) and
            committed.get("canonical_directory_identity") == list(canonical_identity[:2]) and
            prepared.get("canonical_target") == committed.get("canonical_target") ==
            str(paths["canonical"]) and
            prepared.get("publication_approval_sha256") ==
            committed.get("publication_approval_sha256") == approval_sha and
            committed.get("original_scientific_execution") == "COMPLETED" and
            committed.get("original_prepublication_audit") == "FAILED" and
            committed.get("separately_authorized_recovery_audit") == "PASS" and
            committed.get("canonical_publication") == "SEPARATELY_AUTHORIZED",
            "Publication provenance does not commit this canonical evidence")
    return committed


def verify_published_pilot(unit_id):
    """Required consumer gate: a directory or standalone audit PASS is insufficient."""
    require(type(unit_id) is str and unit_id == UNIT_ID, "Publication is confined to one pilot")
    paths = _production_inputs()
    chain = _verify_chain(paths)
    bindings = expected_publication_bindings(paths, chain)
    approval_sha = require_publication_approval(paths, bindings)
    return _verify_published(paths, bindings, approval_sha)


def publish_pilot(unit_id):
    """One create-only attempt; a partial attempt remains blocked for review."""
    require(type(unit_id) is str and unit_id == UNIT_ID, "Publication is confined to one pilot")
    paths = _production_inputs()
    require(not paths["canonical"].exists() and not paths["canonical"].is_symlink() and
            not paths["provenance"].exists() and not paths["provenance"].is_symlink(),
            "Prior canonical publication or publication attempt blocks reuse")
    chain = _verify_chain(paths)
    bindings = expected_publication_bindings(paths, chain)
    approval_sha = require_publication_approval(paths, bindings)
    with output_store.FinalOutputStore(paths["root"], paths["output"]) as store:
        store.require_current()
        require(store._entry(UNIT_ID) is None and
                not any(name.startswith("." + UNIT_ID + ".publish-")
                        for name in os.listdir(store.raw_fd)),
                "Existing canonical or interrupted publication copy blocks reuse")
        start_sha = _begin_provenance(paths, bindings, approval_sha)
        temp_name = "." + UNIT_ID + ".publish-" + secrets.token_hex(16)
        os.mkdir(temp_name, mode=0o700, dir_fd=store.raw_fd)
        os.fsync(store.raw_fd)
        temp_fd = os.open(temp_name, output_store.DIR_FLAGS, dir_fd=store.raw_fd)
        try:
            for name in sorted(recovery.AUDIT_FILES):
                _copy_verified(temp_fd, name, chain["stage"][name])
            _copy_verified(temp_fd, SIDECAR_NAME, chain["sidecar_raw"])
            os.fsync(temp_fd)
            temp_path = paths["canonical"].parent / temp_name
            copied, identity = recovery._read_exact_directory(
                temp_path, bindings["canonical_files_sha256"])
            require(all(copied[name] == chain["stage"][name]
                        for name in recovery.AUDIT_FILES) and
                    copied[SIDECAR_NAME] == chain["sidecar_raw"] and
                    (os.fstat(temp_fd).st_dev, os.fstat(temp_fd).st_ino) == identity[:2],
                    "Private publication copy differs")
            after, after_identity = recovery.verify_original_stage_at(
                paths["stage"], ORIGINAL_FILES)
            require(after == chain["stage"] and after_identity == chain["stage_identity"] and
                    require_publication_approval(paths, bindings) == approval_sha,
                    "Source evidence or publication approval changed during copy")
            prepared = {"schema_version": 1, "state": "PREPARED", "unit_id": UNIT_ID,
                        "prepared": _now(), "start_sha256": start_sha,
                        "canonical_target": str(paths["canonical"]),
                        "canonical_files_sha256": dict(bindings["canonical_files_sha256"]),
                        "private_directory_identity": list(identity[:2]),
                        "publication_approval_sha256": approval_sha}
            prepared_sha = _create_record(paths["provenance"], "prepared.json", prepared)
            store.publish(temp_name, temp_fd, UNIT_ID)
        finally:
            os.close(temp_fd)
    canonical_data, canonical_identity = recovery._read_exact_directory(
        paths["canonical"], bindings["canonical_files_sha256"])
    require(canonical_identity[:2] == identity[:2] and
            canonical_data[SIDECAR_NAME] == chain["sidecar_raw"],
            "Canonical directory changed after no-replace publication")
    after, after_identity = recovery.verify_original_stage_at(paths["stage"], ORIGINAL_FILES)
    require(after == chain["stage"] and after_identity == chain["stage_identity"] and
            require_publication_approval(paths, bindings) == approval_sha,
            "Original evidence or approval changed before publication commit")
    committed = {"schema_version": 1, "state": "COMMITTED", "unit_id": UNIT_ID,
                 "committed": _now(), "prepared_sha256": prepared_sha,
                 "publication_approval_sha256": approval_sha,
                 "canonical_target": str(paths["canonical"]),
                 "canonical_directory_identity": list(canonical_identity[:2]),
                 "canonical_files_sha256": dict(bindings["canonical_files_sha256"]),
                 "original_scientific_execution": "COMPLETED",
                 "original_prepublication_audit": "FAILED",
                 "separately_authorized_recovery_audit": "PASS",
                 "canonical_publication": "SEPARATELY_AUTHORIZED"}
    _create_record(paths["provenance"], "committed.json", committed)
    return _verify_published(paths, bindings, approval_sha)


def main(argv=None):
    import argparse
    parser = argparse.ArgumentParser(description="Separately authorized single-pilot publisher")
    parser.add_argument("unit_id", choices=[UNIT_ID])
    args = parser.parse_args(argv)
    print(json.dumps(publish_pilot(args.unit_id), sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()

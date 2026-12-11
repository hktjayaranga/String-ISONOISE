"""Prospective audit-only recovery of the one preserved failed-audit pilot.

No approval is supplied here. This module never launches a scientific worker or
publishes a canonical result. A future authorized run writes a one-shot attempt
record, a private audit snapshot, and separate independent audit evidence.
"""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import secrets
import shutil
import stat
import sys
import tempfile
import time
from types import SimpleNamespace

from string_isonoise.exceptions import ConfigurationError, OracleExecutionTimeout
from string_isonoise.experiment.runner import source_identity
from string_isonoise.grammar2fix.evidence_loader import load_evidence
from string_isonoise.io import evidence_digest
from string_isonoise.oracle.c_trusted_oracle import CProgramTrustedOracle, resolve_c_subject
from tools.stage5 import audit_revised_final_results as auditor
from tools.stage5 import revised_final_execution_authorization as execution
from tools.stage5 import revised_final_execution_foundation as foundation
from tools.stage5 import revised_final_protocol_gate as protocol_gate


ROOT = Path(__file__).resolve().parents[2]
UNIT_ID = execution.PILOT["unit_id"]
STAGE = execution.OUTPUT / "raw" / ("." + UNIT_ID + ".stage")
RECOVERY_APPROVAL = ROOT / "docs/protocol-records/stage5-revised-final-audit-recovery-approval.json"
AUDIT_OUTPUT = ROOT / "results/stage5/g2f600/revised-reserved-final-audit-recovery" / (UNIT_ID + ".json")
ATTEMPT_DIR = AUDIT_OUTPUT.parent / "attempts" / UNIT_ID
START_RECORD = ATTEMPT_DIR / "start.json"
TERMINAL_RECORD = ATTEMPT_DIR / "terminal.json"
ORIGINAL_APPROVAL_SHA256 = "64f2ba851e25b8eb9b397b790f775b6222d572b94898266ad8348162f898736a"
ORIGINAL_WORKER_SHA256 = "0f7dba77547a98e347b144eee245363e5bba19bed2d43c95280624321815e376"
HISTORICAL_AUDITOR_SHA256 = "5254e31c4727a3a52a5f689bbdce985ad65c17da5ed1b1b5cc5f17105b9ff07f"
CORRECTED_AUDITOR_SHA256 = "ed70662df93aa81a01f2096b4de848bb1ad9015e96b61559b2efa6309b498728"
PILOT_MANIFEST_SHA256 = "a6988377f0b7a8142a5631723c7165e7e8bc3da78909588fbdd10ab998fb3d32"
ORIGINAL_FILES = {
    "FULL.jsonl": "a691927120e9b19c1989a0882b1a7f108bdd051a41b88ebd23116e27dede94ce",
    "NC.jsonl": "f6d9721450269646dc832b87a8a41b9bfe1c96b98d8893024836958b56ac090a",
    "RND.jsonl": "f6d9721450269646dc832b87a8a41b9bfe1c96b98d8893024836958b56ac090a",
    "SISON.jsonl": "a691927120e9b19c1989a0882b1a7f108bdd051a41b88ebd23116e27dede94ce",
    "confirmed_noise.json": "91242e212397e509f8ec29d6c3480fccdca5c23122d1cc10c20a4dbe2b9db1bb",
    "independent-audit-failure.json": "d80ce15bc3612c7e33e9d2ae5865a134d8576df96a707dec3c136e1c700b6855",
    "random_selected.json": "261b90316bccb7a3fda41dd67983968ca569cd3cfa0417553d751e9d384926ba",
    "receipt.json": "1cbc7c97ecb1f7c9621f3408df9da90c67f0725c11c21be936788260fc4ecf74",
    "result.json": "276c618682cd24f656d383eb3997764c925f6ab8971527ffd909407cfba9f93f",
    "settings.json": "b4d4e2f55ee174fca250bb2602a42c13adecee4a20af0e9fab128eaf9d9154c3",
    "trace.json": "d177dcb8c04b3616eafb9e7a29430c23def744b9b0771cbcfe10bf73d87ca12b",
    "validation.jsonl": "6e8f15ca16a808eb7346affa492f8a7db8c9c8c757cc4728077aa849d8162cb2",
    "verified_cache.json": "373b857466bc5f188d0b8bfb5f0c96217ffe3478c3bfc1490dda6f63e39af149",
    "worker.log": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
}
SCIENTIFIC_FILES = frozenset(ORIGINAL_FILES) - {"receipt.json", "independent-audit-failure.json"}
AUDIT_FILES = SCIENTIFIC_FILES | {"receipt.json"}
ONE_SHOT_POLICY = ("One authorized audit attempt only; a STARTED, PASS, FAIL or "
                   "interrupted attempt blocks reuse. Another attempt requires a new "
                   "prospective researcher and protocol decision. No scientific child "
                   "execution or canonical publication is authorized.")


class RecoveryIntegrityError(ConfigurationError):
    """Keep the primary audit error and separate postcheck/cleanup errors."""

    def __init__(self, primary, secondary):
        self.primary = primary
        self.secondary = tuple(secondary)
        super().__init__("Recovery integrity or cleanup verification failed")


def require(ok, message):
    if not ok:
        raise ConfigurationError(message)


def digest(raw):
    return sha256(raw).hexdigest()


def strict_json(raw):
    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=protocol_gate._unique_pairs,
                          parse_constant=protocol_gate._reject_json_constant)
    except (ValueError, UnicodeError) as exc:
        raise ConfigurationError("Malformed recovery evidence JSON") from exc


def _no_symlink_ancestors(path):
    path = Path(os.path.abspath(path))
    for part in (path, *path.parents):
        require(not part.is_symlink(), "Recovery path contains a symlink")


def _open_directory_nofollow(path):
    """Anchor every path component with openat so ancestor links cannot redirect it."""
    absolute = Path(os.path.abspath(path))
    try:
        fd = os.open("/", os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
        for component in absolute.parts[1:]:
            next_fd = os.open(component, os.O_RDONLY | os.O_DIRECTORY |
                              os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=fd)
            os.close(fd)
            fd = next_fd
        return fd
    except OSError as exc:
        if "fd" in locals():
            os.close(fd)
        raise ConfigurationError("Recovery directory is missing or redirected") from exc


def _ensure_durable_directory(path):
    """Create missing directory components without links; sync each new entry."""
    absolute = Path(os.path.abspath(path))
    fd = os.open("/", os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
    try:
        for component in absolute.parts[1:]:
            try:
                next_fd = os.open(component, os.O_RDONLY | os.O_DIRECTORY |
                                  os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=fd)
            except FileNotFoundError:
                os.mkdir(component, mode=0o700, dir_fd=fd)
                os.fsync(fd)
                next_fd = os.open(component, os.O_RDONLY | os.O_DIRECTORY |
                                  os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=fd)
            os.close(fd)
            fd = next_fd
        os.fsync(fd)
    except OSError as exc:
        raise ConfigurationError("Recovery directory could not be durably created") from exc
    finally:
        os.close(fd)


def _read_exact_directory(path, expected):
    """Read every regular file through a held directory fd, without following links."""
    require(type(expected) is dict and len(expected) == len(set(expected)) and
            all(type(k) is str and k not in ("", ".", "..") and "/" not in k and
                type(v) is str and len(v) == 64 for k, v in expected.items()),
            "Malformed recovery inventory")
    directory = _open_directory_nofollow(path)
    try:
        identity = os.fstat(directory)
        require(stat.S_ISDIR(identity.st_mode) and set(os.listdir(directory)) == set(expected),
                "Recovery directory inventory differs")
        data, inodes = {}, {}
        for name, wanted in expected.items():
            try:
                fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC,
                             dir_fd=directory)
            except OSError as exc:
                raise ConfigurationError("Recovery file is missing or redirected") from exc
            try:
                before = os.fstat(fd)
                require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1,
                        "Recovery artifact is not a single regular file")
                with os.fdopen(os.dup(fd), "rb") as stream:
                    raw = stream.read()
                after = os.fstat(fd)
                require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) ==
                        (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns) and
                        len(raw) == before.st_size and digest(raw) == wanted,
                        "Recovery artifact hash or identity differs")
                data[name] = raw
                inodes[name] = (before.st_dev, before.st_ino)
            finally:
                os.close(fd)
        _no_symlink_ancestors(path)
        require(set(os.listdir(directory)) == set(expected) and
                (os.stat(path, follow_symlinks=False).st_dev,
                 os.stat(path, follow_symlinks=False).st_ino) ==
                (identity.st_dev, identity.st_ino) and
                all((os.stat(name, dir_fd=directory, follow_symlinks=False).st_dev,
                     os.stat(name, dir_fd=directory, follow_symlinks=False).st_ino) == inode
                    for name, inode in inodes.items()),
                "Recovery directory changed during verification")
        return data, (identity.st_dev, identity.st_ino,
                      tuple(sorted(inodes.items())))
    finally:
        os.close(directory)


def _record_bytes(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode("utf-8") + b"\n"


def _create_only_record(path, value):
    """Fsync file, atomically link its complete bytes, then fsync the directory."""
    require(path.parent == ATTEMPT_DIR and path.name in {"start.json", "terminal.json"},
            "Attempt record escaped its pinned namespace")
    raw = _record_bytes(value)
    directory = _open_directory_nofollow(ATTEMPT_DIR)
    temporary = "." + path.stem + "-" + secrets.token_hex(16) + ".tmp"
    try:
        fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL |
                     os.O_NOFOLLOW | os.O_CLOEXEC, 0o400, dir_fd=directory)
        try:
            with os.fdopen(os.dup(fd), "wb") as stream:
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
        finally:
            os.close(fd)
        # Linking is create-only: a prior terminal or start is never replaced.
        os.link(temporary, path.name, src_dir_fd=directory,
                dst_dir_fd=directory, follow_symlinks=False)
        os.fsync(directory)
        os.unlink(temporary, dir_fd=directory)
        os.fsync(directory)
        check = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC,
                        dir_fd=directory)
        try:
            with os.fdopen(os.dup(check), "rb") as stream:
                require(stream.read() == raw, "Durable recovery record differs")
        finally:
            os.close(check)
        return digest(raw)
    finally:
        os.close(directory)


def _start_attempt(bindings, approval_sha, original_data):
    require(approval_sha == require_recovery_approval(bindings),
            "Recovery approval changed before attempt start")
    require(set(original_data) == set(ORIGINAL_FILES) and
            all(digest(original_data[name]) == ORIGINAL_FILES[name]
                for name in ORIGINAL_FILES),
            "Original evidence changed before attempt start")
    _ensure_durable_directory(ATTEMPT_DIR)
    directory = _open_directory_nofollow(ATTEMPT_DIR)
    try:
        require(not os.listdir(directory),
                "Recovery attempt already started or an interrupted record remains")
    finally:
        os.close(directory)
    attempt_id = digest(_record_bytes({
        "unit_id": UNIT_ID, "recovery_approval_sha256": approval_sha,
        "original_receipt_sha256": ORIGINAL_FILES["receipt.json"],
        "wrapper_sha256": bindings["recovery_wrapper_sha256"],
    }))
    start = {
        "schema_version": 1, "state": "STARTED", "unit_id": UNIT_ID,
        "attempt_id": attempt_id, "started": datetime.now(timezone.utc).isoformat(),
        "recovery_approval_sha256": approval_sha,
        "original_execution_approval_sha256": ORIGINAL_APPROVAL_SHA256,
        "recovery_wrapper_sha256": bindings["recovery_wrapper_sha256"],
        "corrected_auditor_sha256": CORRECTED_AUDITOR_SHA256,
        "original_stage_files_sha256": dict(ORIGINAL_FILES),
        "scientific_source_identity": foundation.DEVELOPMENT_SOURCE_IDENTITY,
        "approved_protocol_sha256": foundation.PINNED_SHA256["protocol"],
        "experiment_plan_sha256": foundation.PINNED_SHA256["plan"],
        "package_index_sha256": foundation.PINNED_SHA256["index"],
        "pilot_manifest_sha256": PILOT_MANIFEST_SHA256,
        "one_shot_policy": ONE_SHOT_POLICY,
        "scientific_child_execution_authorized": False,
        "canonical_publication_authorized": False,
    }
    start_sha = _create_only_record(START_RECORD, start)
    _read_exact_directory(ATTEMPT_DIR, {"start.json": start_sha})
    return start, start_sha


def _terminal_attempt(start, start_sha, approval_sha, state, *, elapsed, details):
    require(state in {"PASS", "FAIL"}, "Invalid recovery terminal state")
    _read_exact_directory(ATTEMPT_DIR, {"start.json": start_sha})
    terminal = {
        "schema_version": 1, "state": state, "unit_id": UNIT_ID,
        "attempt_id": start["attempt_id"], "start_sha256": start_sha,
        "recovery_approval_sha256": approval_sha,
        "started": start["started"],
        "completed": datetime.now(timezone.utc).isoformat(),
        "elapsed_seconds": elapsed,
        "original_stage_files_sha256": dict(ORIGINAL_FILES),
        "details": details,
        "scientific_child_reexecuted": False,
        "canonical_publication_performed": False,
    }
    terminal_sha = _create_only_record(TERMINAL_RECORD, terminal)
    _read_exact_directory(ATTEMPT_DIR,
                          {"start.json": start_sha, "terminal.json": terminal_sha})
    return terminal


def _safe_failure(exc):
    return {"exception_type": type(exc).__name__,
            "diagnostic": " ".join(str(exc).split())[:400]}


def verify_original_stage_at(path, expected, *, unit_id=UNIT_ID):
    """Internal verifier shared by pinned production and disposable synthetic tests."""
    require(type(expected) is dict and set(expected) == SCIENTIFIC_FILES |
            {"receipt.json", "independent-audit-failure.json"},
            "Recovery inventory must contain exactly the original 14 filenames")
    data, identity = _read_exact_directory(path, expected)
    receipt = strict_json(data["receipt.json"])
    diagnostic = strict_json(data["independent-audit-failure.json"])
    require(type(receipt) is dict and type(receipt.get("artifacts")) is dict and
            receipt["artifacts"] == {k: expected[k] for k in SCIENTIFIC_FILES} and
            receipt.get("unit_id") == unit_id and
            type(diagnostic) is dict and diagnostic.get("schema_version") == 1 and
            diagnostic.get("verdict") == "FAIL" and diagnostic.get("unit_id") == unit_id and
            diagnostic.get("receipt_sha256") == expected["receipt.json"] and
            diagnostic.get("result_sha256") == expected["result.json"],
            "Original receipt or failure diagnostic linkage differs")
    return data, identity


def _pinned_original_stage():
    canonical = execution.OUTPUT / "raw" / UNIT_ID
    require(STAGE == ROOT / "results/stage5/g2f600/revised-reserved-final-execution/raw" /
            ("." + UNIT_ID + ".stage") and not canonical.exists() and
            not canonical.is_symlink(),
            "Original staging location or unpublished state differs")
    data, identity = verify_original_stage_at(STAGE, ORIGINAL_FILES)
    receipt = strict_json(data["receipt.json"])
    diagnostic = strict_json(data["independent-audit-failure.json"])
    require(receipt.get("execution_approval_sha256") == ORIGINAL_APPROVAL_SHA256 and
            receipt.get("plan_sha256") == foundation.PINNED_SHA256["plan"] and
            receipt.get("package_index_sha256") == foundation.PINNED_SHA256["index"] and
            receipt.get("noise_sha256") == PILOT_MANIFEST_SHA256 and
            receipt.get("scientific_source_identity") == foundation.DEVELOPMENT_SOURCE_IDENTITY and
            receipt.get("terminal_status") == "completed" and
            receipt.get("worker_exit_code") == 0 and
            receipt.get("scientific_elapsed_seconds") == receipt.get("elapsed_seconds") and
            diagnostic.get("reason") == "Held-out validation suite differs" and
            diagnostic.get("error_type") == "ConfigurationError" and
            diagnostic.get("expected_reference_identity") == receipt.get("environment"),
            "Original pilot completion or failed-audit provenance differs")
    require(digest(protocol_gate._regular_bytes(execution.APPROVAL)) == ORIGINAL_APPROVAL_SHA256 and
            digest(protocol_gate._regular_bytes(execution.WORKER)) == ORIGINAL_WORKER_SHA256 and
            digest(protocol_gate._regular_bytes(execution.AUDITOR)) == CORRECTED_AUDITOR_SHA256 and
            source_identity() == foundation.DEVELOPMENT_SOURCE_IDENTITY,
            "Original approval, worker, corrected auditor or scientific source changed")
    original = strict_json(protocol_gate._regular_bytes(execution.APPROVAL))
    execution.validate_approval(original, original["bindings"])
    require(original["bindings"]["worker_sha256"] == ORIGINAL_WORKER_SHA256 and
            original["bindings"]["independent_results_auditor_sha256"] == HISTORICAL_AUDITOR_SHA256 and
            original["bindings"]["scientific_source_identity"] == foundation.DEVELOPMENT_SOURCE_IDENTITY and
            original["bindings"]["experiment_plan_sha256"] == foundation.PINNED_SHA256["plan"] and
            original["bindings"]["package_index_sha256"] == foundation.PINNED_SHA256["index"],
            "Historical execution approval bindings differ")
    return data, identity


@contextmanager
def private_audit_snapshot(original_data):
    """Create-only, unshared working copy; hash again before and after auditing."""
    require(set(original_data) == set(ORIGINAL_FILES), "Unverified source inventory")
    expected = {name: digest(original_data[name]) for name in AUDIT_FILES}
    parent = Path(tempfile.mkdtemp(prefix="string-isonoise-recovery-", dir="/tmp"))
    os.chmod(parent, 0o700)
    body_error = None
    secondary = []
    try:
        for name in sorted(AUDIT_FILES):
            fd = os.open(parent / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL |
                         os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
            try:
                with os.fdopen(os.dup(fd), "wb") as stream:
                    stream.write(original_data[name])
                    stream.flush()
                    os.fsync(stream.fileno())
                os.fchmod(fd, 0o400)
            finally:
                os.close(fd)
        os.chmod(parent, 0o500)
        check, identity = _read_exact_directory(parent, expected)
        require(check == {name: original_data[name] for name in AUDIT_FILES},
                "Private audit snapshot differs from preserved evidence")
        try:
            yield parent
        except BaseException as exc:
            body_error = exc
        try:
            after, after_identity = _read_exact_directory(parent, expected)
            require(after_identity == identity and after == check,
                    "Private audit snapshot changed during audit")
        except Exception as exc:
            secondary.append(("SNAPSHOT_INTEGRITY", exc))
    finally:
        try:
            os.chmod(parent, 0o700)
            for child in parent.iterdir():
                if child.is_file() and not child.is_symlink():
                    child.chmod(0o600)
            shutil.rmtree(parent)
        except Exception as exc:
            secondary.append(("SNAPSHOT_CLEANUP", exc))
    if isinstance(body_error, BaseException) and not isinstance(body_error, Exception):
        if secondary:
            body_error.add_note("Snapshot integrity or cleanup also failed")
        raise body_error
    if secondary:
        raise RecoveryIntegrityError(body_error, secondary) from body_error
    if body_error is not None:
        raise body_error


def expected_recovery_bindings(stage_data, package):
    """Prospective bindings. The wrapper hash is calculated, never embedded in itself."""
    require(set(stage_data) == set(ORIGINAL_FILES), "Original evidence has not been verified")
    diagnostic = strict_json(stage_data["independent-audit-failure.json"])
    return {
        "pilot_unit_id": UNIT_ID,
        "original_execution_approval_sha256": ORIGINAL_APPROVAL_SHA256,
        "original_worker_sha256": ORIGINAL_WORKER_SHA256,
        "historical_auditor_sha256_from_original_approval": HISTORICAL_AUDITOR_SHA256,
        "corrected_auditor_sha256": CORRECTED_AUDITOR_SHA256,
        "recovery_wrapper_sha256": digest(protocol_gate._regular_bytes(Path(__file__))),
        "original_stage": str(STAGE),
        "recovery_audit_output": str(AUDIT_OUTPUT),
        "attempt_start_record": str(START_RECORD),
        "attempt_terminal_record": str(TERMINAL_RECORD),
        "one_shot_attempt_policy": ONE_SHOT_POLICY,
        "original_stage_files_sha256": dict(ORIGINAL_FILES),
        "approved_protocol_sha256": foundation.PINNED_SHA256["protocol"],
        "experiment_plan_sha256": foundation.PINNED_SHA256["plan"],
        "package_index_sha256": foundation.PINNED_SHA256["index"],
        "pilot_manifest_sha256": PILOT_MANIFEST_SHA256,
        "scientific_source_identity": foundation.DEVELOPMENT_SOURCE_IDENTITY,
        "approved_reference_subject_key": execution.PILOT["subject_key"],
        "approved_reference_binding": package.subject_bindings[execution.PILOT["subject_key"]],
        "original_reference_identity_sha256": digest(json.dumps(
            diagnostic["expected_reference_identity"], sort_keys=True,
            separators=(",", ":"), allow_nan=False).encode()),
        "oracle_execution_timeout_seconds": 2,
        "c_kill_grace_seconds": 2,
        "permissions": {
            "independent_truth_verification_only": True,
            "scientific_child_reexecution": False,
            "new_paired_experiment_execution": False,
            "canonical_publication": False,
            "bulk_or_subsequent_unit_execution": False,
            "automatic_recovery_audit_retry": False,
        },
    }


def approval_statement(bindings):
    return ("I approve independent audit-only verification of the preserved String-ISONOISE "
            "pilot " + UNIT_ID + " under recovery bindings SHA-256 " +
            digest(json.dumps(bindings, sort_keys=True, separators=(",", ":"),
                              allow_nan=False).encode()) +
            ". No scientific child rerun, new paired experiment, bulk or subsequent unit, "
            "automatic recovery retry or canonical publication is authorized. "
            "A separate publication decision is required.")


def validate_recovery_approval(record, bindings):
    require(type(record) is dict and set(record) == {
        "schema_version", "status", "approved_by", "source", "statement", "bindings"} and
        record.get("schema_version") == 1 and
        record.get("status") == "APPROVED_ORIGINAL_PILOT_INDEPENDENT_AUDIT_ONLY" and
        record.get("approved_by") == "researcher" and
        record.get("source") == "direct user message in this chat" and
        record.get("statement") == approval_statement(bindings) and
        record.get("bindings") == bindings,
        "Missing, stale or malformed separate recovery authorization")


def require_recovery_approval(bindings):
    require(sys.flags.optimize == 0, "Optimized Python disables recovery verification")
    raw = protocol_gate._regular_bytes(RECOVERY_APPROVAL)
    validate_recovery_approval(strict_json(raw), bindings)
    return digest(raw)


def _recovery_reference(binding, baseline_identity, original_identity, unit,
                        bindings, approval_sha):
    """Resolve C truth only after a distinct recovery approval has passed."""
    require(require_recovery_approval(bindings) == approval_sha,
            "Recovery authorization changed before C access")
    execution.require_pilot_unit(unit)
    require(binding == bindings["approved_reference_binding"] and
            digest(json.dumps(original_identity, sort_keys=True, separators=(",", ":"),
                              allow_nan=False).encode()) ==
            bindings["original_reference_identity_sha256"] and
            bindings["approved_reference_subject_key"] == unit["subject_key"],
            "Reference subject or original C identity is outside the approved pilot")
    spec = resolve_c_subject(binding["benchmark_type"], Path(binding["benchmark"]),
                             binding["subject"], build_root=binding["c_build_root"],
                             kill_grace_seconds=2)
    live = spec.identity()
    auditor._verify_live_c_independent(baseline_identity, live)
    require(live == original_identity,
            "Live C reference differs from the original failed-audit identity")
    return CProgramTrustedOracle(spec, timeout_seconds=2), live


def _write_recovery_audit(result, bindings, approval_sha):
    """Create-only audit evidence in its own namespace; never a publication."""
    require(require_recovery_approval(bindings) == approval_sha and
            result.get("verdict") == "PASS" and
            result.get("publication_authorized") is False and
            result.get("unit_id") == UNIT_ID,
            "Recovery audit output is not authorized")
    _ensure_durable_directory(AUDIT_OUTPUT.parent)
    parent_fd = _open_directory_nofollow(AUDIT_OUTPUT.parent)
    raw = json.dumps(result, sort_keys=True, separators=(",", ":"),
                     allow_nan=False).encode() + b"\n"
    try:
        fd = os.open(AUDIT_OUTPUT.name, os.O_WRONLY | os.O_CREAT | os.O_EXCL |
                     os.O_NOFOLLOW | os.O_CLOEXEC, 0o400, dir_fd=parent_fd)
    except OSError as exc:
        os.close(parent_fd)
        raise ConfigurationError("Recovery audit evidence already exists or is unsafe") from exc
    try:
        with os.fdopen(os.dup(fd), "wb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        os.fsync(parent_fd)
    finally:
        os.close(fd)
        os.close(parent_fd)
    require(digest(protocol_gate._regular_bytes(AUDIT_OUTPUT)) == digest(raw),
            "Recovery audit output changed after create-only write")
    return digest(raw)


def _verified_recovery_inputs():
    """Pinned production inputs; tests replace this private source with synthetic data."""
    original_data, identity = _pinned_original_stage()
    package = foundation.verify_prepared_package()
    contract = foundation.unit_contract(package, UNIT_ID)
    unit = contract["provenance"]
    execution.require_pilot_unit(unit)
    require(unit["manifest_sha256"] == PILOT_MANIFEST_SHA256,
            "Pilot manifest differs")
    receipt = strict_json(original_data["receipt.json"])
    binding = package.subject_bindings[unit["subject_key"]]
    record = load_evidence(Path(binding["evidence"]))
    require(record.metadata["run_id"] == unit["run_id"] and
            evidence_digest(record.T) == unit["evidence_sha256"],
            "Original baseline or C identity differs")
    auditor._verify_live_c_independent(record.metadata["benchmark_identity"],
                                       receipt["environment"])
    manifest_raw = protocol_gate._regular_bytes(Path(contract["manifest_path"]))
    return {
        "original_data": original_data, "stage_identity": identity,
        "package": package, "contract": contract, "record": record,
        "binding": binding, "manifest_raw": manifest_raw,
        "recheck_stage": _pinned_original_stage,
        "reference_resolver": _recovery_reference,
        "candidate_source": auditor._source_validation_candidates,
    }


def _preauthorization_inputs():
    """Read only pinned stage and protocol metadata; do not resolve a C subject."""
    original_data, identity = _pinned_original_stage()
    metadata, count = protocol_gate.require_final_protocol_approval()
    require(count == 3960, "Final protocol grid changed before recovery approval")
    return {
        "original_data": original_data, "stage_identity": identity,
        "package": SimpleNamespace(subject_bindings=metadata["subject_bindings"]),
        "recheck_stage": _pinned_original_stage,
    }


def _failure_details(primary, stage_error, *, audit_output_sha256=None):
    if stage_error is not None:
        category = "ORIGINAL_STAGE_INTEGRITY"
    elif isinstance(primary, RecoveryIntegrityError):
        category = "SNAPSHOT_INTEGRITY_OR_CLEANUP"
    elif isinstance(primary, OracleExecutionTimeout):
        category = "C_REFERENCE_TIMEOUT"
    elif isinstance(primary, ConfigurationError):
        category = "SCIENTIFIC_OR_PROVENANCE_MISMATCH"
    else:
        category = "C_REFERENCE_OR_INFRASTRUCTURE"
    details = {"category": category,
               "primary": _safe_failure(primary) if primary is not None else None,
               "original_stage_integrity": _safe_failure(stage_error)
               if stage_error is not None else None,
               "audit_output_sha256": audit_output_sha256,
               "receipt_sha256": ORIGINAL_FILES["receipt.json"],
               "result_sha256": ORIGINAL_FILES["result.json"]}
    if isinstance(primary, RecoveryIntegrityError):
        details["underlying_audit_error"] = (
            _safe_failure(primary.primary) if primary.primary is not None else None)
        details["snapshot_secondary_errors"] = [
            {"category": category, **_safe_failure(exc)}
            for category, exc in primary.secondary]
    return details


def recover_pilot_audit(unit_id):
    """Future one-shot audit. Public entry has no alternate unit, path or test mode."""
    require(type(unit_id) is str and unit_id == UNIT_ID, "Recovery is confined to one pilot")
    pre = _preauthorization_inputs()
    original_data, identity = pre["original_data"], pre["stage_identity"]
    bindings = expected_recovery_bindings(original_data, pre["package"])
    approval_sha = require_recovery_approval(bindings)
    start, start_sha = _start_attempt(bindings, approval_sha, original_data)
    attempt_clock = time.monotonic()
    receipt = strict_json(original_data["receipt.json"])
    primary = None
    stage_error = None
    finding = None
    live = None
    try:
        inputs = _verified_recovery_inputs()
        require(inputs["original_data"] == original_data and
                inputs["stage_identity"] == identity and
                inputs["package"].subject_bindings[execution.PILOT["subject_key"]] ==
                bindings["approved_reference_binding"],
                "Prepared package or original stage changed after attempt start")
        contract, record = inputs["contract"], inputs["record"]
        unit, binding = contract["provenance"], inputs["binding"]
        execution.require_pilot_unit(unit)
        require(unit["manifest_sha256"] == PILOT_MANIFEST_SHA256 and
                binding == bindings["approved_reference_binding"],
                "Pilot manifest or C binding differs")
        truth, live = inputs["reference_resolver"](
            binding, record.metadata["benchmark_identity"], receipt["environment"],
            unit, bindings, approval_sha)
        with private_audit_snapshot(original_data) as snapshot:
            candidates = inputs["candidate_source"](truth)
            finding = auditor.audit_unit(
                snapshot, unit, record.T, record.context, inputs["manifest_raw"],
                expected_provenance_sha256=contract["unit_provenance_sha256"],
                expected_approval_sha256=ORIGINAL_APPROVAL_SHA256,
                expected_environment=live, reference_oracle=truth,
                reference_identity=live, validation_candidates=candidates,
                require_audit_evidence=False)
    except BaseException as exc:
        primary = exc
    try:
        after, after_identity = pre["recheck_stage"]()
        require(after_identity == identity and after == original_data,
                "Original stage changed during recovery audit")
    except BaseException as exc:
        stage_error = exc
    # Interruptions leave durable STARTED evidence. They are never auto-retried.
    for exc in (primary, stage_error):
        if isinstance(exc, BaseException) and not isinstance(exc, Exception):
            raise exc
    audit_output_sha = None
    if primary is None and stage_error is None:
        try:
            require(type(finding) is dict and finding.get("verdict") == "PASS" and
                    finding.get("unit_id") == UNIT_ID and finding.get("condition_count") == 4,
                    "Independent scientific audit did not pass")
            result = {"verdict": "PASS", "unit_id": UNIT_ID,
                      "recovery_approval_sha256": approval_sha,
                      "original_execution_approval_sha256": ORIGINAL_APPROVAL_SHA256,
                      "original_stage_files_sha256": dict(ORIGINAL_FILES),
                      "scientific_elapsed_seconds": receipt["scientific_elapsed_seconds"],
                      "independent_audit": finding,
                      "publication_authorized": False}
            audit_output_sha = _write_recovery_audit(result, bindings, approval_sha)
        except Exception as exc:
            primary = exc
    if primary is None and stage_error is None:
        # A failed or interrupted terminal write leaves STARTED, never a claimed PASS.
        _terminal_attempt(start, start_sha, approval_sha, "PASS",
                          elapsed=time.monotonic() - attempt_clock,
                          details={"audit_output_sha256": audit_output_sha,
                                   "independent_audit_verdict": finding["verdict"],
                                   "receipt_sha256": ORIGINAL_FILES["receipt.json"]})
        return result
    details = _failure_details(primary, stage_error,
                               audit_output_sha256=audit_output_sha)
    try:
        _terminal_attempt(start, start_sha, approval_sha, "FAIL",
                          elapsed=time.monotonic() - attempt_clock, details=details)
    except Exception as recording_error:
        cause = primary if primary is not None else stage_error
        cause.add_note("Terminal failure recording failed; STARTED remains pending")
        raise cause from recording_error
    if primary is not None:
        if stage_error is not None:
            primary.add_note("Original stage recheck also failed: " +
                             _safe_failure(stage_error)["diagnostic"])
        raise primary
    raise stage_error


def main(argv=None):
    import argparse
    parser = argparse.ArgumentParser(description="Separately authorized audit-only pilot recovery")
    parser.add_argument("unit_id", choices=[UNIT_ID])
    args = parser.parse_args(argv)
    result = recover_pilot_audit(args.unit_id)
    # Deliberately no receipt rewrite, canonical output operation or worker launch.
    print(json.dumps(result, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()

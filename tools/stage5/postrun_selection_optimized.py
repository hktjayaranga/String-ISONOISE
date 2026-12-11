"""Approval-gated, pass-local preflight cache for the revised Stage 5 selector.

Only the package reconstruction inside ``noise_policy._verified_inputs`` is
reused. The original per-unit preflight, scientific reconstruction, selector,
independent selection audit, and create-only report publisher remain in use.
"""

import argparse
from contextlib import contextmanager
from copy import deepcopy
import json
import os
from pathlib import Path
import threading

from string_isonoise.exceptions import ConfigurationError
from string_isonoise.stage4.common import digest
from string_isonoise.stage5 import noise_policy
from tools.stage5 import postrun_analysis as postrun
from tools.stage5 import postrun_selection_report as writer


ROOT = postrun.ROOT
APPROVAL = ROOT / "docs/protocol-records/stage5-postrun-optimized-selection-approval.json"
ATTEMPT_MARKER = Path.home() / "string-isonoise-operations/stage5-optimized-selection-attempt.json"
ORIGINAL_VERIFIED_INPUTS = noise_policy._verified_inputs
_PASS_LOCK = threading.Lock()

EXPECTED = {
    "writer_code_sha256": "8899b321b18d8691e5cbd3490a31aefa525e86737ec88c2db0fa7bca0695f9f1",
    "postrun_code_sha256": "a688181c122e102eb2b503fc454aa507e32c08d173719a65dc1db2874d4b7563",
    "report_contract_sha256": "3a85cf88cb15bb777e8b556e33b67fc58d55c537e2d322e10f452145e330c7a7",
    "scientific_audit_sha256": "94235cd21edf5aa2fe07aff347336b565172c31e1460e9cdb6aafbb71fa829f8",
    "selection_evidence_freeze_sha256": "086bd114737181465fc424d7cbb8969b4cab958d131332c9737589d1c73685f6",
    "existing_report_approval_sha256": "b2a024a723e72e5eeb7d6d8a1040d4a04f2b3fe54736680e81f704cc0a40e839",
}
CACHE_SCOPE = "one deep-copied _verified_inputs snapshot per reconstruction pass; no cached scientific rows or metrics"
ATTEMPT_SCOPE = "one additional selection attempt after the interrupted 2026-10-29 attempt"


def _require_isolated():
    writer._require_unoptimized_single_thread()
    if noise_policy._verified_inputs is not ORIGINAL_VERIFIED_INPUTS:
        raise ConfigurationError("Full-package preflight function was already replaced")


def current_bindings():
    """Require the original writer approval before binding this additive code."""
    _require_isolated()
    original = writer.require_approval()
    found = {name: original[name] for name in EXPECTED if name in original}
    found["existing_report_approval_sha256"] = digest(writer.APPROVAL)
    if found != EXPECTED or writer.contract_sha256() != EXPECTED["report_contract_sha256"]:
        raise ConfigurationError("Original report authorization or frozen evidence changed")
    if original["scientific_source_identity"] != postrun.SOURCE_SHA256 or \
            original["protocol_version"] != postrun.REVISED_PROTOCOL:
        raise ConfigurationError("Wrong scientific source or revised development protocol")
    return {
        **original,
        "optimized_code_sha256": digest(Path(__file__)),
        "existing_report_approval_sha256": found["existing_report_approval_sha256"],
        "cache_scope": CACHE_SCOPE,
        "attempt_scope": ATTEMPT_SCOPE,
        "attempt_marker": str(ATTEMPT_MARKER),
    }


def approval_statement(bindings):
    return (
        "I approve one additional create-only official N/D selection-report attempt "
        "for the completed revised Stage 5 development campaign using optimized "
        f"code SHA-256 {bindings['optimized_code_sha256']}, original writer SHA-256 "
        f"{bindings['writer_code_sha256']}, existing report approval SHA-256 "
        f"{bindings['existing_report_approval_sha256']}, report-contract SHA-256 "
        f"{bindings['report_contract_sha256']}, selection-evidence-freeze SHA-256 "
        f"{bindings['selection_evidence_freeze_sha256']}, and scientific-audit SHA-256 "
        f"{bindings['scientific_audit_sha256']}. Only the validated full-package "
        "preflight inputs may be deep-copy cached within each separate reconstruction "
        "pass; all per-unit checks, the original selector, and the independent "
        "selection auditor must still run. The create-only attempt marker is "
        f"{bindings['attempt_marker']}. No experiment execution, evidence "
        "replacement, historical or reserved-final tuning, or final parameter "
        "freeze is authorized."
    )


def validate_approval(record, bindings):
    expected = {
        "schema_version": 1,
        "status": "APPROVED_STAGE5_POSTRUN_OPTIMIZED_SELECTION_REPORT_ONLY",
        "approved_by": "researcher",
        "source": "direct user message in this chat",
        "statement": approval_statement(bindings),
        "scopes": ["create_one_verified_revised_development_selection_report_with_pass_scoped_preflight_cache"],
        "bindings": bindings,
    }
    if record != expected:
        raise ConfigurationError("Missing or mismatched optimized selection approval")


def require_approval():
    bindings = current_bindings()
    if not APPROVAL.is_file() or APPROVAL.is_symlink():
        raise ConfigurationError("PENDING_OPTIMIZED_SELECTION_RESEARCHER_APPROVAL")
    validate_approval(json.loads(APPROVAL.read_text()), bindings)
    return bindings


@contextmanager
def _pass_scoped_verified_inputs():
    """Cache only package preparation; retain the official per-unit gate."""
    _require_isolated()
    if not _PASS_LOCK.acquire(blocking=False):
        raise ConfigurationError("Another optimized reconstruction pass is active")
    replacement = None
    try:
        before = postrun.require_selection_binding()  # Original disk-backed gates.
        snapshot = deepcopy(ORIGINAL_VERIFIED_INPUTS())
        if not isinstance(snapshot, tuple) or len(snapshot) != 4:
            raise ConfigurationError("Unexpected full-package preflight return contract")
        pristine = deepcopy(snapshot)

        def cached_verified_inputs():
            # The production gate may inspect the returned objects, but cannot
            # mutate the shared snapshot seen by the next unit.
            writer._require_unoptimized_single_thread()
            return deepcopy(snapshot)

        replacement = cached_verified_inputs
        noise_policy._verified_inputs = replacement
        try:
            # Validate the exact snapshot through the unchanged full gate.
            noise_policy.require_approved_preflight()
            yield
        finally:
            observed = noise_policy._verified_inputs
            noise_policy._verified_inputs = ORIGINAL_VERIFIED_INPUTS
            if observed is not replacement:
                raise ConfigurationError("Pass-local preflight replacement changed unexpectedly")
        if snapshot != pristine:
            raise ConfigurationError("Pass-local preflight snapshot was mutated")
        writer._require_unoptimized_single_thread()
        after = postrun.require_selection_binding()  # Fresh disk-backed gates.
        if after != before:
            raise ConfigurationError("Selection binding changed during reconstruction pass")
    finally:
        if replacement is not None:
            noise_policy._verified_inputs = ORIGINAL_VERIFIED_INPUTS
        _PASS_LOCK.release()


def _require_attempt_absent():
    if not ATTEMPT_MARKER.parent.is_dir() or ATTEMPT_MARKER.parent.is_symlink():
        raise ConfigurationError("Approved external operations directory is unavailable")
    if os.path.lexists(ATTEMPT_MARKER):
        raise ConfigurationError("Optimized selection approval has already been used")


def _mark_attempt(bindings):
    """Consume the one-attempt authorization before scientific calculation."""
    _require_attempt_absent()
    record = {
        "schema_version": 1,
        "status": "OPTIMIZED_SELECTION_ATTEMPT_STARTED",
        "optimized_code_sha256": bindings["optimized_code_sha256"],
        "approval_sha256": digest(APPROVAL),
        "report_output": str(writer.REPORT),
    }
    data = (json.dumps(record, sort_keys=True, indent=2) + "\n").encode("utf-8")
    fd = os.open(ATTEMPT_MARKER, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    directory = os.open(ATTEMPT_MARKER.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


def create_selection_report():
    """Two fresh reconstruction passes, then the original create-only writer."""
    _require_isolated()
    before = require_approval()
    writer._require_output_absent()
    _mark_attempt(before)

    with _pass_scoped_verified_inputs():
        report = postrun.select_postrun_official()
    if (not isinstance(report, dict) or set(report) != set(writer.REPORT_FIELDS) or
            report.get("status") not in writer.CONTRACT["statuses"]):
        raise ConfigurationError("Official selector returned an invalid report")

    with _pass_scoped_verified_inputs():
        summary = postrun.audit_postrun_official(report)
    if (summary.get("verdict"), summary.get("planned"),
            summary.get("configurations"), summary.get("status")) != (
            "PASS", 2700, 25, report["status"]):
        raise ConfigurationError("Independent selection audit did not pass")

    if require_approval() != before:
        raise ConfigurationError("Optimized selection authorization changed during calculation")
    writer._require_output_absent()
    writer._publish_once(report)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description="Approval-gated optimized Stage 5 selection report")
    parser.add_argument("action", choices=["show-authorization", "create-selection-report"])
    args = parser.parse_args(argv)
    if args.action == "show-authorization":
        bindings = current_bindings()
        print(json.dumps({"statement": approval_statement(bindings),
                          "bindings": bindings, "approval_path": str(APPROVAL),
                          "attempt_marker": str(ATTEMPT_MARKER),
                          "contract": writer.CONTRACT}, sort_keys=True, indent=2))
    else:
        report = create_selection_report()
        print(json.dumps({"report": str(writer.REPORT), "sha256": digest(writer.REPORT),
                          "status": report["status"],
                          "selected_candidate": report["selected_candidate"]}, sort_keys=True))


if __name__ == "__main__":
    main()

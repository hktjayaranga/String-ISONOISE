"""Create-only report writer for the approved revised Stage 5 selection.

The selector, scientific reconstruction, and independent selection auditor are
imported unchanged. This module cannot authorize itself or run an experiment.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import threading

from string_isonoise.exceptions import ConfigurationError
from string_isonoise.stage4.common import digest
from tools.stage5 import postrun_analysis as postrun


ROOT = postrun.ROOT
REPORT = postrun.BASE / "selection-report.json"
APPROVAL = ROOT / "docs/protocol-records/stage5-postrun-selection-report-approval.json"
REPORT_FIELDS = (
    "policy_version", "policy_sha256", "provenance", "status", "reasons",
    "selected_candidate", "near_ties", "planned_per_configuration", "planned_units",
    "expected_configurations", "required_groups", "minimum_completed",
    "minimum_common_cases", "eligible_configurations", "common_case_count",
    "common_cases", "common_case_sha256", "common_missing_groups",
    "common_missing_cases", "configurations", "matched_ranking",
    "exploratory_partial_coverage_common_scores", "sensitivity",
)
CONTRACT = {
    "schema_version": 1,
    "output": "results/stage5/g2f600/revised-benchmark-timeout-pilot/selection-report.json",
    "report": "exact select_postrun_official() result; unchanged audit_selection() schema",
    "report_fields": list(REPORT_FIELDS),
    "provenance": "unchanged selector provenance including complete postrun selection binding",
    "verification": "audit_postrun_official(report) must return PASS before publication",
    "encoding": "UTF-8 JSON, sorted keys, two-space indentation, final newline",
    "publication": "same-directory staging, fsync, atomic create-only hard link; retain staging on failure",
    "statuses": ["CANDIDATE_FOR_RESEARCHER_REVIEW", "INCONCLUSIVE"],
}
EXPECTED = {
    "postrun_code_sha256": "a688181c122e102eb2b503fc454aa507e32c08d173719a65dc1db2874d4b7563",
    "scientific_audit_sha256": "94235cd21edf5aa2fe07aff347336b565172c31e1460e9cdb6aafbb71fa829f8",
    "selection_binding_approval_sha256": "595ba35f72e3e15f6470bede715912c7e79996c453aac211ce56e36656f65910",
    "selection_evidence_freeze_sha256": "086bd114737181465fc424d7cbb8969b4cab958d131332c9737589d1c73685f6",
    "analysis_approval_sha256": "e8545eb0cb3b97933ed38f0ba981545b3f2a48d749e6d3c20cb4e75d92b4770f",
}


def _require_unoptimized_single_thread():
    if sys.flags.optimize:
        raise ConfigurationError("Selection report requires Python assertions (no -O/-OO/PYTHONOPTIMIZE)")
    if threading.active_count() != 1:
        raise ConfigurationError("Selection report requires an isolated single-threaded process")


def contract_sha256():
    encoded = json.dumps(CONTRACT, sort_keys=True, separators=(",", ":"),
                         ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _require_output_identity():
    if REPORT != ROOT / CONTRACT["output"] or REPORT.parent.is_symlink() or not REPORT.parent.is_dir():
        raise ConfigurationError("Selection-report output differs from approved contract")


def current_bindings():
    """Run the original production gates and bind this writer's exact bytes."""
    _require_unoptimized_single_thread()
    _require_output_identity()
    selection = postrun.require_selection_binding()
    if postrun.REVISED_PROTOCOL != "uncapped-query-matched-benchmark-timeout-v2":
        raise ConfigurationError("Wrong revised selection protocol")
    found = {
        "postrun_code_sha256": digest(Path(postrun.__file__)),
        "scientific_audit_sha256": digest(postrun.AUDIT),
        "selection_binding_approval_sha256": digest(postrun.SELECTION_APPROVAL),
        "selection_evidence_freeze_sha256": digest(postrun.SELECTION_FREEZE),
        "analysis_approval_sha256": digest(postrun.ANALYSIS_APPROVAL),
    }
    if found != EXPECTED or any(selection[key] != found[key] for key in (
            "scientific_audit_sha256", "analysis_approval_sha256")) or \
            selection["postrun_code_sha256"] != found["postrun_code_sha256"] or \
            selection["selection_approval_sha256"] != found["selection_binding_approval_sha256"]:
        raise ConfigurationError("Protected selection evidence identity changed")
    return {
        "scope": "completed_revised_stage5_development_selection_report_only",
        "protocol_version": postrun.REVISED_PROTOCOL,
        "scientific_source_identity": postrun.SOURCE_SHA256,
        "writer_code_sha256": digest(Path(__file__)),
        "report_contract_sha256": contract_sha256(),
        "report_output": CONTRACT["output"],
        **found,
        "preparation_freeze_sha256": selection["preparation_freeze_sha256"],
        "receipt_index_sha256": selection["receipt_index_sha256"],
        "plan_sha256": selection["plan_sha256"],
        "p1_approval_sha256": postrun.ORIGINAL_SHA256["p1_approval"],
        "p2_approval_sha256": postrun.ORIGINAL_SHA256["p2_approval"],
        "p3_approval_sha256": postrun.ORIGINAL_SHA256["p3_approval"],
        "combined_approval_sha256": postrun.ORIGINAL_SHA256["combined_approval"],
        "selection_policy_sha256": postrun.ORIGINAL_SHA256["selection_policy"],
        "original_selector_sha256": postrun.ORIGINAL_SHA256["original_selector"],
        "independent_selection_auditor_sha256": postrun.ORIGINAL_SHA256["selection_auditor"],
    }


def approval_statement(bindings):
    return ("I approve one create-only official N/D selection report for the completed "
            "revised Stage 5 development campaign using writer SHA-256 "
            f"{bindings['writer_code_sha256']}, report-contract SHA-256 "
            f"{bindings['report_contract_sha256']}, selection-evidence-freeze SHA-256 "
            f"{bindings['selection_evidence_freeze_sha256']}, and scientific-audit "
            f"SHA-256 {bindings['scientific_audit_sha256']}. The report may be "
            "published only after the approved postrun selector and unchanged "
            "independent selection auditor pass. I do not authorize experiment "
            "execution, evidence replacement, historical or reserved-final tuning, "
            "or a final parameter freeze.")


def validate_approval(record, bindings):
    expected = {
        "schema_version": 1,
        "status": "APPROVED_STAGE5_POSTRUN_SELECTION_REPORT_ONLY",
        "approved_by": "researcher",
        "source": "direct user message in this chat",
        "statement": approval_statement(bindings),
        "scopes": ["create_one_verified_revised_development_selection_report"],
        "bindings": bindings,
    }
    if record != expected:
        raise ConfigurationError("Missing or mismatched postrun selection-report approval")


def require_approval():
    bindings = current_bindings()
    if not APPROVAL.is_file() or APPROVAL.is_symlink():
        raise ConfigurationError("PENDING_POSTRUN_SELECTION_REPORT_RESEARCHER_APPROVAL")
    validate_approval(json.loads(APPROVAL.read_text()), bindings)
    return bindings


def _require_output_absent():
    _require_output_identity()
    if os.path.lexists(REPORT):
        raise FileExistsError(REPORT)
    if list(REPORT.parent.glob(".selection-report-staging-*")):
        raise ConfigurationError("Previous selection-report staging evidence requires review")


def _publish_once(report):
    """Never replace a report; keep staging bytes if publication fails."""
    _require_output_absent()
    encoded = (json.dumps(report, sort_keys=True, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    fd, staging = tempfile.mkstemp(prefix=".selection-report-staging-", dir=REPORT.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(encoded)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(staging, REPORT)
    except BaseException:
        # A failed or interrupted publication retains staging for diagnosis.
        raise
    else:
        os.unlink(staging)


def create_selection_report():
    """One authorized selection, then an independent audit, then publication."""
    _require_unoptimized_single_thread()
    before = require_approval()
    _require_output_absent()
    report = postrun.select_postrun_official()
    if (not isinstance(report, dict) or set(report) != set(REPORT_FIELDS) or
            report.get("status") not in CONTRACT["statuses"]):
        raise ConfigurationError("Official selector returned an invalid report")
    summary = postrun.audit_postrun_official(report)
    if (summary.get("verdict"), summary.get("planned"),
            summary.get("configurations"), summary.get("status")) != (
            "PASS", 2700, 25, report["status"]):
        raise ConfigurationError("Independent selection audit did not pass")
    if require_approval() != before:
        raise ConfigurationError("Selection-report authorization changed during calculation")
    _publish_once(report)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description="Authorized create-only Stage 5 selection report")
    parser.add_argument("action", choices=["show-authorization", "create-selection-report"])
    args = parser.parse_args(argv)
    if args.action == "show-authorization":
        bindings = current_bindings()
        print(json.dumps({"statement": approval_statement(bindings), "bindings": bindings,
                          "approval_path": str(APPROVAL), "contract": CONTRACT},
                         sort_keys=True, indent=2))
    else:
        report = create_selection_report()
        print(json.dumps({"report": str(REPORT), "sha256": digest(REPORT),
                          "status": report["status"],
                          "selected_candidate": report["selected_candidate"]}, sort_keys=True))


if __name__ == "__main__":
    main()

"""Official read-only consumer for the separately recovered final pilot.

Future final-results aggregation of this pilot must enter through
load_verified_recovered_pilot(). A canonical directory, scientific audit PASS,
or FinalOutputStore.open_existing() descriptor alone does not establish
publication. The historical audit_production_unit() remains bound to the old
execution approval and is not the recovered-pilot consumer. Development
postrun_analysis targets another campaign.

This module has no C reference, scientific worker, publication, or approval
creation path. It consumes only a publisher-verified COMMITTED publication.
"""
from __future__ import annotations

from tools.stage5 import publish_recovered_final_pilot as publisher
from tools.stage5 import recover_revised_final_pilot_audit as recovery


UNIT_ID = publisher.UNIT_ID


def load_verified_recovered_pilot(unit_id: str) -> dict:
    """Return verified saved evidence, or fail before classifying a publication.

    The publisher first verifies the separate approval, original stage,
    recovery terminal PASS, complete publication ledger, and canonical hashes.
    Canonical bytes are then read via no-follow directory handles. A second
    publisher verification and identical read detect replacement across the
    verification-to-consumption boundary within the documented local threat
    model. Returned JSON values are independent in-memory copies, never a new
    scientific computation or an authorization for additional units.
    """
    publisher.require(type(unit_id) is str and unit_id == UNIT_ID,
                      "Recovered final consumer is confined to the pinned pilot")
    committed = publisher.verify_published_pilot(unit_id)
    publisher.require(committed.get("state") == "COMMITTED" and
                      committed.get("unit_id") == UNIT_ID,
                      "Recovered pilot has no committed publication")
    paths = publisher._production_inputs()
    expected = committed["canonical_files_sha256"]
    first, first_identity = recovery._read_exact_directory(paths["canonical"], expected)
    publisher.require(list(first_identity[:2]) ==
                      committed["canonical_directory_identity"],
                      "Canonical directory differs from publication commit")
    receipt = recovery.strict_json(first["receipt.json"])
    result = recovery.strict_json(first["result.json"])
    sidecar = recovery.strict_json(first[publisher.SIDECAR_NAME])
    publisher.require(receipt.get("unit_id") == result.get("unit_id") ==
                      sidecar.get("unit_id") == UNIT_ID and
                      receipt.get("terminal_status") == result.get("outcome") ==
                      "completed" and sidecar.get("verdict") == "PASS" and
                      receipt.get("artifacts") == {
                          name: expected[name] for name in recovery.SCIENTIFIC_FILES} and
                      sidecar.get("receipt_sha256") == expected["receipt.json"] and
                      sidecar.get("result_sha256") == expected["result.json"],
                      "Canonical scientific evidence differs from the commit")
    checked_again = publisher.verify_published_pilot(unit_id)
    second, second_identity = recovery._read_exact_directory(paths["canonical"], expected)
    publisher.require(checked_again == committed and second_identity == first_identity and
                      second == first,
                      "Published evidence changed during recovered-pilot consumption")
    return {
        "schema_version": 1,
        "classification": "VERIFIED_PUBLISHED_RECOVERED_PILOT",
        "unit_id": UNIT_ID,
        "publication_state": "COMMITTED",
        "original_scientific_execution": "COMPLETED",
        "original_prepublication_audit": "FAILED",
        "separately_authorized_recovery_audit": "PASS",
        "full_grid_primary_status": "INCONCLUSIVE",
        "scientific_result": result,
        "scientific_receipt": receipt,
        "independent_audit": sidecar,
        "publication_provenance": committed,
        "provenance_sha256": {
            "original_execution_approval": recovery.ORIGINAL_APPROVAL_SHA256,
            "original_scientific_receipt": publisher.ORIGINAL_RECEIPT_SHA256,
            "recovery_approval": publisher.RECOVERY_APPROVAL_SHA256,
            "recovery_start": publisher.START_SHA256,
            "recovery_terminal_pass": publisher.TERMINAL_SHA256,
            "independent_recovery_audit": publisher.RECOVERY_AUDIT_SHA256,
            "publication_approval": committed["publication_approval_sha256"],
        },
        "canonical_files_sha256": dict(expected),
        "canonical_directory_identity": list(first_identity[:2]),
    }

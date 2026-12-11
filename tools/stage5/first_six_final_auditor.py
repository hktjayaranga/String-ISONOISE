"""Independent reference resolution for the prospectively approved six units.

The corrected scientific auditor remains unchanged. This adapter supplies its
verified, per-subject C oracle and original C test-file candidate ordering.
"""
from __future__ import annotations

from pathlib import Path

from string_isonoise.grammar2fix.evidence_loader import load_evidence
from string_isonoise.io import evidence_digest
from string_isonoise.oracle.c_trusted_oracle import CProgramTrustedOracle, resolve_c_subject
from tools.stage5 import audit_revised_final_results as scientific
from tools.stage5 import first_six_final_authorization as approval
from tools.stage5 import revised_final_execution_foundation as foundation


def checked_reference(package: foundation.VerifiedPackage, unit_id: str):
    """Require the new approval *before* resolving or querying any C subject."""
    approval_sha, unit = approval.require_approved_unit(package, unit_id)
    binding = package.subject_bindings[unit["subject_key"]]
    authorized = approval.expected_bindings(package)["approved_c_subjects"][unit["subject_key"]]
    approval.require(binding == authorized["subject_binding"],
                     "Approved C subject binding differs")
    record = load_evidence(Path(binding["evidence"]))
    approval.require(record.metadata["run_id"] == unit["run_id"] and
                     evidence_digest(record.T) == unit["evidence_sha256"] and
                     record.metadata["benchmark_identity"] ==
                     authorized["historical_reference_identity"],
                     "Independent C baseline identity differs")
    spec = resolve_c_subject(binding["benchmark_type"], Path(binding["benchmark"]),
                             binding["subject"], build_root=binding["c_build_root"],
                             kill_grace_seconds=2)
    live = spec.identity()
    scientific._verify_live_c_independent(record.metadata["benchmark_identity"], live)
    oracle = CProgramTrustedOracle(spec, timeout_seconds=2)
    candidates = scientific._source_validation_candidates(oracle)
    return approval_sha, unit, record, oracle, live, candidates


def audit_stage(output: Path, package: foundation.VerifiedPackage, unit_id: str,
                manifest_raw: bytes, *, expected_environment: dict,
                require_sidecar: bool = False) -> dict:
    """Replay saved science or classify an unsuccessful terminal outcome."""
    approval_sha, unit, record, truth, live, candidates = checked_reference(package, unit_id)
    approval.require(live == expected_environment and
                     foundation.unit_contract(package, unit_id)["provenance"] == unit,
                     "Scientific and independent C reference identities differ")
    contract = foundation.unit_contract(package, unit_id)
    result = scientific._json(scientific._raw(Path(output) / "result.json"))
    receipt = scientific._json(scientific._raw(Path(output) / "receipt.json"))
    approval.require(result.get("execution_environment") == live and
                     receipt.get("environment") == live and
                     receipt.get("noise_manifest") == contract["manifest_path"],
                     "Saved scientific C identity or manifest path differs")
    if result.get("outcome") == "completed":
        return scientific.audit_unit(
            output, unit, record.T, record.context, manifest_raw,
            expected_provenance_sha256=contract["unit_provenance_sha256"],
            expected_approval_sha256=approval_sha,
            expected_environment=live, reference_oracle=truth,
            reference_identity=live, validation_candidates=candidates,
            require_audit_evidence=require_sidecar, anchored_output=True)
    approval.require(not require_sidecar, "Unsuccessful unit has no PASS sidecar")
    return scientific.audit_unsuccessful(
        output, unit, expected_provenance_sha256=contract["unit_provenance_sha256"],
        expected_approval_sha256=approval_sha, Tclean=record.T,
        context=record.context, reference_oracle=truth,
        validation_candidates=candidates, anchored_output=True)

"""One authorized V4 collection with a prospective, class-blind exclusion envelope."""

from __future__ import annotations

from pathlib import Path

from tools.full_rq1_validation_v4 import collector as v4
from .contract import ATTEMPT_ID, SUBJECT, authorize_context, envelope_binding, sha256


def collect(manifest_path: Path | str, authorization_path: Path | str,
            identity: str = SUBJECT, attempt_id: str = ATTEMPT_ID) -> Path:
    if identity != SUBJECT or attempt_id != ATTEMPT_ID:
        raise ValueError("Only the bound envelope subject and attempt are permitted")
    context = authorize_context(Path(manifest_path), Path(authorization_path))
    attempt = v4._create_namespace(context)
    try:
        envelope_binding(context.manifest)
        bindings = attempt / "envelope_bindings"
        bindings.mkdir(exist_ok=False)
        for name, source in (("subject_config.json", context.manifest["envelope_config_path"]),
                             ("class_blind_preview.json", context.manifest["envelope_preview_path"])):
            v4._copy_bound_source(source, bindings / name, sha256(source))
        return v4._collect_created(context, attempt)
    except BaseException as exc:
        try:
            if not (attempt / "summary.json").exists():
                v4.create_json(attempt / "terminal_setup_failure.json", {
                    "status": "INCOMPLETE", "stage": "ENVELOPE_SETUP_OR_COLLECTION",
                    "error_type": type(exc).__name__, "reason": str(exc),
                    "canonical_identity": identity, "attempt_id": attempt_id,
                    "rq1_subject_eligibility": "NOT_DETERMINED"})
            elif not (attempt / "file_inventory.json").exists():
                v4.create_json(attempt / "terminal_finalize_failure.json", {
                    "status": "INCOMPLETE", "stage": "FINALIZE",
                    "error_type": type(exc).__name__, "reason": str(exc)})
            if not (attempt / "file_inventory.json").exists():
                v4.create_json(attempt / "file_inventory.json", v4._file_inventory(attempt))
        except OSError:
            pass
        raise

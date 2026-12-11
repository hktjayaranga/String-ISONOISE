"""Create-only prospective validation collector for a future approved campaign.

Importing this module has no effect. The CLI always calls authorize() first.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import time
from collections import Counter
from pathlib import Path

from .contract import (
    AuthorizedContext, ContractError, SEMANTIC, authorize, generate,
    input_sha256, require, sha256, validate_input,
)
from .execution import build_c, evaluate_c, evaluate_python


def create_json(path: Path, value: dict) -> None:
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, ensure_ascii=True)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def _create_namespace(context: AuthorizedContext) -> Path:
    root = context.attempt_path.parent
    marker = root / "campaign.json"
    if not root.exists():
        root.mkdir(parents=False, exist_ok=False)
        create_json(marker, {"campaign": context.manifest["campaign"],
                             "manifest_sha256": sha256(context.manifest_path),
                             "authorization_sha256": sha256(context.authorization_path)})
    else:
        require(root.is_dir() and marker.is_file() and not root.is_symlink(), "Existing output namespace is unbound")
        saved = json.loads(marker.read_text(encoding="utf-8"))
        require(saved == {"campaign": context.manifest["campaign"],
                          "manifest_sha256": sha256(context.manifest_path),
                          "authorization_sha256": sha256(context.authorization_path)},
                "Existing output namespace belongs to another authorization")
    context.attempt_path.mkdir(exist_ok=False)
    return context.attempt_path


def _copy_bound_source(source: str, destination: Path, expected: str) -> None:
    with Path(source).open("rb") as inp, destination.open("xb") as out:
        shutil.copyfileobj(inp, out)
    require(sha256(destination) == expected, "Copied source mismatch")


def _file_inventory(attempt: Path) -> dict[str, str]:
    return {str(path.relative_to(attempt)): sha256(path)
            for path in sorted(attempt.rglob("*")) if path.is_file() and path.name != "file_inventory.json"}


def proposal_disposition(digest: str, seen: set[str], excluded: frozenset[str], retained_count: int) -> str:
    if digest in seen:
        return "DUPLICATE_PROPOSAL"
    if digest in excluded:
        return "EXCLUDED_ORIGINAL_TRAINING_PRESCAN_OR_PROTECTED"
    if retained_count >= 64:
        return "NOT_EXECUTED_RETENTION_FULL"
    return "EXECUTED"


def validation_status(retained_count: int, pass_count: int, fail_count: int) -> str:
    return ("VALIDATION_SET_CANDIDATE_READY_FOR_VERIFICATION"
            if retained_count >= 20 and pass_count >= 5 and fail_count >= 5
            else "INSUFFICIENT_VALIDATION_EVIDENCE")


def collect(manifest_path: Path | str, authorization_path: Path | str,
            identity: str, attempt_id: str) -> Path:
    """Attempt one subject once; preserve a terminal receipt for every failure."""
    context = authorize(manifest_path, authorization_path, identity, attempt_id)
    attempt = _create_namespace(context)
    try:
        return _collect_created(context, attempt)
    except BaseException as exc:
        # A setup failure may occur before events.jsonl or summary.json exists.
        # Preserve the create-only attempt as terminal evidence, even then.
        try:
            if not (attempt / "summary.json").exists():
                create_json(attempt / "terminal_setup_failure.json", {
                    "status": "INCOMPLETE", "stage": "SETUP_OR_UNRECORDED_FAILURE",
                    "error_type": type(exc).__name__, "reason": str(exc),
                    "canonical_identity": identity, "attempt_id": attempt_id,
                    "rq1_subject_eligibility": "NOT_DETERMINED",
                })
            elif not (attempt / "file_inventory.json").exists():
                create_json(attempt / "terminal_finalize_failure.json", {
                    "status": "INCOMPLETE", "stage": "FINALIZE",
                    "error_type": type(exc).__name__, "reason": str(exc),
                    "canonical_identity": identity, "attempt_id": attempt_id,
                    "rq1_subject_eligibility": "NOT_DETERMINED",
                })
            if not (attempt / "file_inventory.json").exists():
                create_json(attempt / "file_inventory.json", _file_inventory(attempt))
        except OSError:
            # A disk/resource failure cannot always be recorded; never retry
            # the existing attempt or turn the failure into a semantic label.
            pass
        raise


def _collect_created(context: AuthorizedContext, attempt: Path) -> Path:
    started = time.monotonic()
    deadline = started + float(context.manifest["resources"]["whole_attempt_seconds"])
    subject = context.subject
    resources = context.manifest["resources"]
    identity = subject["canonical_identity"]
    attempt_id = subject["attempt_id"]
    require(attempt == context.attempt_path and attempt.name == attempt_id,
            "Created attempt differs from authorized subject attempt")
    create_json(attempt / "request.json", {
        "canonical_identity": identity, "attempt_id": attempt_id,
        "manifest_sha256": sha256(context.manifest_path),
        "authorization_sha256": sha256(context.authorization_path),
        "subject": subject, "resources": resources,
    })
    binding_dir = attempt / "bindings"
    binding_dir.mkdir(exist_ok=False)
    for name, source, digest in (
        ("manifest.json", context.manifest_path, sha256(context.manifest_path)),
        ("authorization.json", context.authorization_path, sha256(context.authorization_path)),
        ("exclusions.json", subject["exclusions_path"], subject["exclusions_sha256"]),
        ("source_decision.json", subject["source_decision_path"], subject["source_decision_sha256"]),
        ("frontier.json", subject["frontier_path"], subject["frontier_sha256"]),
        ("prescan_receipt.json", subject["prescan_isolation_receipt_path"], subject["prescan_isolation_receipt_sha256"]),
    ):
        _copy_bound_source(str(source), binding_dir / name, digest)
    suffix = ".py" if subject["benchmark_family"] == "QuixBugs" else ".c"
    _copy_bound_source(subject["buggy_program_path"], attempt / f"buggy{suffix}", subject["buggy_sha256"])
    _copy_bound_source(subject["golden_program_path"], attempt / f"golden{suffix}", subject["golden_sha256"])
    (attempt / "calls").mkdir(exist_ok=False)
    status = "INCOMPLETE"
    failure = None
    stage = "BUILD"
    retained = []
    counts = Counter()
    seen = set()
    proposals_recorded = 0
    with (attempt / "events.jsonl").open("x", encoding="utf-8") as ledger:
        def append(event: dict) -> None:
            nonlocal proposals_recorded
            ledger.write(json.dumps(event, sort_keys=True, ensure_ascii=True) + "\n")
            ledger.flush()
            os.fsync(ledger.fileno())
            proposals_recorded += 1

        try:
            build = None
            if subject["benchmark_family"] != "QuixBugs":
                build = build_c(subject, attempt, resources, deadline)
                create_json(attempt / "build_receipt.json", build)
            stage = "PROPOSALS"
            for index in range(500):
                if time.monotonic() >= deadline:
                    raise TimeoutError("Whole-attempt deadline exhausted")
                value = generate(identity, index, subject["domain"])
                require(validate_input(value, subject["domain"]), "Generator returned outside-domain value")
                digest = input_sha256(value)
                event = {"canonical_identity": identity, "attempt_id": attempt_id,
                         "proposal_index": index, "input": list(value), "input_sha256": digest}
                event["disposition"] = proposal_disposition(digest, seen, context.exclusion_hashes, len(retained))
                if event["disposition"] != "DUPLICATE_PROPOSAL":
                    seen.add(digest)
                if event["disposition"] == "EXECUTED":
                    stage = f"EXECUTE_PROPOSAL_{index}"
                    result = (evaluate_python(subject, value, attempt, index, resources, deadline)
                              if subject["benchmark_family"] == "QuixBugs"
                              else evaluate_c(subject, value, attempt, index, build, resources, deadline))
                    event["execution"] = result
                    event["outcome"] = result["outcome"]
                    if result["outcome"] in SEMANTIC:
                        event["retained_index"] = len(retained)
                        retained.append({"input": list(value), "input_sha256": digest,
                                         "outcome": result["outcome"], "proposal_index": index})
                        counts[result["outcome"]] += 1
                    else:
                        event["terminal"] = True
                        append(event)
                        raise ContractError(f"Required execution not semantically labelable: {result['outcome']}")
                append(event)
                stage = "PROPOSALS"
            status = validation_status(len(retained), counts["DEFINED_PASS"], counts["DEFINED_FAIL"])
        except (ContractError, TimeoutError, OSError, ValueError, KeyError, json.JSONDecodeError, KeyboardInterrupt) as exc:
            failure = {"type": type(exc).__name__, "reason": str(exc), "stage": stage}
            status = "INCOMPLETE"
    summary = {
        "status": status, "canonical_identity": identity, "attempt_id": attempt_id,
        "proposals_recorded": proposals_recorded, "proposal_bound": 500,
        "retention_bound": 64, "retained": retained,
        "retained_count": len(retained), "label_counts": dict(counts),
        "failure": failure, "elapsed_seconds": time.monotonic() - started,
        "whole_attempt_limit_seconds": resources["whole_attempt_seconds"],
        "rq1_subject_eligibility": "NOT_DETERMINED",
    }
    create_json(attempt / "summary.json", summary)
    create_json(attempt / "file_inventory.json", _file_inventory(attempt))
    return attempt

"""Independent, non-executing reconstruction of one validation attempt.

This verifier never runs buggy, golden, compiler, or Grammar2Fix code. Its
generator replay and semantic comparison are separate from the collector.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

from .contract import (
    BOUND_SHA256, IMPLEMENTATION_FILES, PACKAGE, STATIC_REVIEW, STRICT_BOOLEAN_SUBJECT, TRANCHE,
    domain_for, input_sha256, json_bytes, original_inputs, require, sha256,
    suite_sha256, CONFIG_SHA, PREVIEW_SHA, envelope_binding,
    implementation_list_sha, OWN_PACKAGE, implementation_hashes, v4,
    COLLISION_SHA,
)


def _replay(identity: str, index: int, domain: dict) -> list[str]:
    words = []
    counter = 0
    stream = b""

    def next_byte() -> int:
        nonlocal counter, stream
        if not stream:
            phrase = "full-rq1-validation-v1\n" + identity + "\n" + str(index) + "\n" + str(counter)
            stream = hashlib.sha256(phrase.encode("utf-8")).digest()
            counter += 1
        head, stream = stream[0], stream[1:]
        return head

    for spec in domain["components"]:
        count = spec["min_length"] + next_byte() % (spec["max_length"] - spec["min_length"] + 1)
        word = ""
        for position in range(count):
            alphabet = spec["first_alphabet"] if position == 0 else spec["alphabet"]
            word += alphabet[next_byte() % len(alphabet)]
        words.append(word)
    return words


def _safe_file(attempt: Path, filename: str, digest: str) -> Path:
    target = Path(filename)
    require(target.is_absolute() and target.is_file() and not target.is_symlink(),
            "Raw evidence path/hash mismatch")
    canonical = target.resolve(strict=True)
    require(target == canonical and canonical.is_relative_to(attempt.resolve(strict=True)) and
            sha256(canonical) == digest, "Raw evidence path/hash mismatch")
    return target


def _normalized(record: dict, attempt: Path) -> str:
    path = _safe_file(attempt, record["stdout_path"], record["stdout_sha256"])
    return path.read_bytes().decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")


def _role_record(record: dict, attempt: Path) -> None:
    for stream in ("stdout", "stderr"):
        file = _safe_file(attempt, record[f"{stream}_path"], record[f"{stream}_sha256"])
        require(file.stat().st_size == record[f"{stream}_bytes"], "Raw stream size mismatch")
    if "result_path" in record:
        _safe_file(attempt, record["result_path"], record["result_sha256"])


def _semantic_from_raw(event: dict, subject: dict, attempt: Path) -> str:
    execution = event["execution"]
    records = execution["records"]
    if subject["benchmark_family"] == "QuixBugs":
        args = _safe_file(attempt, execution["args_path"], execution["args_sha256"])
        require(json.loads(args.read_text(encoding="utf-8")) == event["input"], "Python argument mismatch")
        typed = []
        for role in ("buggy", "golden"):
            rec = records[role]
            require(rec["argv"][3] == str(attempt / f"{role}.py") and
                    rec["argv"][5] == str(args), "Python source/arguments not bound to raw call")
            require(rec["returncode"] == 0 and not rec["timed_out"] and not rec["output_cap_hit"], "Python role did not return normally")
            data = json.loads(_safe_file(attempt, rec["result_path"], rec["result_sha256"]).read_text(encoding="utf-8"))
            require(data.get("status") == "RETURNED" and data.get("type") in ("bool", "int", "str"), "Invalid typed Python result")
            require(type(data["value"]).__name__ == data["type"], "Python type/value mismatch")
            if subject["canonical_identity"] == STRICT_BOOLEAN_SUBJECT:
                require(subject.get("python_return_type") == "bool" and data["type"] == "bool",
                        "Non-Boolean result cannot support a semantic label")
            typed.append((data["type"], data["value"]))
        return "DEFINED_PASS" if typed[0] == typed[1] else "DEFINED_FAIL"
    payload = _safe_file(attempt, execution["stdin_path"], execution["stdin_sha256"])
    require(payload.read_bytes() == (event["input"][0] + "\n").encode("utf-8"), "C stdin mismatch")
    for role in ("buggy", "golden"):
        normal, diagnostic = records[f"{role}_normal"], records[f"{role}_diagnostic"]
        for mode, record in (("normal", normal), ("diagnostic", diagnostic)):
            require(record["argv"] == [str(attempt / "build" / f"{role}-{mode}")] and
                    record.get("stdin_path") == str(payload) and
                    record.get("stdin_sha256") == execution["stdin_sha256"],
                    "C source binary or stdin not bound to raw call")
        require(all(r["returncode"] == 0 and not r["timed_out"] and not r["output_cap_hit"]
                    for r in (normal, diagnostic)), "C role did not return normally")
        require(_safe_file(attempt, diagnostic["stderr_path"], diagnostic["stderr_sha256"]).stat().st_size == 0,
                "Diagnostic stderr present")
        require(_normalized(normal, attempt) == _normalized(diagnostic, attempt), "Normal/diagnostic output differs")
    return ("DEFINED_PASS" if _normalized(records["buggy_normal"], attempt) ==
            _normalized(records["golden_normal"], attempt) else "DEFINED_FAIL")


def verify_attempt(attempt: Path | str) -> dict:
    supplied = Path(attempt)
    require(supplied.is_dir() and not supplied.is_symlink(), "Missing attempt")
    attempt = supplied.resolve(strict=True)
    require(not (attempt / "terminal_setup_failure.json").exists() and
            not (attempt / "terminal_finalize_failure.json").exists(),
            "Terminal setup/finalization failure cannot be an accepted package")
    request = json.loads((attempt / "request.json").read_text(encoding="utf-8"))
    manifest = json.loads((attempt / "bindings/manifest.json").read_text(encoding="utf-8"))
    auth = json.loads((attempt / "bindings/authorization.json").read_text(encoding="utf-8"))
    exclusions = json.loads((attempt / "bindings/exclusions.json").read_text(encoding="utf-8"))
    subject = request["subject"]
    identity = request["canonical_identity"]
    require(request["attempt_id"] == subject["attempt_id"] and
            request["resources"] == manifest["resources"],
            "Attempt identity or resource policy differs from approved manifest")
    require(attempt == Path(manifest["output_root"]) / request["attempt_id"],
            "Attempt path differs from approved output namespace")
    require(manifest.get("campaign") == "FULL_RQ1_VALIDATION_COLLECTION_V1" and
            manifest.get("status") == "APPROVED_FOR_EXECUTABLE_COLLECTION" and
            auth.get("campaign") == manifest["campaign"], "Campaign snapshot mismatch")
    require(sha256(attempt / "bindings/manifest.json") == request["manifest_sha256"], "Manifest snapshot mismatch")
    require(sha256(attempt / "bindings/authorization.json") == request["authorization_sha256"], "Authorization snapshot mismatch")
    require(auth.get("status") == "APPROVED_EXECUTABLE_COLLECTION" and auth.get("manifest_sha256") == request["manifest_sha256"], "Invalid authorization snapshot")
    config, preview, envelope_excluded = envelope_binding(manifest)
    require(auth.get("envelope_config_sha256") == CONFIG_SHA and
            auth.get("envelope_preview_sha256") == PREVIEW_SHA and
            auth.get("collision_policy_implementation_list_sha256") == COLLISION_SHA and
            auth.get("envelope_adapter_implementation_list_sha256") == implementation_list_sha() and
            auth.get("envelope_methodology_acknowledgement") ==
            "Prospective envelope amendment adopted after disposable attempt 002 collision" and
            auth.get("no_automatic_retry") is True,
            "Envelope authorization snapshot mismatch")
    require(sha256(attempt / "envelope_bindings/subject_config.json") == CONFIG_SHA and
            sha256(attempt / "envelope_bindings/class_blind_preview.json") == PREVIEW_SHA,
            "Envelope config/preview snapshots mismatch")
    require(subject["canonical_identity"] == identity and auth["permitted_subjects"].count(identity) == 1, "Wrong subject identity")
    require(auth.get("confirmation") == manifest.get("required_researcher_confirmation") and
            auth.get("output_root") == manifest.get("output_root"), "Researcher scope mismatch")
    require(subject in manifest.get("subjects", []), "Subject omitted from approved manifest")
    if identity == STRICT_BOOLEAN_SUBJECT:
        require(subject.get("python_return_type") == "bool", "Strict Boolean return contract missing")
    for path, digest in BOUND_SHA256.items():
        require(sha256(path) == digest, "Historical scientific binding changed")
    tranche = json.loads(TRANCHE.read_text(encoding="utf-8"))
    static = json.loads(STATIC_REVIEW.read_text(encoding="utf-8"))
    original_row = next((x for x in tranche["initial_tranche_candidates"] if x["canonical_identity"] == identity), None)
    review_row = next((x for x in static["candidate_reviews"] if x["canonical_identity"] == identity), None)
    require(original_row is not None and review_row is not None and
            review_row["static_review_category"] == "DOMAIN_PLAUSIBLE_UNVERIFIED", "Subject is outside cleared static scope")
    require(subject["domain"] == domain_for(subject["benchmark_family"], subject["rank_in_family"]), "Domain changed")
    require(all(subject.get(key) == original_row[key] for key in
                ("benchmark_family", "rank_in_family", "ranking_sha256", "buggy_sha256", "golden_sha256",
                 "original_test_suite_sha256")), "Canonical source/rank binding changed")
    require(suite_sha256(subject) == subject["original_test_suite_sha256"], "Original suite changed")
    if identity == STRICT_BOOLEAN_SUBJECT:
        training_path = Path(manifest.get("training_only_suite_snapshot_path", ""))
        training_sha = manifest.get("training_only_suite_snapshot_sha256")
        require(training_path.is_absolute() and training_path.is_file() and
                training_sha == subject["original_test_suite_sha256"] and
                sha256(training_path) == training_sha,
                "Training-only suite snapshot binding changed")
    require(sha256(attempt / "bindings/exclusions.json") == subject["exclusions_sha256"], "Exclusion snapshot mismatch")
    for name, field in (("source_decision.json", "source_decision_sha256"),
                        ("frontier.json", "frontier_sha256"),
                        ("prescan_receipt.json", "prescan_isolation_receipt_sha256")):
        require(sha256(attempt / "bindings" / name) == subject[field], f"{name} snapshot mismatch")
    decision = json.loads((attempt / "bindings/source_decision.json").read_text(encoding="utf-8"))
    require(decision.get("status") == "CLEARED_FOR_COLLECTION" and decision.get("canonical_identity") == identity and
            decision.get("domain_sha256") == hashlib.sha256(json_bytes(subject["domain"])).hexdigest(), "Source decision mismatch")
    if identity == STRICT_BOOLEAN_SUBJECT:
        require(decision.get("python_return_type") == "bool", "Source decision lacks strict Boolean contract")
    prescan = json.loads((attempt / "bindings/prescan_receipt.json").read_text(encoding="utf-8"))
    require(prescan.get("status") == "VERIFIED" and prescan.get("canonical_identity") == identity and
            prescan.get("exclusions_sha256") == subject["exclusions_sha256"] and
            prescan.get("training_only_prescan") is True, "Pre-scan isolation receipt mismatch")
    if identity == STRICT_BOOLEAN_SUBJECT:
        require(prescan.get("receipt_type") == "PRE_COLLECTION_TRAINING_ONLY_CONFIGURATION_VERIFICATION" and
                prescan.get("actual_prescan_executed") is False and
                prescan.get("live_c3_worker_route_verified") is False and
                prescan.get("training_only_suite_snapshot_path") == str(training_path) and
                prescan.get("training_only_suite_snapshot_sha256") == training_sha,
                "Configuration-only pre-scan receipt scope changed")
    suffix = ".py" if subject["benchmark_family"] == "QuixBugs" else ".c"
    for role in ("buggy", "golden"):
        require(sha256(attempt / f"{role}{suffix}") == subject[f"{role}_sha256"], "Source snapshot mismatch")
    summary = json.loads((attempt / "summary.json").read_text(encoding="utf-8"))
    if subject["benchmark_family"] != "QuixBugs":
        if (attempt / "build_receipt.json").is_file():
            build = json.loads((attempt / "build_receipt.json").read_text(encoding="utf-8"))
            require(len(build.get("compilations", [])) == 4 and
                    len(build.get("binaries", {})) == 4, "Incomplete C build provenance")
            compiler = subject["c_execution"]
            for role in ("buggy", "golden"):
                for mode in ("normal", "diagnostic"):
                    key = f"{role}_{mode}"
                    binary = build["binaries"][key]
                    expected_path = attempt / "build" / f"{role}-{mode}"
                    require(binary["path"] == str(expected_path) and
                            sha256(expected_path) == binary["sha256"],
                            "C binary hash/path differs from build receipt")
                    record = build["compilations"][(0 if role == "buggy" else 2) +
                                                   (0 if mode == "normal" else 1)]
                    flags = compiler[f"{mode}_flags"]
                    require(record["argv"] == [compiler["compiler_path"], *flags,
                                                str(attempt / f"{role}.c"), "-o", str(expected_path)] and
                            record["returncode"] == 0 and not record["timed_out"] and
                            not record["output_cap_hit"],
                            "C compiler invocation not reproducibly bound")
        else:
            require(summary["status"] == "INCOMPLETE", "Complete C attempt lacks build receipt")
    require(set(manifest["implementation_sha256"]) == set(IMPLEMENTATION_FILES), "Implementation list changed")
    for name, digest in manifest["implementation_sha256"].items():
        require(sha256(PACKAGE / name) == digest, f"Implementation changed: {name}")
    excluded = {input_sha256(v) for key in ("original_suite_inputs", "training_inputs", "prescan_inputs", "protected_inputs")
                for v in exclusions[key]}
    excluded.update(envelope_excluded)
    require({input_sha256(v) for v in exclusions["original_suite_inputs"]} ==
            {input_sha256(v) for v in original_inputs(subject)}, "Original suite overlap set incomplete")
    if identity == STRICT_BOOLEAN_SUBJECT:
        ordered = [list(value) for value in original_inputs(subject)]
        require(len(ordered) == 3 and exclusions["original_suite_inputs"] == ordered and
                exclusions["training_inputs"] == ordered and exclusions["prescan_inputs"] == ordered and
                exclusions["protected_inputs"] == [["(("]],
                "Frozen three-case exclusion identities changed")
    require(subject["protected_failing_input_sha256"] in
            {input_sha256(v) for v in exclusions["protected_inputs"]}, "Protected input missing")
    events = [json.loads(line) for line in (attempt / "events.jsonl").read_text(encoding="utf-8").splitlines()]
    require(summary["canonical_identity"] == identity and
            summary["attempt_id"] == request["attempt_id"] and
            summary["proposals_recorded"] == len(events), "Summary/attempt/event binding mismatch")
    retained = []
    seen = set()
    counts = Counter()
    for index, event in enumerate(events):
        require(event.get("canonical_identity") == identity and
                event.get("attempt_id") == request["attempt_id"], "Event subject/attempt binding mismatch")
        require(event["proposal_index"] == index and event["input"] == _replay(identity, index, subject["domain"]), "Generator replay mismatch")
        digest = input_sha256(event["input"])
        require(event["input_sha256"] == digest, "Input identity hash mismatch")
        require(preview["proposals"][index]["input_sha256"] == digest,
                "Class-blind preview differs from raw proposal")
        disposition = event["disposition"]
        if digest in seen:
            require(disposition == "DUPLICATE_PROPOSAL" and "outcome" not in event, "Duplicate was executed")
        elif digest in excluded:
            require(disposition == "EXCLUDED_ORIGINAL_TRAINING_PRESCAN_OR_PROTECTED" and "outcome" not in event, "Excluded input was executed")
            seen.add(digest)
        elif len(retained) == 64:
            require(disposition == "NOT_EXECUTED_RETENTION_FULL" and "outcome" not in event, "Retention cap bypassed")
            seen.add(digest)
        else:
            require(disposition == "EXECUTED" and "execution" in event, "Unaccounted unique proposal")
            seen.add(digest)
            for rec in event["execution"]["records"].values():
                _role_record(rec, attempt)
                require(rec["cgroup_path"] == manifest["resources"]["cgroup_path"] and
                        0 < rec["wall_limit_seconds"] <= manifest["resources"]["per_call_wall_seconds"] and
                        rec["stdout_bytes"] <= manifest["resources"]["output_cap_bytes"] and
                        rec["stderr_bytes"] <= manifest["resources"]["output_cap_bytes"],
                        "Raw call resource provenance differs from approved manifest")
            outcome = event["outcome"]
            if outcome in ("DEFINED_PASS", "DEFINED_FAIL"):
                require(_semantic_from_raw(event, subject, attempt) == outcome, "Semantic label disagrees with raw evidence")
                require(event["retained_index"] == len(retained), "Retention order changed")
                retained.append({"input": event["input"], "input_sha256": digest,
                                 "outcome": outcome, "proposal_index": index})
                counts[outcome] += 1
            else:
                require(outcome in ("INVALID_INPUT", "UNDEFINED_EXECUTION", "CRASH", "TIMEOUT", "INCONCLUSIVE") and
                        event.get("terminal") is True and index == len(events) - 1 and
                        "retained_index" not in event, "Unsupported execution labelled or hidden")
                if identity == STRICT_BOOLEAN_SUBJECT and event["execution"].get("reason", "").endswith("non-Boolean RETURNED"):
                    role = event["execution"]["reason"].split(" ", 1)[0]
                    require(role in ("buggy", "golden") and outcome == "INCONCLUSIVE", "Non-Boolean outcome mismatch")
                    rec = event["execution"]["records"][role]
                    raw = json.loads(_safe_file(attempt, rec["result_path"], rec["result_sha256"]).read_text(encoding="utf-8"))
                    require(raw.get("status") == "RETURNED" and
                            (raw.get("type") != "bool" or type(raw.get("value")) is not bool),
                            "Non-Boolean reason lacks raw support")
    require(summary["retained"] == retained and summary["retained_count"] == len(retained), "Retained set mismatch")
    require([row["input_sha256"] for row in retained] ==
            [row["input_sha256"] for row in preview["planned_eligible_executions"][:len(retained)]],
            "Outcome-based refill or prospective selection changed")
    require(summary["label_counts"] == dict(counts), "Class counts mismatch")
    require(summary["retention_bound"] == 64 and summary["proposal_bound"] == 500, "Frozen bounds changed")
    if summary["status"] != "INCOMPLETE":
        require(len(events) == 500 and summary["failure"] is None, "Incomplete stream marked complete")
        expected = ("VALIDATION_SET_CANDIDATE_READY_FOR_VERIFICATION" if len(retained) >= 20 and
                    counts["DEFINED_PASS"] >= 5 and counts["DEFINED_FAIL"] >= 5 else
                    "INSUFFICIENT_VALIDATION_EVIDENCE")
        require(summary["status"] == expected, "Validation floor/status mismatch")
    else:
        require(summary["failure"] is not None, "Incomplete attempt lacks failure")
    inventory = json.loads((attempt / "file_inventory.json").read_text(encoding="utf-8"))
    current = {str(p.relative_to(attempt)): sha256(p) for p in sorted(attempt.rglob("*"))
               if p.is_file() and p.name != "file_inventory.json"}
    require(inventory == current, "Package file inventory mismatch")
    return {"result": "INCOMPLETE_RECONCILED" if summary["status"] == "INCOMPLETE" else "PASS",
            "attempt": str(attempt), "status": summary["status"],
            "verified_proposals": len(events), "verified_retained_inputs": len(retained),
            "label_counts": dict(counts), "file_inventory_sha256": sha256(attempt / "file_inventory.json"),
            "rq1_subject_eligibility": "NOT_DETERMINED"}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--attempt", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        require(not args.receipt.exists() and
                not args.receipt.is_relative_to(args.attempt),
                "Independent receipt must be create-only outside attempt")
        result = verify_attempt(args.attempt)
        args.receipt.parent.mkdir(parents=True, exist_ok=True)
        with args.receipt.open("x", encoding="utf-8") as stream:
            json.dump(result, stream, sort_keys=True, indent=2)
            stream.write("\n")
        print(json.dumps(result, sort_keys=True))
        return 0 if result["result"] == "PASS" else 3
    except (v4.ContractError, OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        print(json.dumps({"result": "VERIFICATION_FAILED", "reason": str(exc)}, sort_keys=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

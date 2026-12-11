"""Read-only, stdlib-only audit of disposable QuixBugs-shaped Stage B fixtures.

This script does not import the collector, verifier, benchmark programs, or learner.
It only reads saved synthetic attempt files and never invokes a child process.
"""

from __future__ import annotations

import hashlib
import json
import sys
from collections import Counter
from pathlib import Path


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(ok: bool, message: str) -> None:
    if not ok:
        raise ValueError(message)


def input_hash(value: list[str]) -> str:
    return hashlib.sha256(json.dumps(value, ensure_ascii=True, separators=(",", ":")).encode()).hexdigest()


def proposal(identity: str, index: int, domain: dict) -> list[str]:
    counter = 0
    stream = b""

    def next_byte() -> int:
        nonlocal counter, stream
        if not stream:
            stream = hashlib.sha256(f"full-rq1-validation-v1\n{identity}\n{index}\n{counter}".encode()).digest()
            counter += 1
        byte, stream = stream[0], stream[1:]
        return byte

    words = []
    for rule in domain["components"]:
        length = rule["min_length"] + next_byte() % (rule["max_length"] - rule["min_length"] + 1)
        words.append("".join((rule["first_alphabet"] if i == 0 else rule["alphabet"])
                             [next_byte() % len(rule["first_alphabet"] if i == 0 else rule["alphabet"])]
                             for i in range(length)))
    return words


def audit(attempt: Path) -> dict:
    attempt = attempt.resolve(strict=True)
    request = json.loads((attempt / "request.json").read_text())
    summary = json.loads((attempt / "summary.json").read_text())
    manifest = json.loads((attempt / "bindings/manifest.json").read_text())
    authorization = json.loads((attempt / "bindings/authorization.json").read_text())
    exclusions = json.loads((attempt / "bindings/exclusions.json").read_text())
    identity = request["canonical_identity"]
    attempt_id = request["attempt_id"]
    subject = request["subject"]
    require(identity == subject["canonical_identity"] == summary["canonical_identity"], "subject identity")
    require(attempt_id == subject["attempt_id"] == summary["attempt_id"] == attempt.name, "attempt identity")
    require(attempt == Path(manifest["output_root"]) / attempt_id, "create-only output binding")
    require(digest(attempt / "bindings/manifest.json") == request["manifest_sha256"], "manifest hash")
    require(digest(attempt / "bindings/authorization.json") == request["authorization_sha256"], "authorization hash")
    require(authorization["manifest_sha256"] == request["manifest_sha256"] and
            authorization["permitted_subjects"] == [identity], "authorization scope")
    require(request["resources"] == manifest["resources"], "resource binding")
    for role in ("buggy", "golden"):
        require(digest(attempt / f"{role}.py") == subject[f"{role}_sha256"], "source copy")
    inventory = json.loads((attempt / "file_inventory.json").read_text())
    actual = {str(p.relative_to(attempt)): digest(p) for p in sorted(attempt.rglob("*"))
              if p.is_file() and p.name != "file_inventory.json"}
    require(inventory == actual, "file inventory")

    excluded = {input_hash(value) for key in
                ("original_suite_inputs", "training_inputs", "prescan_inputs", "protected_inputs")
                for value in exclusions[key]}
    events = [json.loads(line) for line in (attempt / "events.jsonl").read_text().splitlines()]
    seen: set[str] = set()
    retained: list[dict] = []
    labels: Counter[str] = Counter()
    for index, event in enumerate(events):
        require(event["canonical_identity"] == identity and event["attempt_id"] == attempt_id, "event binding")
        require(event["proposal_index"] == index and
                event["input"] == proposal(identity, index, subject["domain"]), "proposal replay")
        token = input_hash(event["input"])
        require(event["input_sha256"] == token, "input hash")
        disposition = event["disposition"]
        if token in seen:
            require(disposition == "DUPLICATE_PROPOSAL" and "execution" not in event, "duplicate")
            continue
        seen.add(token)
        if token in excluded:
            require(disposition == "EXCLUDED_ORIGINAL_TRAINING_PRESCAN_OR_PROTECTED" and
                    "execution" not in event, "excluded input")
            continue
        if len(retained) == 64:
            require(disposition == "NOT_EXECUTED_RETENTION_FULL" and "execution" not in event, "retention cap")
            continue
        require(disposition == "EXECUTED", "execution disposition")
        execution = event["execution"]
        for role, record in execution["records"].items():
            require(record["cgroup_path"] == manifest["resources"]["cgroup_path"], "synthetic resource binding")
            for stream in ("stdout", "stderr"):
                path = Path(record[f"{stream}_path"])
                require(path.is_relative_to(attempt) and digest(path) == record[f"{stream}_sha256"] and
                        path.stat().st_size == record[f"{stream}_bytes"], "raw stream")
            result = record.get("result_path")
            if result:
                require(Path(result).is_relative_to(attempt) and digest(Path(result)) == record["result_sha256"],
                        "raw result hash")
        outcome = event["outcome"]
        if outcome in ("DEFINED_PASS", "DEFINED_FAIL"):
            args = Path(execution["args_path"])
            require(digest(args) == execution["args_sha256"] and
                    json.loads(args.read_text()) == event["input"], "raw argument")
            typed = []
            for role in ("buggy", "golden"):
                record = execution["records"][role]
                require(record["returncode"] == 0 and not record["timed_out"] and
                        not record["output_cap_hit"], "role completion")
                result = json.loads(Path(record["result_path"]).read_text())
                require(result["status"] == "RETURNED" and result["type"] == "bool" and
                        type(result["value"]) is bool, "typed result")
                typed.append(result["value"])
            reconstructed = "DEFINED_PASS" if typed[0] == typed[1] else "DEFINED_FAIL"
            require(outcome == reconstructed and event["retained_index"] == len(retained), "semantic label")
            retained.append({"input": event["input"], "input_sha256": token,
                             "outcome": outcome, "proposal_index": index})
            labels[outcome] += 1
        else:
            require(outcome in ("INVALID_INPUT", "UNDEFINED_EXECUTION", "CRASH", "TIMEOUT", "INCONCLUSIVE")
                    and event.get("terminal") is True and index == len(events) - 1 and
                    "retained_index" not in event, "nonsemantic terminal outcome")
            if outcome == "CRASH":
                require(any(record.get("returncode") not in (None, 0) or
                            (record.get("result_path") and
                             json.loads(Path(record["result_path"]).read_text()).get("status") == "EXCEPTION")
                            for record in execution["records"].values()), "CRASH lacks raw cause")
            if outcome == "TIMEOUT":
                require(any(record.get("timed_out") is True for record in execution["records"].values()),
                        "TIMEOUT lacks raw cause")
    require(summary["retained"] == retained and summary["label_counts"] == dict(labels), "summary reconstruction")
    require(summary["proposals_recorded"] == len(events) and summary["retained_count"] == len(retained),
            "summary denominators")
    require(summary["proposal_bound"] == 500 and summary["retention_bound"] == 64, "frozen bounds")
    if summary["status"] == "INCOMPLETE":
        require(summary["failure"] is not None, "missing terminal failure")
    else:
        require(len(events) == 500 and summary["failure"] is None, "complete stream")
    return {"status": summary["status"], "canonical_identity": identity, "attempt_id": attempt_id,
            "events": len(events), "retained": len(retained), "labels": dict(labels),
            "events_sha256": digest(attempt / "events.jsonl"),
            "inventory_sha256": digest(attempt / "file_inventory.json")}


if __name__ == "__main__":
    print(json.dumps([audit(Path(value)) for value in sys.argv[1:]], indent=2, sort_keys=True))

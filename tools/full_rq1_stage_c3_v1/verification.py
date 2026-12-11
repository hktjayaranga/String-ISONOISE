"""Independent reconstruction of query logs, noise, graphs and held-out metrics."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from random import Random

from string_isonoise.grammar2fix.complete_oracle import CompleteOracle
from string_isonoise.grammar2fix.serialization import Serialization
from string_isonoise.models import Label

from .contract import FrozenSplit, input_identity, require, sha


def verify_event_log(path: Path, forbidden_ids: frozenset[str]) -> dict:
    previous, rows = "0" * 64, []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines()):
        row = json.loads(line)
        digest = row.pop("row_sha256")
        require(row["sequence"] == number and row["previous_sha256"] == previous, "Broken event chain")
        raw = json.dumps(row, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
        require(hashlib.sha256(raw).hexdigest() == digest, "Event row changed")
        row["row_sha256"] = digest
        if row.get("input_sha256") in forbidden_ids:
            require(row["event"] == "BLOCKED_VALIDATION_COLLISION", "Held-out identity reached execution or learning")
        previous = digest
        rows.append(row)
    require(bool(rows), "Empty query evidence")
    return {"rows": rows, "row_count": len(rows), "last_row_sha256": previous, "file_sha256": sha(path)}


def verify_noise(rows: list[dict], *, protected_id: str, rate: float, noise_seed: int) -> dict:
    require(0 <= rate <= 1, "Invalid assigned noise rate")
    rng, answers, truths = Random(noise_seed), {protected_id: "Fail"}, {protected_id: "Fail"}
    logical, flips, eligible = 0, 0, 0
    for row in rows:
        if row.get("event") != "LOGICAL_HUMAN_QUERY":
            continue
        logical += 1
        identity, truth, answer = row["input_sha256"], row["true_label"], row["recorded_label"]
        require(truth in {"Pass", "Fail"} and answer in {"Pass", "Fail"}, "Nonsemantic query label")
        is_new = identity not in answers
        require(row["new_input"] == is_new, "Incorrect first-unique status")
        if identity in truths:
            require(truth == truths[identity], "Conflicting trusted truth")
        else:
            truths[identity] = truth
        corrupted = is_new and identity != protected_id and rate > 0 and rng.random() < rate
        if is_new and identity != protected_id:
            eligible += 1
        expected = answers.get(identity, ("Fail" if truth == "Pass" else "Pass") if corrupted else truth)
        require(answer == expected and row["injected_now"] == corrupted, "Noise/cache replay mismatch")
        require(not (identity == protected_id and answer != "Fail"), "Protected seed changed")
        answers[identity] = answer
        flips += bool(corrupted)
    return {"logical_queries": logical, "eligible_unique_inputs": eligible,
            "injected_flips": flips, "realized_noise_rate": flips / eligible if eligible else 0.0}


def verify_query_accounting(rows: list[dict]) -> dict:
    """Reconcile role requests, cached pairs, logical queries and invalid calls."""
    started, finished, invalid, physical, cached, logical = [], [], 0, 0, 0, 0
    for row in rows:
        event = row.get("event")
        if event == "ROLE_REQUEST_STARTED":
            started.append((row["input_sha256"], row["role"]))
        elif event in {"ROLE_REQUEST_FINISHED", "ROLE_REQUEST_ERROR"}:
            finished.append((row["input_sha256"], row["role"]))
            if event == "ROLE_REQUEST_FINISHED":
                count = row.get("physical_execution_count")
                require(type(count) is int and count >= 0, "Missing physical execution count")
                physical += count
                cached += bool(row.get("pair_cache_hit"))
                invalid += row.get("outcome") != "RETURNED"
            else:
                invalid += 1
        elif event == "LOGICAL_HUMAN_QUERY":
            logical += 1
        elif event == "BLOCKED_VALIDATION_COLLISION":
            invalid += 1
    require(started == finished, "Unfinished role request")
    return {"role_requests": len(started), "physical_executions": physical,
            "cached_pair_role_requests": cached, "invalid_or_blocked": invalid,
            "logical_human_queries": logical}


def verify_graph(data: dict) -> dict:
    require(data.get("schema_version") == 1 and data.get("oracle_kind") == "OG_complete_Grammar2Fix", "Wrong graph kind")
    parsers = data.get("parsers")
    require(type(parsers) is list and bool(parsers), "Missing complete parser branches")
    nodes = 0
    for branch in parsers:
        states = branch.get("states")
        require(type(states) is dict and bool(states), "Empty DFA")
        require(type(branch.get("fmin")) is str and branch["fmin"] != "" and
                branch.get("assignment") is not None and branch.get("negative_assignment") is not None,
                "Incomplete parser branch")
        start = branch.get("start")
        require(start in states, "Missing DFA start state")
        require(sum(row.get("start") is True for row in states.values()) == 1 and states[start]["start"] is True,
                "Inconsistent DFA start flags")
        for name, row in states.items():
            require(type(row.get("final")) is bool and type(row.get("start")) is bool, "Invalid state flags")
            transitions = row.get("transitions")
            require(transitions is None or type(transitions) is dict, "Invalid transitions")
            for character, target in (transitions or {}).items():
                require(type(character) is str and
                        (len(character) == 1 or character == "any_o" or
                         (character.startswith("all_fmin") and character[8:].isdigit())),
                        "Invalid transition symbol")
                require(target == "self" or target in states, "Transition target missing")
        nodes += len(states)
    return {"parser_branches": len(parsers), "dfa_states": nodes}


def verify_predictions(data: dict, validation: list[dict], predictions: list[dict], *, allowed_characters=None) -> dict:
    """Reconstruct the exported complete oracle; do not use learner prediction totals."""
    verify_graph(data)
    require(len(validation) == len(predictions), "Validation denominator changed")
    arity = len(validation[0]["input"])
    codec = Serialization(arity, allowed_characters)
    oracle = CompleteOracle(data, codec)
    seen, confusion = set(), {"PASS": {"PASS": 0, "FAIL": 0}, "FAIL": {"PASS": 0, "FAIL": 0}}
    for expected, saved in zip(validation, predictions):
        identity = input_identity(expected["input"])
        require(identity not in seen and saved.get("input_sha256") == identity, "Prediction identity/order mismatch")
        seen.add(identity)
        truth = expected["label"]
        require(truth in {"PASS", "FAIL"}, "Invalid validation truth")
        calculated = "PASS" if oracle(tuple(expected["input"])) is Label.PASS else "FAIL"
        require(saved.get("predicted_label") == calculated, "Saved prediction does not reconstruct")
        confusion[truth][calculated] += 1
    n = len(validation)
    tp = confusion["FAIL"]["FAIL"]
    fp = confusion["PASS"]["FAIL"]
    fn = confusion["FAIL"]["PASS"]
    precision = tp / (tp + fp) if tp + fp else None
    recall = tp / (tp + fn) if tp + fn else None
    f1 = 2 * precision * recall / (precision + recall) if precision is not None and recall is not None and precision + recall else None
    return {"n": n, "accuracy": (confusion["PASS"]["PASS"] + tp) / n,
            "fail_precision": precision, "fail_recall": recall, "fail_f1": f1, "confusion": confusion}


def verify_split(split: FrozenSplit, validation: list[dict], training: list[tuple[str, ...]]) -> None:
    require({input_identity(x["input"]) for x in validation} == split.validation_ids, "Validation binding changed")
    require({input_identity(x) for x in training} == split.training_ids, "Training binding changed")


def verify_worker_receipt(output: Path) -> dict:
    receipt = json.loads((output / "worker_receipt.json").read_text())
    require(receipt["cleanup"]["attempted"] and receipt["cleanup"]["verified_empty"] and
            receipt["cleanup"]["error"] is None, "Process-tree cleanup unverified")
    for stream in ("stdout", "stderr"):
        path = output / f"{stream}.bin"
        require(path.is_file() and sha(path) == receipt[f"{stream}_sha256"] and
                path.stat().st_size == receipt[f"{stream}_bytes"], "Worker stream changed")
    require(receipt["complete"] == (receipt["returncode"] == 0 and not receipt["timed_out"] and
            receipt["error"] is None and not receipt.get("output_cap_exceeded", False)),
            "Worker completion status inconsistent")
    return {"complete": receipt["complete"], "returncode": receipt["returncode"],
            "timed_out": receipt["timed_out"], "receipt_sha256": sha(output / "worker_receipt.json")}


def verify_pair_receipts(attempt: Path, *, expected_subject: str) -> dict:
    """Rehash every saved strict source-call receipt and its referenced raw files."""
    root = attempt / "calls"
    require(root.is_dir(), "Strict source-call evidence absent")
    receipts, physical = [], 0
    for index, case in enumerate(sorted(p for p in root.iterdir() if p.is_dir())):
        require(case.name == f"{index:03d}", "Source-call order changed")
        path = case / "pair_result.json"
        require(path.is_file(), "Pair receipt absent")
        row = json.loads(path.read_text(encoding="utf-8"))
        require(row.get("canonical_identity") == expected_subject, "Pair subject changed")
        require(row.get("outcome") in {"DEFINED_PASS", "DEFINED_FAIL", "INVALID_INPUT",
                "UNDEFINED_EXECUTION", "CRASH", "TIMEOUT", "INCONCLUSIVE"}, "Invalid pair status")
        require(type(row.get("input")) is list and all(type(x) is str for x in row["input"]),
                "Invalid pair input")
        records = row.get("records")
        require(type(records) is dict and (bool(records) or row["outcome"] == "INVALID_INPUT"),
                "Raw role records absent")
        for record in records.values():
            require(type(record) is dict, "Malformed raw role record")
            for key, value in record.items():
                if key.endswith("_path"):
                    digest = record.get(key[:-5] + "_sha256")
                    require(type(digest) is str and sha(Path(value)) == digest,
                            f"Raw source evidence changed: {key}")
            physical += 1
        if row["outcome"] in {"DEFINED_PASS", "DEFINED_FAIL"}:
            values = row.get("values")
            require(type(values) is dict and set(values) == {"buggy", "golden"}, "Defined pair lacks outputs")
            require((values["buggy"] == values["golden"]) == (row["outcome"] == "DEFINED_PASS"),
                    "Pair label disagrees with outputs")
        else:
            require(row.get("values") is None, "Nonsemantic pair was given outputs")
        receipts.append({"input_sha256": input_identity(row["input"]),
                         "outcome": row["outcome"], "receipt_sha256": sha(path)})
    require(bool(receipts), "No strict source-call receipts")
    return {"pair_count": len(receipts), "physical_execution_records": physical, "receipts": receipts}

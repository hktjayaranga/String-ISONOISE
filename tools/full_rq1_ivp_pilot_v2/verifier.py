"""Read-only reconstruction of one complete or incomplete four-run pilot."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from string_isonoise.grammar2fix.complete_oracle import CompleteOracle
from string_isonoise.grammar2fix.serialization import Serialization
from string_isonoise.models import Label
from tools.full_rq1_stage_c3_v1.contract import FrozenSplit, input_identity, require, sha
from tools.full_rq1_stage_c3_v1.verification import (
    verify_event_log, verify_graph, verify_noise, verify_pair_receipts,
    verify_predictions, verify_query_accounting,
)

from . import contract as c


def _events(raw: str) -> dict[str, int]:
    rows = {}
    for line in raw.splitlines():
        parts = line.split()
        require(len(parts) == 2 and parts[1].isdecimal(), "Malformed cgroup event counter")
        rows[parts[0]] = int(parts[1])
    return rows


def _snapshot(value: dict, manifest: dict, policy: dict) -> None:
    require(type(value) is dict and value.get("service_unit") == manifest["service_unit"] and
            value.get("fixture_memory_max") == policy["aggregate_fixture_memory_bytes"] and
            value.get("fixture_memory_swap_max") == policy["aggregate_fixture_swap_bytes"] and
            value.get("fixture_pids_max") == policy["aggregate_fixture_max_pids"] and
            set(value.get("leaves", {})) == {"worker", "call", "evaluation"} and
            all(row.get("procs") == [] and
                row.get("memory_swap_max") == policy["aggregate_fixture_swap_bytes"] and
                row.get("memory_max") == policy["aggregate_fixture_memory_bytes"] and
                row.get("pids_max") == policy["aggregate_fixture_max_pids"]
                for row in value["leaves"].values()) and
            value.get("systemd_identity", {}).get("ControlGroup") == manifest["control_group"] and
            value["systemd_identity"].get("Delegate") == "yes" and
            value["systemd_identity"].get("DelegateSubgroup") == "controller" and
            value["systemd_identity"].get("MainPID") == str(value.get("controller_pid")),
            "Host receipt lacks private containment or cleanup proof")


def _verify_run(run: dict, root: Path, dataset: dict, split: FrozenSplit,
                manifest: dict) -> dict:
    work = root / run["run_id"]
    require(work.is_dir(), "Completed run directory absent")
    settings = c.load(work / "worker_settings.json")
    require(settings.get("worker_split") == split.worker_binding() and
            "validation" not in settings and
            settings.get("online_rate") == run["online_rate"] and
            settings.get("noise_seed") == run["noise_seed"],
            "Learning worker received wrong split or noise assignment")
    for name, leaf in (("worker_process_receipt.json", "worker"),
                       ("evaluation_process_receipt.json", "evaluation")):
        record = c.load(work / name)
        expected_argv = ([manifest["python_path"], "-m", "tools.full_rq1_ivp_pilot_v2.worker",
                          str(work / "worker_settings.json")] if leaf == "worker" else
                         [manifest["python_path"], "-m", "tools.full_rq1_ivp_pilot_v2.evaluation",
                          "--dataset", str(c.DATASET),
                          "--graph", str(work / "worker_output/complete_oracle.json"),
                          "--output", str(work / "held_out_evaluation")])
        require(record.get("returncode") == 0 and record.get("timed_out") is False and
                record.get("output_cap_hit") is False and
                record.get("cgroup_path") == manifest["leaf_cgroups"][leaf] and
                record.get("argv") == expected_argv,
                "Completed subprocess lacks clean bounded execution")
    for role, folder in (("buggy", "python_programs"), ("golden", "correct_python_programs")):
        digest = manifest["subject"][f"{role}_sha256"]
        require(sha(work / "source_calls" / f"{role}.py") == digest and
                sha(work / "benchmark" / folder / "is_valid_parenthesization.py") == digest,
                "Prepared subject source copy changed")
    require(sha(work / "benchmark/json_testcases/is_valid_parenthesization.json") ==
            manifest["training_suite_sha256"], "Prepared training-only suite changed")
    worker_output = work / "worker_output"
    integration = c.load(worker_output / "integration_receipt.json")
    require(integration.get("status") == "COMPLETE_UPSTREAM_GE", "Full GE did not complete")
    event = verify_event_log(worker_output / "query_events.jsonl", split.validation_ids)
    require(not any(row.get("event") == "BLOCKED_VALIDATION_COLLISION" for row in event["rows"]),
            "Completed worker encountered a held-out collision")
    noise = verify_noise(event["rows"], protected_id=split.protected_id,
                         rate=run["online_rate"], noise_seed=run["noise_seed"] or 0)
    accounting = verify_query_accounting(event["rows"])
    pairs = verify_pair_receipts(work / "source_calls", expected_subject=manifest["canonical_identity"])
    for index in range(pairs["pair_count"]):
        pair = c.load(work / "source_calls/calls" / f"{index:03d}" / "pair_result.json")
        require(pair["outcome"] in {"DEFINED_PASS", "DEFINED_FAIL"} and
                set(pair["records"]) == {"buggy", "golden"},
                "Completed worker contains invalid source execution")
        raw_values = {}
        for role in ("buggy", "golden"):
            record = pair["records"][role]
            result = c.load(Path(record["result_path"]))
            require(record["cgroup_path"] == manifest["leaf_cgroups"]["call"] and
                    0 < record["wall_limit_seconds"] <= 2 and
                    record["returncode"] == 0 and record["timed_out"] is False and
                    result.get("status") == "RETURNED" and result.get("type") == "bool" and
                    type(result.get("value")) is bool,
                    "Raw source call does not support a Boolean semantic label")
            raw_values[role] = result["value"]
        require(raw_values == pair["values"] and
                (raw_values["buggy"] == raw_values["golden"]) ==
                (pair["outcome"] == "DEFINED_PASS"),
                "Pair label differs from independently decoded raw results")
    require(pairs["pair_count"] == integration["source_call_pairs"] and
            pairs["physical_execution_records"] == accounting["physical_executions"] and
            accounting["role_requests"] == integration["role_requests"] and
            accounting["logical_human_queries"] == noise["logical_queries"],
            "Raw source calls and logical-query counts disagree")
    require(all(row["input_sha256"] not in split.validation_ids for row in pairs["receipts"]),
            "Held-out validation input reached source execution")
    graph_path = worker_output / "complete_oracle.json"
    graph = c.load(graph_path)
    structure = verify_graph(graph)
    saved = json.loads((work / "held_out_evaluation/predictions.json").read_text())
    calculated = verify_predictions(graph, dataset["validation"], saved,
                                    allowed_characters="()")
    require(calculated == c.load(work / "held_out_evaluation/metrics.json") and
            calculated["n"] == 64, "Held-out metrics differ from raw predictions")
    original = [tuple(json.loads(line)[0]) for line in
                Path(manifest["training_suite_path"]).read_text().splitlines() if line.strip()]
    upstream = [json.loads(line) for line in
                (worker_output / "upstream_predictions.jsonl").read_text().splitlines()]
    require(len(original) == len(upstream) == 3, "Live upstream prediction evidence missing")
    oracle = CompleteOracle(graph, Serialization(1, "()"))
    for x, row in zip(original, upstream):
        predicted = "Pass" if oracle(x) is Label.PASS else "Fail"
        require(row.get("input") == list(x) and row.get("label") == predicted,
                "Exported DFA disagrees with live upstream prediction")
    instrumentation = c.load(worker_output / "instrumentation.json")
    require(instrumentation["original_sha256"] == manifest["upstream_sha256"]["QuixBugs_GE.py"] and
            instrumentation["patched_sha256"] == sha(work / "working_copy/QuixBugs_GE.py"),
            "Pinned upstream instrumentation changed")
    return {"run_id": run["run_id"], "status": "VERIFIED_FULL_ORACLE",
            "graph_sha256": sha(graph_path), "graph": structure,
            "noise": noise, "queries": accounting, "held_out_metrics": calculated}


def verify() -> dict:
    require(sha(c.MANIFEST) == c.MANIFEST_SHA and sha(c.POLICY) == c.POLICY_SHA and
            sha(c.DATASET) == c.DATASET_SHA, "Pilot scientific binding changed")
    manifest, policy, dataset = c.load(c.MANIFEST), c.load(c.POLICY), c.load(c.DATASET)
    auth = c.load(c.AUTH)
    require(auth.get("status") == "APPROVED_FOUR_RUN_RQ1_PILOT" and
            auth.get("manifest_sha256") == c.MANIFEST_SHA and
            auth.get("resource_policy_sha256") == c.POLICY_SHA and
            auth.get("accepted_validation_sha256") == c.DATASET_SHA and
            auth.get("implementation_list_sha256") == c.implementation_list_sha(),
            "Researcher pilot authorization missing or modified")
    training = [tuple(json.loads(line)[0]) for line in
                Path(manifest["training_suite_path"]).read_text().splitlines() if line.strip()]
    split = FrozenSplit(dataset["validation"], training, tuple(manifest["protected_seed"]))
    ready, run = c.load(c.READINESS), c.load(c.RUN_RECEIPT)
    require(ready.get("result") == "HOST_READY_ONLY" and
            ready.get("subject_programs_executed") is False and
            run.get("result") == "RUN_RECORDED" and
            run.get("host_readiness_sha256") == sha(c.READINESS) and
            run.get("manifest_sha256") == c.MANIFEST_SHA and
            run.get("authorization_sha256") == sha(c.AUTH) and
            run.get("implementation_list_sha256") == c.implementation_list_sha() and
            run.get("attempt") == str(c.ATTEMPT), "Host receipts do not bind attempt")
    for snapshot in (ready["snapshot"], run["before"], run["after"]):
        _snapshot(snapshot, manifest, policy)
    for field, keyset in (("fixture_memory_events", ("oom", "oom_kill")),
                          ("fixture_pids_events", ("max",))):
        before, after = _events(run["before"][field]), _events(run["after"][field])
        require(all(before.get(k, 0) == after.get(k, 0) for k in keyset),
                "Containment event during alleged clean pilot")
    inventory = c.load(c.ATTEMPT / "file_inventory.json")
    actual = {str(p.relative_to(c.ATTEMPT)): sha(p) for p in sorted(c.ATTEMPT.rglob("*"))
              if p.is_file() and p.name != "file_inventory.json"}
    require(inventory == actual and run["attempt_inventory_sha256"] ==
            sha(c.ATTEMPT / "file_inventory.json"), "Create-only attempt file inventory changed")
    summary = c.load(c.ATTEMPT / "summary.json")
    require(summary.get("manifest_sha256") == c.MANIFEST_SHA and
            summary.get("source_validation_dataset_sha256") == c.DATASET_SHA and
            len(summary.get("run_results", [])) == 4 and
            [r["run_id"] for r in summary["run_results"]] ==
            [r["run_id"] for r in manifest["runs"]], "Four-run outcome ledger incomplete")
    verified = []
    for assigned, recorded in zip(manifest["runs"], summary["run_results"]):
        if recorded["status"] == "COMPLETED_UNVERIFIED":
            verified.append(_verify_run(assigned, c.ATTEMPT, dataset, split, manifest))
        else:
            require(recorded.get("metrics") is None and recorded["status"] in
                    {"INCOMPLETE_LEARNING", "INCOMPLETE_EVALUATION", "INCOMPLETE_INTEGRATION",
                     "NOT_ATTEMPTED"}, "Incomplete run was given metrics")
            verified.append({"run_id": assigned["run_id"], "status": recorded["status"],
                             "metrics": None})
    complete = all(r["status"] == "VERIFIED_FULL_ORACLE" for r in verified)
    require((summary["status"] == "COMPLETE_UNVERIFIED") == complete,
            "Summary completeness disagrees with independent reconstruction")
    return {"result": "FOUR_RUN_PILOT_VERIFIED" if complete else "INCOMPLETE_PILOT_RECONCILED",
            "attempt": str(c.ATTEMPT), "manifest_sha256": c.MANIFEST_SHA,
            "accepted_validation_sha256": c.DATASET_SHA,
            "attempt_inventory_sha256": sha(c.ATTEMPT / "file_inventory.json"),
            "runs": verified}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args()
    require(not args.receipt.exists() and not args.receipt.is_relative_to(c.ATTEMPT),
            "Independent receipt must be create-only outside attempt")
    result = verify()
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    with args.receipt.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, sort_keys=True, indent=2)
        stream.write("\n")
    print(json.dumps({"result": result["result"], "receipt": str(args.receipt)}, sort_keys=True))
    return 0 if result["result"] == "FOUR_RUN_PILOT_VERIFIED" else 3


if __name__ == "__main__":
    raise SystemExit(main())

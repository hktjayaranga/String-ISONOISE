#!/usr/bin/env python3
"""Independent, read-only Stage 5 Problem 1 forensic recheck.

No revised selector/auditor imports and no benchmark or worker invocation.
The only command output is JSON on stdout.
"""
from collections import Counter, defaultdict
from decimal import Decimal, ROUND_CEILING
from hashlib import sha256
import json
from pathlib import Path
import sys

import yaml

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "results/stage5/g2f600"
SUBJECT = "quixbugs:longest_common_subsequence"
RATE = .20
SEEDS = (101, 202, 303)


def load(path):
    return json.loads(Path(path).read_text())


def digest(path):
    h = sha256()
    with Path(path).open("rb") as stream:
        for part in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(part)
    return h.hexdigest()


def identity(value):
    return sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def key(row):
    return (row["N"], row["D"], row.get("subject_key", row.get("subject")), row["rate"], row["seed"])


def case(row):
    return (row.get("subject_key", row.get("subject")), row["rate"], row["seed"])


def as_case(value):
    return dict(subject=value[0], requested_noise_rate=value[1], seed=value[2])


def main():
    plan_path = BASE / "uncapped-pilot-preparation/experiment-plan.json"
    audit_path = BASE / "uncapped-recovery/original-independent-audit.json"
    preflight_path = BASE / "uncapped-pilot-preparation/noise-preflight.json"
    allocation_path = BASE / "corpus-report/clean-accepted-subjects.json"
    comparison_path = ROOT / "docs/STAGE5_REVISED_SELECTION_HISTORICAL_FEASIBILITY.json"
    policy_path = ROOT / "config/stage5_revised_selection_policy.yaml"
    config_path = ROOT / "config/pilot.yaml"
    plan, audit, preflight, allocation = (load(path) for path in
        (plan_path, audit_path, preflight_path, allocation_path))
    policy = yaml.safe_load(policy_path.read_text())
    config = yaml.safe_load(config_path.read_text())
    require(audit.get("verdict") == "PASS" and preflight.get("verdict") == "PASS", "Saved scientific audit or preflight not PASS")
    units = plan["units"]
    require(len(units) == audit["checked"] == audit["planned"] == plan["planned"] == 2700, "Original plan/audit count mismatch")
    development = {r["benchmark"]+":"+r["subject_id"] for r in allocation["subjects"] if r["allocation"] == "development"}
    reserved = {r["benchmark"]+":"+r["subject_id"] for r in allocation["subjects"] if r["allocation"] == "reserved_final"}
    require(len(development) == 12 and not development & reserved, "Unexpected development allocation")
    config_set = {tuple(pair) for pair in config["ND_candidates"]}
    require(len(config_set) == 25, "Unexpected candidate grid")
    expected_cases = {(subject, rate, seed) for subject in development for rate in config["noise_rates"] for seed in config["seeds"]}
    require(len(expected_cases) == 108, "Unexpected planned case grid")
    preflight_map = {}
    for record in preflight["rows"]:
        c = (record["subject"], record["rate"], record["seed"])
        require(c in expected_cases and c not in preflight_map, "Duplicate or unexpected noise preflight case")
        require(digest(record["path"]) == record["sha256"], "Noise preflight file hash changed")
        preflight_map[c] = record
    require(set(preflight_map) == expected_cases, "Noise preflight missing cases")
    audited = {}
    for record in audit["rows"]:
        k = key(record)
        require(k not in audited, "Duplicate independent scientific audit row")
        audited[k] = record
    require(len(audited) == len(units), "Independent scientific audit row count mismatch")
    planned = defaultdict(dict)
    verified = {}
    classifications = Counter()
    subject_oracle_by_rate = Counter()
    subject_oracle_by_seed = Counter()
    subject_outcomes_by_rate = defaultdict(Counter)
    for unit in units:
        nd, c, k = (unit["N"], unit["D"]), case(unit), key(unit)
        require(nd in config_set and c in expected_cases and c not in planned[nd], "Unexpected or duplicated planned unit")
        planned[nd][c] = unit
        require(unit["source_sha256"] == audit["source_sha256"] and unit["oracle_execution_timeout_seconds"] == 2,
                "Changed source identity or individual watchdog")
        require(unit["subject_key"] in development and unit["subject_key"] not in reserved,
                "Reserved-final subject in plan")
        output = Path(unit["unit_output"])
        require(output.parent == BASE / "uncapped-pilot-experiment/raw", "Unit outside original experiment")
        require(output.name == identity({name: value for name, value in unit.items() if name != "unit_output"}),
                "Original planned unit identity mismatch")
        require((output / "result.json").is_file() and (output / "receipt.json").is_file(), "Missing terminal result or receipt")
        result, receipt = load(output / "result.json"), load(output / "receipt.json")
        expected_artifacts = {path.name: digest(path) for path in output.iterdir()
                              if path.is_file() and path.name not in ("receipt.json", ".lock")}
        require(receipt["artifacts"] == expected_artifacts, "Receipt artifact inventory mismatch")
        settings_hash = identity(unit)
        require(receipt["settings_sha256"] == settings_hash and receipt["timeout_seconds"] == 600,
                "Original 600-second settings/receipt mismatch")
        require(result["settings"] == unit and result["configuration_sha256"] == settings_hash,
                "Result settings differ from frozen plan")
        if receipt.get("noise_manifest"):
            require(digest(receipt["noise_manifest"]) == receipt["noise_sha256"], "Receipt noise hash invalid")
        if result.get("noise_manifest"):
            require(result["noise_manifest"] == preflight_map[c]["path"] and
                    digest(result["noise_manifest"]) == preflight_map[c]["sha256"],
                    "Result noise instance differs from frozen preflight")
        row = audited.get(k)
        require(row is not None and row["unit"] == str(output) and row["result_sha256"] == digest(output / "result.json")
                and row["outcome"] == result["outcome"], "Saved independent scientific audit contradicts result")
        outcome = result["outcome"]
        require(outcome in ("completed", "OracleExecutionTimeout", "timeout"), "Unexpected terminal outcome")
        if outcome == "completed":
            require(result.get("algorithm_status") == "completed" and
                    row["noise_sha256"] == preflight_map[c]["sha256"] and
                    row["detection"] == result["detection"] and row["query"] == result["query"] and
                    row["runtime_seconds"] == result["runtime_seconds"],
                    "Completed scientific audit/metric disagreement")
        classifications[outcome] += 1
        if c[0] == SUBJECT and outcome == "OracleExecutionTimeout":
            subject_oracle_by_rate[str(c[1])] += 1
            subject_oracle_by_seed[str(c[2])] += 1
        if c[0] == SUBJECT:
            subject_outcomes_by_rate[str(c[1])][outcome] += 1
        verified[k] = dict(unit_id=output.name, unit_output=str(output), result_path=str(output / "result.json"),
                           receipt_path=str(output / "receipt.json"), result_sha256=digest(output / "result.json"),
                           receipt_sha256=digest(output / "receipt.json"), outcome=outcome,
                           result_runtime_seconds=result.get("runtime_seconds"),
                           receipt_elapsed_seconds=receipt.get("elapsed_seconds"),
                           configured_whole_unit_timeout_seconds=receipt["timeout_seconds"],
                           individual_oracle_timeout_seconds=unit["oracle_execution_timeout_seconds"],
                           reported_oracle_timeout_seconds=result.get("timeout_seconds"),
                           implementation_role=result.get("implementation_role"),
                           timed_out_input=result.get("input"),
                           failure_reason=result.get("reason"), evidence_path=unit["evidence"],
                           source_sha256=unit["source_sha256"],
                           noise_manifest_path=preflight_map[c]["path"],
                           noise_manifest_sha256=preflight_map[c]["sha256"],
                           noise_manifest_recorded_in_result=bool(result.get("noise_manifest")),
                           realized_eligible_noise_rate=preflight_map[c]["realized"],
                           realized_total_noise_rate=row.get("realized_total_rate"),
                           receipt_validation="PASS", scientific_audit_consistency="PASS")
    require(set(planned) == config_set and all(set(part) == expected_cases for part in planned.values()),
            "Frozen plan not rectangular")
    require(set(verified) == set(audited) and dict(classifications) == audit["outcomes"],
            "Observed outcomes differ from original independent audit")
    complete = {nd: {c for c in expected_cases if verified[(nd[0], nd[1], *c)]["outcome"] == "completed"}
                for nd in config_set}
    groups = {(c[0], c[1]) for c in expected_cases}
    minimum = int((Decimal(len(expected_cases))*Decimal(str(policy["minimum_completed_fraction"]))).to_integral_value(rounding=ROUND_CEILING))
    common_minimum = int((Decimal(len(expected_cases))*Decimal(str(policy["minimum_common_fraction"]))).to_integral_value(rounding=ROUND_CEILING))
    eligible = sorted(nd for nd in config_set if len(complete[nd]) >= minimum and groups <= {c[:2] for c in complete[nd]})
    common = set.intersection(*(complete[nd] for nd in eligible)) if eligible else set()
    common_groups = {c[:2] for c in common}
    missing = sorted(expected_cases - common)
    per_configuration = []
    for nd in sorted(config_set):
        absent = sorted(groups - {c[:2] for c in complete[nd]})
        per_configuration.append(dict(N=nd[0], D=nd[1], planned=len(expected_cases), completed=len(complete[nd]),
                                      meets_count=len(complete[nd]) >= minimum, eligible=nd in eligible,
                                      missing_groups=[dict(subject=s, requested_noise_rate=r) for s,r in absent],
                                      outcomes=dict(Counter(verified[(nd[0], nd[1], *c)]["outcome"] for c in expected_cases))))
    target_cases = [(SUBJECT, RATE, seed) for seed in SEEDS]
    target_matrix = []
    for nd in eligible:
        cells = {}
        for c in target_cases:
            record = verified[(nd[0], nd[1], *c)]
            cells[str(c[2])] = dict(N=nd[0], D=nd[1], subject=SUBJECT, requested_noise_rate=RATE,
                                   seed=c[2], **record)
        target_matrix.append(dict(N=nd[0], D=nd[1], seeds=cells,
                                  group_covered_individually=any(c in complete[nd] for c in target_cases)))
    blockers = {str(seed): [dict(N=n,D=d,outcome=verified[(n,d,SUBJECT,RATE,seed)]["outcome"],
                                    unit_id=verified[(n,d,SUBJECT,RATE,seed)]["unit_id"])
                            for n,d in eligible if (SUBJECT,RATE,seed) not in complete[(n,d)]]
                for seed in SEEDS}
    sensitivity = {}
    for fraction in policy["sensitivity_completed_fractions"]:
        count = int((Decimal(len(expected_cases))*Decimal(str(fraction))).to_integral_value(rounding=ROUND_CEILING))
        alt = sorted(nd for nd in config_set if len(complete[nd]) >= count and groups <= {c[:2] for c in complete[nd]})
        shared = set.intersection(*(complete[nd] for nd in alt)) if alt else set()
        sensitivity[str(fraction)] = dict(required_completed=count, eligible=[dict(N=n,D=d) for n,d in alt],
                                          common_case_count=len(shared), common_groups=len({c[:2] for c in shared}),
                                          missing_groups=[dict(subject=s,requested_noise_rate=r) for s,r in sorted(groups-{c[:2] for c in shared})],
                                          target_seed_blockers={str(seed):[dict(N=n,D=d,outcome=verified[(n,d,SUBJECT,RATE,seed)]["outcome"])
                                              for n,d in alt if (SUBJECT,RATE,seed) not in complete[(n,d)]] for seed in SEEDS})
    decision = "INCONCLUSIVE" if not eligible or len(common) < common_minimum or common_groups != groups else "EVIDENCE_SUFFICIENT_FOR_RANKING"
    previous = load(comparison_path)
    crosscheck = dict(eligible_match=previous["eligible_configurations"] == [dict(N=n,D=d) for n,d in eligible],
                      common_count_match=previous["common_case_count"] == len(common),
                      common_manifest_match=previous["common_cases"] == [as_case(c) for c in sorted(common)],
                      decision_match=previous["status"] == decision,
                      missing_groups_match=previous["common_missing_groups"] ==
                      [dict(subject=s,requested_noise_rate=r) for s,r in sorted(groups-common_groups)])
    require(all(crosscheck.values()), "Independent recheck differs from saved feasibility report")
    return dict(verdict="PASS", audit_method="Independent stdlib receipt/artifact hashing and set arithmetic; no revised selector/auditor imports; saved scientific audit is cross-checked, not rerun",
        evidence_sha256={str(p.relative_to(ROOT)):digest(p) for p in (plan_path,audit_path,preflight_path,allocation_path,policy_path,config_path,comparison_path)},
        source_identity=audit["source_sha256"], planned_units=len(units), configurations=len(config_set),
        planned_cases_per_configuration=len(expected_cases),required_groups=len(groups),
        outcomes=dict(classifications),minimum_completed=minimum,minimum_common_cases=common_minimum,
        configurations_detail=per_configuration,eligible_configurations=[dict(N=n,D=d) for n,d in eligible],
        common_case_count=len(common),common_groups=len(common_groups),
        common_cases=[as_case(c) for c in sorted(common)],
        common_missing_cases=[dict(**as_case(c),blockers=[dict(N=n,D=d,outcome=verified[(n,d,*c)]["outcome"])
                                for n,d in eligible if c not in complete[(n,d)]]) for c in missing],
        missing_groups=[dict(subject=s,requested_noise_rate=r) for s,r in sorted(groups-common_groups)],
        target_matrix=target_matrix,target_seed_blockers=blockers,
        target_oracle_timeouts_by_requested_rate=dict(subject_oracle_by_rate),
        target_oracle_timeouts_by_seed=dict(subject_oracle_by_seed),
        target_outcomes_by_requested_rate={rate:dict(counts) for rate,counts in subject_outcomes_by_rate.items()},
        sensitivity=sensitivity,decision=decision,crosscheck_saved_feasibility=crosscheck)


if __name__ == "__main__":
    try:
        print(json.dumps(main(),sort_keys=True,indent=2,allow_nan=False))
    except Exception as exc:
        print(f"RECHECK FAILED: {exc}",file=sys.stderr)
        raise

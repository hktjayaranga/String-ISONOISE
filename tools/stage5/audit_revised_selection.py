"""Independent arithmetic audit of the proposed matched Stage 5 selector.

Uses frozen plan and independently validated scientific rows. It does not
trust the selector's eligibility flags, common-case manifest, scores or winner.
"""
from collections import Counter, defaultdict
from decimal import Decimal, ROUND_CEILING
from fractions import Fraction
import hashlib
import json
from statistics import mean
from pathlib import Path

from string_isonoise.configuration import load_config
from string_isonoise.stage4.common import digest


def audit_p1_approval(record_path=None):
    """Independently check scoped approval, fixed terms and frozen grid.

    This does not call the selector's policy or approval validators and does
    not grant combined revised-protocol execution authorization.
    """
    root = Path(__file__).resolve().parents[2]
    policy_path = root / "config/stage5_revised_selection_policy.yaml"
    record_path = Path(record_path) if record_path is not None else root / "docs/protocol-records/stage5-problem1-selection-approval.json"
    def require(condition, message):
        if not condition:
            raise AssertionError("Problem 1 approval audit: " + message)
    def sha(path):
        return hashlib.sha256(path.read_bytes()).hexdigest()

    policy = load_config(policy_path)
    expected_policy = {
        "version": "stage5-revised-matched-selection-v1", "status": "approved_researcher",
        "minimum_completed_fraction": 0.90, "minimum_common_fraction": 0.90,
        "required_coverage": "every_subject_requested_noise_rate",
        "case_identity": "subject_requested_noise_rate_seed",
        "aggregation": "equal_subject_equal_requested_rate_mean_seed",
        "primary_metric": "detection_f1", "near_tie_absolute_f1": 0.01,
        "near_tie_secondary": "fewer_actual_sison_trusted_queries",
        "exact_tie": "inconclusive_researcher_review",
        "sensitivity_completed_fractions": [0.95],
        "sensitivity_aggregation": "equal_benchmark_family_subject_requested_rate",
        "revised_timeout_policy": "config/stage5_revised_benchmark_timeout_900.yaml",
    }
    require(policy == expected_policy, "scientific terms or approved status differ")
    require(record_path.is_file(), "scoped approval record is missing")
    record = json.loads(record_path.read_text())
    require(isinstance(record, dict) and set(record) == {
        "status", "approved_by", "source", "statement", "policy_version", "scopes", "bindings"
    }, "approval record structure")
    require(record["status"] == "APPROVED_REVISED_SELECTION_POLICY" and
            record["approved_by"] == "researcher" and
            record["source"] == "direct user message in this chat" and
            isinstance(record["statement"], str) and
            hashlib.sha256(record["statement"].encode()).hexdigest() ==
            "abcd68a722489650c80a100584cc22e4ba2b64a97161fa7bbffe2e338c6ffe7f" and
            record["policy_version"] == policy["version"] and
            record["scopes"] == [f"P1.{number}" for number in range(1, 8)],
            "approval scope, version or statement")
    sources = {
        "policy": policy_path,
        "policy_document": root / "docs/STAGE5_REVISED_PARAMETER_SELECTION_POLICY.md",
        "development_subjects": root / "config/subjects_stage5_g2f600_pilot.yaml",
        "experiment_config": root / "config/pilot.yaml",
        "development_allocation": root / "results/stage5/g2f600/corpus-report/clean-accepted-subjects.json",
        "historical_plan": root / "results/stage5/g2f600/uncapped-pilot-preparation/experiment-plan.json",
    }
    require(record["bindings"] == {name: sha(path) for name, path in sources.items()},
            "stale or incompatible file identity")
    config, subjects = load_config(sources["experiment_config"]), load_config(sources["development_subjects"])
    allocation = json.loads(sources["development_allocation"].read_text())
    plan = json.loads(sources["historical_plan"].read_text())
    development = {row["benchmark"] + ":" + row["subject_id"] for row in allocation["subjects"]
                   if row["allocation"] == "development"}
    reserved = {row["benchmark"] + ":" + row["subject_id"] for row in allocation["subjects"]
                if row["allocation"] == "reserved_final"}
    candidates = {tuple(pair) for pair in config["ND_candidates"]}
    require(len(development) == 12 and len(reserved) == 44 and not development & reserved and
            set(subjects["pilot_subjects"]) == development and
            set(subjects["final_subjects"]) == reserved and
            len(candidates) == len(config["ND_candidates"]) == 25 and
            config["noise_rates"] == [0.05, 0.1, 0.2] and
            config["seeds"] == [101, 202, 303], "allocation or configured grid")
    expected_cases = {(subject, rate, seed) for subject in development
                      for rate in config["noise_rates"] for seed in config["seeds"]}
    expected_units = {(n, d, subject, rate, seed) for n, d in candidates
                      for subject, rate, seed in expected_cases}
    actual_units = [(u["N"], u["D"], u["subject_key"], u["rate"], u["seed"])
                    for u in plan["units"]]
    require(len(expected_cases) == 108 and len(actual_units) == len(set(actual_units)) == 2700 and
            set(actual_units) == expected_units and
            (plan["planned"], plan["configurations"], plan["per_configuration"]) == (2700, 25, 108),
            "frozen planned units")
    return {"verdict": "PASS", "policy_sha256": sha(policy_path),
            "approval_sha256": sha(record_path), "development_subjects": 12,
            "reserved_final_subjects": 44, "configurations": 25, "planned_units": 2700}


def audit_selection(units, rows, report, policy, *, development_subjects=None,
                    expected_rates=None, expected_seeds=None, candidates=None,
                    synthetic_test_only=False):
    def require(condition, message):
        if not condition:
            raise AssertionError(message)

    require(report["policy_version"] == policy["version"], "policy version")
    require(report["policy_sha256"] == digest(Path(__file__).resolve().parents[2]/"config/stage5_revised_selection_policy.yaml"), "policy hash")
    from tools.stage5.revised_selection import load_policy
    require(policy == load_policy(), "frozen selection policy")
    base_fields = {"policy_version", "policy_sha256", "provenance", "status",
        "reasons", "selected_candidate", "near_ties", "planned_per_configuration",
        "planned_units", "expected_configurations",
        "required_groups", "minimum_completed", "minimum_common_cases",
        "eligible_configurations", "common_case_count", "common_cases",
        "common_case_sha256", "common_missing_groups", "common_missing_cases",
        "configurations", "matched_ranking",
        "exploratory_partial_coverage_common_scores", "sensitivity"}
    supplementary = {"independent_selection_audit",
                     "historical_only_not_a_parameter_decision"}
    require(base_fields <= set(report) <= base_fields | supplementary,
            "selection report structure")
    if "historical_only_not_a_parameter_decision" in report:
        require(report["historical_only_not_a_parameter_decision"] is True and
                report["provenance"].get("mode") == "historical_600_second_feasibility_only",
                "historical diagnostic marker")
    if not synthetic_test_only:
        require(all(value is not None for value in
                    (development_subjects, expected_rates, expected_seeds, candidates)),
                "official audit requires complete frozen grid")
    require((expected_rates is None) == (expected_seeds is None), "rates/seeds pair")

    planned = defaultdict(dict)
    for unit in units:
        nd = (unit["N"], unit["D"])
        case = (unit["subject_key"], unit["rate"], unit["seed"])
        require(case not in planned[nd], "duplicate planned case")
        planned[nd][case] = unit
    all_cases = set(next(iter(planned.values())))
    require(all(set(part) == all_cases for part in planned.values()), "unequal plan grids")
    if candidates is not None:
        require(len(candidates) == len({tuple(pair) for pair in candidates}),
                "duplicate frozen candidate")
        require(set(planned)=={tuple(pair) for pair in candidates},"frozen candidate grid")
    if development_subjects is not None:
        require(len(development_subjects) == len(set(development_subjects)),
                "duplicate development subject")
        require({case[0] for case in all_cases}==set(development_subjects),"development allocation only")
    if expected_rates is not None and expected_seeds is not None:
        require(len(expected_rates)==len(set(expected_rates)) and
                len(expected_seeds)==len(set(expected_seeds)), "duplicate rate or seed")
        expected={(subject,rate,seed) for subject in (development_subjects or {c[0] for c in all_cases})
                  for rate in expected_rates for seed in expected_seeds}
        require(all_cases==expected,"frozen subject/rate/seed grid")
    require(all(type(n) is int and type(d) is int and 0 <= d < n for n,d in planned),
            "candidate identity")
    by_nd = defaultdict(dict)
    for row in rows:
        nd = (row["N"], row["D"])
        case = (row["subject"], row["rate"], row["seed"])
        require(nd in planned and case in planned[nd] and case not in by_nd[nd], "unknown or duplicate result")
        require(row["outcome"] in ("completed", "timeout", "OracleExecutionTimeout", "worker_failure"), "unknown status")
        by_nd[nd][case] = row
    require(all(set(by_nd[nd]) == all_cases for nd in planned), "missing result")
    require(len(rows) == len(units), "result count")
    groups = {(case[0], case[1]) for case in all_cases}
    threshold = int((Decimal(len(all_cases))*Decimal(str(policy["minimum_completed_fraction"]))).to_integral_value(rounding=ROUND_CEILING))
    common_threshold = int((Decimal(len(all_cases))*Decimal(str(policy["minimum_common_fraction"]))).to_integral_value(rounding=ROUND_CEILING))
    valid = {nd:{case:row for case,row in by_nd[nd].items() if row["outcome"] == "completed"} for nd in planned}
    for part in valid.values():
        for row in part.values():
            require(bool(row.get("noise_sha256")), "missing completed noise provenance")
            require(type(row["query"]["SISON"]["trusted_relabelling_queries"]) is int and
                    row["query"]["SISON"]["trusted_relabelling_queries"] >= 0,
                    "invalid completed queries")
    eligible = sorted(nd for nd,part in valid.items() if len(part)>=threshold and groups <= {c[:2] for c in part})
    common = set.intersection(*(set(valid[nd]) for nd in eligible)) if eligible else set()
    for case in common:
        require(len({valid[nd][case]["noise_sha256"] for nd in eligible})==1,"matched noise provenance")
    require(report["planned_per_configuration"] == len(all_cases), "planned denominator")
    require(report["planned_units"] == len(units), "planned unit count")
    require(report["expected_configurations"] ==
            [{"N":n,"D":d} for n,d in sorted(planned)], "expected configurations")
    require(report["required_groups"] == len(groups), "required groups")
    require(report["minimum_completed"] == threshold and report["minimum_common_cases"] == common_threshold, "threshold")
    require(report["eligible_configurations"] == [{"N":n,"D":d} for n,d in eligible], "eligibility")
    require(report["common_case_count"] == len(common), "common count")
    expected_manifest = [{"subject":s,"requested_noise_rate":r,"seed":seed} for s,r,seed in sorted(common)]
    require(report["common_cases"] == expected_manifest, "common identities")
    expected_hash = hashlib.sha256(json.dumps(expected_manifest,sort_keys=True).encode()).hexdigest()
    require(report["common_case_sha256"] == expected_hash, "common hash")
    by_report = {(r["N"],r["D"]):r for r in report["configurations"]}
    require(len(by_report)==len(report["configurations"]) and set(by_report)==set(planned), "configuration reports")
    for nd in planned:
        entry=by_report[nd]
        require(set(entry)=={"N","D","planned","minimum_completed","valid_completed",
            "completion_fraction","eligible","rejection_reasons",
            "missing_subject_rate_groups","outcomes","failures_by",
            "successful_runtime","full_successful_units_noncomparable"},
            "configuration report structure")
        require(entry["valid_completed"] == len(valid[nd]) and entry["planned"] == len(all_cases), "completion count")
        require(entry["minimum_completed"] == threshold, "configuration threshold")
        require(entry["completion_fraction"] == len(valid[nd])/len(all_cases), "completion fraction")
        require(entry["eligible"] == (nd in eligible), "configuration eligibility")
        require(entry["outcomes"] == dict(Counter(row["outcome"] for row in by_nd[nd].values())), "outcome counts")
        absent=groups-{case[:2] for case in valid[nd]}
        require(entry["missing_subject_rate_groups"] ==
                [{"subject":s,"requested_noise_rate":r} for s,r in sorted(absent)],
                "subject/rate coverage")
        reasons = (["below_completion_minimum"] if len(valid[nd]) < threshold else []) + \
                  (["missing_subject_rate_coverage"] if absent else [])
        require(entry["rejection_reasons"] == reasons, "configuration rejection reasons")
        failures = [row for row in by_nd[nd].values() if row["outcome"] != "completed"]
        for field in ("subject", "requested_noise_rate", "seed", "benchmark"):
            counts = Counter(row["subject"] if field == "subject" else
                             row["rate"] if field == "requested_noise_rate" else
                             row["seed"] if field == "seed" else row["benchmark"]
                             for row in failures)
            require(entry["failures_by"][field] ==
                    {str(k): v for k,v in sorted(counts.items(),key=lambda x:str(x[0]))},
                    "failure count " + field)
        runtime = [row["runtime_seconds"] for row in valid[nd].values() if "runtime_seconds" in row]
        summary = {"count":len(runtime), "min":min(runtime),
                   "mean":mean(runtime), "max":max(runtime)} if runtime else None
        require(entry["successful_runtime"] == summary, "runtime summary")
        supplemental = ({"precision":mean(row["detection"]["precision"] for row in valid[nd].values()),
                         "recall":mean(row["detection"]["recall"] for row in valid[nd].values()),
                         "f1":mean(row["detection"]["f1"] for row in valid[nd].values()),
                         "queries":mean(row["query"]["SISON"]["trusted_relabelling_queries"]
                                        for row in valid[nd].values())} if valid[nd] else None)
        require(entry["full_successful_units_noncomparable"] == supplemental,
                "supplementary successful-unit metrics")
    enough=bool(eligible) and len(common)>=common_threshold and groups <= {c[:2] for c in common}
    missing_groups = groups - {case[:2] for case in common}
    require(report["common_missing_groups"] ==
            [{"subject":s,"requested_noise_rate":r} for s,r in sorted(missing_groups)],
            "common missing groups")
    missing_cases = [{"subject":s,"requested_noise_rate":r,"seed":seed,
                      "blocked_by":[{"N":n,"D":d} for n,d in eligible
                                    if (s,r,seed) not in valid[(n,d)]]}
                     for s,r,seed in sorted(all_cases-common)] if eligible else []
    require(report["common_missing_cases"] == missing_cases, "common missing-case blockers")
    expected_reasons = []
    if not eligible: expected_reasons.append("no_eligible_configuration")
    if eligible and len(common) < common_threshold:
        expected_reasons.append("common_case_count_below_minimum")
    if missing_groups: expected_reasons.append("common_cases_missing_subject_rate_coverage")
    require(len({(r["N"],r["D"]) for r in report["matched_ranking"]}) == len(report["matched_ranking"]),
            "duplicate ranking")
    scores=[]
    if enough:
        require(len(report["matched_ranking"]) == len(eligible), "ranking size")
        for nd in eligible:
            # Rebuild from saved decimal score representations, independently
            # of the selector's grouping and helper functions.
            metrics={}
            for metric in ("precision","recall","f1","queries"):
                subjects=defaultdict(lambda:defaultdict(list))
                for case in common:
                    row=valid[nd][case]
                    value=row["query"]["SISON"]["trusted_relabelling_queries"] if metric=="queries" else row["detection"][metric]
                    subjects[case[0]][case[1]].append(Fraction(Decimal(str(value))))
                def average(values):
                    return sum(values, Fraction()) / len(values)
                metrics[metric]=average([average([average(seed_values) for seed_values in rates.values()])
                                         for rates in subjects.values()])
            recorded=next((r for r in report["matched_ranking"] if (r["N"],r["D"])==nd),None)
            require(recorded is not None and recorded["matched_cases"]==len(common),"matched case count")
            require(set(recorded)=={"N","D","matched_cases","balanced_detection",
                                    "balanced_actual_trusted_queries",
                                    "benchmark_family_balanced_f1_sensitivity"}, "ranking fields")
            for metric in ("precision","recall","f1"):
                require(recorded["balanced_detection"][metric] == float(metrics[metric]),f"balanced {metric}")
            require(recorded["balanced_actual_trusted_queries"] == float(metrics["queries"]),"balanced queries")
            family=defaultdict(lambda:defaultdict(lambda:defaultdict(list)))
            for case in common:
                row=valid[nd][case]
                family[row["benchmark"]][case[0]][case[1]].append(row["detection"]["f1"])
            family_score=mean(mean(mean(mean(seeds) for seeds in rates.values())
                                  for rates in subjects.values()) for subjects in family.values())
            require(recorded["benchmark_family_balanced_f1_sensitivity"] == family_score,
                    "family sensitivity")
            scores.append((nd,metrics["f1"],metrics["queries"]))
        best=max(score for _,score,_ in scores)
        close=[row for row in scores if best-row[1]<=Fraction(Decimal(str(policy["near_tie_absolute_f1"])))]
        minimum=min(row[2] for row in close)
        winners=[row[0] for row in close if row[2] == minimum]
        expected={"N":winners[0][0],"D":winners[0][1]} if len(winners)==1 else None
        require(report["near_ties"]==[{"N":nd[0],"D":nd[1]} for nd,_,_ in close],"near-tie set")
        if len(winners) != 1: expected_reasons.append("unresolved_exact_tie")
    else:
        expected=None
        require(not report["matched_ranking"] and not report["near_ties"],"ranking on inadequate evidence")
        exploratory=report["exploratory_partial_coverage_common_scores"]
        require(len(exploratory)==(len(eligible) if common else 0),"exploratory scores")
        require(len({(r["N"],r["D"]) for r in exploratory}) == len(exploratory),
                "duplicate exploratory entry")
        for nd in eligible if common else []:
            entry=next((r for r in exploratory if (r["N"],r["D"])==nd),None)
            require(entry is not None and entry["valid_for_selection"] is False,"exploratory identity")
            subjects=defaultdict(lambda:defaultdict(list))
            families=defaultdict(lambda:defaultdict(lambda:defaultdict(list)))
            for case in common:
                row=valid[nd][case]
                subjects[case[0]][case[1]].append(row["detection"]["f1"])
                families[row["benchmark"]][case[0]][case[1]].append(row["detection"]["f1"])
            partial=mean(mean(mean(seeds) for seeds in rates.values()) for rates in subjects.values())
            family_partial=mean(mean(mean(mean(seeds) for seeds in rates.values())
                                     for rates in family_subjects.values()) for family_subjects in families.values())
            require(entry["partial_group_balanced_f1"] == partial,"partial score")
            require(entry["partial_group_family_balanced_f1"] == family_partial,
                    "partial family score")
            require(entry["matched_cases"] == len(common) and
                    entry["represented_subject_rate_groups"] == len({c[:2] for c in common}),
                    "exploratory coverage")
    require(report["selected_candidate"]==expected,"selected candidate")
    require(report["status"]==("CANDIDATE_FOR_RESEARCHER_REVIEW" if expected else "INCONCLUSIVE"),"decision status")
    require(report["reasons"] == expected_reasons, "decision reasons")
    require(set(report["sensitivity"]) == {str(x) for x in policy["sensitivity_completed_fractions"]},
            "sensitivity sections")
    for fraction in policy["sensitivity_completed_fractions"]:
        limit=int((Decimal(len(all_cases))*Decimal(str(fraction))).to_integral_value(rounding=ROUND_CEILING))
        alternative=sorted(nd for nd,part in valid.items() if len(part)>=limit and groups <= {c[:2] for c in part})
        other=set.intersection(*(set(valid[nd]) for nd in alternative)) if alternative else set()
        section=report["sensitivity"][str(fraction)]
        require(section == {"minimum_completed":limit,
                            "eligible":[{"N":n,"D":d} for n,d in alternative],
                            "common_case_count":len(other),
                            "common_coverage_groups":len({c[:2] for c in other})},
                "sensitivity")
    summary = {"verdict":"PASS","planned":len(units),"configurations":len(planned),
            "eligible":len(eligible),"common_cases":len(common),"primary_sufficient":enough,
            "status":report["status"]}
    if "independent_selection_audit" in report:
        require(report["independent_selection_audit"] == summary,
                "embedded independent-audit summary")
    return summary


def audit_official(report):
    """Reopen fixed frozen evidence and independently audit an official report."""
    audit_p1_approval()
    from tools.stage5.revised_selection import load_official_evidence, load_policy
    units, rows, config, development, provenance = load_official_evidence()
    require_provenance = report.get("provenance") == provenance
    if not require_provenance:
        raise AssertionError("official report evidence provenance")
    return audit_selection(units, rows, report, load_policy(),
                           development_subjects=development,
                           expected_rates=config["noise_rates"],
                           expected_seeds=config["seeds"],
                           candidates=config["ND_candidates"])

"""Synthetic matched-selection tests. No benchmark unit is run."""
import json
from copy import deepcopy
from pathlib import Path

import pytest

from string_isonoise.experiment.runner import fingerprint
from string_isonoise.stage4.common import digest
from tools.stage5.audit_revised_selection import audit_official, audit_selection
from tools.stage5.revised_selection import (ValidatedRows, load_policy, minimum_count,
                                           select, select_official, validated_rows)
from tools.stage5 import revised_timeout_900


def grid(configs=((10, 0), (20, 15)), subjects=12):
    plan=[]; rows=[]
    for n,d in configs:
        for subject in range(subjects):
            for rate in (.05,.10,.20):
                for seed in (101,202,303):
                    key=f"quixbugs:dev{subject}"
                    unit=dict(N=n,D=d,subject_key=key,rate=rate,seed=seed,
                              benchmark_type="QuixBugs",unit_output=f"/synthetic/{n}/{d}/{key}/{rate}/{seed}")
                    row=dict(N=n,D=d,subject=key,rate=rate,seed=seed,benchmark="QuixBugs",
                             outcome="completed",noise_sha256=f"noise-{key}-{rate}-{seed}",
                             detection=dict(precision=.5,recall=.5,f1=.5),
                             query={"SISON":{"trusted_relabelling_queries":4}},runtime_seconds=1)
                    plan.append(unit);rows.append(row)
    return plan,rows


def change(rows,nd,cases,outcome="timeout"):
    for row in rows:
        if (row["N"],row["D"])==nd and (row["subject"],row["rate"],row["seed"]) in cases:
            row["outcome"]=outcome


def run(plan,rows):
    report=select(plan,rows,synthetic_test_only=True)
    assert audit_selection(plan,rows,report,load_policy(),synthetic_test_only=True)["verdict"]=="PASS"
    return report


def test_count_boundary_and_historical_rule_unmodified():
    assert minimum_count(108,.9)==98
    assert minimum_count(108,.95)==103
    assert Path("tools/stage5/analyse_g2f600_pilot.py").read_text().find("eligible=all(r['outcome']=='completed' for r in units)")>=0


def test_production_selector_rejects_unvalidated_rows():
    plan,rows=grid(configs=((10,0),))
    with pytest.raises(ValueError,match="select_official"):
        select(plan,rows)


@pytest.mark.parametrize("successes,eligible",[(108,True),(105,True),(103,True),(98,True),(97,False)])
def test_completion_threshold(successes,eligible):
    plan,rows=grid(configs=((10,0),))
    failed={(f"quixbugs:dev{s}",r,seed) for s in range(12) for r in (.05,.10,.20) for seed in (101,202,303)}
    # Keep at least one seed in each of the 36 required groups.
    failed={c for c in sorted(failed) if c[2] != 101}
    change(rows,(10,0),set(sorted(failed)[:108-successes]))
    report=run(plan,rows)
    assert report["configurations"][0]["eligible"] is eligible


def test_missing_entire_subject_rate_rejected_even_at_105():
    plan,rows=grid(configs=((10,0),))
    change(rows,(10,0),{("quixbugs:dev0",.2,seed) for seed in (101,202,303)})
    report=run(plan,rows)
    assert report["configurations"][0]["valid_completed"]==105
    assert report["status"]=="INCONCLUSIVE"
    assert report["configurations"][0]["rejection_reasons"]==["missing_subject_rate_coverage"]


@pytest.mark.parametrize("failure",["timeout","OracleExecutionTimeout","worker_failure"])
def test_failure_not_counted(failure):
    plan,rows=grid(configs=((10,0),))
    change(rows,(10,0),{("quixbugs:dev0",.05,101)},failure)
    report=run(plan,rows)
    assert report["configurations"][0]["valid_completed"]==107
    assert report["configurations"][0]["outcomes"][failure]==1


def test_all_eligible_common_intersection_below_threshold_is_inconclusive():
    plan,rows=grid()
    change(rows,(10,0),{("quixbugs:dev0",.05,101),("quixbugs:dev0",.10,101),
                        ("quixbugs:dev0",.20,101),("quixbugs:dev1",.05,101),
                        ("quixbugs:dev1",.10,101),("quixbugs:dev1",.20,101)})
    change(rows,(20,15),{("quixbugs:dev2",.05,101),("quixbugs:dev2",.10,101),
                         ("quixbugs:dev2",.20,101),("quixbugs:dev3",.05,101),
                         ("quixbugs:dev3",.10,101),("quixbugs:dev3",.20,101)})
    report=run(plan,rows)
    assert len(report["eligible_configurations"])==2
    assert report["common_case_count"]==96
    assert report["status"]=="INCONCLUSIVE"
    assert "common_case_count_below_minimum" in report["reasons"]


def test_balanced_seed_rate_subject_means_and_query_near_tie():
    plan,rows=grid()
    # One group has two common seeds; the other groups have three. Its extreme
    # score must carry one group weight, not one unit weight.
    change(rows,(10,0),{("quixbugs:dev0",.05,303)})
    change(rows,(20,15),{("quixbugs:dev0",.05,303)})
    for row in rows:
        if row["N"]==10:
            row["detection"]["f1"]=1.0 if row["subject"]=="quixbugs:dev0" and row["rate"]==.05 else .5
            row["query"]["SISON"]["trusted_relabelling_queries"]=8
        else:
            row["detection"]["f1"]=.49 if row["subject"]=="quixbugs:dev0" and row["rate"]==.05 else .51
            row["query"]["SISON"]["trusted_relabelling_queries"]=2
    report=run(plan,rows)
    assert report["status"]=="CANDIDATE_FOR_RESEARCHER_REVIEW"
    assert report["selected_candidate"]=={"N":20,"D":15}
    assert report["matched_ranking"][0]["balanced_detection"]["f1"]==pytest.approx((.5*35+1)/36)
    assert report["matched_ranking"][0]["balanced_actual_trusted_queries"]==8


def test_exact_tie_and_d_zero_are_not_forced():
    plan,rows=grid()
    report=run(plan,rows)
    assert report["status"]=="INCONCLUSIVE"
    assert report["selected_candidate"] is None
    assert report["near_ties"]==[{"N":10,"D":0},{"N":20,"D":15}]


def test_mismatched_noise_and_missing_metric_rejected():
    plan,rows=grid()
    rows[-1]["noise_sha256"]="other-instance"
    with pytest.raises(ValueError,match="Mismatched injected-noise"):
        select(plan,rows,synthetic_test_only=True)
    rows[-1]["noise_sha256"]="noise-quixbugs:dev11-0.2-303"
    del rows[-1]["detection"]["f1"]
    with pytest.raises(KeyError):
        select(plan,rows,synthetic_test_only=True)


def test_receipt_gate_rejects_corruption_and_historical_as_revised(tmp_path):
    output=tmp_path/"unit";output.mkdir()
    manifest=tmp_path/"noise.json";manifest.write_text("{}")
    settings=dict(N=10,D=0,subject_key="quixbugs:dev0",rate=.05,seed=101,
                  benchmark_type="QuixBugs",oracle_execution_timeout_seconds=2,
                  unit_output=str(output))
    result=dict(settings=settings,configuration_sha256=fingerprint(settings),outcome="completed",
                algorithm_status="completed",detection=dict(precision=.5,recall=.5,f1=.5),
                query={"SISON":{"trusted_relabelling_queries":2}},runtime_seconds=1.0,
                noise_manifest=str(manifest))
    (output/"result.json").write_text(json.dumps(result))
    receipt=dict(artifacts={"result.json":digest(output/"result.json")},
                 settings_sha256=fingerprint(settings),timeout_seconds=600,
                 noise_manifest=str(manifest),noise_sha256=digest(manifest))
    (output/"receipt.json").write_text(json.dumps(receipt))
    audited=dict(N=10,D=0,subject="quixbugs:dev0",rate=.05,seed=101,
                 unit=str(output),result_sha256=digest(output/"result.json"),outcome="completed",
                 noise_sha256=digest(manifest),detection=result["detection"],
                 query=result["query"],runtime_seconds=1.0)
    hashes={("quixbugs:dev0",.05,101):digest(manifest)}
    assert len(validated_rows([settings],[audited],timeout=600,noise_hashes=hashes))==1
    with pytest.raises(Exception):
        validated_rows([settings],[audited],timeout=900,noise_hashes=hashes)
    with pytest.raises(Exception):
        validated_rows([settings],[audited],timeout=900,noise_hashes=hashes,revised=True)
    receipt["settings_sha256"]="corrupt"
    (output/"receipt.json").write_text(json.dumps(receipt))
    with pytest.raises(Exception):
        validated_rows([settings],[audited],timeout=600,noise_hashes=hashes)


def test_independent_audit_detects_falsified_ranking():
    plan,rows=grid()
    rows=[r for r in rows if (r["N"],r["D"])==(10,0)]
    plan=[u for u in plan if (u["N"],u["D"])==(10,0)]
    report=run(plan,rows)
    report["matched_ranking"][0]["balanced_detection"]["f1"]+=.1
    with pytest.raises(AssertionError,match="balanced f1"):
        audit_selection(plan,rows,report,load_policy(),synthetic_test_only=True)


def test_common_group_loss_inconclusive_even_at_98():
    plan,rows=grid()
    # Ten distinct failures, with a complete three-seed group lost only in
    # the intersection. Both candidates separately retain that group.
    failures_a={("quixbugs:dev0",.20,101)}
    failures_b={("quixbugs:dev0",.20,202),("quixbugs:dev0",.20,303)}
    other=[(f"quixbugs:dev{s}",r,101) for s in range(1,4) for r in (.05,.10,.20)]
    failures_a.update(other[:4]);failures_b.update(other[4:7])
    change(rows,(10,0),failures_a);change(rows,(20,15),failures_b)
    report=run(plan,rows)
    assert report["common_case_count"]==98
    assert report["status"]=="INCONCLUSIVE"
    assert report["common_missing_groups"]==[{"subject":"quixbugs:dev0","requested_noise_rate":.2}]


def test_highest_f1_wins_when_outside_near_tie():
    plan,rows=grid()
    for row in rows:
        row["detection"]["f1"]=.8 if row["N"]==10 else .5
        row["query"]["SISON"]["trusted_relabelling_queries"]=10 if row["N"]==10 else 1
    report=run(plan,rows)
    assert report["selected_candidate"]=={"N":10,"D":0}


def test_plan_grid_and_reserved_subject_guard():
    plan,rows=grid(configs=((10,0),),subjects=2)
    development={"quixbugs:dev0","quixbugs:dev1"}
    assert select(plan,rows,synthetic_test_only=True,development_subjects=development,
                  expected_rates=(.05,.10,.20),expected_seeds=(101,202,303))["planned_per_configuration"]==18
    with pytest.raises(ValueError,match="omits development subjects"):
        select(plan,rows,synthetic_test_only=True,development_subjects=development|{"quixbugs:reserved"})
    with pytest.raises(ValueError,match="configured subject/rate/seed grid"):
        select(plan,rows,synthetic_test_only=True,development_subjects=development,
               expected_rates=(.05,.10,.20),expected_seeds=(101,202,303,404))


def test_auditor_rejects_false_completion_and_candidate():
    plan,rows=grid(configs=((10,0),))
    report=run(plan,rows)
    report["configurations"][0]["valid_completed"]=107
    with pytest.raises(AssertionError,match="completion count"):
        audit_selection(plan,rows,report,load_policy(),synthetic_test_only=True)


def test_embedded_independent_audit_summary_is_checked():
    plan, rows = grid(configs=((10,0),), subjects=2)
    report = select(plan, rows, synthetic_test_only=True)
    summary = audit_selection(plan, rows, report, load_policy(), synthetic_test_only=True)
    report["independent_selection_audit"] = summary
    assert audit_selection(plan, rows, report, load_policy(), synthetic_test_only=True) == summary
    report["independent_selection_audit"] = {**summary, "verdict":"FAIL"}
    with pytest.raises(AssertionError, match="embedded independent-audit summary"):
        audit_selection(plan, rows, report, load_policy(), synthetic_test_only=True)


def test_official_interfaces_require_frozen_evidence_and_grid(monkeypatch):
    # Isolate Problem 1's gate after the separately tested P3 approval boundary.
    monkeypatch.setattr("string_isonoise.stage5.noise_policy.require_approved_preflight", lambda *a: {})
    plan, rows = grid(configs=((10, 0),))
    with pytest.raises(ValueError, match="select_official"):
        select(plan, ValidatedRows(rows))
    with pytest.raises(AssertionError, match="complete frozen grid"):
        audit_selection(plan, rows, select(plan, rows, synthetic_test_only=True), load_policy())
    with pytest.raises(ValueError, match="Approved frozen revised experiment evidence"):
        select_official()
    with pytest.raises(ValueError, match="Approved frozen revised experiment evidence"):
        audit_official({"verdict":"PASS"})


def test_invented_pass_package_without_approved_binding_is_rejected(tmp_path, monkeypatch):
    monkeypatch.setattr("string_isonoise.stage5.noise_policy.require_approved_preflight", lambda *a: {})
    base = tmp_path / "revised-pilot-experiment"
    base.mkdir()
    monkeypatch.setattr(revised_timeout_900, "REVISED_OUTPUT", base)
    for name in ("experiment-plan.json", "scientific-audit.json", "noise-preflight.json"):
        (base/name).write_text('{"verdict":"PASS","rows":[]}')
    (base/"selection-evidence-freeze.json").write_text(json.dumps(
        {"status":"APPROVED_SELECTION_EVIDENCE_BINDING","sha256":{}}))
    with pytest.raises(ValueError, match="approved freeze"):
        select_official()


@pytest.mark.parametrize("changed", ["subject", "rate", "seed", "candidate", "extra_subject",
                                      "extra_rate", "extra_seed", "extra_candidate", "duplicate"])
def test_complete_grid_rejects_missing_extra_or_duplicate_planned_units(changed):
    plan, rows = grid(subjects=2)
    candidates = ((10, 0), (20, 15))
    subjects = {"quixbugs:dev0", "quixbugs:dev1"}
    rates = (.05, .10, .20)
    seeds = (101, 202, 303)
    if changed == "subject":
        plan = [u for u in plan if u["subject_key"] != "quixbugs:dev1"]
    elif changed == "rate":
        plan = [u for u in plan if u["rate"] != .20]
    elif changed == "seed":
        plan = [u for u in plan if u["seed"] != 303]
    elif changed == "candidate":
        plan = [u for u in plan if u["N"] != 20]
    elif changed == "extra_subject":
        plan.append({**plan[0], "subject_key":"quixbugs:reserved"})
    elif changed == "extra_rate":
        plan.append({**plan[0], "rate":.30})
    elif changed == "extra_seed":
        plan.append({**plan[0], "seed":404})
    elif changed == "extra_candidate":
        plan.append({**plan[0], "N":30, "D":0})
    else:
        plan.append(deepcopy(plan[0]))
    with pytest.raises(ValueError):
        select(plan, rows, candidates=candidates, development_subjects=subjects,
               expected_rates=rates, expected_seeds=seeds, synthetic_test_only=True)


@pytest.mark.parametrize("missing", ["rates", "seeds"])
def test_partial_grid_fields_are_rejected(missing):
    plan, rows = grid(configs=((10, 0),), subjects=2)
    fields = {"expected_rates":(.05,.10,.20),"expected_seeds":(101,202,303)}
    del fields["expected_rates" if missing == "rates" else "expected_seeds"]
    with pytest.raises(ValueError, match="Rates and seeds"):
        select(plan, rows, synthetic_test_only=True, **fields)
    report = select(plan, rows, synthetic_test_only=True)
    with pytest.raises(AssertionError, match="rates/seeds pair"):
        audit_selection(plan, rows, report, load_policy(), synthetic_test_only=True, **fields)


def test_complete_explicit_synthetic_grid_passes_and_reserved_subject_fails():
    plan, rows = grid(subjects=2)
    kwargs = dict(candidates=((10,0),(20,15)),
                  development_subjects={"quixbugs:dev0","quixbugs:dev1"},
                  expected_rates=(.05,.10,.20),expected_seeds=(101,202,303))
    report = select(plan, rows, synthetic_test_only=True, **kwargs)
    assert audit_selection(plan, rows, report, load_policy(), **kwargs)["verdict"] == "PASS"
    kwargs["development_subjects"].add("quixbugs:reserved")
    with pytest.raises(ValueError, match="omits development subjects"):
        select(plan, rows, synthetic_test_only=True, **kwargs)


@pytest.mark.parametrize("gap,expected", [
    ("0", (20,15)), ("0.009", (20,15)), ("0.01", (20,15)),
    ("0.0100000000005", (10,0)), ("0.02", (10,0))])
def test_exact_f1_window_and_query_preference(gap, expected):
    from decimal import Decimal
    plan, rows = grid(subjects=2)
    for row in rows:
        row["detection"]["f1"] = float(Decimal("0.6") - (Decimal(gap) if row["N"] == 20 else 0))
        row["query"]["SISON"]["trusted_relabelling_queries"] = 1 if row["N"] == 20 else 2
    report = run(plan, rows)
    assert report["selected_candidate"] == {"N":expected[0],"D":expected[1]}


def test_exact_query_tie_is_inconclusive_and_order_independent():
    plan, rows = grid(subjects=2)
    for row in rows:
        row["detection"]["f1"] = .6 if row["N"] == 10 else .59
        row["query"]["SISON"]["trusted_relabelling_queries"] = 2
    first = run(plan, rows)
    second = run(list(reversed(plan)), list(reversed(rows)))
    assert first == second
    assert first["status"] == "INCONCLUSIVE"
    assert first["reasons"] == ["unresolved_exact_tie"]


def test_single_actual_query_difference_is_not_an_exact_tie():
    plan, rows = grid()
    for row in rows:
        row["detection"]["f1"] = .6
        row["query"]["SISON"]["trusted_relabelling_queries"] = 1
        if row["N"] == 20 and row["subject"] == "quixbugs:dev0" and row["rate"] == .05 and row["seed"] == 101:
            row["query"]["SISON"]["trusted_relabelling_queries"] = 2
    report = run(plan, rows)
    assert report["selected_candidate"] == {"N":10,"D":0}
    assert report["matched_ranking"][1]["balanced_actual_trusted_queries"] > 1


@pytest.mark.parametrize("field", ["planned_units", "expected_configurations",
    "required_groups", "reasons", "rejection_reasons",
    "failure_count", "runtime", "common_count", "common_hash", "sensitivity_coverage",
    "missing_group", "missing_blocker", "false_blocker", "near_tie", "selected",
    "status", "duplicate_configuration", "duplicate_ranking", "invented_pass"])
def test_independent_auditor_rejects_material_report_tampering(field):
    plan, rows = grid()
    change(rows, (10,0), {("quixbugs:dev0",.20,101)})
    change(rows, (20,15), {("quixbugs:dev0",.20,202),
                            ("quixbugs:dev0",.20,303)})
    report = select(plan, rows, synthetic_test_only=True)
    damaged = deepcopy(report)
    if field == "planned_units": damaged["planned_units"] += 1
    elif field == "expected_configurations": damaged["expected_configurations"] = []
    elif field == "required_groups": damaged["required_groups"] += 1
    elif field == "reasons": damaged["reasons"] = []
    elif field == "rejection_reasons": damaged["configurations"][0]["rejection_reasons"] = ["invented"]
    elif field == "failure_count": damaged["configurations"][0]["failures_by"]["seed"]["101"] = 99
    elif field == "runtime": damaged["configurations"][0]["successful_runtime"]["mean"] = 99
    elif field == "common_count": damaged["common_case_count"] += 1
    elif field == "common_hash": damaged["common_case_sha256"] = "invented"
    elif field == "sensitivity_coverage": damaged["sensitivity"]["0.95"]["common_coverage_groups"] = 99
    elif field == "missing_group": damaged["common_missing_groups"] = []
    elif field == "missing_blocker": damaged["common_missing_cases"][0]["blocked_by"] = []
    elif field == "false_blocker": damaged["common_missing_cases"][0]["blocked_by"].append({"N":30,"D":0})
    elif field == "near_tie": damaged["near_ties"] = [{"N":30,"D":0}]
    elif field == "selected": damaged["selected_candidate"] = {"N":10,"D":0}
    elif field == "status": damaged["status"] = "CANDIDATE_FOR_RESEARCHER_REVIEW"
    elif field == "duplicate_configuration": damaged["configurations"].append(deepcopy(damaged["configurations"][0]))
    elif field == "duplicate_ranking": damaged["matched_ranking"].append({"N":10,"D":0})
    else: damaged["verdict"] = "PASS"
    with pytest.raises(AssertionError):
        audit_selection(plan, rows, damaged, load_policy(), synthetic_test_only=True)

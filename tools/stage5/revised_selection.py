"""Proposed Stage 5 matched-case selector; never executes experimental units.

Only ``select_official`` can produce a production candidate. The pure selector
and legacy ``validated_rows`` gate are explicit synthetic/historical diagnostics.
"""
from collections import Counter, defaultdict
from decimal import Decimal, ROUND_CEILING
from fractions import Fraction
from pathlib import Path
import json
import hashlib
import math
import statistics

from string_isonoise.configuration import load_config
from string_isonoise.exceptions import ConfigurationError
from string_isonoise.experiment.audited_unit import verify as verify_receipt
from string_isonoise.stage4.common import digest, fingerprint
from tools.stage5 import revised_timeout_900

ROOT = Path(__file__).resolve().parents[2]
POLICY_PATH = ROOT / "config/stage5_revised_selection_policy.yaml"
POLICY_DOCUMENT = ROOT / "docs/STAGE5_REVISED_PARAMETER_SELECTION_POLICY.md"
P1_APPROVAL = ROOT / "docs/protocol-records/stage5-problem1-selection-approval.json"
P1_APPROVAL_STATEMENT_SHA256 = "abcd68a722489650c80a100584cc22e4ba2b64a97161fa7bbffe2e338c6ffe7f"
VALID_METRICS = ("precision", "recall", "f1")


class ValidatedRows(list):
    """Legacy diagnostic rows; this marker never authorizes official selection."""


def load_policy(path=POLICY_PATH):
    policy = load_config(Path(path))
    required = {"version": "stage5-revised-matched-selection-v1",
                "status": "approved_researcher",
                "required_coverage": "every_subject_requested_noise_rate",
                "case_identity": "subject_requested_noise_rate_seed",
                "aggregation": "equal_subject_equal_requested_rate_mean_seed",
                "primary_metric": "detection_f1",
                "near_tie_secondary": "fewer_actual_sison_trusted_queries",
                "exact_tie": "inconclusive_researcher_review",
                "sensitivity_aggregation": "equal_benchmark_family_subject_requested_rate",
                "revised_timeout_policy": "config/stage5_revised_benchmark_timeout_900.yaml"}
    numerics = ("minimum_completed_fraction", "minimum_common_fraction",
                "near_tie_absolute_f1", "sensitivity_completed_fractions")
    if set(policy) != set(required) | set(numerics) or any(policy[k] != value for k, value in required.items()):
        raise ValueError("Unreviewed revised selection policy")
    for key in ("minimum_completed_fraction", "minimum_common_fraction"):
        value=policy[key]
        if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value) or not 0<value<=1:
            raise ValueError(f"Invalid {key}")
    tolerance=policy["near_tie_absolute_f1"]
    if isinstance(tolerance,bool) or not isinstance(tolerance,(int,float)) or not math.isfinite(tolerance) or not 0<=tolerance<=1:
        raise ValueError("Invalid near-tie tolerance")
    sensitivity=policy["sensitivity_completed_fractions"]
    if not isinstance(sensitivity,list) or not sensitivity or any(isinstance(x,bool) or not isinstance(x,(int,float)) or not math.isfinite(x) or not 0<x<=1 for x in sensitivity):
        raise ValueError("Invalid sensitivity thresholds")
    if (policy["minimum_completed_fraction"] != 0.90 or
        policy["minimum_common_fraction"] != 0.90 or
        policy["near_tie_absolute_f1"] != 0.01 or
        sensitivity != [0.95]):
        raise ValueError("Revised selection thresholds differ from approved terms")
    return policy


def p1_approval_bindings():
    """Local integrity references for the scoped scientific selection decision."""
    files = {
        "policy": POLICY_PATH,
        "policy_document": POLICY_DOCUMENT,
        "development_subjects": ROOT / "config/subjects_stage5_g2f600_pilot.yaml",
        "experiment_config": ROOT / "config/pilot.yaml",
        "development_allocation": ROOT / "results/stage5/g2f600/corpus-report/clean-accepted-subjects.json",
        "historical_plan": ROOT / "results/stage5/g2f600/uncapped-pilot-preparation/experiment-plan.json",
    }
    return {name: digest(path) for name, path in files.items()}


def validate_p1_approval(record):
    """Validate P1 approval only; this never authorizes revised execution."""
    if not isinstance(record, dict) or set(record) != {
        "status", "approved_by", "source", "statement", "policy_version", "scopes", "bindings"
    }:
        raise ValueError("Invalid scoped Problem 1 approval record")
    if (record["status"] != "APPROVED_REVISED_SELECTION_POLICY" or
        record["approved_by"] != "researcher" or
        record["source"] != "direct user message in this chat" or
        not isinstance(record["statement"], str) or
        hashlib.sha256(record["statement"].encode()).hexdigest() != P1_APPROVAL_STATEMENT_SHA256 or
        record["policy_version"] != "stage5-revised-matched-selection-v1" or
        record["scopes"] != [f"P1.{number}" for number in range(1, 8)]):
        raise ValueError("Problem 1 approval scope or researcher statement is invalid")
    if load_policy(POLICY_PATH)["version"] != record["policy_version"] or \
       record["bindings"] != p1_approval_bindings():
        raise ValueError("Stale or incompatible Problem 1 approval identity")


def require_p1_approval():
    if not P1_APPROVAL.is_file():
        raise ConfigurationError("PENDING_P1_RESEARCHER_APPROVAL: scoped selection record is absent")
    try:
        validate_p1_approval(json.loads(P1_APPROVAL.read_text()))
    except (OSError, ValueError, TypeError, KeyError) as exc:
        raise ConfigurationError("Invalid or stale scoped Problem 1 approval record") from exc
    return {"p1_approval_sha256": digest(P1_APPROVAL)}


def minimum_count(total, fraction):
    if total <= 0 or not 0 < fraction <= 1:
        raise ValueError("Invalid planned count or completion fraction")
    return int((Decimal(total) * Decimal(str(fraction))).to_integral_value(rounding=ROUND_CEILING))


def case_of(row):
    return (row["subject_key"] if "subject_key" in row else row["subject"], row["rate"], row["seed"])


def nd_of(row):
    return (row["N"], row["D"])


def case_json(case):
    return {"subject": case[0], "requested_noise_rate": case[1], "seed": case[2]}


def validate_plan(units, candidates=None, development_subjects=None,
                  expected_rates=None, expected_seeds=None):
    if (expected_rates is None) != (expected_seeds is None):
        raise ValueError("Rates and seeds must be supplied together")
    if not units:
        raise ValueError("Empty frozen experiment plan")
    matrix = defaultdict(dict)
    for unit in units:
        nd, case = nd_of(unit), case_of(unit)
        if not (type(nd[0]) is int and type(nd[1]) is int and 0 <= nd[1] < nd[0]):
            raise ValueError("Invalid N/D candidate")
        if case in matrix[nd]:
            raise ValueError("Duplicate planned case")
        if development_subjects is not None and case[0] not in development_subjects:
            raise ValueError("Reserved-final or unknown subject in plan")
        matrix[nd][case] = unit
    if candidates is not None and set(matrix) != {tuple(pair) for pair in candidates}:
        raise ValueError("Plan N/D grid differs from frozen candidate set")
    planned_cases = set(next(iter(matrix.values())))
    if any(set(part) != planned_cases for part in matrix.values()):
        raise ValueError("Configurations have different planned case identities")
    groups = {(subject, rate) for subject, rate, _ in planned_cases}
    if development_subjects is not None and {c[0] for c in planned_cases} != set(development_subjects):
        raise ValueError("Frozen plan omits development subjects")
    if expected_rates is not None and expected_seeds is not None:
        expected_cases={(subject, rate, seed) for subject in (development_subjects or {c[0] for c in planned_cases})
                        for rate in expected_rates for seed in expected_seeds}
        if planned_cases != expected_cases:
            raise ValueError("Frozen plan differs from configured subject/rate/seed grid")
    return matrix, planned_cases, groups


def _finite_number(value, name, lower=0, upper=None):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < lower or (upper is not None and value > upper):
        raise ValueError(f"Invalid {name}")


def validated_rows(units, audit_rows, *, timeout, noise_hashes, revised=False,
                   candidates=None, development_subjects=None,
                   expected_rates=None, expected_seeds=None):
    """Legacy diagnostic receipt gate; caller rows are not an official audit.

    ``noise_hashes`` maps each frozen case to its independently preflighted
    manifest SHA-256 when used by the historical feasibility command. No
    failure is promoted to a completion. Official selection reopens and
    independently reconstructs its own audit package.
    """
    matrix, cases, _ = validate_plan(units, candidates, development_subjects,
                                     expected_rates, expected_seeds)
    if timeout != (900 if revised else 600):
        raise ValueError("Receipt timeout differs from selected experiment protocol")
    if len(audit_rows) != len(units) or set(noise_hashes) != cases:
        raise ValueError("Audit or noise preflight does not cover the frozen plan")
    expected = {(nd, case): unit for nd, part in matrix.items() for case, unit in part.items()}
    seen = set(); checked = []
    for audited in audit_rows:
        nd, case = nd_of(audited), case_of(audited)
        key = (nd, case)
        if key not in expected or key in seen:
            raise ValueError("Unknown or duplicate audited unit")
        seen.add(key); unit = expected[key]
        if audited.get("unit") != unit.get("unit_output"):
            raise ValueError("Audited unit output differs from frozen plan")
        if revised:
            revised_timeout_900.check_revised_settings(unit, revised_timeout_900.load_policy())
        elif unit.get("whole_unit_timeout_seconds") not in (None, 600):
            raise ValueError("Historical feasibility requires original 600-second identities")
        if not revised and (unit.get("oracle_execution_timeout_seconds") != 2 or
                            (unit.get("benchmark_type") != "QuixBugs" and unit.get("c_kill_grace_seconds") != 2)):
            raise ValueError("Changed individual executable watchdog")
        result = verify_receipt(Path(unit["unit_output"]), unit, timeout)
        if result.get("outcome") != audited.get("outcome") or digest(Path(unit["unit_output"]) / "result.json") != audited.get("result_sha256"):
            raise ValueError("Result differs from scientific independent audit")
        if result["outcome"] == "completed":
            if result.get("algorithm_status") != "completed":
                raise ValueError("Incomplete algorithm reported as completed")
            if audited.get("noise_sha256") != noise_hashes[case] or digest(result["noise_manifest"]) != noise_hashes[case]:
                raise ValueError("Mismatched frozen noise instance")
            for metric in VALID_METRICS:
                _finite_number(audited["detection"][metric], metric, upper=1)
                if audited["detection"][metric] != result["detection"][metric]:
                    raise ValueError("Scientific metric differs from saved result")
            qr = audited["query"]["SISON"]["trusted_relabelling_queries"]
            if type(qr) is not int or qr < 0 or qr != result["query"]["SISON"]["trusted_relabelling_queries"]:
                raise ValueError("Invalid actual trusted-query count")
            _finite_number(audited["runtime_seconds"], "runtime")
            if audited["runtime_seconds"] != result["runtime_seconds"]:
                raise ValueError("Runtime differs from saved result")
        checked.append({**audited, "subject": case[0], "benchmark": unit["benchmark_type"],
                        "noise_sha256": noise_hashes[case] if result["outcome"] == "completed" else None})
    if seen != set(expected):
        raise ValueError("Unaccounted frozen units")
    return ValidatedRows(checked)


def _balanced(rows_by_case, cases, metric):
    by_subject = defaultdict(lambda: defaultdict(list))
    for case in cases:
        row = rows_by_case[case]
        value = row["query"]["SISON"]["trusted_relabelling_queries"] if metric == "queries" else row["detection"][metric]
        by_subject[case[0]][case[1]].append(value)
    return statistics.mean(statistics.mean(statistics.mean(values) for values in rates.values())
                           for rates in by_subject.values())


def _exact_balanced(rows_by_case, cases, metric):
    """Equal group weights using the decimal representation saved in JSON.

    Each binary float is converted through its shortest round-trip decimal
    spelling; no score is rounded or given an eligibility tolerance.
    """
    grouped = defaultdict(lambda: defaultdict(list))
    for case in cases:
        row = rows_by_case[case]
        value = (row["query"]["SISON"]["trusted_relabelling_queries"]
                 if metric == "queries" else row["detection"][metric])
        grouped[case[0]][case[1]].append(Fraction(Decimal(str(value))))
    def average(values):
        return sum(values, Fraction()) / len(values)
    return average([average([average(seeds) for seeds in rates.values()])
                    for rates in grouped.values()])


def _family_balanced(rows_by_case, cases, metric):
    by_family = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
    for case in cases:
        row = rows_by_case[case]
        value = row["query"]["SISON"]["trusted_relabelling_queries"] if metric == "queries" else row["detection"][metric]
        by_family[row["benchmark"]][case[0]][case[1]].append(value)
    return statistics.mean(statistics.mean(statistics.mean(statistics.mean(values) for values in rates.values())
                                          for rates in subjects.values()) for subjects in by_family.values())


def select(units, rows, policy=None, *, candidates=None, development_subjects=None,
           expected_rates=None, expected_seeds=None, provenance=None,
           synthetic_test_only=False, historical_diagnostic_only=False):
    """Pure diagnostic calculation; production callers use select_official."""
    policy = load_policy() if policy is None else policy
    if policy != load_policy():
        raise ValueError("Unknown selection policy")
    if not synthetic_test_only and not historical_diagnostic_only:
        raise ValueError("Official selection requires select_official()")
    if historical_diagnostic_only and not isinstance(rows, ValidatedRows):
        raise ValueError("Historical diagnostic requires receipt-validated rows")
    matrix, planned_cases, groups = validate_plan(units, candidates, development_subjects,
                                                 expected_rates, expected_seeds)
    lookup = {}
    expected_keys = {(n, c) for n, part in matrix.items() for c in part}
    for row in rows:
        key = (nd_of(row), case_of(row))
        if key not in expected_keys or key in lookup:
            raise ValueError("Unexpected or duplicate outcome")
        if row.get("outcome") not in ("completed", "timeout", "OracleExecutionTimeout", "worker_failure"):
            raise ValueError("Unknown or unfinished outcome")
        lookup[key] = row
    if len(lookup) != len(units):
        raise ValueError("Missing terminal outcome")
    counts = {}; valid = {}; candidates_report = []
    required = minimum_count(len(planned_cases), policy["minimum_completed_fraction"])
    for nd in sorted(matrix):
        part = {case: lookup[(nd, case)] for case in planned_cases}
        done = {case: row for case, row in part.items() if row["outcome"] == "completed"}
        for case, row in done.items():
            if not row.get("noise_sha256"):
                raise ValueError("Completed case lacks validated noise provenance")
            for metric in VALID_METRICS:
                _finite_number(row["detection"][metric], metric, upper=1)
            qr = row["query"]["SISON"]["trusted_relabelling_queries"]
            if type(qr) is not int or qr < 0:
                raise ValueError("Invalid actual queries")
        valid[nd] = done
        missing_groups = sorted(groups - {case[:2] for case in done})
        eligible = len(done) >= required and not missing_groups
        outcomes = Counter(row["outcome"] for row in part.values())
        failure = [row for row in part.values() if row["outcome"] != "completed"]
        breakdown = {field: {str(value): count for value, count in sorted(Counter(
            (row["subject"] if field == "subject" else row["rate"] if field == "requested_noise_rate" else row["seed"] if field == "seed" else row["benchmark"])
            for row in failure).items(), key=lambda item: str(item[0]))}
            for field in ("subject", "requested_noise_rate", "seed", "benchmark")}
        runtimes = [row["runtime_seconds"] for row in done.values() if "runtime_seconds" in row]
        report = dict(N=nd[0], D=nd[1], planned=len(planned_cases), minimum_completed=required,
                      valid_completed=len(done), completion_fraction=len(done)/len(planned_cases),
                      eligible=eligible, rejection_reasons=(["below_completion_minimum"] if len(done)<required else [])+
                      (["missing_subject_rate_coverage"] if missing_groups else []),
                      missing_subject_rate_groups=[{"subject": s, "requested_noise_rate": r} for s,r in missing_groups],
                      outcomes=dict(outcomes), failures_by=breakdown,
                      successful_runtime=dict(count=len(runtimes), min=min(runtimes), mean=statistics.mean(runtimes), max=max(runtimes)) if runtimes else None,
                      full_successful_units_noncomparable=dict(
                          precision=statistics.mean(r["detection"]["precision"] for r in done.values()),
                          recall=statistics.mean(r["detection"]["recall"] for r in done.values()),
                          f1=statistics.mean(r["detection"]["f1"] for r in done.values()),
                          queries=statistics.mean(r["query"]["SISON"]["trusted_relabelling_queries"] for r in done.values())) if done else None)
        candidates_report.append(report); counts[nd] = eligible
    eligible = [nd for nd in sorted(matrix) if counts[nd]]
    common = set.intersection(*(set(valid[nd]) for nd in eligible)) if eligible else set()
    # The same injected-noise instance must underlie every matched observation.
    for case in common:
        if len({valid[nd][case]["noise_sha256"] for nd in eligible}) != 1:
            raise ValueError("Mismatched injected-noise manifest among matched cases")
    common_missing = sorted(groups - {case[:2] for case in common})
    common_minimum = minimum_count(len(planned_cases), policy["minimum_common_fraction"])
    sufficient = bool(eligible) and len(common) >= common_minimum and not common_missing
    ranking = []; selected = None; near_ties = []; reasons = []
    if not eligible: reasons.append("no_eligible_configuration")
    if eligible and len(common) < common_minimum: reasons.append("common_case_count_below_minimum")
    if common_missing: reasons.append("common_cases_missing_subject_rate_coverage")
    exploratory = []
    if eligible and common and not sufficient:
        # Diagnostic only: averaging the represented groups omits at least one
        # required group or misses the common-count threshold. Never rank it.
        for nd in eligible:
            exploratory.append(dict(N=nd[0],D=nd[1],matched_cases=len(common),
                represented_subject_rate_groups=len({c[:2] for c in common}),
                partial_group_balanced_f1=_balanced(valid[nd],common,"f1"),
                partial_group_family_balanced_f1=_family_balanced(valid[nd],common,"f1"),
                valid_for_selection=False))
    if sufficient:
        for nd in eligible:
            exact_score = {name: _exact_balanced(valid[nd], common, name)
                           for name in (*VALID_METRICS,"queries")}
            score = {name: float(value) for name, value in exact_score.items()}
            family = _family_balanced(valid[nd], common, "f1")
            ranking.append(dict(N=nd[0],D=nd[1],matched_cases=len(common),
                                balanced_detection= {key:score[key] for key in VALID_METRICS},
                                balanced_actual_trusted_queries=score["queries"],
                                benchmark_family_balanced_f1_sensitivity=family))
        exact = {nd: {name: _exact_balanced(valid[nd], common, name)
                      for name in ("f1", "queries")} for nd in eligible}
        best = max(value["f1"] for value in exact.values())
        window = Fraction(Decimal(str(policy["near_tie_absolute_f1"])))
        near_ties = [dict(N=n,D=d) for n,d in eligible if best-exact[(n,d)]["f1"] <= window]
        minimum_queries = min(exact[(r["N"],r["D"])]["queries"] for r in near_ties)
        winners = [row for row in ranking if {"N":row["N"],"D":row["D"]} in near_ties
                   and exact[(row["N"],row["D"])]["queries"] == minimum_queries]
        if len(winners) == 1: selected = {"N":winners[0]["N"],"D":winners[0]["D"]}
        else: reasons.append("unresolved_exact_tie")
    sensitivity = {}
    for fraction in policy["sensitivity_completed_fractions"]:
        threshold = minimum_count(len(planned_cases), fraction)
        alt = [nd for nd in sorted(matrix) if len(valid[nd])>=threshold and not (groups-{c[:2] for c in valid[nd]})]
        alt_common = set.intersection(*(set(valid[nd]) for nd in alt)) if alt else set()
        sensitivity[str(fraction)] = dict(minimum_completed=threshold,
            eligible=[{"N":n,"D":d} for n,d in alt],common_case_count=len(alt_common),
            common_coverage_groups=len({c[:2] for c in alt_common}))
    return dict(policy_version=policy["version"],policy_sha256=digest(POLICY_PATH),
                provenance=provenance or {},status="CANDIDATE_FOR_RESEARCHER_REVIEW" if selected else "INCONCLUSIVE",
                reasons=reasons,selected_candidate=selected,near_ties=near_ties,
                planned_units=len(units),
                expected_configurations=[{"N":n,"D":d} for n,d in sorted(matrix)],
                planned_per_configuration=len(planned_cases),required_groups=len(groups),
                minimum_completed=required,minimum_common_cases=common_minimum,
                eligible_configurations=[{"N":n,"D":d} for n,d in eligible],
                common_case_count=len(common),common_cases=[case_json(c) for c in sorted(common)],
                common_case_sha256=fingerprint([case_json(c) for c in sorted(common)]),
                common_missing_groups=[{"subject":s,"requested_noise_rate":r} for s,r in common_missing],
                common_missing_cases=[{**case_json(c), "blocked_by":
                    [{"N":n,"D":d} for n,d in eligible if c not in valid[(n,d)]]}
                    for c in sorted(planned_cases-common)] if eligible else [],
                configurations=candidates_report,matched_ranking=ranking,
                exploratory_partial_coverage_common_scores=exploratory,
                sensitivity=sensitivity)


def load_official_evidence():
    """Reconstruct selection evidence from the fixed revised experiment namespace.

    The local freeze is an integrity reference, not a signature or proof of
    authorship. No caller-supplied audit rows or validation marker are used.
    This path is intentionally unavailable until a revised protocol is frozen.
    """
    require_p1_approval()
    from tools.stage5.audit_revised_timeout_900 import scientific_auditor
    from string_isonoise.stage5.noise_policy import require_approved_preflight
    noise_policy_provenance = require_approved_preflight()
    base = revised_timeout_900.REVISED_OUTPUT
    freeze_path = base / "selection-evidence-freeze.json"
    plan_path = base / "experiment-plan.json"
    audit_path = base / "scientific-audit.json"
    noise_path = base / "noise-preflight.json"
    allocation_path = ROOT / "results/stage5/g2f600/corpus-report/clean-accepted-subjects.json"
    subjects_path = revised_timeout_900.HISTORICAL_SUBJECTS
    config_path = ROOT / "config/pilot.yaml"
    adapter_path = ROOT / "tools/stage5/audit_revised_timeout_900.py"
    auditor_path = ROOT / "tools/stage5/audit_g2f600_pilot.py"
    if not freeze_path.is_file():
        raise ValueError("Approved frozen revised experiment evidence is absent")
    freeze = json.loads(freeze_path.read_text())
    sources = {"plan": plan_path, "audit": audit_path, "noise_preflight": noise_path,
               "allocation": allocation_path, "subjects_config": subjects_path,
               "config": config_path,
               "selection_policy": POLICY_PATH,
               "timeout_policy": revised_timeout_900.POLICY_PATH,
               "subject_timeout_overrides": revised_timeout_900.REVISED_SUBJECT_OVERRIDES,
               "scientific_auditor": auditor_path, "audit_adapter": adapter_path}
    if freeze.get("status") != "APPROVED_SELECTION_EVIDENCE_BINDING" or \
       freeze.get("sha256") != {name: digest(path) for name, path in sources.items()}:
        raise ValueError("Revised evidence does not match approved freeze")
    if type(freeze.get("protocol_version")) is not str or not freeze["protocol_version"]:
        raise ValueError("Missing frozen revised scientific protocol identity")
    revised_timeout_900.load_policy()
    plan = json.loads(plan_path.read_text())
    audit = json.loads(audit_path.read_text())
    preflight = json.loads(noise_path.read_text())
    allocation = json.loads(allocation_path.read_text())
    config = load_config(config_path)
    subject_config = load_config(subjects_path)
    revised_timeout_900.load_subject_overrides(subject_config)
    development = {r["benchmark"] + ":" + r["subject_id"] for r in allocation["subjects"]
                   if r["allocation"] == "development"}
    reserved = {r["benchmark"] + ":" + r["subject_id"] for r in allocation["subjects"]
                if r["allocation"] == "reserved_final"}
    if len(development) != 12 or len(reserved) != 44 or development & reserved or \
       set(subject_config["pilot_subjects"]) != development or \
       set(subject_config["final_subjects"]) != reserved or \
       len(config["ND_candidates"]) != 25 or len({tuple(x) for x in config["ND_candidates"]}) != 25 or \
       config["noise_rates"] != [0.05, 0.1, 0.2] or config["seeds"] != [101, 202, 303]:
        raise ValueError("Authoritative allocation or grid differs from reviewed design")
    units = plan["units"]
    matrix, cases, _ = validate_plan(units, config["ND_candidates"], development,
                                     config["noise_rates"], config["seeds"])
    if len(cases) != 108 or len(units) != 2700 or \
       (plan.get("planned"), plan.get("configurations"), plan.get("per_configuration")) != (2700, 25, 108):
        raise ValueError("Revised plan totals differ from complete frozen grid")
    if freeze["protocol_version"] != revised_timeout_900.load_policy()["protocol_version"] or \
       any(u["subject_key"] in reserved or u.get("protocol_version") != freeze["protocol_version"]
           for u in units):
        raise ValueError("Reserved subject or wrong scientific protocol in revised plan")
    if (audit.get("verdict"), audit.get("planned"), audit.get("checked"), audit.get("noise_instances")) != ("PASS", 2700, 2700, 108) or \
       audit.get("auditor_sha256") != digest(auditor_path) or \
       audit.get("source_sha256") != freeze.get("source_sha256") or \
       any(u.get("source_sha256") != audit["source_sha256"] for u in units):
        raise ValueError("Scientific audit identity or completeness mismatch")
    if preflight.get("verdict") != "PASS" or preflight.get("instances") != len(cases):
        raise ValueError("Incomplete noise preflight")
    noise_hashes = {}; noise_paths = {}
    for item in preflight["rows"]:
        case = (item["subject"], item["rate"], item["seed"])
        path = Path(item["path"])
        if case not in cases or case in noise_hashes or \
           not path.resolve().is_relative_to((base / "noise-manifests").resolve()) or \
           digest(path) != item["sha256"]:
            raise ValueError("Mismatched, duplicate or unexpected noise preflight")
        noise_hashes[case] = item["sha256"]
        noise_paths[case] = path
    if set(noise_hashes) != cases:
        raise ValueError("Noise preflight omits frozen cases")
    supplied = {}
    expected_keys = {(nd, case) for nd, part in matrix.items() for case in part}
    for row in audit["rows"]:
        key = (nd_of(row), case_of(row))
        if key not in expected_keys or key in supplied:
            raise ValueError("Duplicate or unexpected scientific audit unit")
        supplied[key] = row
    if len(supplied) != len(units):
        raise ValueError("Scientific audit omits frozen units")
    auditor = scientific_auditor(protocol_version=freeze["protocol_version"])
    paired, recovery_cache, training_cache = {}, {}, {}
    reconstructed = []
    for unit in units:
        revised_timeout_900.check_revised_settings(unit, revised_timeout_900.load_policy())
        row = auditor.audit_unit(unit, paired, recovery_cache, training_cache)
        key = (nd_of(unit), case_of(unit))
        if row != supplied[key]:
            raise ValueError("Scientific audit row differs from independent reconstruction")
        if row["outcome"] == "completed":
            result = json.loads((Path(unit["unit_output"]) / "result.json").read_text())
            if row["noise_sha256"] != noise_hashes[case_of(unit)] or \
               Path(result["noise_manifest"]).resolve() != noise_paths[case_of(unit)].resolve():
                raise ValueError("Scientific audit noise differs from preflight")
        reconstructed.append(row)
    if dict(Counter(row["outcome"] for row in reconstructed)) != audit.get("outcomes"):
        raise ValueError("Scientific audit outcome summary mismatch")
    rows = validated_rows(units, reconstructed, timeout=900, revised=True,
                          noise_hashes=noise_hashes, candidates=config["ND_candidates"],
                          development_subjects=development,
                          expected_rates=config["noise_rates"], expected_seeds=config["seeds"])
    return units, rows, config, development, {"mode": "verified_revised_900_second", **noise_policy_provenance,
        **{name + "_sha256": digest(path) for name, path in sources.items()}}


def select_official():
    """Only production selection entry point; loads and reaudits evidence itself."""
    units, rows, config, development, provenance = load_official_evidence()
    return select(units, rows, candidates=config["ND_candidates"],
                  development_subjects=development, expected_rates=config["noise_rates"],
                  expected_seeds=config["seeds"], provenance=provenance,
                  historical_diagnostic_only=True)

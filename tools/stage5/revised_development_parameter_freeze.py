"""Create-only, development-only freeze of the verified revised Stage 5 choice.

This is a postrun evidence binding. It neither selects parameters nor grants
permission to execute the historical or reserved-final experiment runner.
"""

import argparse
from collections import defaultdict
from copy import deepcopy
from decimal import Decimal
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import statistics
import tempfile

from string_isonoise.configuration import load_config
from string_isonoise.exceptions import ConfigurationError
from string_isonoise.stage4.common import digest
from tools.stage5 import postrun_analysis as postrun
from tools.stage5 import postrun_selection_optimized as optimized
from tools.stage5 import postrun_selection_report as report_writer
from tools.stage5 import revised_selection


ROOT = postrun.ROOT
BASE = postrun.BASE
OUTPUT = BASE / "development-parameter-freeze.json"
APPROVAL = ROOT / "docs/protocol-records/stage5-revised-development-parameter-freeze-approval.json"
REPORT = BASE / "selection-report.json"
AUDIT = BASE / "scientific-audit.json"
PLAN = BASE / "experiment-plan.json"
SUBJECTS = ROOT / "config/subjects_stage5_g2f600_pilot.yaml"
POLICY = revised_selection.POLICY_PATH

EXPECTED = {
    "selection_report_sha256": "030dfa79f9bd9ba15c80d76ae0851d46bd646b77ace22b7c60e6a59620c704db",
    "scientific_audit_sha256": "94235cd21edf5aa2fe07aff347336b565172c31e1460e9cdb6aafbb71fa829f8",
    "selection_evidence_freeze_sha256": "086bd114737181465fc424d7cbb8969b4cab958d131332c9737589d1c73685f6",
    "selection_policy_sha256": "357374fddaa7540247d2bdac338da0eb84e563eda08c6231f8c3cb5b02c8ead1",
    "scientific_source_identity": "a14e42ca6dffc19abd9e537642ba1c6daa6fb99fea24b66aa14824e9a170567d",
    "optimized_code_sha256": "66836dc294e68ec2697268ef43f7b344953dca913607cc8a8eeacf9005a60a9b",
    "optimized_approval_sha256": "dfd06fd6d937b40027826f6f5bef992934d81a4bd4a8fcbd5333df9cf190bfae",
}
SELECTED = {"N": 30, "D": 22}
SELECTED_F1 = 0.6358534676065858
SELECTED_QUERIES = 6.138888888888889
CAUTIONS = {
    "selected_zero_detection_f1_units": 24,
    "selected_sison_one_class_recovery_collapses": 5,
    "identical_subject_f1_vector_group_sizes": [5, 3],
    "checksum_subjects_with_collapsed_realized_rates": 5,
    "supplementary_family_weighting_top_candidate": {"N": 10, "D": 7},
    "supplementary_family_weighting_differs_from_primary": True,
}
FIELDS = (
    "schema_version", "status", "scope", "protocol_version", "parameters",
    "balanced_detection_f1", "balanced_actual_trusted_queries", "cautions",
    "bindings", "researcher_approval_sha256",
)
CONTRACT = {
    "schema_version": 1,
    "output": "results/stage5/g2f600/revised-benchmark-timeout-pilot/development-parameter-freeze.json",
    "approval": "docs/protocol-records/stage5-revised-development-parameter-freeze-approval.json",
    "fields": list(FIELDS),
    "scope": "revised_stage5_development_selected_parameters_only",
    "status": "FROZEN_REVISED_STAGE5_DEVELOPMENT_SELECTED_ND",
    "validation": "production selection bindings plus independent arithmetic from persisted scientific-audit rows",
    "publication": "same-directory staging, fsync, atomic create-only hard link; retain staging on failure",
    "encoding": "UTF-8 JSON, sorted keys, two-space indentation, final newline",
    "excludes": ["historical_selection", "reserved_final_evaluation", "final_runner_authorization"],
}


def contract_sha256():
    encoded = json.dumps(CONTRACT, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    return hashlib.sha256(encoded).hexdigest()


def _regular_json(path):
    if path.is_symlink() or not path.is_file():
        raise ConfigurationError(f"Missing or unsafe frozen evidence: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def _mean(values):
    values = list(values)
    if not values:
        raise ConfigurationError("Empty scientific aggregation group")
    return sum(values, Fraction()) / len(values)


def verify_decision_evidence(report, audit, plan, subjects, policy):
    """Recalculate decision arithmetic from saved rows; never reconstruct units."""
    if (set(report) != set(report_writer.REPORT_FIELDS) or
            report.get("status") != "CANDIDATE_FOR_RESEARCHER_REVIEW" or
            report.get("selected_candidate") != SELECTED or report.get("reasons") != [] or
            report.get("policy_sha256") != EXPECTED["selection_policy_sha256"] or
            report.get("policy_version") != policy["version"] or
            policy != revised_selection.load_policy()):
        raise ConfigurationError("Selection report or approved policy changed")
    development = set(subjects["pilot_subjects"])
    reserved = set(subjects["final_subjects"])
    candidates = {(u["N"], u["D"]) for u in plan["units"]}
    planned = [(u["N"], u["D"], u["subject_key"], u["rate"], u["seed"])
               for u in plan["units"]]
    actual = [(r["N"], r["D"], r["subject"], r["rate"], r["seed"])
              for r in audit["rows"]]
    if (len(development) != 12 or len(reserved) != 44 or development & reserved or
            len(candidates) != 25 or len(planned) != len(set(planned)) != 2700 or
            len(actual) != len(set(actual)) != 2700 or set(actual) != set(planned) or
            audit.get("verdict") != "PASS" or audit.get("outcomes") != {"completed": 2700} or
            any(r["outcome"] != "completed" for r in audit["rows"]) or
            {r["subject"] for r in audit["rows"]} != development or
            {r["rate"] for r in audit["rows"]} != {0.05, 0.10, 0.20} or
            {r["seed"] for r in audit["rows"]} != {101, 202, 303}):
        raise ConfigurationError("Scientific audit differs from frozen development grid")
    cases = {(s, rate, seed) for s in development
             for rate in (0.05, 0.10, 0.20) for seed in (101, 202, 303)}
    by_candidate = defaultdict(dict)
    for row in audit["rows"]:
        by_candidate[(row["N"], row["D"])][(row["subject"], row["rate"], row["seed"])] = row
    if (set(by_candidate) != candidates or
            any(set(part) != cases for part in by_candidate.values()) or
            report["planned_units"] != 2700 or report["planned_per_configuration"] != 108 or
            report["common_case_count"] != 108 or report["required_groups"] != 36 or
            len(report["eligible_configurations"]) != 25 or
            {(x["N"], x["D"]) for x in report["eligible_configurations"]} != candidates or
            report["common_missing_cases"] or report["common_missing_groups"]):
        raise ConfigurationError("Selection coverage or eligibility changed")

    def balanced(nd, field, one_subject=None):
        members = [one_subject] if one_subject is not None else sorted(development)
        return _mean(_mean(_mean(Fraction(Decimal(str(
            by_candidate[nd][(subject, rate, seed)]["query"]["SISON"]["trusted_relabelling_queries"]
            if field == "queries" else
            by_candidate[nd][(subject, rate, seed)]["detection"][field])))
            for seed in (101, 202, 303)) for rate in (0.05, 0.10, 0.20))
            for subject in members)

    exact = {nd: (balanced(nd, "f1"), balanced(nd, "queries")) for nd in candidates}
    ranking = {(row["N"], row["D"]): row for row in report["matched_ranking"]}
    if (len(ranking) != len(report["matched_ranking"]) or set(ranking) != candidates or
            any(ranking[nd]["matched_cases"] != 108 or
                ranking[nd]["balanced_detection"]["f1"] != float(exact[nd][0]) or
                ranking[nd]["balanced_actual_trusted_queries"] != float(exact[nd][1])
                for nd in candidates)):
        raise ConfigurationError("Reported balanced F1 or query evidence differs")
    best = max(value[0] for value in exact.values())
    window = Fraction(Decimal(str(policy["near_tie_absolute_f1"])))
    near = sorted(nd for nd in candidates if best - exact[nd][0] <= window)
    minimum_queries = min(exact[nd][1] for nd in near)
    winners = [nd for nd in near if exact[nd][1] == minimum_queries]
    if (report["near_ties"] != [{"N": n, "D": d} for n, d in near] or
            len(winners) != 1 or winners[0] != (30, 22) or
            float(exact[(30, 22)][0]) != SELECTED_F1 or
            float(exact[(30, 22)][1]) != SELECTED_QUERIES):
        raise ConfigurationError("Frozen near-tie or trusted-query decision differs")
    selected_rows = list(by_candidate[(30, 22)].values())
    subject_vectors = defaultdict(list)
    for subject in sorted(development):
        subject_vectors[tuple(balanced(nd, "f1", subject) for nd in sorted(candidates))].append(subject)
    group_sizes = sorted((len(group) for group in subject_vectors.values() if len(group) > 1), reverse=True)
    checksum = [subject for subject in development if subject.startswith("introclass:checksum/")]
    collapsed = sum(all(by_candidate[(30, 22)][(subject, rate, seed)]["realized_eligible_rate"] == 0.25
                        for rate in (0.05, 0.10, 0.20) for seed in (101, 202, 303))
                    for subject in checksum)
    family_top = max(candidates, key=lambda nd: ranking[nd]["benchmark_family_balanced_f1_sensitivity"])
    cautions = {
        "selected_zero_detection_f1_units": sum(r["detection"]["f1"] == 0 for r in selected_rows),
        "selected_sison_one_class_recovery_collapses": sum(
            r["recovery"]["SISON"]["one_class_collapse"] is True for r in selected_rows),
        "identical_subject_f1_vector_group_sizes": group_sizes,
        "checksum_subjects_with_collapsed_realized_rates": collapsed,
        "supplementary_family_weighting_top_candidate": {"N": family_top[0], "D": family_top[1]},
        "supplementary_family_weighting_differs_from_primary": family_top != (30, 22),
    }
    if cautions != CAUTIONS:
        raise ConfigurationError("Documented scientific interpretation cautions changed")
    return cautions


def _require_output_identity():
    if (OUTPUT != ROOT / CONTRACT["output"] or OUTPUT.parent != BASE or
            APPROVAL != ROOT / CONTRACT["approval"] or
            OUTPUT.parent.is_symlink() or not OUTPUT.parent.is_dir()):
        raise ConfigurationError("Development freeze output differs from reviewed contract")


def current_bindings():
    """Require all existing production gates, then bind the saved decision."""
    report_writer._require_unoptimized_single_thread()
    _require_output_identity()
    prior = optimized.require_approval()
    found = {
        "selection_report_sha256": digest(REPORT),
        "scientific_audit_sha256": digest(AUDIT),
        "selection_evidence_freeze_sha256": digest(postrun.SELECTION_FREEZE),
        "selection_policy_sha256": digest(POLICY),
        "scientific_source_identity": prior["scientific_source_identity"],
        "optimized_code_sha256": digest(Path(optimized.__file__)),
        "optimized_approval_sha256": digest(optimized.APPROVAL),
    }
    if found != EXPECTED or any(prior[key] != found[key] for key in (
            "scientific_audit_sha256", "selection_evidence_freeze_sha256",
            "selection_policy_sha256", "scientific_source_identity", "optimized_code_sha256")):
        raise ConfigurationError("Approved revised selection evidence changed")
    report = _regular_json(REPORT)
    audit = _regular_json(AUDIT)
    plan = _regular_json(PLAN)
    subjects = load_config(SUBJECTS)
    policy = revised_selection.load_policy()
    cautions = verify_decision_evidence(report, audit, plan, subjects, policy)
    freeze = _regular_json(postrun.SELECTION_FREEZE)
    if (report["provenance"].get("postrun") != freeze["postrun"] or
            any(report["provenance"].get(key + "_sha256") != value
                for key, value in freeze["sha256"].items())):
        raise ConfigurationError("Selection report provenance differs from frozen evidence")
    return {
        **prior,
        "development_freeze_writer_sha256": digest(Path(__file__)),
        "development_freeze_contract_sha256": contract_sha256(),
        "development_freeze_output": CONTRACT["output"],
        "selection_report_sha256": found["selection_report_sha256"],
        "optimized_approval_sha256": found["optimized_approval_sha256"],
        "selected_candidate": deepcopy(SELECTED),
        "balanced_detection_f1": SELECTED_F1,
        "balanced_actual_trusted_queries": SELECTED_QUERIES,
        "cautions": deepcopy(cautions),
    }


def approval_statement(bindings):
    return (
        "I accept N=30, D=22 as the development-selected configuration for the "
        "revised Stage 5 campaign and authorize one create-only development "
        "parameter freeze using writer SHA-256 "
        f"{bindings['development_freeze_writer_sha256']} and freeze-contract SHA-256 "
        f"{bindings['development_freeze_contract_sha256']}. This decision binds "
        f"selection-report SHA-256 {bindings['selection_report_sha256']}, "
        f"scientific-audit SHA-256 {bindings['scientific_audit_sha256']}, "
        f"selection-evidence-freeze SHA-256 {bindings['selection_evidence_freeze_sha256']}, "
        f"selection-policy SHA-256 {bindings['selection_policy_sha256']}, scientific "
        f"source identity {bindings['scientific_source_identity']}, and optimized "
        f"selection approval SHA-256 {bindings['optimized_approval_sha256']}. I have "
        "reviewed the 24 zero-F1 selected units, five SISON one-class recovery "
        "collapses, related IntroClass subjects with identical F1 vectors, five "
        "checksum subjects with collapsed realized noise rates, and the "
        "supplementary family-weighted preference for N=10, D=7. This freeze "
        "applies only to development-based parameter selection; it does not "
        "authorize historical or reserved-final analysis, final evaluation, "
        "experiment execution, evidence replacement, or a change in selection policy."
    )


def validate_approval(record, bindings):
    expected = {
        "schema_version": 1,
        "status": "APPROVED_REVISED_STAGE5_DEVELOPMENT_PARAMETER_FREEZE_ONLY",
        "approved_by": "researcher",
        "source": "direct user message in this chat",
        "statement": approval_statement(bindings),
        "scopes": ["create_one_revised_stage5_development_parameter_freeze"],
        "bindings": bindings,
    }
    if record != expected:
        raise ConfigurationError("Missing or mismatched development parameter-freeze approval")


def require_approval():
    bindings = current_bindings()
    validate_approval(_regular_json(APPROVAL), bindings)
    return bindings


def expected_freeze(bindings):
    return {
        "schema_version": CONTRACT["schema_version"],
        "status": CONTRACT["status"],
        "scope": CONTRACT["scope"],
        "protocol_version": postrun.REVISED_PROTOCOL,
        "parameters": deepcopy(SELECTED),
        "balanced_detection_f1": SELECTED_F1,
        "balanced_actual_trusted_queries": SELECTED_QUERIES,
        "cautions": deepcopy(CAUTIONS),
        "bindings": deepcopy(bindings),
        "researcher_approval_sha256": digest(APPROVAL),
    }


def _require_output_absent():
    _require_output_identity()
    if os.path.lexists(OUTPUT):
        raise FileExistsError(OUTPUT)
    if list(OUTPUT.parent.glob(".development-parameter-freeze-staging-*")):
        raise ConfigurationError("Previous development-freeze staging evidence requires review")


def _publish_once(record):
    _require_output_absent()
    encoded = (json.dumps(record, sort_keys=True, indent=2, ensure_ascii=False) + "\n").encode()
    fd, staging = tempfile.mkstemp(prefix=".development-parameter-freeze-staging-", dir=OUTPUT.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(encoded)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(staging, OUTPUT)
    except BaseException:
        raise  # Retain staging bytes for inspection; never replace evidence.
    else:
        os.unlink(staging)
        directory = os.open(OUTPUT.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)


def create_development_freeze():
    before = require_approval()
    _require_output_absent()
    record = expected_freeze(before)
    if set(record) != set(FIELDS) or require_approval() != before:
        raise ConfigurationError("Development freeze authorization changed before publication")
    _publish_once(record)
    return record


def validate_completed_freeze():
    """Standalone read-only validation of an already published freeze."""
    bindings = require_approval()
    if list(OUTPUT.parent.glob(".development-parameter-freeze-staging-*")):
        raise ConfigurationError("Unresolved development-freeze staging evidence")
    actual = _regular_json(OUTPUT)
    if actual != expected_freeze(bindings):
        raise ConfigurationError("Development parameter freeze differs from approved evidence")
    return {"verdict": "PASS", "path": str(OUTPUT), "sha256": digest(OUTPUT),
            "parameters": SELECTED}


def main(argv=None):
    parser = argparse.ArgumentParser(description="Development-only revised Stage 5 parameter freeze")
    parser.add_argument("action", choices=["show-authorization", "create-development-freeze",
                                           "validate-development-freeze"])
    args = parser.parse_args(argv)
    if args.action == "show-authorization":
        bindings = current_bindings()
        result = {"statement": approval_statement(bindings), "bindings": bindings,
                  "approval_path": str(APPROVAL), "contract": CONTRACT}
    elif args.action == "create-development-freeze":
        create_development_freeze()
        result = validate_completed_freeze()
    else:
        result = validate_completed_freeze()
    print(json.dumps(result, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()

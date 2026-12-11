#!/usr/bin/env python3
"""Exact identity crosswalk; reads frozen records, writes only this assessment."""

from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
V2 = OUT.parent / "grammar2fix-feasibility-v2-20261103"
config = ROOT / "config/subjects_stage5_g2f600_pilot.yaml"
frozen = yaml.safe_load(config.read_text())
ids = frozen["final_subjects"]
assert len(ids) == len(set(ids)) == 44
v2 = json.loads((V2 / "subject_feasibility_inventory.json").read_text())
v2_by_id = {(("codeflaws" if x["benchmark_family"] == "Codeflaws" else
             "quixbugs" if x["benchmark_family"] == "QuixBugs" else "introclass") + ":" + x["subject_identifier"]): x for x in v2}
handoff = json.loads((ROOT / "results/stage4/final-audit-g2f600/corpus/stage5-handoff.json").read_text())
handoff_by_id = {x["benchmark"] + ":" + x["subject_id"]: x for x in handoff}
plan = json.loads((ROOT / "results/stage5/g2f600/revised-reserved-final-preparation/experiment-plan.json").read_text())
assert plan["planned_units"] == 3960
units = {key: [] for key in ids}
raw = ROOT / "results/stage5/g2f600/revised-reserved-final-execution/raw"
for unit in plan["units"]:
    if unit["subject_key"] in units and (raw / unit["unit_id"] / "receipt.json").exists():
        units[unit["subject_key"]].append(unit["unit_id"])
rows = []
for key in ids:
    row = v2_by_id[key]
    h = handoff_by_id.get(key)
    historical_source_hashes = h["source_reference_identity"].get("build", {}).get("source_sha256", {}) if h else {}
    value = {
        "subject_key": key, "benchmark_family": row["benchmark_family"],
        "subject_identifier": row["subject_identifier"],
        "frozen_final_plan_eligibility": "INCLUDED_IN_APPROVED_44_SUBJECT_PLAN",
        "v2_technical_feasibility": row["technical_feasibility"],
        "frozen_vs_v2_conflict": row["technical_feasibility"] != "READY",
        "current_buggy_sha256": row["buggy_sha256"], "current_golden_sha256": row["golden_sha256"],
        "historical_source_sha256": historical_source_hashes,
        "input_representation": row["input_representation"],
        "v2_reason": row["technical_reason"],
        "disagreement_analysis": (
            "v2 inferred mixed-input ineligibility from active numeric scanf, but the integer is unused and all original suite inputs begin with nondigits; that scanf consumes nothing. Effective original-suite input is one string. Paper interpretation requires researcher decision."
            if key == "codeflaws:118-A-bug-18103516-18103560" else "No frozen-versus-v2 conflict"),
        "historical_clean_evidence_path": h["evidence"] if h else None,
        "historical_clean_evidence_sha256": h["source_reference_identity"]["sha256"] if h else None,
        "reserved_final_unit_ids_executed": units[key],
        "reserved_final_units_executed": len(units[key]),
        "frozen_config_path": str(config),
        "frozen_config_sha256": hashlib.sha256(config.read_bytes()).hexdigest(),
    }
    rows.append(value)
assert len(rows) == 44
(OUT / "old_44_identity_crosswalk.json").write_text(json.dumps(rows, indent=2) + "\n")
fields = list(rows[0])
with (OUT / "old_44_identity_crosswalk.csv").open("w", newline="") as stream:
    writer = csv.DictWriter(stream, fields)
    writer.writeheader()
    writer.writerows({k: json.dumps(v) if isinstance(v, (list, dict)) else v for k, v in row.items()} for row in rows)
print("44", Counter(row["v2_technical_feasibility"] for row in rows),
      "conflicts", sum(row["frozen_vs_v2_conflict"] for row in rows),
      "executed", sum(row["reserved_final_units_executed"] for row in rows))

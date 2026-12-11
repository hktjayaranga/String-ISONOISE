#!/usr/bin/env python3
"""Read-only reconstruction of the second 900-second diagnostic, output locally."""
from collections import Counter
from pathlib import Path
import importlib.util
import json

from string_isonoise.experiment.audited_unit import verify as verify_receipt
from string_isonoise.experiment.runner import fingerprint, source_identity
from string_isonoise.io import read_json
from string_isonoise.stage4.common import atomic, digest, hashes, now

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "results/stage5/g2f600"
ORIGINAL = BASE / "uncapped-pilot-experiment"
FIRST = BASE / "timeout-900-diagnostic"
OUTPUT = BASE / "timeout-900-diagnostic-2"


def old_auditor():
    path = ROOT / "tools/stage5/audit_g2f600_pilot.py"
    spec = importlib.util.spec_from_file_location("stage5_independent_auditor_for_second_diagnostic", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    original_verify = module.verify

    def diagnostic_verify(folder, settings, requested_timeout):
        assert requested_timeout == 600  # Historical auditor's fixed call site.
        return verify_receipt(folder, settings, 900)

    assert original_verify is not diagnostic_verify
    module.verify = diagnostic_verify
    return module


def main():
    plan = read_json(OUTPUT / "plan.json")
    before = read_json(OUTPUT / "integrity-before.json")
    completion = read_json(OUTPUT / "completion.json")
    assert len(plan["rows"]) == completion["planned"] == 9
    assert source_identity() == plan["source_sha256"]
    assert hashes(ORIGINAL) == before["original"]
    assert hashes(FIRST) == before["first_diagnostic"]
    assert read_json(OUTPUT / "integrity-after.json")["original_unchanged"]
    first_ids = set(plan["first_diagnostic_ids"])
    timeout_ids = set(plan["original_timeout_ids"])
    assert len(timeout_ids) == 48 and len(first_ids) == 3 and first_ids <= timeout_ids
    selected = {row["original_id"] for row in plan["rows"]}
    assert len(selected) == 9 and selected <= timeout_ids - first_ids
    raw = OUTPUT / "raw"
    assert {p.name for p in raw.iterdir()} == {row["diagnostic_id"] for row in plan["rows"]}

    # Reconstruct the deterministic least-represented-seed choice from original
    # frozen plan and 600-second outcomes, rather than trusting selected IDs.
    frozen = read_json(BASE / "uncapped-pilot-preparation/experiment-plan.json")["units"]
    candidates = {}
    for u in frozen:
        original_id = Path(u["unit_output"]).name
        if original_id in timeout_ids - first_ids:
            assert verify_receipt(Path(u["unit_output"]), u, 600)["outcome"] == "timeout"
            candidates[original_id] = u
    assert len(candidates) == 45
    seed_counts = Counter()
    expected = []
    for stratum in plan["strata"]:
        possible = [(unit_id, u) for unit_id, u in candidates.items()
                    if u["subject_key"] == stratum["subject"]
                    and u["N"] == stratum["N"] and u["D"] == stratum["D"]]
        assert possible
        unit_id, u = min(possible, key=lambda pair: (seed_counts[pair[1]["seed"]],
                                                      pair[1]["seed"], pair[0]))
        expected.append(unit_id)
        seed_counts[u["seed"]] += 1
    assert expected == [r["original_id"] for r in plan["rows"]]

    auditor = old_auditor()
    paired, cache, training = {}, {}, {}
    checked = []
    for row in plan["rows"]:
        u = row["settings"]
        old = candidates[row["original_id"]]
        assert {k: v for k, v in u.items() if k != "unit_output"} == \
               {k: v for k, v in old.items() if k != "unit_output"}
        assert u["unit_output"] == str(raw / row["diagnostic_id"])
        assert fingerprint(old) == row["original_settings_sha256"]
        assert u["source_sha256"] == plan["source_sha256"] and "B" not in u
        assert u["oracle_execution_timeout_seconds"] == 2
        if u["benchmark_type"] != "QuixBugs":
            assert u["c_kill_grace_seconds"] == 2
        assert digest(row["noise_manifest"]) == row["noise_sha256"]
        old_path = Path(old["unit_output"])
        assert digest(old_path / "result.json") == row["original_result_sha256"]
        assert digest(old_path / "receipt.json") == row["original_receipt_sha256"]
        folder = Path(u["unit_output"])
        result = verify_receipt(folder, u, 900)
        receipt = read_json(folder / "receipt.json")
        assert receipt["started"] >= plan["created"]
        assert receipt["timeout_seconds"] == 900
        assert result["configuration_sha256"] == fingerprint(u)
        assert result["settings"] == u
        assert result["outcome"] in {"completed", "timeout", "OracleExecutionTimeout"}
        if result["outcome"] == "timeout":
            assert receipt["worker_exit_code"] == -9 and receipt["elapsed_seconds"] >= 900
            assert not (folder / "trace.json").exists()
        elif result["outcome"] == "completed":
            assert receipt["worker_exit_code"] == 0
        # Historical auditor independently replans noise, reconstructs the trace,
        # labels, QR, baselines, metrics, and fixed-tree recovery for successes.
        reconstructed = auditor.audit_unit(u, paired, cache, training)
        assert reconstructed["outcome"] == result["outcome"]
        checked.append(dict(original_id=row["original_id"], diagnostic_id=row["diagnostic_id"],
            subject=u["subject_key"], N=u["N"], D=u["D"], rate=u["rate"], seed=u["seed"],
            original_outcome="timeout", original_elapsed_seconds=row["original_elapsed_seconds"],
            outcome=result["outcome"], elapsed_seconds=receipt["elapsed_seconds"],
            result_path=str(folder / "result.json"), receipt_path=str(folder / "receipt.json"),
            result_sha256=digest(folder / "result.json"), receipt_sha256=digest(folder / "receipt.json"),
            artifact_hashes=receipt["artifacts"], noise_sha256=row["noise_sha256"],
            reconstruction=reconstructed, verification="PASS"))
        print("AUDITED", len(checked), "/ 9", row["original_id"], result["outcome"], flush=True)
    assert len(checked) == 9 and len({r["diagnostic_id"] for r in checked}) == 9
    assert Counter(r["outcome"] for r in checked) == completion["outcomes"]
    assert hashes(ORIGINAL) == before["original"] and hashes(FIRST) == before["first_diagnostic"]
    atomic(OUTPUT / "independent-audit.json", dict(verdict="PASS", checked=9, completed=now(),
        outcomes=dict(Counter(r["outcome"] for r in checked)), plan_sha256=digest(OUTPUT / "plan.json"),
        original_unchanged=True, first_diagnostic_unchanged=True,
        historical_auditor_sha256=digest(ROOT / "tools/stage5/audit_g2f600_pilot.py"),
        second_auditor_sha256=digest(__file__), rows=checked,
        scope="Fresh 900-second receipts, full artifact hashes, plan recreation, original-to-diagnostic settings and source identity, independent historical trace/noise/QR/metric/recovery reconstruction for completed units; no rerun of executables in auditor."))
    print("PASS", dict(Counter(r["outcome"] for r in checked)), flush=True)


if __name__ == "__main__":
    main()

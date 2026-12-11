"""Full-grid synthetic evidence tests; all 2,700 outcomes are saved timeouts.

No worker, benchmark, oracle, or pilot runner is invoked. The real 900-second
receipt verifier and the failure branch of the real scientific auditor run.
"""
from collections import Counter
from copy import deepcopy
import json
from pathlib import Path

import pytest

from string_isonoise.configuration import load_config
from string_isonoise.exceptions import ConfigurationError
from string_isonoise.experiment.runner import fingerprint, source_identity
from string_isonoise.stage4.common import digest
from tools.stage5 import audit_revised_timeout_900, revised_timeout_900
from tools.stage5.audit_revised_selection import audit_official
from tools.stage5.revised_selection import ROOT, POLICY_PATH, select_official


@pytest.fixture(scope="module")
def saved_package(tmp_path_factory):
    base = tmp_path_factory.mktemp("synthetic_revised") / "revised-pilot-experiment"
    (base / "raw").mkdir(parents=True)
    (base / "noise-manifests").mkdir()
    config = load_config(ROOT / "config/pilot.yaml")
    allocation_path = ROOT / "results/stage5/g2f600/corpus-report/clean-accepted-subjects.json"
    allocation = json.loads(allocation_path.read_text())
    subjects = sorted(r["benchmark"] + ":" + r["subject_id"]
                      for r in allocation["subjects"] if r["allocation"] == "development")
    cases = [(subject, rate, seed) for subject in subjects
             for rate in config["noise_rates"] for seed in config["seeds"]]
    noise_rows = []
    for index, (subject, rate, seed) in enumerate(cases):
        manifest = base / "noise-manifests" / f"{index}.json"
        manifest.write_text(json.dumps({"subject":subject,"rate":rate,"seed":seed}))
        noise_rows.append({"subject":subject,"rate":rate,"seed":seed,
                           "path":str(manifest),"sha256":digest(manifest)})
    units, audited = [], []
    source = source_identity()
    frozen_subjects = load_config(revised_timeout_900.HISTORICAL_SUBJECTS)["subject_bindings"]
    for n,d in config["ND_candidates"]:
        for subject, rate, seed in cases:
            binding = frozen_subjects[subject]
            family = binding["benchmark_type"]
            identity = dict(N=n,D=d,subject_key=subject,rate=rate,seed=seed,
                            subject=binding["subject"], benchmark_type=family,audited_unit=True,
                            oracle_execution_timeout_seconds=None if family == "QuixBugs" else 2,
                            c_kill_grace_seconds=binding.get("c_kill_grace_seconds", 0.1),
                            whole_unit_timeout_seconds=900,
                            execution_identity=revised_timeout_900.IDENTITY,
                            protocol_version=revised_timeout_900.load_policy()["protocol_version"],
                            timeout_policy_sha256=digest(revised_timeout_900.POLICY_PATH),
                            subject_timeout_overrides_sha256=digest(revised_timeout_900.REVISED_SUBJECT_OVERRIDES),
                            source_sha256=source)
            output = base / "raw" / fingerprint(identity)
            output.mkdir()
            unit = {**identity,"unit_output":str(output)}
            result = {"settings":unit,"configuration_sha256":fingerprint(unit),
                      "outcome":"timeout","reason":"synthetic saved timeout"}
            result_path = output / "result.json"
            result_path.write_text(json.dumps(result))
            receipt = {"settings_sha256":fingerprint(unit),"timeout_seconds":900,
                       "artifacts":{"result.json":digest(result_path)}}
            (output / "receipt.json").write_text(json.dumps(receipt))
            units.append(unit)
            audited.append({"subject":subject,"N":n,"D":d,"seed":seed,"rate":rate,
                            "outcome":"timeout","reason":"synthetic saved timeout",
                            "unit":str(output),"result_sha256":digest(result_path)})
    assert len(units) == 2700 and len(cases) == 108
    paths = {"plan":base / "experiment-plan.json",
             "audit":base / "scientific-audit.json",
             "noise_preflight":base / "noise-preflight.json",
             "allocation":allocation_path,"config":ROOT / "config/pilot.yaml",
             "subjects_config":revised_timeout_900.HISTORICAL_SUBJECTS,
             "selection_policy":POLICY_PATH,
             "timeout_policy":revised_timeout_900.POLICY_PATH,
             "subject_timeout_overrides":revised_timeout_900.REVISED_SUBJECT_OVERRIDES,
             "scientific_auditor":ROOT / "tools/stage5/audit_g2f600_pilot.py",
             "audit_adapter":ROOT / "tools/stage5/audit_revised_timeout_900.py"}
    paths["plan"].write_text(json.dumps({"planned":2700,"configurations":25,
                                         "per_configuration":108,"units":units}))
    paths["audit"].write_text(json.dumps({"verdict":"PASS","planned":2700,"checked":2700,
        "noise_instances":108,"outcomes":dict(Counter(r["outcome"] for r in audited)),
        "source_sha256":source,"auditor_sha256":digest(paths["scientific_auditor"]),
        "rows":audited}))
    paths["noise_preflight"].write_text(json.dumps({"verdict":"PASS","instances":108,
                                                     "rows":noise_rows}))
    freeze_path = base / "selection-evidence-freeze.json"
    def refresh_freeze():
        freeze_path.write_text(json.dumps({"status":"APPROVED_SELECTION_EVIDENCE_BINDING",
            "protocol_version":revised_timeout_900.load_policy()["protocol_version"],"source_sha256":source,
            "sha256":{name:digest(path) for name,path in paths.items()}}))
    refresh_freeze()
    return base, paths, refresh_freeze


@pytest.fixture
def official_package(saved_package, monkeypatch):
    # This fixture isolates Problem 1's saved-outcome audit. P3 authorization and
    # real manifest content are exercised separately in test_stage5_noise_policy.
    monkeypatch.setattr("string_isonoise.stage5.noise_policy.require_approved_preflight", lambda *a: {})
    base, paths, refresh = saved_package
    policy = revised_timeout_900.load_policy()
    monkeypatch.setattr(revised_timeout_900, "REVISED_OUTPUT", base)
    monkeypatch.setattr(revised_timeout_900, "load_policy", lambda: policy)
    monkeypatch.setattr(audit_revised_timeout_900, "load_policy", lambda: policy)
    originals = {path:path.read_bytes() for path in (paths["plan"],paths["audit"],
                 paths["noise_preflight"],base / "selection-evidence-freeze.json")}
    first_output = Path(json.loads(paths["plan"].read_text())["units"][0]["unit_output"])
    for path in (first_output / "result.json",first_output / "receipt.json"):
        originals[path] = path.read_bytes()
    first_noise = Path(json.loads(paths["noise_preflight"].read_text())["rows"][0]["path"])
    originals[first_noise] = first_noise.read_bytes()
    yield base, paths, refresh
    for path, data in originals.items():
        path.write_bytes(data)


def test_verified_full_grid_timeout_package_passes_official_gate(official_package):
    report = select_official()
    assert report["planned_units"] == 2700
    assert len(report["expected_configurations"]) == 25
    assert report["status"] == "INCONCLUSIVE"
    assert report["eligible_configurations"] == []
    assert audit_official(report)["verdict"] == "PASS"


@pytest.mark.parametrize("alteration", ["fabricated_row", "duplicate_audit", "missing_audit",
    "unexpected_audit", "wrong_plan_identity", "wrong_noise_preflight", "changed_result",
    "missing_artifact", "historical_600_receipt", "fabricated_completion"])
def test_official_gate_rejects_corrupt_saved_package(official_package, alteration):
    base, paths, refresh = official_package
    plan = json.loads(paths["plan"].read_text())
    audit = json.loads(paths["audit"].read_text())
    preflight = json.loads(paths["noise_preflight"].read_text())
    first_output = Path(plan["units"][0]["unit_output"])
    if alteration == "fabricated_row": audit["rows"][0]["reason"] = "forged"
    elif alteration == "duplicate_audit": audit["rows"][1] = deepcopy(audit["rows"][0])
    elif alteration == "missing_audit": audit["rows"].pop()
    elif alteration == "unexpected_audit": audit["rows"][0]["subject"] = "quixbugs:reserved-final"
    elif alteration == "wrong_plan_identity": plan["units"][0]["protocol_version"] = "wrong"
    elif alteration == "wrong_noise_preflight":
        preflight["rows"][0]["sha256"] = "forged"
    elif alteration == "changed_result":
        (first_output / "result.json").write_text('{"outcome":"completed"}')
    elif alteration == "missing_artifact":
        (first_output / "result.json").unlink()
    elif alteration == "historical_600_receipt":
        receipt = json.loads((first_output / "receipt.json").read_text())
        receipt["timeout_seconds"] = 600
        (first_output / "receipt.json").write_text(json.dumps(receipt))
    else:
        result_path = first_output / "result.json"
        result = json.loads(result_path.read_text())
        result["outcome"] = "completed"
        result["algorithm_status"] = "completed"
        result_path.write_text(json.dumps(result))
        receipt_path = first_output / "receipt.json"
        receipt = json.loads(receipt_path.read_text())
        receipt["artifacts"]["result.json"] = digest(result_path)
        receipt_path.write_text(json.dumps(receipt))
        audit["rows"][0]["outcome"] = "completed"
        audit["rows"][0]["result_sha256"] = digest(result_path)
        audit["outcomes"] = {"timeout":2699,"completed":1}
    paths["plan"].write_text(json.dumps(plan))
    paths["audit"].write_text(json.dumps(audit))
    paths["noise_preflight"].write_text(json.dumps(preflight))
    refresh()
    with pytest.raises((ValueError, AssertionError, KeyError, FileNotFoundError,
                        ConfigurationError)):
        select_official()

"""Adversarial review tests; synthetic files only, no benchmark execution."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path

import pytest

from tools.stage5.audit_revised_selection import audit_selection
from tools.stage5.revised_selection import load_policy, select, validated_rows


def _fingerprint(value):
    return sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def _case_grid():
    units=[]; rows=[]
    for n,d in ((10,0),(20,15)):
        for subject in range(12):
            for rate in (.05,.10,.20):
                for seed in (101,202,303):
                    name=f"quixbugs:synthetic-{subject}"
                    units.append(dict(N=n,D=d,subject_key=name,rate=rate,seed=seed))
                    rows.append(dict(N=n,D=d,subject=name,rate=rate,seed=seed,
                        benchmark="QuixBugs",outcome="completed",
                        noise_sha256=f"sha:{name}:{rate}:{seed}",
                        detection=dict(precision=.6,recall=.8,f1=.68 if n==10 else .65),
                        query={"SISON":{"trusted_relabelling_queries":2 if n==10 else 3}},
                        runtime_seconds=1.0))
    return units,rows


def test_order_invariance_with_different_completed_sets():
    units,rows=_case_grid()
    rows[0]["outcome"]="timeout"
    first=select(units,rows,synthetic_test_only=True)
    shuffled=select(list(reversed(units)),list(reversed(rows)),synthetic_test_only=True)
    assert first==shuffled
    assert first["common_case_count"]==107
    assert first["selected_candidate"]=={"N":10,"D":0}


def test_independent_auditor_rejects_falsified_missing_group_reason():
    units,rows=_case_grid()
    # Each configuration keeps a different seed of one subject/rate group.
    for row in rows:
        if row["subject"]=="quixbugs:synthetic-0" and row["rate"]==.2:
            if (row["N"],row["D"],row["seed"]) in ((10,0,101),(20,15,202),(20,15,303)):
                row["outcome"]="OracleExecutionTimeout"
    report=select(units,rows,synthetic_test_only=True)
    assert report["status"]=="INCONCLUSIVE"
    assert report["common_missing_groups"]==[{"subject":"quixbugs:synthetic-0","requested_noise_rate":.2}]
    falsified=deepcopy(report)
    falsified["common_missing_groups"]=[]
    falsified["reasons"]=[]
    with pytest.raises(AssertionError,match="common missing groups"):
        audit_selection(units,rows,falsified,load_policy(),synthetic_test_only=True)


def _minimal_saved_unit(tmp_path):
    output=tmp_path/"raw"/"one";output.mkdir(parents=True)
    manifest=tmp_path/"manifest.json";manifest.write_text("{}")
    settings=dict(N=10,D=0,subject_key="quixbugs:synthetic",rate=.2,seed=101,
                  benchmark_type="QuixBugs",oracle_execution_timeout_seconds=2,
                  unit_output=str(output))
    detection=dict(precision=.5,recall=.5,f1=.5,tp=0,fp=2,fn=2)
    result=dict(settings=settings,configuration_sha256=_fingerprint(settings),
                outcome="completed",algorithm_status="completed",detection=detection,
                query={"SISON":{"trusted_relabelling_queries":1}},
                runtime_seconds=1.0,noise_manifest=str(manifest))
    result_path=output/"result.json";result_path.write_text(json.dumps(result))
    receipt=dict(settings_sha256=_fingerprint(settings),timeout_seconds=600,
                 artifacts={"result.json":sha256(result_path.read_bytes()).hexdigest()},
                 noise_manifest=str(manifest),noise_sha256=sha256(manifest.read_bytes()).hexdigest())
    (output/"receipt.json").write_text(json.dumps(receipt))
    audited=dict(N=10,D=0,subject=settings["subject_key"],rate=.2,seed=101,
                 unit=str(output),result_sha256=sha256(result_path.read_bytes()).hexdigest(),
                 outcome="completed",detection=detection,query=result["query"],
                 runtime_seconds=1.0,noise_sha256=receipt["noise_sha256"])
    noise={(settings["subject_key"],.2,101):receipt["noise_sha256"]}
    return settings,audited,noise,output


def test_legacy_receipt_gate_cannot_authorize_official_selection(tmp_path):
    settings,audited,noise,output=_minimal_saved_unit(tmp_path)
    # Only result.json exists: no trace, suites or recovered-label artifacts.
    # F1 is also inconsistent with the supplied confusion counts.
    assert {p.name for p in output.iterdir()}=={"result.json","receipt.json"}
    admitted=validated_rows([settings],[audited],timeout=600,noise_hashes=noise)
    with pytest.raises(ValueError,match="select_official"):
        select([settings],admitted)


def test_duplicate_audit_row_and_mismatched_manifest_are_rejected(tmp_path):
    settings,audited,noise,_=_minimal_saved_unit(tmp_path)
    with pytest.raises(ValueError,match="Audit or noise preflight"):
        validated_rows([settings],[audited,audited],timeout=600,noise_hashes=noise)
    wrong={next(iter(noise)):"different-sha256"}
    with pytest.raises(ValueError,match="Mismatched frozen noise instance"):
        validated_rows([settings],[audited],timeout=600,noise_hashes=wrong)


def test_just_outside_f1_boundary_no_longer_changes_choice():
    units,rows=_case_grid()
    for row in rows:
        if row["N"]==10:
            row["detection"]["f1"]=.6
            row["query"]["SISON"]["trusted_relabelling_queries"]=2
        else:
            row["detection"]["f1"]=.5899999999995
            row["query"]["SISON"]["trusted_relabelling_queries"]=1
    assert .6-.5899999999995 > .01
    report=select(units,rows,synthetic_test_only=True)
    assert report["selected_candidate"]=={"N":10,"D":0}
    assert audit_selection(units,rows,report,load_policy(),synthetic_test_only=True)["verdict"]=="PASS"

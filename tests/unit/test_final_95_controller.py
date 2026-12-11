"""Disposable integration checks for the accepted-95 final dispatch gate."""
import copy
import json
import sys
from pathlib import Path

import pytest

from tools.expanded_v11.common import ROOT, read
from tools.final_95.authorization import OUTPUT, authorize, static_check
from tools.final_95.controller import perform


CAMPAIGN = ROOT / "assessments/final-experiment-95-v1-20261106/final_95_campaign_PENDING.json"


def test_exact_95_grid_and_fail_closed_authorization():
    campaign = read(CAMPAIGN)
    checked = static_check(campaign)
    assert checked["subjects"] == 95 and checked["units"] == 8550
    assert checked["condition_executions"] == 34200
    assert checked["final_execution_authorized"] is False
    assert not OUTPUT.exists()
    with pytest.raises(ValueError, match="Unapproved or mismatched accepted_manifest"):
        authorize(campaign)
    assert not OUTPUT.exists()


def test_rejects_wrong_namespace_and_dataset(tmp_path):
    campaign = read(CAMPAIGN)
    with pytest.raises(ValueError, match="output namespace"):
        static_check(dict(campaign, output=str(tmp_path / "wrong")))
    dataset = read(campaign["production_dataset"])
    dataset["subjects"] = dataset["subjects"][:-1]
    changed = tmp_path / "dataset.json"
    changed.write_text(json.dumps(dataset))
    with pytest.raises(ValueError, match="membership differs"):
        static_check(dict(campaign, production_dataset=str(changed)))


def test_rejects_wrong_subject_split_and_package(tmp_path):
    campaign = read(CAMPAIGN)
    cohort = read(campaign["cohort"])
    cohort["subjects"] = cohort["subjects"][:-1]
    changed_cohort = tmp_path / "cohort.json"
    changed_cohort.write_text(json.dumps(cohort))
    with pytest.raises(ValueError, match="membership differs"):
        static_check(dict(campaign, cohort=str(changed_cohort)))
    dataset = read(campaign["production_dataset"])
    dataset["subjects"][0]["package_manifest_sha256"] = "0" * 64
    changed_dataset = tmp_path / "dataset.json"
    changed_dataset.write_text(json.dumps(dataset))
    with pytest.raises(ValueError, match="package binding differs"):
        static_check(dict(campaign, production_dataset=str(changed_dataset)))


def test_rejects_changed_resources_implementation_and_wrong_campaign_approval(tmp_path):
    campaign = read(CAMPAIGN)
    policy = read(campaign["runtime_policy"])
    policy["whole_unit_seconds"] = 901
    changed_policy = tmp_path / "policy.json"
    changed_policy.write_text(json.dumps(policy))
    with pytest.raises(ValueError, match="resource policy"):
        static_check(dict(campaign, runtime_policy=str(changed_policy)))
    implementation = read(campaign["implementation"])
    implementation[0]["sha256"] = "0" * 64
    changed_impl = tmp_path / "implementation.json"
    changed_impl.write_text(json.dumps(implementation))
    with pytest.raises(ValueError, match="implementation fingerprint"):
        static_check(dict(campaign, implementation=str(changed_impl)))
    old_approval = ROOT / "assessments/final-benchmark-selection-20261105/FINAL_EXECUTION_APPROVAL_PENDING.json"
    with pytest.raises(ValueError, match="Unapproved or mismatched accepted_manifest"):
        authorize(dict(campaign, approval=str(old_approval)))


def test_pending_worker_rejects_before_output(tmp_path):
    import subprocess

    request = tmp_path / "request.json"
    request.write_text(json.dumps(dict(scope="APPROVED_FINAL", campaign=read(CAMPAIGN),
                                       unit_timeout=900, subject=read(read(CAMPAIGN)["cohort"])["subjects"][0],
                                       output=str(tmp_path / "never-created"))))
    process = subprocess.run([sys.executable, "-m", "tools.final_95.worker", str(request)],
                             capture_output=True, text=True, timeout=10, cwd=ROOT)
    assert process.returncode != 0
    assert "Unapproved or mismatched accepted_manifest" in process.stderr
    assert not (tmp_path / "never-created").exists()


@pytest.fixture(scope="module")
def synthetic_row(tmp_path_factory):
    from tools.expanded_v9.fixtures import build

    index = read(build(tmp_path_factory.mktemp("final-95-synthetic") / "data"))
    return next(read(x["path"]) for x in index["results"] if read(x["path"])["status"] == "COMPLETED")


def _settings(tmp_path, row, code):
    return dict(scope="DISPOSABLE_NONFINAL_SMOKE", unit_id=row["unit_id"],
                output=str(tmp_path / "unit"), seed=row["seed"], rate=row["requested_rate"],
                algorithm_sha256="SYNTHETIC", environment_sha256="SYNTHETIC",
                _fixture_command=[sys.executable, "-c", code])


def test_disposable_four_condition_result_and_create_only(tmp_path, synthetic_row):
    source = tmp_path / "synthetic.json"
    source.write_text(json.dumps(synthetic_row))
    code = f"import shutil;shutil.copyfile({str(source)!r},{str(tmp_path/'unit/result.json')!r})"
    request = _settings(tmp_path, synthetic_row, code)
    result = perform(request, timeout=3, fixture=True)
    assert result["status"] == "COMPLETED"
    assert result["execution"]["resources"]["peak_rss_kib"] > 0
    assert set(read(tmp_path / "unit/result.json")["conditions"]) == {"NC", "RND", "SISON", "FULL"}
    with pytest.raises(FileExistsError):
        perform(request, timeout=3, fixture=True)


def test_disposable_budget_mismatch_and_timeout_have_null_metrics(tmp_path, synthetic_row):
    bad = copy.deepcopy(synthetic_row)
    bad["query_budget"]["RND"] += 1
    source = tmp_path / "bad.json"
    source.write_text(json.dumps(bad))
    code = f"import shutil;shutil.copyfile({str(source)!r},{str(tmp_path/'unit/result.json')!r})"
    failed = perform(_settings(tmp_path, synthetic_row, code), timeout=3, fixture=True)
    assert failed["status"] == "FAILED" and failed["metrics_available"] is False
    assert read(tmp_path / "unit/failed_result.json")["metrics"] is None
    timeout_dir = tmp_path / "timeout"
    timeout_dir.mkdir()
    stopped = perform(_settings(timeout_dir, synthetic_row, "import time;time.sleep(10)"),
                      timeout=0.2, fixture=True)
    assert stopped["status"] == "TIMEOUT" and stopped["metrics_available"] is False
    assert read(timeout_dir / "unit/failed_result.json")["metrics"] is None

"""Synthetic-only execution-store checks for the exact-count disposable router."""
import copy
import json
from pathlib import Path
import sys
import pytest
from tools.expanded_v9.common import create,read
from tools.expanded_v9.fixtures import build


@pytest.fixture(params=['counted','execution'])
def perform(request):
    if request.param=='counted':from tools.expanded_v11.counted_controller import perform as selected
    else:from tools.expanded_v11.execution_controller import perform as selected
    return selected


@pytest.fixture(scope='module')
def row(tmp_path_factory):
    index=read(build(tmp_path_factory.mktemp('v11-synthetic-controller')/'data'))
    return next(read(x['path']) for x in index['results'] if read(x['path'])['status']=='COMPLETED')


def settings(tmp_path,row,code):
    return dict(scope='DISPOSABLE_NONFINAL_SMOKE',unit_id=row['unit_id'],output=str(tmp_path/'unit'),
        seed=row['seed'],rate=row['requested_rate'],algorithm_sha256='SYNTHETIC',environment_sha256='SYNTHETIC',
        _fixture_command=[sys.executable,'-c',code])


def test_count_router_valid_fixture_atomic_resume_and_duplicate_protection(tmp_path,row,perform):
    source=tmp_path/'synthetic.json';create(source,row)
    code=f'import shutil;shutil.copyfile({str(source)!r},{str(tmp_path/"unit/result.json")!r})'
    request=settings(tmp_path,row,code)
    result=perform(request,timeout=3,fixture=True)
    assert result['status']=='COMPLETED' and result['execution']['resources']['peak_rss_kib']>0
    assert perform(request,timeout=3,fixture=True,resume=True)==result
    with pytest.raises(FileExistsError):perform(request,timeout=3,fixture=True)
    with pytest.raises(ValueError):perform(dict(request,seed=99),timeout=3,fixture=True,resume=True)


def test_count_router_rejects_inconsistent_query_budget(tmp_path,row,perform):
    broken=copy.deepcopy(row);broken['query_budget']['RND']+=1
    source=tmp_path/'contradictory.json';create(source,broken)
    code=f'import shutil;shutil.copyfile({str(source)!r},{str(tmp_path/"unit/result.json")!r})'
    result=perform(settings(tmp_path,row,code),timeout=3,fixture=True)
    assert result['status']=='FAILED' and result['metrics_available'] is False
    assert read(tmp_path/'unit/failed_result.json')['metrics'] is None


def test_count_router_timeout_is_terminal_and_has_no_measured_metrics(tmp_path,row,perform):
    request=settings(tmp_path,row,'import time;time.sleep(10)')
    result=perform(request,timeout=.2,fixture=True)
    assert result['status']=='TIMEOUT'
    assert read(tmp_path/'unit/failed_result.json')['metrics'] is None
    assert perform(request,timeout=.2,fixture=True,resume=True)==result


def test_final_dispatch_rejects_pending_before_creating_output(tmp_path):
    from tools.expanded_v11.execution_controller import perform
    from tools.expanded_v11.common import V10,COHORT,SPLIT
    campaign=dict(approval=str(V10/'researcher_approval_record_PENDING.json'),cohort=str(COHORT),split=str(SPLIT),
                  protocol=str(V10/'expanded_fixed_evidence_protocol_APPROVAL_DRAFT.md'))
    with pytest.raises(ValueError,match='pending'):
        perform(dict(scope='APPROVED_FINAL',campaign=campaign,output=str(tmp_path/'forbidden')),timeout=1)
    assert not (tmp_path/'forbidden').exists()


def test_new_genuine_report_gate_rejects_pending_without_figures(tmp_path):
    from tools.expanded_v11.regenerate import regenerate
    from tools.expanded_v11.common import V10,COHORT,SPLIT
    p=tmp_path/'pending_campaign.json'
    create(p,dict(approval=str(V10/'researcher_approval_record_PENDING.json'),cohort=str(COHORT),split=str(SPLIT),
                  protocol=str(V10/'expanded_fixed_evidence_protocol_APPROVAL_DRAFT.md')))
    with pytest.raises(ValueError,match='rejected'):regenerate(p,tmp_path/'forbidden_figures')
    assert not (tmp_path/'forbidden_figures').exists()


def test_campaign_resource_mode_requires_an_exact_supported_value():
    from tools.expanded_v11.resource_policy import mode
    assert mode('GC_ONLY')=='GC_ONLY'
    assert mode('EXACT_DOCUMENT_COUNT_REPLAY_GC')=='EXACT_DOCUMENT_COUNT_REPLAY_GC'
    for invalid in (None,{},[],0,True,'gc_only','AUTO','GC_ONLY '):
        with pytest.raises(ValueError):mode(invalid)

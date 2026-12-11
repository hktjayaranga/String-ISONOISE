"""Four frozen fixture groups; no source calls, learner or services."""
import ast
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch
import pytest
from tools.full_rq1_seven_subject_fatal_v2.admission import regression_gate, validate_regression_result, select_future_job

ROOT = Path(__file__).resolve().parents[2]


def fixture():
    result = {'status':'V2_LAUNCHER_AND_SIXTEEN_CLASSIFIER_REGRESSIONS_RECONCILED','all_passed':True,
              'classifier_passed':16,'launcher_passed':8,'failed':0,'errors':0,'skipped':0,'source_calls':0,'learning_runs':0,
              'authorization_sha256':'d05437fc66d2fcb27ac13d7c2a897f0e83acf7690060b01bae6cfb0d9904d45b',
              'file_inventory_sha256':'190d8a4e126e1eeac9936c23f39c9eb1ba451494a8b19e0750df7029c7cf7ce6'}
    cert = {'result':result,'verification_receipt':{'path':'/fixture/receipt','sha256':'receipt-hash'},
            'launch_receipt':{'path':'/fixture/launch','sha256':'launch-hash'},
            'inventory':{'path':'/fixture/inventory','sha256':'inventory-hash'},
            'evidence_files':{'proof.json':'proof-hash'},'output_root':'/fixture/evidence'}
    return cert


def metadata(cert):
    def saved(path):
        name = Path(path).name
        return {'receipt':cert['result'],'launch':{'exit_code':0},'inventory':cert['evidence_files']}[name]
    return saved


def test_valid_v2_controller_and_worker_gate():
    cert = fixture()
    assert validate_regression_result(cert,cert['result']) == cert['result']
    with patch('tools.full_rq1_seven_subject_fatal_v2.admission.inspect_integration',return_value=({},cert)), \
         patch('tools.full_rq1_seven_subject_fatal_v2.admission.bound',side_effect=lambda r:Path(r['path'])), \
         patch('tools.full_rq1_seven_subject_fatal_v2.admission.load',side_effect=metadata(cert)), \
         patch('tools.full_rq1_seven_subject_fatal_v2.admission.sha',return_value='proof-hash'), \
         patch('tools.full_rq1_fatal_regression_launcher_v2.controller.authorize',return_value=({}, {}, {})) as auth, \
         patch('tools.full_rq1_fatal_regression_launcher_v2.verification.reconcile',return_value=cert['result']) as verify:
        assert regression_gate(controller=True) == cert['result']
        auth.assert_called_once_with(existing=True);verify.assert_called_once()
        assert regression_gate(controller=False) == cert['result']
        assert verify.call_count == 1  # training boundary does not load the evaluator/held-out dataset.


def test_missing_failed_hash_or_disagreeing_evidence():
    cert = fixture()
    for key,value in [('status','REGRESSION_FAILED_NO_RETRY'),('all_passed',False),('classifier_passed',15),
                      ('launcher_passed',7),('errors',1),('source_calls',1),('authorization_sha256','wrong'),
                      ('file_inventory_sha256','wrong')]:
        observed = deepcopy(cert['result']);observed[key] = value
        with pytest.raises(Exception):validate_regression_result(cert,observed)
    with pytest.raises(Exception):validate_regression_result(cert,{})
    common = 'tools.full_rq1_seven_subject_fatal_v2.admission.'
    with patch(common+'inspect_integration',side_effect=FileNotFoundError('missing bound evidence')):
        with pytest.raises(FileNotFoundError):regression_gate(controller=False)
    with patch(common+'inspect_integration',return_value=({},cert)), \
         patch(common+'bound',side_effect=lambda r:Path(r['path'])),patch(common+'load',side_effect=metadata(cert)), \
         patch(common+'sha',return_value='incorrect-proof-hash'):
        with pytest.raises(Exception,match='raw evidence mismatch'):regression_gate(controller=False)
    with patch(common+'inspect_integration',return_value=({},cert)), \
         patch(common+'bound',side_effect=lambda r:Path(r['path'])),patch(common+'load',side_effect=metadata(cert)), \
         patch('tools.full_rq1_fatal_regression_launcher_v2.controller.authorize',return_value=({}, {}, {})), \
         patch('tools.full_rq1_fatal_regression_launcher_v2.verification.reconcile',return_value={}):
        with pytest.raises(Exception):regression_gate(controller=True)


def test_real_dispatch_and_no_v1_regression_or_validation_load():
    directory = ROOT/'tools/full_rq1_seven_subject_fatal_v2'
    sources = {p.name:p.read_text() for p in directory.glob('*.py')}
    for name,source in sources.items():
        tree = ast.parse(source)
        assert not any(isinstance(n,ast.Name) and n.id=='regression_verify' for n in ast.walk(tree)),name
    assert "tools.full_rq1_seven_subject_fatal_v2.worker" in sources['executor.py']
    assert "tools.full_rq1_seven_subject_fatal_v2.verification" in sources['executor.py']
    assert "tools.full_rq1_seven_subject_fatal_v2" in sources['controller.py']
    assert 'from .admission import worker_gate' in sources['worker.py']
    assert 'from .admission import verify_execution_authority' in sources['executor.py']
    tree=ast.parse(sources['admission.py'])
    worker=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='worker_gate')
    text=ast.get_source_segment(sources['admission.py'],worker)
    assert 'verify_integration_authority(a, controller=False)' in text
    assert 'base_authorize' not in text and 'regression_reconcile' not in text and "['validation']" not in text
    assert 'verify_integration_authority(a, controller=True)' in sources['admission.py']
    assert 'if j in future_jobs(): worker_gate' in sources['verification.py']


def test_consumed_id_and_unknown_classifier_remain_rejected():
    allowed = [{'job_id':'future','subject':'QuixBugs/longest_common_subsequence'}]
    assert select_future_job('future',allowed[0]['subject'],allowed) == allowed[0]
    for jid,subject in [('consumed',allowed[0]['subject']),('future','wrong')]:
        with pytest.raises(Exception):select_future_job(jid,subject,allowed)
    with pytest.raises(Exception):select_future_job('future',allowed[0]['subject'],allowed+allowed)
    from tools.full_rq1_seven_subject_fatal_v1.fingerprint import capture_exception, validate_core
    assert capture_exception(RuntimeError('unknown'),{}, {}) is None
    with pytest.raises(Exception):validate_core({}, {})

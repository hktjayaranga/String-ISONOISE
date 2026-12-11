"""Four proposed regression cases: Implementation complete; execution requires the separately bound v2 authorization."""
import copy
import hashlib
import json
import pytest
from tools.full_rq1_campaign_v3_native_qualification_v1 import core as c
from tools.full_rq1_campaign_v3_native_qualification_v2 import validation as v


@pytest.fixture
def tmp_path(tmp_path_factory, request):
    # Match the verified evidence policy: no pytest convenience symlinks.
    return tmp_path_factory.mktemp(request.node.name, numbered=False)


def fixture(tmp_path, size=64, passed=32):
    contract = {'output_contract': 'PYTHON_BOOL',
                'sources': {'buggy': {'sha256': 'a'*64}, 'golden': {'sha256': 'b'*64}}}
    plan = {'contract_sha256': c.digest(contract), 'planned': []}
    records = []
    for index in range(size):
        value = ['synthetic-%d' % index]
        key = c.input_identity(value)
        plan['planned'].append(dict(proposal_index=index, input=value, input_sha256=key))
        raw = dict(input_sha256=key, contract_sha256=c.digest(contract),
                   source_sha256={k:r['sha256'] for k,r in contract['sources'].items()},
                   results={'buggy': {'outcome': 'DEFINED', 'value': True},
                            'golden': {'outcome': 'DEFINED', 'value': index < passed}})
        path = tmp_path / ('raw-%d.json' % index)
        path.write_text(json.dumps(raw))
        records.append(dict(proposal_index=index,input_sha256=key,
                            raw=dict(path=str(path),sha256=hashlib.sha256(path.read_bytes()).hexdigest())))
    return contract, plan, records


def test_01_any_undefined_required_call_blocks_adequate_counts(tmp_path):
    for outcome in ('INVALID_INPUT','UNDEFINED_EXECUTION','CRASH','TIMEOUT','INCONCLUSIVE','INFRASTRUCTURE_ERROR'):
        root = tmp_path / outcome; root.mkdir()
        contract, plan, records = fixture(root)
        path = root/'raw-20.json'; raw = json.loads(path.read_text())
        raw['results']['buggy'] = {'outcome': outcome}; path.write_text(json.dumps(raw))
        records[20]['raw']['sha256'] = hashlib.sha256(path.read_bytes()).hexdigest()
        result = v.reconcile_records(plan, records, contract)
        assert result['status'] == 'INCOMPLETE' and result['evaluation_metrics'] is None
        assert min(result['label_counts'].values()) >= 5
        assert len(result['observations_after_terminal']) == 43
        assert result['terminal_stop_policy_violated']
        bindings = {(arm,seed): result for arm in c.ARMS for seed in c.SEEDS}
        with pytest.raises(c.CampaignFatal): v.paired_validation_binding(bindings)
        log = [dict(input_sha256=records[20]['input_sha256'],outcome=outcome,cached=False,
                    truth=None,answer=None,noise_flipped=False,protected=False)]
        assert v.qualification_query_status(log)['status'] == 'INCOMPLETE'
        stopped = v.reconcile_records(plan, records[:21], contract)
        assert stopped['status'] == 'INCOMPLETE' and len(stopped['unattempted']) == 43
        assert not stopped['terminal_stop_policy_violated']


def test_02_missing_calls_cannot_qualify_from_20_defined(tmp_path):
    contract, plan, records = fixture(tmp_path, passed=10)
    result = v.reconcile_records(plan, records[:20], contract)
    assert result['label_counts'] == {'PASS': 10, 'FAIL': 10}
    assert result['status'] == 'INCOMPLETE' and len(result['unattempted']) == 44
    assert result['evaluation_metrics'] is None and not result['scientific_acceptance']


def test_03_complete_plan_preserves_20_minimum_and_64_denominator(tmp_path):
    for size, passed in ((20,10),(64,32),(64,62)):
        root=tmp_path/('%d-%d' % (size,passed))
        root.mkdir(); contract, plan, records = fixture(root,size,passed)
        result = v.reconcile_records(plan,records,contract)
        expected = 'FAILED_VALIDATION_ADEQUACY' if passed == 62 else 'VALIDATION_ADEQUACY_SUPPORTED_ACCEPTANCE_PENDING'
        assert result['status'] == expected and result['distinct_defined_inputs'] == size
        assert sum(result['label_counts'].values()) == size
        assert not result['unlabelled'] and not result['unattempted']


def test_04_verifier_reconstructs_and_rejects_forgery(tmp_path, monkeypatch):
    contract, plan, records = fixture(tmp_path)
    result = v.reconcile_records(plan,records,contract)
    monkeypatch.setattr(v,'plan_first64',lambda *args: copy.deepcopy(plan))
    receipt = v.verify_freeze(plan,records,contract,result,[],{}, {}, {})
    assert receipt['physical_execution_verified'] is False
    forged=copy.deepcopy(result); forged['label_counts']['FAIL']=5
    with pytest.raises(c.CampaignFatal): v.verify_freeze(plan,records,contract,forged,[],{}, {}, {})
    for bad in (records+[records[-1]], list(reversed(records))):
        with pytest.raises(c.CampaignFatal): v.reconcile_records(plan,bad,contract)
    path=tmp_path/'raw-0.json'; path.write_text('{}')
    with pytest.raises(c.CampaignFatal): v.reconcile_records(plan,records,contract)

"""Four explicit groups; genuine verifier functions and private tampered evidence."""
import ast
import hashlib
import json
import os
import shutil
import tempfile
from pathlib import Path
from unittest.mock import patch
from tools.full_rq1_campaign_v3.common import CampaignFatal
from tools.full_rq1_seven_subject_fatal_v2 import admission as admission

ROOT = Path(__file__).resolve().parents[2]
TEST_SHA = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
PREFIX = 'tools.full_rq1_seven_subject_fatal_v2.admission.'
# Independent verifier compares these fixed IDs/types/reasons, not pytest exit alone.
RULES = {
 'valid-controller': {'kind':'ACCEPTED','function':'regression_gate(controller=True)'},
 'valid-worker': {'kind':'ACCEPTED','function':'regression_gate(controller=False)'},
 'valid-controller-authority': {'kind':'ACCEPTED','function':'verify_integration_authority(controller=True)'},
 'valid-worker-authority': {'kind':'ACCEPTED','function':'verify_integration_authority(controller=False)'},
 'failed-result': {'kind':'EXPECTED_REJECTION','function':'validate_regression_result','exception_type':'CampaignFatal','reason':'V2 regression evidence missing, failed or contradictory'},
 'wrong-result-auth': {'kind':'EXPECTED_REJECTION','function':'validate_regression_result','exception_type':'CampaignFatal','reason':'V2 regression evidence missing, failed or contradictory'},
 'wrong-result-inventory': {'kind':'EXPECTED_REJECTION','function':'validate_regression_result','exception_type':'CampaignFatal','reason':'V2 regression evidence missing, failed or contradictory'},
 'missing-certificate': {'kind':'EXPECTED_REJECTION','function':'inspect_integration','exception_type':'FileNotFoundError','reason':'EXPECTED_PRIVATE_CERTIFICATE_ABSENT','tamper':'missing-certificate'},
 'tampered-certificate': {'kind':'EXPECTED_REJECTION','function':'inspect_integration','exception_type':'CampaignFatal','reason':'Regression certificate changed','tamper':'certificate-hash'},
 'tampered-authorization': {'kind':'EXPECTED_REJECTION','function':'inspect_integration','exception_type':'CampaignFatal','reason':'V2 implementation approval/input mismatch','tamper':'authorization-hash'},
 'tampered-implementation': {'kind':'EXPECTED_REJECTION','function':'inspect_integration','exception_type':'CampaignFatal','reason':'EXPECTED_PRIVATE_IMPLEMENTATION_HASH_MISMATCH','tamper':'implementation-hash'},
 'tampered-inventory': {'kind':'EXPECTED_REJECTION','function':'inspect_integration','exception_type':'CampaignFatal','reason':'EXPECTED_PRIVATE_INVENTORY_HASH_MISMATCH','tamper':'inventory-hash'},
 'wrong-authority-certificate': {'kind':'EXPECTED_REJECTION','function':'verify_integration_authority(controller=False)','exception_type':'CampaignFatal','reason':'Separate V2 integration/session authority missing'},
 'dispatch-wiring': {'kind':'ACCEPTED','function':'AST_DISPATCH_AND_TRAINING_BOUNDARY'},
 'metadata-import-rejected': {'kind':'EXPECTED_REJECTION','function':'Backend.__call__','exception_type':'CampaignFatal','reason':'Classifier continuation permits zero metadata imports'},
 'valid-future-identity': {'kind':'ACCEPTED','function':'select_future_job'},
 'consumed-identity': {'kind':'EXPECTED_REJECTION','function':'select_future_job','exception_type':'CampaignFatal','reason':'Consumed, substituted or unknown future identity'},
 'unknown-native-error': {'kind':'ACCEPTED','function':'capture_exception(RuntimeError)'},
 'invalid-fingerprint': {'kind':'EXPECTED_REJECTION','function':'validate_core','exception_type':'CampaignFatal','reason':'Missing or unknown fingerprint fields'},
 'private-copy-cleanup': {'kind':'ACCEPTED','function':'PRIVATE_FIXTURE_CLEANUP_AND_PRODUCTION_HASHES'}
}
GROUP_IDS = {
 'test_group_1_genuine_valid_controller_and_worker': ['valid-controller','valid-worker','valid-controller-authority','valid-worker-authority'],
 'test_group_2_exact_evidence_and_hash_rejections': ['failed-result','wrong-result-auth','wrong-result-inventory','missing-certificate','tampered-certificate','tampered-authorization','tampered-implementation','tampered-inventory'],
 'test_group_3_authority_dispatch_and_training_boundary': ['wrong-authority-certificate','dispatch-wiring','metadata-import-rejected'],
 'test_group_4_identity_classifier_and_cleanup': ['valid-future-identity','consumed-identity','unknown-native-error','invalid-fingerprint','private-copy-cleanup']
}


def output():
    p = Path(os.environ['GATE_FIXTURE_OUTPUT_ROOT'])
    expected = ROOT/'data/full-rq1-fatal-v2-gate-integration-fixtures-v2-001'
    assert p == expected and p.resolve() == p and p.is_dir() and not p.is_symlink()
    return p


def digest(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def accepted(events, key, fn):
    result = fn()
    assert result is not False
    events.append({'id':key, **RULES[key], 'verified':True})
    return result


def rejected(events, key, fn, *, missing=None, expected_message=None, tamper=None):
    rule = RULES[key]
    expected = FileNotFoundError if rule['exception_type']=='FileNotFoundError' else CampaignFatal
    try:
        fn()
    except expected as exc:
        assert type(exc) is expected, 'Unexpected exception subclass'
        if missing is not None:
            assert exc.filename == str(missing) and not missing.exists()
        else:
            assert str(exc) == (expected_message or rule['reason']), 'Wrong failure reason/provenance'
        event={'id':key,'kind':rule['kind'],'function':rule['function'],'exception_type':type(exc).__name__,
               'reason':rule['reason'],'actual_reason':str(exc),'actual_filename':exc.filename if isinstance(exc,FileNotFoundError) else None}
        if tamper: event['tamper']=tamper
        events.append(event)
    else:
        raise AssertionError('Required fail-closed rejection did not occur: '+key)
    # All unrelated exceptions escape and fail pytest; none are accepted as expected rejection.


def finish(name, events):
    assert [x['id'] for x in events] == GROUP_IDS[name]
    p=output()/'group-results'/(name+'.json')
    with p.open('x') as f:
        json.dump({'group':name,'status':'PASS','test_sha256':TEST_SHA,'observations':events},f,sort_keys=True,indent=2)


def authority():
    cert=json.loads(admission.REGRESSION_CERTIFICATE.read_text())
    return {'classifier_integration':{'path':str(admission.INTEGRATION_SEAL),'sha256':digest(admission.INTEGRATION_SEAL)},
            'classifier_regression_certificate':{'path':str(admission.REGRESSION_CERTIFICATE),'sha256':digest(admission.REGRESSION_CERTIFICATE)},
            'classifier_regression_receipt':cert['verification_receipt'],'session_id':admission.SESSION_ID,
            'classifier_integration_confirmation':f'I approve the V2 regression-gate integration {digest(admission.INTEGRATION_SEAL)} and verified regression evidence certificate {digest(admission.REGRESSION_CERTIFICATE)} for exactly the 114 untouched jobs at checkpoint {admission.CHECKPOINT}; no historical retry or scientific change.'}


def private_tamper(events, key, kind):
    original_c=admission.C
    seal=json.loads(admission.INTEGRATION_SEAL.read_text())
    cert=json.loads(admission.REGRESSION_CERTIFICATE.read_text())
    protected=[original_c/'V2_REGRESSION_EVIDENCE_CERTIFICATE.json', original_c/'IMPLEMENTATION_AUTHORIZATION_PENDING.json',
               Path(cert['inventory']['path']), ROOT/next(iter(seal['files']))]
    before={str(p):digest(p) for p in protected}
    with tempfile.TemporaryDirectory(prefix=kind+'-',dir=output()/'fixture-work') as raw:
        private=Path(raw); c=private/'metadata';c.mkdir(); clone=private/'root';clone.mkdir()
        for name in ('MINIMAL_REGRESSION_GATE_BRIDGE_PROPOSAL.json','INPUT_BINDINGS.json','IMPLEMENTATION_AUTHORIZATION_PENDING.json',
                     'V2_GATE_IMPLEMENTATION_SEAL.json','V2_REGRESSION_EVIDENCE_CERTIFICATE.json'):
            shutil.copyfile(original_c/name,c/name)
        for relative in seal['files']:
            target=clone/relative;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/relative,target)
        certificate=c/'V2_REGRESSION_EVIDENCE_CERTIFICATE.json'; target=certificate; original_target=original_c/certificate.name
        redirects={}
        if kind=='missing-certificate': certificate.unlink()
        elif kind=='certificate-hash': certificate.write_bytes(certificate.read_bytes()+b'\n')
        elif kind=='authorization-hash':
            target=c/'IMPLEMENTATION_AUTHORIZATION_PENDING.json';original_target=original_c/target.name;target.write_bytes(target.read_bytes()+b'\n')
        elif kind=='implementation-hash':
            relative=next(iter(seal['files']));target=clone/relative;original_target=ROOT/relative;target.write_bytes(target.read_bytes()+b'\n')
        elif kind=='inventory-hash':
            original_target=Path(cert['inventory']['path']);target=private/'inventory.json';target.write_bytes(original_target.read_bytes()+b'\n');redirects[str(original_target)]=target
        else: raise AssertionError('Unknown tamper kind')
        common_sha=admission.sha
        def read_actual_hash(path):
            # Route a fixture-controlled filesystem read, never replace a verification decision/hash with success.
            return common_sha(redirects.get(str(path),path))
        provenance={'kind':kind,'private_copy':target.is_relative_to(private),'unchanged_production':all(digest(p)==h for p,h in before.items()),
                    'original_path':str(original_target),'original_sha256':digest(original_target),
                    'private_path':str(target),'private_sha256':digest(target) if target.exists() else None}
        with patch.object(admission,'C',c),patch.object(admission,'ROOT',clone), \
             patch.object(admission,'INTEGRATION_SEAL',c/'V2_GATE_IMPLEMENTATION_SEAL.json'), \
             patch.object(admission,'REGRESSION_CERTIFICATE',certificate), \
             patch.object(admission,'sha',side_effect=read_actual_hash):
            message=None
            if kind=='implementation-hash':message='V2 source mismatch: '+next(iter(seal['files']))
            if kind=='inventory-hash':message='Regression proof/code/receipt hash mismatch: '+str(original_target)
            rejected(events,key,admission.inspect_integration,missing=certificate if kind=='missing-certificate' else None,
                     expected_message=message,tamper=provenance)
    assert not private.exists()
    assert all(digest(p)==h for p,h in before.items())


def test_group_1_genuine_valid_controller_and_worker():
    events=[]
    accepted(events,'valid-controller',lambda:admission.regression_gate(controller=True))
    accepted(events,'valid-worker',lambda:admission.regression_gate(controller=False))
    accepted(events,'valid-controller-authority',lambda:admission.verify_integration_authority(authority(),controller=True))
    accepted(events,'valid-worker-authority',lambda:admission.verify_integration_authority(authority(),controller=False))
    finish('test_group_1_genuine_valid_controller_and_worker',events)


def test_group_2_exact_evidence_and_hash_rejections():
    events=[];cert=json.loads(admission.REGRESSION_CERTIFICATE.read_text())
    for key,field,value in [('failed-result','failed',1),('wrong-result-auth','authorization_sha256','wrong'),
                            ('wrong-result-inventory','file_inventory_sha256','wrong')]:
        changed=dict(cert['result']);changed[field]=value
        rejected(events,key,lambda changed=changed:admission.validate_regression_result(cert,changed))
    for key,kind in [('missing-certificate','missing-certificate'),('tampered-certificate','certificate-hash'),
                     ('tampered-authorization','authorization-hash'),('tampered-implementation','implementation-hash'),
                     ('tampered-inventory','inventory-hash')]:private_tamper(events,key,kind)
    finish('test_group_2_exact_evidence_and_hash_rejections',events)


def test_group_3_authority_dispatch_and_training_boundary():
    events=[];a=authority();a['classifier_regression_certificate']=dict(a['classifier_regression_certificate'],sha256='wrong')
    rejected(events,'wrong-authority-certificate',lambda:admission.verify_integration_authority(a,controller=False))
    def wiring():
        directory=ROOT/'tools/full_rq1_seven_subject_fatal_v2';sources={p.name:p.read_text() for p in directory.glob('*.py')}
        for source in sources.values():
            assert not any(isinstance(n,ast.Name) and n.id=='regression_verify' for n in ast.walk(ast.parse(source)))
        assert 'tools.full_rq1_seven_subject_fatal_v2.worker' in sources['executor.py']
        assert 'tools.full_rq1_seven_subject_fatal_v2.verification' in sources['executor.py']
        assert 'from .admission import worker_gate' in sources['worker.py']
        assert 'from .admission import verify_execution_authority' in sources['executor.py']
        tree=ast.parse(sources['admission.py']);worker=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='worker_gate')
        text=ast.get_source_segment(sources['admission.py'],worker)
        assert 'verify_integration_authority(a, controller=False)' in text and 'base_authorize' not in text and "['validation']" not in text
        assert 'if j in future_jobs(): worker_gate' in sources['verification.py']
        return True
    accepted(events,'dispatch-wiring',wiring)
    from tools.full_rq1_seven_subject_fatal_v2.controller import Backend
    rejected(events,'metadata-import-rejected',lambda:Backend({}, {})({'phase':'PREFLIGHT'},Path('/unused')))
    finish('test_group_3_authority_dispatch_and_training_boundary',events)


def test_group_4_identity_classifier_and_cleanup():
    events=[];allowed=[{'job_id':'future','subject':'QuixBugs/longest_common_subsequence'}]
    accepted(events,'valid-future-identity',lambda:admission.select_future_job('future',allowed[0]['subject'],allowed))
    rejected(events,'consumed-identity',lambda:admission.select_future_job('consumed',allowed[0]['subject'],allowed))
    from tools.full_rq1_seven_subject_fatal_v1.fingerprint import capture_exception,validate_core
    accepted(events,'unknown-native-error',lambda:capture_exception(RuntimeError('unknown'),{}, {}) is None)
    rejected(events,'invalid-fingerprint',lambda:validate_core({}, {}))
    def cleanup():
        assert not any((output()/'fixture-work').iterdir())
        assert digest(admission.C/'V2_GATE_IMPLEMENTATION_SEAL.json')=='e304b9e70ddc8eb1e6da1e4c889ad362c6655628848801c90cacb43486528a7a'
        assert digest(admission.REGRESSION_CERTIFICATE)=='59569252c566393465878f079403d09cac97c96622f6f7861450a5e6021add9f'
        return True
    accepted(events,'private-copy-cleanup',cleanup)
    finish('test_group_4_identity_classifier_and_cleanup',events)

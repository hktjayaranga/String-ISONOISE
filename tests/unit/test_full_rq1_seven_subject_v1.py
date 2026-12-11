"""Sixteen focused adapter checks. Frozen for separate execution approval."""
import ast,copy
from pathlib import Path
import pytest
from tools.full_rq1_campaign_v3.common import ROOT,load,sha,new_json,CampaignFatal
from tools.full_rq1_seven_subject_v1 import scope,manifest,admission
B=scope.B

@pytest.fixture(autouse=True)
def guarded(request,monkeypatch):
    import subprocess,os
    from tools.full_rq1_campaign_v3 import adapters
    from tools.full_rq1_nine_subject_v3 import validation
    from tools.full_rq1_seven_subject_v1 import replay_worker,replay_executor
    r=load(B/'REGRESSION_MANIFEST_PENDING.json');root=Path(r['output_root'])
    assert root.exists() and load(root/'request.json')['manifest_sha256']==sha(B/'REGRESSION_MANIFEST_PENDING.json')
    blocked=[]
    def deny(*args,**kwargs):
        blocked.append('FORBIDDEN_SOURCE_LEARNING_OR_GENERATION');raise AssertionError('Focused regression scope violated')
    for obj,key in [(subprocess,'run'),(subprocess,'Popen'),(os,'system'),(adapters,'compile_sources'),
                    (adapters.SourcePair,'__call__'),(replay_worker,'run'),(replay_executor.RealExecutor,'__call__'),(validation,'proposals')]:
        monkeypatch.setattr(obj,key,deny)
    yield
    new_json(root/('scope-'+request.node.name+'.json'),{'test_id':request.node.name,'source_and_learning_entrypoints_blocked':True,
        'blocked_requests':blocked,'source_executions':0,'learning_runs':0})

def model():return load(B/'LEARNING_MANIFEST_PENDING.json')

def test_01_exact_implementation_authority():
    assert scope.inputs()['cohort_manifest']['sha256']=='ebf1af83f48f4c9926480dae7cc6c97dd858d502348d6308d1e9c1a552016974'

def test_02_exact_seven_accepted():
    d,c=scope.decisions();assert len(d['datasets'])==len(scope.original()[1])==7 and not d['execution_authorized'] and not c['execution_authorized']

def test_03_both_inadequate_panels_excluded():
    m=model();excluded=load(scope.inputs()['acceptance_manifest']['path'])['excluded_subjects']
    assert len(excluded)==2 and not set(excluded)&{s['canonical_identity'] for s in m['subjects']}

def test_04_all_original_seed_noise_assignments():
    old,_=scope.original();assert all(j in old['plan']['learning'] for j in scope.grid()['untouched_jobs'])

def test_05_all_consumed_denied():
    g=scope.grid();deny={r['job']['job_id'] for r in g['preserved_consumed']}
    assert len(deny)==12 and sum(r['in_proposed_cohort'] for r in g['preserved_consumed'])==8
    assert not deny&{j['job_id'] for j in g['untouched_jobs']}

def test_06_exact_grid_denominators():
    g=scope.grid();assert len(g['original_selected_grid'])==840 and len(g['untouched_jobs'])==832 and g['prospective_pairs']==624

def test_07_pilot_seed202_family_arms():
    p=scope.grid()['pilot_jobs'];assert len(p)==16 and {j['seed'] for j in p}=={202}
    assert len({j['family'] for j in p})==4 and all(sum(j['arm']==a for j in p)==4 for a in ('CLEAN','NOISY_05','NOISY_10','NOISY_20'))

def test_08_full816_disjoint():
    g=scope.grid();p={j['job_id'] for j in g['pilot_jobs']};f={j['job_id'] for j in g['post_pilot_full_jobs']}
    assert len(f)==816 and not p&f and len(p|f)==832

def test_09_metadata_only_imports():
    m=model();assert len(m['plan']['preflight'])==7 and all(j['phase']=='PREFLIGHT' and j['seed']==0 for j in m['plan']['preflight'])
    assert len(admission.permitted(m,'PILOT'))==23 and len(admission.permitted(m,'FULL'))==816

def test_10_raw_dataset_admission(monkeypatch):
    from tools.full_rq1_seven_subject_v1.verification import accepted_subject
    from tools.full_rq1_nine_subject_v3 import validation
    m=model();cert=load(m['certificate']['path'])
    q=load(m['qualification_manifest']['path'])
    frozen=load(Path(q['output_root'])/'all_subject_plans.json')
    # Replay existing immutable proposal records; never invoke a generator.
    monkeypatch.setattr(validation,'proposals',lambda s:iter(frozen[s['canonical_identity']]['proposals']))
    assert all(accepted_subject(s,cert['subjects'][s['canonical_identity']]) for s in m['subjects'])

def test_11_reject_changed_dataset_binding():
    m=model();m['subjects'][0]['validation']['sha256']='0'*64
    with pytest.raises(CampaignFatal):manifest.validate(m)

def test_12_reject_excluded_subject_admission():
    m=model();s=load(scope.inputs()['qualification_manifest']['path'])['subjects']
    m['subjects'].append(next(x for x in s if x['canonical_identity']=='QuixBugs/lcs_length'))
    with pytest.raises(CampaignFatal):manifest.validate(m)

def test_13_reject_consumed_learning_identity():
    m=model();m['plan']['learning'].append(scope.grid()['preserved_consumed'][0]['job'])
    with pytest.raises(CampaignFatal):manifest.validate(m)

def test_14_reject_changed_pilot_noise():
    m=model();jid=m['plan']['pilot_job_ids'][1];j=next(j for j in m['plan']['learning'] if j['job_id']==jid);j['noise_seed']+=1
    with pytest.raises(CampaignFatal):manifest.validate(m)

def test_15_native_replay_routing_equivalence():
    parent=ROOT/'tools/full_rq1_nine_subject_v3';new=ROOT/'tools/full_rq1_seven_subject_v1'
    assert (parent/'replay_worker.py').read_bytes()==(new/'replay_worker.py').read_bytes()
    expected=(parent/'replay_executor.py').read_text().replace('tools.full_rq1_nine_subject_v3.replay_worker','tools.full_rq1_seven_subject_v1.replay_worker').replace('tools.full_rq1_nine_subject_v3.verification','tools.full_rq1_seven_subject_v1.verification')
    assert expected==(new/'replay_executor.py').read_text()
    for name in ('verify_completed','raw_observation','verify_local_failure','verify_job','pilot_go'):
        def body(path):
            node=next(n for n in ast.parse(path.read_text()).body if isinstance(n,ast.FunctionDef) and n.name==name)
            text=ast.get_source_segment(path.read_text(),node).replace('from .certificates import','from tools.full_rq1_nine_subject_v3.certificates import')
            return ast.dump(ast.parse(text),include_attributes=False)
        assert body(parent/'verification.py')==body(new/'verification.py')

def test_16_no_heldout_labels_or_paths_in_worker_contract():
    m=model()
    for s in m['subjects']:
        c=m['worker_contracts'][s['canonical_identity']]
        assert not {'validation','validation_labels','validation_path'}&set(c)
        assert not {'validation','validation_acceptance','envelope_config'}&set(c['source'])
        assert len(c['validation_input_sha256'])==64 and not any(k in c for k in ('cohort_review','certificate'))

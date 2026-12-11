"""Forty frozen synthetic/static cases. Prepared only; execution requires own approval."""
import copy,json,random,ast
from pathlib import Path
import pytest
from tools.full_rq1_campaign_v3.common import ROOT,load,sha,new_json,CampaignFatal,digest
from tools.full_rq1_nine_subject_v3 import scope,certificates,validation,manifest,admission,analysis,controller
B=scope.B

@pytest.fixture(autouse=True)
def guarded(request,monkeypatch):
    import subprocess,os
    from tools.full_rq1_campaign_v3 import adapters
    from tools.full_rq1_nine_subject_v3 import replay_worker,replay_executor
    m=load(B/'REGRESSION_MANIFEST_PENDING.json');root=Path(m['output_root'])
    assert root.exists() and load(root/'request.json')['manifest_sha256']==sha(B/'REGRESSION_MANIFEST_PENDING.json')
    blocked=[]
    def deny(*a,**k):blocked.append('SOURCE_PROCESS_OR_LEARNING');raise AssertionError('Synthetic scope violated')
    for obj,key in [(subprocess,'run'),(subprocess,'Popen'),(os,'system'),(adapters,'compile_sources'),(adapters.SourcePair,'__call__'),
                    (replay_worker,'run'),(replay_executor.RealExecutor,'__call__')]:monkeypatch.setattr(obj,key,deny)
    original=validation.proposals
    def synthetic_only(s):
        assert s['canonical_identity'].startswith('SYNTHETIC/'),'No real validation generation in regression'
        return original(s)
    monkeypatch.setattr(validation,'proposals',synthetic_only)
    yield
    new_json(root/('scope-'+request.node.name+'.json'),{'test_id':request.node.name,'source_and_learning_entrypoints_blocked':True,
             'blocked_requests':blocked,'source_executions':0,'learning_runs':0})


def synthetic():
    alphabet='0123456789_'
    s={'canonical_identity':'SYNTHETIC/one','domain':{'transport':'PYTHON_TYPED_JSON','components':[{'min_length':1,'max_length':10,'alphabet':alphabet,'first_alphabet':alphabet}]},'source_guards':{}}
    c={'arity':1,'finite_original_queries':[],'alphabet':'0123456789','serialized_maximum':9,'short_component_bound':None,'separator':'UNDERSCORE'}
    proposed=[{'proposal_index':i,'input':['_'+str(i)]} for i in range(500)]
    return s,c,proposed


def panel():
    s,c,p=synthetic();plan=validation.freeze(p,s,c,[])
    rows=[{'input':r['input'],'input_sha256':r['input_sha256'],'outcome':'DEFINED_FAIL' if k<5 else 'DEFINED_PASS'} for k,r in enumerate(plan['planned'])]
    return plan,rows


def test_01_method_approval():assert scope.verify_implementation_permission()['approved_methodology_decision']['sha256']==scope.METHOD_SHA

def test_02_original_nine():assert len(scope.original()[1])==9 and not any(s.endswith('/is_valid_parenthesization') for s in scope.original()[1])

def test_03_contracts_unchanged():
    old,roster=scope.original()
    assert all(s in old['subjects'] and s['source_guards']==next(x for x in old['subjects'] if x['canonical_identity']==sid)['source_guards'] for sid,s in roster.items())

def test_04_consumed_denylist():assert len(scope.consumed())==12 and not scope.consumed().intersection(j['job_id'] for j in scope.jobs())

def test_05_seed_noise_assignments():
    old,_=scope.original();assert all(j in old['plan']['learning'] for j in scope.jobs())

def test_06_1068_801():assert len(scope.jobs())==1068 and sum(j['arm']!='CLEAN' for j in scope.jobs())==801

def test_07_pilot202():
    p=scope.inputs()['prospective_frame']['pilot_jobs_proposed_not_authorized'];assert len(p)==16 and all(j['seed']==202 and j in scope.jobs() for j in p) and len({j['family'] for j in p})==4

def test_08_full1052():assert len(scope.jobs())-len(scope.inputs()['prospective_frame']['pilot_jobs_proposed_not_authorized'])==1052

def test_09_route_coverage():
    c=certificates.construct();assert len(c['subjects'])==9 and all(len(x['routes'])==11 for x in c['subjects'].values())

def test_10_original_suite_exceptions():
    _,c,_=synthetic();c['finite_original_queries']=[['_old']];assert certificates.contains(['_old'],c) and not certificates.separate(['_old'],c)

def test_11_underscore_separator():
    _,c,_=synthetic();assert certificates.separate(['_3'],c) and certificates.contains(['3'],c)

def test_12_space_separator():
    _,c,_=synthetic();c.update(arity=2,separator='SPACE',short_component_bound=2);assert certificates.separate([' a','a'],c)

def test_13_correlated_bound():
    c={'arity':2,'finite_original_queries':[],'alphabet':'a','serialized_maximum':421,'short_component_bound':116,'separator':'BOTH_LENGTHS_117_255'}
    assert certificates.contains(['a'*116,'a'*200],c) and certificates.separate(['a'*117,'a'*117],c)

def test_14_stale_certificate():
    c=certificates.construct();c['subjects'][next(iter(c['subjects']))]['serialized_maximum']+=1
    with pytest.raises(CampaignFatal):certificates.verify(c)

def test_15_support_contradiction():
    _,c,_=synthetic();assert not certificates.contains(['z'],c)

def test_16_support_does_not_claim_definedness():assert all(not c['all_queries_source_defined'] for c in certificates.construct()['subjects'].values())

def test_17_draw_determinism():
    a=validation.Draw('SYNTHETIC/a');b=validation.Draw('SYNTHETIC/a');assert [a.integer(255) for _ in range(20)]==[b.integer(255) for _ in range(20)]

def test_18_first64():
    s,c,p=synthetic();f=validation.freeze(p,s,c,[]);assert len(f['planned'])==64 and f['planned'][0]['input']==['_0'] and f['planned'][-1]['input']==['_63']

def test_19_exclusions():
    s,c,p=synthetic();key=certificates.input_identity(['_0']);f=validation.freeze(p,s,c,[key]);assert f['planned'][0]['input']==['_1'] and f['decisions'][0]['decision']=='FORBIDDEN'

def test_20_no_outcome_selection():
    s,c,p=synthetic();p[0]['label']='PASS'
    with pytest.raises(CampaignFatal):validation.freeze(p,s,c,[])

def test_21_all64_and5_5():
    p,r=panel();assert validation.admit(p,r)['status']=='VERIFIED_VALIDATION';assert validation.admit(p,r[:-1])['status']=='FAILED_VALIDATION_ADEQUACY'

def test_22_undefined_incomplete_no_refill():
    p,r=panel();r[10]['outcome']='TIMEOUT';assert not validation.admit(p,r)['all_selected_defined']

def test_23_typed_contracts():
    from tools.full_rq1_campaign_v3_native_qualification_v1.contracts import label_pair
    from tools.full_rq1_campaign_v3.domain import valid_input
    s,_,_=synthetic();assert not valid_input([True],s['domain'],{})

def test_24_metadata_only_import():
    import inspect
    text=inspect.getsource(controller.Backend.__call__);assert "'new_source_calls':0" in text and 'copy_exact(bound(truth)' in text

def test_25_undefined_oracle_abort():
    from tools.full_rq1_stage_c3_v1.audit import StrictExecutionOracle,UnlabelledExecution
    class Backend:
        def execute(self,*a):return {'outcome':'INVALID_INPUT'}
    class Split:
        def guard(self,*a):pass
    class Log:
        def append(self,*a):pass
    with pytest.raises(UnlabelledExecution):StrictExecutionOracle(Backend(),Split(),Log(),lambda:'SYNTHETIC').run('buggy',(' ',))

def test_26_human_query_abort():
    from tools.full_rq1_stage_c3_v1.audit import StrictExecutionOracle,UnlabelledExecution
    calls=[]
    class Backend:
        def execute(self,role,value):calls.append(role);return {'outcome':'TIMEOUT'}
    class Split:
        def guard(self,*a):pass
    class Log:
        def append(self,*a):pass
    with pytest.raises(UnlabelledExecution):StrictExecutionOracle(Backend(),Split(),Log(),lambda:'SYNTHETIC').label(('x',))
    assert calls==['buggy']

def test_27_invalid_has_no_label():
    p,r=panel();r[0]['outcome']='CRASH';v=validation.admit(p,r);assert v['PASS']+v['FAIL']==63 and v['accepted'] is False

def test_28_noise_cache_and_protected():
    from tools.full_rq1_stage_c3_v1.verification import verify_noise
    assert callable(verify_noise)
    old=Path(ROOT/'tools/full_rq1_nine_subject_v2/replay_worker.py').read_text();new=Path(ROOT/'tools/full_rq1_nine_subject_v3/replay_worker.py').read_text();assert old==new

def test_29_native_body_identical():assert (ROOT/'tools/full_rq1_nine_subject_v2/replay_worker.py').read_bytes()==(ROOT/'tools/full_rq1_nine_subject_v3/replay_worker.py').read_bytes()

def test_30_rng_order_replay():
    from tools.full_rq1_oracle_replay_v2.contract import capture_rng,replay_predictions,order_binding,restore_order
    import numpy as np
    before = capture_rng(); inputs = [('a', 'b'), ('ab', ''), ('', 'ba')]
    from string_isonoise.grammar2fix.complete_oracle import CompleteOracle
    from string_isonoise.grammar2fix.serialization import Serialization
    graph = {'schema_version': 1, 'oracle_kind': 'OG_complete_Grammar2Fix', 'multiple_inputs': True,
             'parsers': [{'fmin': 'a_b', 'assignment': [['a', 'b']], 'negative_assignment': None, 'start': 'S',
                'states': {'S': {'start': True, 'final': False, 'transitions': {'all_fmin1': 'q1'}},
                           'q1': {'start': False, 'final': False, 'transitions': {'_': 'q2'}},
                           'q2': {'start': False, 'final': False, 'transitions': {'all_fmin2': 'F'}},
                           'F': {'start': False, 'final': True, 'transitions': None}}}]}
    oracle = CompleteOracle(graph, Serialization(2, 'ab'))
    f = lambda pair: (oracle(pair), float(np.random.random()), random.random())
    assert replay_predictions(f, inputs, before) == replay_predictions(f, inputs, before)
    assert capture_rng() == before


    # Also exercise the observed transition insertion-order mechanism.

    graph = {'parsers': [{'states': {'S': {'transitions': {'z': 'q', 'a': 'q'}}, 'q': {'transitions': None}}}]}
    binding = order_binding(graph)
    restored = restore_order(json.loads(json.dumps(graph, sort_keys=True)), binding)
    assert list(restored['parsers'][0]['states']['S']['transitions']) == ['z', 'a']
    bad = copy.deepcopy(binding); bad['branches'][0]['transitions']['S'] = ['a', 'a']
    with pytest.raises(CampaignFatal): restore_order(graph, bad)


def test_31_unknown_native_provenance():
    from tools.full_rq1_nine_subject_v2.failure import native_delimiter_failure
    assert native_delimiter_failure({'error_type':'KeyError','native_key':'other'}, {}, '') is False

def test_32_wrapper_error_global():
    from tools.full_rq1_nine_subject_v3.replay_executor import shared_worker_failure
    with pytest.raises(CampaignFatal):shared_worker_failure({'error_type':'NameError'})

def test_33_host_identity_static():
    h=scope.host_binding('QUALIFICATION');assert h['controller_cgroup']!=h['fixture_cgroup'] and h['control_group'].startswith('/system.slice/string-isonoise-nine-')

def test_34_cleanup_fail_closed():
    import inspect
    from tools.full_rq1_nine_subject_v3.qualification import Backend
    assert "raise CampaignFatal('Qualification containment cleanup failed')" in inspect.getsource(Backend.__call__)

def test_35_symlink_inventory(monkeypatch):
    from tools.full_rq1_campaign_v3.common import inventory
    root=Path(load(B/'REGRESSION_MANIFEST_PENDING.json')['output_root'])/'synthetic-inventory';root.mkdir();(root/'a').write_text('x')
    assert set(inventory(root))=={'a'}
    original=Path.is_symlink
    monkeypatch.setattr(Path,'is_symlink',lambda p:True if p==root else original(p))
    with pytest.raises(CampaignFatal):inventory(root)

def test_36_authorization_boundaries():
    assert admission.execution_confirmation('PILOT','x')!=admission.execution_confirmation('QUALIFICATION','x')
    assert admission.resource_confirmation('PILOT','x')!=admission.resource_confirmation('QUALIFICATION','x')

def test_37_local_failure_next_job_no_retry(monkeypatch):
    from tools.full_rq1_campaign_v3 import runner
    root=Path(load(B/'REGRESSION_MANIFEST_PENDING.json')['output_root'])/'synthetic-ledger'
    jobs=[{'job_id':'synthetic-'+str(i),'phase':'VALIDATION','subject':'SYNTHETIC/a'} for i in range(2)]
    m={'_manifest_sha256':'m','plan':{'preparation':jobs},'output_root':str(root)}
    a={'_authorization_sha256':'a','session_id':'synthetic-session','phase':'QUALIFICATION','permitted_job_ids':[j['job_id'] for j in jobs],'session_job_limit':2,'session_wall_seconds':10}
    seen=[]
    def backend(j,folder):seen.append(j['job_id']);return {'status':'FAILED_VALIDATION_ADEQUACY' if len(seen)==1 else 'VERIFIED_VALIDATION','metrics':None}
    result=runner.run_core(m,a,{'run_wall_seconds':1,'minimum_free_disk_bytes':0},root,backend)
    assert result['processed']==2 and result['status']=='SESSION_FINISHED' and not runner.remaining_jobs(m,a['permitted_job_ids'],set(seen))

def test_38_real_session_entrypoint_mocked(monkeypatch):
    # Reach real service-session entrypoint with containment mocked and no workload.
    from tools.full_rq1_campaign_v3 import host,runner
    from tools.full_rq1_nine_subject_v3 import controller as c
    root=Path(load(B/'REGRESSION_MANIFEST_PENDING.json')['output_root'])/'synthetic-session'
    m={'output_root':str(root),'host_readiness_root':str(root)+'-ready','host_binding':{'test':True}}
    a={'session_id':'synthetic','phase':'QUALIFICATION'};p={'thread_environment':{}}
    monkeypatch.setattr(c,'authorize',lambda *a:(m,dict(a={})|{'session_id':'synthetic','phase':'QUALIFICATION'},p))
    monkeypatch.setattr(c,'controller_limit',lambda p:None);monkeypatch.setattr(host.checked,'_service_only',lambda b:None)
    monkeypatch.setattr(host,'prepare',lambda *a:{});monkeypatch.setattr(host,'verify_snapshot',lambda *a:None);monkeypatch.setattr(host,'finish',lambda *a:None)
    monkeypatch.setattr(host,'verify_readiness',lambda *a:None);monkeypatch.setattr(runner,'run_core',lambda *a,**k:{'status':'SESSION_FINISHED','processed':0})
    monkeypatch.setattr(runner,'validate_resume',lambda *a:None)
    for k,v in {'PYTHONHASHSEED':'0','PYTHONDONTWRITEBYTECODE':'1','LC_ALL':'C'}.items():monkeypatch.setenv(k,v)
    mf=root.parent/'synthetic-manifest.json';af=root.parent/'synthetic-authorization.json';rr=root.parent/'synthetic-resume.json'
    new_json(mf,{});new_json(af,{});new_json(rr,{'synthetic_checkpoint':True})
    assert c.session(mf,af,'QUALIFICATION',rr)['status']=='SESSION_FINISHED'

def test_39_changed_observation_rejected():
    p,r=panel();r[0]['input']=['_changed']
    with pytest.raises(CampaignFatal):validation.admit(p,r)

def test_40_completion_denominators():
    jobs=[{'job_id':str(i),'subject':'SYNTHETIC/a','seed':101,'arm':a} for i,a in enumerate(['CLEAN','NOISY_05','NOISY_10','NOISY_20'])]
    t={'0':{'status':'VERIFIED'},'1':{'status':'FAILED_LEARNING'}};out=analysis.completion(jobs,t)['SYNTHETIC/a']
    assert out['arms']['NOISY_05']['completion_fraction']==0 and out['paired_completion']['NOISY_05']['completion_delta_noisy_minus_clean']==-1

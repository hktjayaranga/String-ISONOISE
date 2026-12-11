"""Synthetic-only campaign contracts. Never launch a benchmark, compiler or GE learner."""
from pathlib import Path
import copy
import json
import string
import ast
import pytest
from tools.full_rq1_campaign_v1.common import *
from tools.full_rq1_campaign_v1.manifest import schedule, job_id, validate_policy, create, authorize
from tools.full_rq1_campaign_v1.compatibility import query_support, CHAR_ALPHABET, suite_sha256
from tools.full_rq1_campaign_v1.adapters import valid_input, CampaignBackend, SourcePair
from tools.full_rq1_campaign_v1.ledger import Ledger,replay
from tools.full_rq1_campaign_v1.runner import run_core,remaining_jobs
from tools.full_rq1_campaign_v1.report import summarize
from tools.full_rq1_stage_c3_v1.contract import FrozenSplit, input_identity,IntegrationError
from tools.full_rq1_stage_c3_v1.audit import StrictExecutionOracle,EventLog,UnlabelledExecution,AuditedRecorder
from string_isonoise.models import Label


def cohort():
    return [{'canonical_identity':f'{family}/synthetic-{i}','benchmark_family':family,'rank_in_family':i}
            for family in FAMILIES for i in (1,2,3)]


def mini():
    subjects=cohort();plan=schedule(subjects)
    return {'subjects':subjects,'plan':plan,'_manifest_sha256':'a'*64}


def policy():
    p={k:1 for k in ('learning_wall_seconds_per_run','evaluation_wall_seconds_per_run','verification_wall_seconds_per_run','source_call_wall_seconds',
                     'compiler_wall_seconds','cleanup_grace_seconds','output_cap_bytes','file_cap_bytes',
                     'worker_cpu_soft_seconds','worker_cpu_hard_seconds','evaluation_cpu_soft_seconds','evaluation_cpu_hard_seconds',
                     'source_call_cpu_soft_seconds','source_call_cpu_hard_seconds','compiler_cpu_soft_seconds','compiler_cpu_hard_seconds',
                     'verification_cpu_soft_seconds','verification_cpu_hard_seconds')}
    return dict(p,concurrency=1,shared_failure_subject_threshold=2,aggregate_fixture_memory_bytes=2**31,aggregate_fixture_swap_bytes=0,
                aggregate_fixture_max_pids=32,per_process_address_space_bytes=1610612736,run_wall_seconds=3,
                service_seconds_per_job=10,minimum_free_disk_bytes=1,maximum_run_evidence_bytes=2**30,readiness_max_age_seconds=3600)


def auth(jobs,session='session-synthetic'):
    return {'permitted_job_ids':jobs,'session_id':session,'session_job_limit':len(jobs),
            'session_wall_seconds':10000,'_authorization_sha256':'b'*64}


def test_grid_and_shared_clean():
    p=schedule(cohort());jobs=p['learning']
    assert len(jobs)==len({j['job_id'] for j in jobs})==1440
    assert len(p['preflight'])==12 and len(p['pilot_job_ids'])==16
    assert sum(j['arm']=='CLEAN' for j in jobs)==360
    assert sum(j['rate']>0 for j in jobs)==1080
    assert {j['seed'] for j in jobs}==set(SEEDS)
    for s in cohort():
        for seed in SEEDS:
            selected=[j for j in jobs if j['subject']==s['canonical_identity'] and j['seed']==seed]
            assert [j['rate'] for j in selected]==[0,.05,.1,.2]
            assert len({j['noise_seed'] for j in selected})==4


def test_outcome_independent_selection_and_unique_pilot():
    p=schedule(cohort());q=schedule(list(reversed(cohort())))
    assert p==q
    assert all(j['seed']==101 for j in p['learning'] if j['job_id'] in p['pilot_job_ids'])
    assert {j['family'] for j in p['learning'] if j['job_id'] in p['pilot_job_ids']}==set(FAMILIES)


def test_no_invented_12_cohort(tmp_path):
    with pytest.raises(CampaignFatal,match='3/3/3/3'):
        create([],str(ROOT/'data/full-rq1-campaign-absent'),{}, {},'/tmp')


@pytest.mark.parametrize('field,value',[('concurrency',2),('aggregate_fixture_swap_bytes',1),
 ('aggregate_fixture_memory_bytes',4*2**30),('source_call_wall_seconds',0),('run_wall_seconds',1),
 ('worker_cpu_soft_seconds',3),('output_cap_bytes',None)])
def test_resource_policy_fail_closed(field,value):
    p=policy();p[field]=value
    with pytest.raises(CampaignFatal):validate_policy(p)


def test_resource_policy_complete():validate_policy(policy())


def test_domain_prediction_003_is_not_noise_result():
    d={'components':[{'alphabet':'()','first_alphabet':'()','min_length':0,'max_length':20}], 'transport':'PYTHON_TYPED_JSON'}
    r=query_support(d)
    assert r['status']=='KNOWN_ALPHABET_CONFLICT' and set(string.ascii_letters)<=set(r['missing_characters'])
    assert not valid_input(['a(('],d,{})
    d['components'][0]['alphabet']=CHAR_ALPHABET
    d['components'][0]['first_alphabet']=CHAR_ALPHABET
    assert query_support(d)['status']=='ALPHABET_COVERS_PINNED_FUZZERS'
    assert not query_support(d)['covers_all_adaptive_queries']


@pytest.mark.parametrize('text,expected',[('',False),('abc',True),('abcd',False),('abc   longtail',True),('-n',False)])
def test_consumed_token_and_transport(text,expected):
    d={'components':[{'alphabet':string.ascii_lowercase+' -','first_alphabet':string.ascii_lowercase+' -',
                      'min_length':0,'max_length':30}],'transport':'GNU_ECHO_ONE_ARGUMENT'}
    assert valid_input([text],d,{'scanf_s_requires_token':True,'scanf_s_buffer_bytes':4}) is expected


def test_collision_before_physical_calls_and_no_validation_labels(tmp_path):
    vals=[{'input':[f'held{i}'],'label':'PASS' if i<10 else 'FAIL'} for i in range(20)]
    split=FrozenSplit(vals,[('seed',)],('seed',));b=split.worker_binding()
    assert set(b)=={'validation_input_sha256','training_input_sha256','protected_input_sha256'}
    assert 'held0' not in json.dumps(b) and 'PASS' not in json.dumps(b)
    log=EventLog(tmp_path/'events.jsonl')
    class Backend:
        def execute(self,*a):pytest.fail('Held-out source must never run')
    oracle=StrictExecutionOracle(Backend(),split,log,lambda:'pre_scan')
    with pytest.raises(IntegrationError):oracle.run('buggy',('held0',))
    log.close()
    assert json.loads((tmp_path/'events.jsonl').read_text())['event']=='BLOCKED_VALIDATION_COLLISION'


@pytest.mark.parametrize('state',['INVALID_INPUT','UNDEFINED_EXECUTION','CRASH','TIMEOUT','INCONCLUSIVE'])
def test_nonsemantic_never_labels(tmp_path,state):
    split=FrozenSplit([{'input':[f'held{i}'],'label':'PASS' if i<10 else 'FAIL'} for i in range(20)],[('s',)],('s',))
    class Backend:
        def execute(self,*a):return {'outcome':state,'physical_execution_count':0}
    log=EventLog(tmp_path/'events.jsonl');oracle=StrictExecutionOracle(Backend(),split,log,lambda:'learning')
    with pytest.raises(UnlabelledExecution):oracle.label(('s',))
    log.close()
    assert all(r.get('label') is None for r in map(json.loads,(tmp_path/'events.jsonl').read_text().splitlines()))


def test_source_specific_python_type_not_bool_int_equivalence(tmp_path,monkeypatch):
    from tools.full_rq1_campaign_v1 import adapters
    def pair(*args):
        d=tmp_path/'calls'/'000';d.mkdir()
        records={}
        for role,typ,value in [('buggy','int',1),('golden','bool',True)]:
            p=d/(role+'.json');new_json(p,{'status':'RETURNED','type':typ,'value':value})
            records[role]={'result_path':str(p),'result_sha256':sha(p)}
        return {'outcome':'DEFINED_FAIL','records':records}
    monkeypatch.setattr(adapters,'evaluate_python',pair)
    s={'benchmark_family':'QuixBugs','canonical_identity':'synthetic','python_return_type':'bool'}
    r=SourcePair(s,tmp_path,{},0)(('x',))
    assert r['outcome']=='INCONCLUSIVE' and r['values'] is None


def test_ledger_integrity_lock_and_no_retry(tmp_path):
    p=tmp_path/'log.jsonl';l=Ledger(p);l.append('START',job_id='x')
    with pytest.raises(BlockingIOError):Ledger(p)
    l.append('TERMINAL',job_id='x',status='FAILED_LEARNING');l.close()
    assert len(replay(p))==2
    rows=p.read_text().replace('FAILED_LEARNING','VERIFIED');p.write_text(rows)
    with pytest.raises(CampaignFatal):replay(p)


def test_failure_isolation_no_automatic_retry(tmp_path):
    m=mini();jobs=m['plan']['preflight'][:2];seen=[]
    def fake(job,path):
        seen.append(job['job_id']);new_json(path/'synthetic_evidence.json',{'not_a_scientific_run':True})
        return {'status':'FAILED_SOURCE_PREFLIGHT' if len(seen)==1 else 'VERIFIED_PREFLIGHT','metrics':None}
    root=tmp_path/'campaign';result=run_core(m,auth([j['job_id'] for j in jobs]),policy(),root,fake)
    assert result['processed']==2 and len(seen)==2
    assert (root/'sessions/session-synthetic/progress-0002.json').is_file()
    with pytest.raises(CampaignFatal,match='resume'):run_core(m,auth([j['job_id'] for j in jobs]),policy(),root,fake)
    assert summarize(m,root)['outcome_counts']=={'NOT_ATTEMPTED':1440}


def test_shared_failure_stops(tmp_path):
    m=mini();jobs=m['plan']['preflight'][:2]
    def fake(*a):raise CampaignFatal('CONTAINMENT_CHANGED')
    result=run_core(m,auth([j['job_id'] for j in jobs]),policy(),tmp_path/'campaign',fake)
    assert result['processed']==1 and result['status']=='STOPPED_FATAL'
    rows=replay(tmp_path/'campaign/outcomes.jsonl')
    assert len([r for r in rows if r['event']=='START'])==1


def test_resume_exact_checkpoint_no_started_retry(tmp_path):
    m=mini();jobs=m['plan']['preflight'][:2];root=tmp_path/'campaign'
    first=auth([j['job_id'] for j in jobs]);first['session_job_limit']=1
    def fake(*a):return {'status':'FAILED_SOURCE_PREFLIGHT','metrics':None}
    run_core(m,first,policy(),root,fake)
    checkpoint=sha(root/'outcomes.jsonl');a=auth([j['job_id'] for j in jobs],'session-second')
    record={'status':'APPROVED_CAMPAIGN_RESUME','manifest_sha256':m['_manifest_sha256'],
            'checkpoint_sha256':checkpoint,'session_id':a['session_id'],'researcher_name':'Synthetic fixture','review_date':'2000-01-01',
            'confirmation':f"I authorize resume session {a['session_id']} from exact checkpoint {checkpoint}, without retrying any started or terminal job.",
            'permitted_remaining_job_ids':[jobs[1]['job_id']]}
    run_core(m,a,policy(),root,fake,resume_record=record)
    rows=replay(root/'outcomes.jsonl');starts=[r['job_id'] for r in rows if r['event']=='START']
    assert len(starts)==len(set(starts))==2


def test_failed_metric_and_no_preflight_learning_guards(tmp_path):
    m=mini();j=m['plan']['learning'][0]
    def fake(*a):pytest.fail('No source preflight')
    r=run_core(m,auth([j['job_id']]),policy(),tmp_path/'campaign',fake)
    assert r['processed']==0 and summarize(m,tmp_path/'campaign')['complete_pairs']==0


def test_source_instrumentation_all_routes_and_native_rng():
    import numpy as np
    from string_isonoise.grammar2fix.baseline_worker import instrument_source
    from string_isonoise.grammar2fix.c_baseline_worker import instrument_c_source
    upstream=Path('/home/thilina-jayaranga/Documents/grammar2fix')
    for name,fam in [('QuixBugs_GE.py','QuixBugs'),('Codeflaws_GE.py','Codeflaws'),('Introclass_GE.py','IntroClass')]:
        source=(upstream/name).read_text()
        patched=instrument_source(source) if fam=='QuixBugs' else instrument_c_source(source,fam)
        ast.parse(patched)
        assert patched.count('sison_choose_seed(')==1
        tree=ast.parse(patched)
        assert 'sison_recorder.begin(' in patched
        assert any(isinstance(n,ast.Assign) and isinstance(n.value,ast.Constant) and n.value.value is False and
                   any(isinstance(t,ast.Attribute) and t.attr=='active' for t in n.targets) for n in ast.walk(tree))
    np.random.seed(101);np.random.choice([0,2,3]);expected=np.random.randint(0,100000,size=4).tolist()
    np.random.seed(101);cases=[[['x'],None],[['y'],None],[['z'],None],[['q'],None]]
    selected=cases[np.random.choice([0,2,3])]
    assert selected[0] in [['x'],['z'],['q']]
    assert np.random.randint(0,100000,size=4).tolist()==expected
    text=(ROOT/'tools/full_rq1_campaign_v1/worker.py').read_text()
    assert "selected = test_cases[np.random.choice(failing_indexes)]" in text


def test_all_canonical_static_fingerprints_and_no_fake_cohort():
    from tools.full_rq1_campaign_v1.compatibility import build_matrix
    m=build_matrix()
    assert m['all_candidates_accounted']==348 and len(m['rows'])==348
    assert m['verified_final_eligible_subjects']==0
    assert sum(r['in_current_detailed_frontier'] for r in m['rows'])==23
    ivp=next(r for r in m['rows'] if r['canonical_identity']=='QuixBugs/is_valid_parenthesization')
    assert ivp['validation']['count']==64 and not ivp['validation']['learning_compatible']
    assert ivp['query_support']['status']=='KNOWN_ALPHABET_CONFLICT'


def test_pending_or_wrong_manifest_stops_before_any_executor(tmp_path,monkeypatch):
    from tools.full_rq1_campaign_v1.cli import main
    manifest=tmp_path/'m.json';approval=tmp_path/'a.json'
    new_json(manifest,{'schema':'complete-rq1-campaign-v1','status':'BLOCKED_COHORT_PENDING'})
    new_json(approval,{'status':'PENDING'})
    def forbidden(*a,**kw):pytest.fail('No external process allowed')
    import subprocess
    monkeypatch.setattr(subprocess,'Popen',forbidden)
    assert main(['check','--manifest',str(manifest),'--authorization',str(approval),'--phase','FULL'])==2
    assert main(['run','--manifest',str(manifest),'--authorization',str(approval),'--phase','FULL','--readiness',str(tmp_path/'missing')])==2


def test_current_resource_schema_host_paths_are_reused():
    import inspect
    from tools.full_rq1_campaign_v1 import host
    text=inspect.getsource(host.checked.prepare)+inspect.getsource(host.checked.readback)
    assert 'aggregate_fixture_memory_bytes' in text and 'aggregate_fixture_swap_bytes' in text
    assert 'policy["aggregate_memory_bytes"]' not in text
    assert 'require_empty' in inspect.getsource(host.finish)


def test_nested_inventory_files_are_not_omitted(tmp_path):
    new_json(tmp_path/'child/file_inventory.json',{'x':'y'})
    assert 'child/file_inventory.json' in inventory(tmp_path)


def test_raw_role_value_reconstruction_rejects_tampering(tmp_path):
    from tools.full_rq1_campaign_v1.verification import raw_pairs
    source=tmp_path.resolve();case=source/'calls/000';case.mkdir(parents=True)
    args=case/'args.json';new_json(args,['synthetic'])
    records={};values={}
    for role,value in [('buggy',True),('golden',False)]:
        (source/(role+'.py')).write_text('# synthetic only, never executed\n')
        result=case/(role+'-result.json');new_json(result,{'status':'RETURNED','type':'bool','value':value})
        stdout=case/(role+'-stdout.bin');stdout.write_bytes(b'')
        stderr=case/(role+'-stderr.bin');stderr.write_bytes(b'')
        records[role]={'argv':['synthetic-python','-I','synthetic-worker',str(source/(role+'.py')),'synthetic',str(args)],
                       'returncode':0,'timed_out':False,'output_cap_hit':False,
                       'stdout_path':str(stdout),'stdout_sha256':sha(stdout),'stderr_path':str(stderr),'stderr_sha256':sha(stderr),
                       'result_path':str(result),'result_sha256':sha(result)}
        values[role]={'type':'bool','value':value}
    pair={'canonical_identity':'QuixBugs/synthetic','input':['synthetic'],'input_sha256':input_identity(['synthetic']),
          'records':records,'outcome':'DEFINED_FAIL','args_path':str(args),'args_sha256':sha(args),'values':values}
    new_json(case/'pair_result.json',pair)
    subject={'canonical_identity':'QuixBugs/synthetic','benchmark_family':'QuixBugs','python_return_type':'bool'}
    assert raw_pairs(source,subject)==({input_identity(['synthetic']):'DEFINED_FAIL'},2)
    pair['values']['buggy']['value']=False
    (case/'pair_result.json').write_text(json.dumps(pair))
    with pytest.raises(CampaignFatal,match='comparable'):raw_pairs(source,subject)


def test_host_snapshot_readback_and_cleanup_not_exit_code():
    from tools.full_rq1_campaign_v1.host import verify_snapshot
    binding={'service_unit':'synthetic.service','control_group':'/system.slice/synthetic.service','service_uid':1000}
    p=policy();leaf={'procs':[],'memory_max':p['aggregate_fixture_memory_bytes'],'memory_swap_max':0,'pids_max':32}
    s={'service_unit':'synthetic.service','uid':1000,'service_owner_uid':1000,'fixture_owner_uid':1000,'fixture_mode':0o700,
       'writable_cgroup_mount':True,'delegated_controllers':['cpu','memory','pids'],'enabled_controllers':['cpu','memory','pids'],
       'systemd_identity':{'ControlGroup':binding['control_group'],'Delegate':'yes','User':'thilina-jayaranga',
            'DelegateSubgroup':'controller','MainPID':'123'},'controller_pid':123,
       'fixture_memory_max':p['aggregate_fixture_memory_bytes'],'fixture_memory_swap_max':0,'fixture_pids_max':32,
       'leaves':{n:copy.deepcopy(leaf) for n in ('worker','call','evaluation')}}
    verify_snapshot(s,binding,p)
    for key,value in [('procs',['999']),('memory_swap_max',1),('pids_max',33)]:
        broken=copy.deepcopy(s);broken['leaves']['call'][key]=value
        with pytest.raises(CampaignFatal):verify_snapshot(broken,binding,p)


def test_actual_schema_prepare_and_readback_identity_are_same_bound_functions():
    from tools.full_rq1_campaign_v1 import host
    from tools.full_rq1_ivp_pilot_v3 import host as prior
    import inspect
    assert host.checked is prior
    assert 'checked.prepare(manifest,policy)' in inspect.getsource(host.prepare)
    assert 'checked.readback(manifest,policy' in inspect.getsource(host.readback)
    tree=ast.parse((ROOT/'tools/full_rq1_campaign_v1/executor.py').read_text())
    assert not any(isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='exec' for n in ast.walk(tree))


def test_interrupted_started_job_never_retried(tmp_path):
    m=mini();j=m['plan']['preflight'][0];root=tmp_path/'campaign';root.mkdir()
    new_json(root/'campaign.json',{'manifest_sha256':m['_manifest_sha256']})
    ledger=Ledger(root/'outcomes.jsonl');ledger.append('START',job_id=j['job_id'],session_id='old');ledger.close()
    checkpoint=sha(root/'outcomes.jsonl');a=auth([j['job_id']],'session-interrupted')
    record={'status':'APPROVED_CAMPAIGN_RESUME','manifest_sha256':m['_manifest_sha256'],'checkpoint_sha256':checkpoint,
            'session_id':a['session_id'],'researcher_name':'Synthetic','review_date':'2000-01-01',
            'confirmation':f"I authorize resume session {a['session_id']} from exact checkpoint {checkpoint}, without retrying any started or terminal job.",
            'permitted_remaining_job_ids':[]}
    def never(*a):pytest.fail('Started job cannot be retried')
    run_core(m,a,policy(),root,never,resume_record=record)
    assert [r['status'] for r in replay(root/'outcomes.jsonl') if r['event']=='TERMINAL']==['INTERRUPTED_UNVERIFIED']


def test_incomplete_metrics_stop_as_integrity_failure(tmp_path):
    m=mini();j=m['plan']['preflight'][0]
    def bad(*a):return {'status':'FAILED_SOURCE_PREFLIGHT','metrics':{'accuracy':1}}
    r=run_core(m,auth([j['job_id']]),policy(),tmp_path/'campaign',bad)
    assert r['status']=='STOPPED_FATAL'
    assert 'measured metrics' in r['failure']


@pytest.mark.parametrize('change',['status','manifest','implementation','resource','phase','scope','date','confirmation','deadline','session'])
def test_authorization_negatives_from_otherwise_bound_synthetic_manifest(tmp_path,monkeypatch,change):
    from tools.full_rq1_campaign_v1 import manifest as mod
    m=mini();m.pop('_manifest_sha256');p=policy()
    # Synthetic calibration receipt: tests record validation only; no cgroup or compiler runs.
    p['c_diagnostic_address_space_bytes']=p['per_process_address_space_bytes']
    cp=tmp_path/'synthetic-calibration.json'
    new_json(cp,{'status':'VERIFIED_DISPOSABLE_C_DIAGNOSTIC_CONTAINMENT','resource_values_sha256':digest(p)})
    p['c_sanitizer_resource_contract']='APPROVED_CALIBRATED';p['c_calibration_receipt']={'path':str(cp),'sha256':sha(cp)}
    pp=tmp_path/'policy.json';new_json(pp,p)
    python=str(ROOT/'.venv/bin/python')
    m.update(schema='complete-rq1-campaign-v1',planned_learning_runs=1440,planned_comparisons=1080,
             candidate_frame_sha256=UNIVERSE_SHA,ranked_metadata_sha256=RANKED_SHA,implementation_sha256=implementation(),
             dependencies={python:sha(python)},python_path=python,resource_policy={'path':str(pp),'sha256':sha(pp)},
             output_root=str(tmp_path/'not-created'),upstream_root='/synthetic',host_binding={},
             family_counts={f:3 for f in FAMILIES},worker_contracts={})
    monkeypatch.setattr(mod,'create',lambda *a:copy.deepcopy(m))
    mp=tmp_path/'manifest.json';new_json(mp,m)
    a={'status':'APPROVED_CAMPAIGN_PHASE','manifest_sha256':sha(mp),'implementation_list_sha256':digest(m['implementation_sha256']),
       'resource_policy_sha256':sha(pp),'phase':'PREFLIGHT','researcher_name':'Synthetic fixture','review_date':'2000-01-01',
       'confirmation':f'I authorize only the exact PREFLIGHT jobs and resource policy bound to campaign manifest {sha(mp)}; no automatic retry or scientific changes.',
       'permitted_job_ids':[j['job_id'] for j in m['plan']['preflight']],'session_job_limit':12,'session_id':'session-synthetic','session_wall_seconds':100,
       'output_root':m['output_root'],'worker_contracts_sha256':{}}
    ap=tmp_path/'authorization.json';new_json(ap,a)
    assert mod.authorize(mp,ap,'PREFLIGHT')[1]['status']=='APPROVED_CAMPAIGN_PHASE'
    fields={'status':('status','PENDING'),'manifest':('manifest_sha256','0'*64),
            'implementation':('implementation_list_sha256','0'*64),'resource':('resource_policy_sha256','0'*64),
            'phase':('phase','FULL'),'scope':('permitted_job_ids',['unauthorized-job']),
            'date':('review_date',''),'confirmation':('confirmation','not approval'),
            'deadline':('session_wall_seconds',float('inf')),'session':('session_id','../../evil')}
    k,v=fields[change];a[k]=v
    # JSON infinity is rejected by the file-writing contract itself.
    if change=='deadline':
        with pytest.raises(ValueError):new_json(tmp_path/'invalid.json',a)
        a[k]=999999
    ap.write_text(json.dumps(a))
    with pytest.raises(CampaignFatal):mod.authorize(mp,ap,'PREFLIGHT')


def test_worker_gate_uses_phase_contract_without_reading_heldout_labels(tmp_path):
    from tools.full_rq1_campaign_v1.worker_gate import verify_worker_gate
    s={'canonical_identity':'QuixBugs/synthetic'};seed=101;arm='CLEAN';jid=job_id(s['canonical_identity'],seed,arm)
    root=tmp_path/'campaign';run=root/'runs'/jid;run.mkdir(parents=True)
    training=tmp_path/'training.json';new_json(training,{'cases':[[['seed'],False]]})
    pp=tmp_path/'policy.json';new_json(pp,policy())
    c={'source':s,'allowed_characters':'seed','training_sha256':sha(training),
       'validation_input_sha256':['0'*64]*20,'training_input_sha256':[input_identity(['seed'])],
       'resource_policy':{'path':str(pp),'sha256':sha(pp)},'dependencies':{},'upstream_sha256':{}}
    ap=tmp_path/'authorization.json';a={'status':'APPROVED_CAMPAIGN_PHASE','phase':'PILOT','researcher_name':'Synthetic','review_date':'2000-01-01',
       'manifest_sha256':'a'*64,'implementation_list_sha256':digest(implementation()),
       'worker_contracts_sha256':{s['canonical_identity']:digest(c)},'resource_policy_sha256':sha(pp),
       'output_root':str(root),'permitted_job_ids':[jid],
       'confirmation':'I authorize only the exact PILOT jobs and resource policy bound to campaign manifest '+ 'a'*64+'; no automatic retry or scientific changes.'}
    new_json(ap,a)
    settings={'authorization_context':{'authorization_path':str(ap),'contract':c},'source':s,
              'seed':seed,'rate':0,'noise_seed':None,'manifest_sha256':'a'*64,'run_id':jid,
              'working_copy':str(run/'working_copy'),'source_attempt':str(run/'source'),'output':str(run/'worker_output'),
              'training_cases':str(training),'allowed_characters':'seed','upstream_sha256':{},'f':['seed'],
              'split':{'validation_input_sha256':c['validation_input_sha256'],'training_input_sha256':c['training_input_sha256'],
                       'protected_input_sha256':input_identity(['seed'])},
              'call_resources':{'per_call_wall_seconds':policy()['source_call_wall_seconds'],'address_space_bytes':policy()['per_process_address_space_bytes']}}
    log=Ledger(root/'outcomes.jsonl');log.append('START',job_id=jid);log.close()
    assert verify_worker_gate(settings,run/'worker_settings.json')
    a['status']='PENDING';ap.write_text(json.dumps(a))
    with pytest.raises(CampaignFatal,match='Worker phase'):verify_worker_gate(settings,run/'worker_settings.json')


def test_synthetic_supervisor_process_contract_and_cleanup(tmp_path,monkeypatch):
    from tools.full_rq1_campaign_v1 import supervision as sv
    checks=[];observed={}
    monkeypatch.setattr(sv,'verify_cgroup',lambda r:checks.append('checked'))
    class Fake:
        returncode=0
        def poll(self):return 0
    def launch(argv,**kwargs):observed.update(kwargs);return Fake()
    monkeypatch.setattr(sv.subprocess,'Popen',launch)
    monkeypatch.setattr(sv,'_stop_tree',lambda proc,res:checks.append('cleaned'))
    rec=sv.run_process(['synthetic-only'],ROOT,tmp_path/'streams',{'cgroup_path':'synthetic','output_cap_bytes':1024},
                       1,1,2,tmp_path,policy())
    assert checks==['checked','cleaned','checked'] and rec['returncode']==0
    assert observed['start_new_session'] and observed['close_fds'] and callable(observed['preexec_fn'])
    assert observed['env']['OPENBLAS_NUM_THREADS']=='1' and observed['env']['PYTHONHASHSEED']=='0'


def test_undefined_class_metric_denominators_are_explicit():
    from tools.full_rq1_campaign_v1.metrics import classes
    m=classes({'PASS':{'PASS':0,'FAIL':10},'FAIL':{'PASS':0,'FAIL':5}})
    assert m['PASS']['precision'] is None and m['PASS']['undefined_precision']
    assert m['FAIL']['precision']==1/3 and m['FAIL']['recall']==1


def test_c_adapter_has_no_implicit_sanitizer_allowance(tmp_path):
    from tools.full_rq1_campaign_v1.c_adapter import evaluate
    with pytest.raises(CampaignFatal,match='diagnostic address-space'):
        evaluate({},('abc',),tmp_path,0,{}, {'address_space_bytes':1536},9999999999)


def test_c_mode_specific_limits_preserve_raw_comparison(tmp_path,monkeypatch):
    from tools.full_rq1_campaign_v1 import c_adapter as c
    seen=[];build={'binaries':{}}
    for role in ('buggy','golden'):
        for mode in ('normal','diagnostic'):
            p=tmp_path/(role+'-'+mode);p.write_bytes(b'synthetic binary never executed')
            build['binaries'][role+'_'+mode]={'path':str(p),'sha256':sha(p)}
    def fake(argv,cwd,out,resources,*args,**kwargs):
        out.mkdir();stdout=out/'stdout.bin';stderr=out/'stderr.bin'
        stdout.write_bytes(b'bug\n' if 'buggy' in argv[0] else b'gold\n');stderr.write_bytes(b'')
        seen.append(resources['address_space_bytes'])
        return {'returncode':0,'timed_out':False,'output_cap_hit':False,'stdout_path':str(stdout),'stderr_path':str(stderr)}
    monkeypatch.setattr(c,'run_process',fake)
    res={'address_space_bytes':100,'diagnostic_address_space_bytes':200,'per_call_wall_seconds':1,'call_cpu_soft_seconds':1,'call_cpu_hard_seconds':2}
    r=c.evaluate({},('abc',),tmp_path,0,build,res,9999999999)
    assert r['outcome']=='DEFINED_FAIL' and seen==[100,200,100,200]
    assert (tmp_path/'calls/000/stdin.bin').read_bytes()==b'abc\n'


def test_repeated_cross_subject_framework_error_stops_campaign(tmp_path):
    m=mini();jobs=m['plan']['preflight'][:3]
    def fake(*a):return {'status':'FAILED_LEARNING','metrics':None,'failure':{'error_type':'NameError','stage':'synthetic'}}
    r=run_core(m,auth([j['job_id'] for j in jobs]),policy(),tmp_path/'campaign',fake)
    assert r['processed']==2 and r['status']=='STOPPED_FATAL'


def test_training_snapshot_uses_original_three_case_order_no_execution(tmp_path):
    from tools.full_rq1_campaign_v1.training import prepare,original_cases
    row=dict(load(RANKED)['ranked_candidates']['QuixBugs'][0],benchmark_family='QuixBugs')
    cases=original_cases(row)
    assert len(cases)==3 and any(r[0]==['(('] for r in cases)
    refs=prepare([row['canonical_identity']],tmp_path/'snapshots')
    snapshot=load(bound(refs[row['canonical_identity']]))
    assert snapshot['cases']==cases and snapshot['expected_outputs_are_not_semantic_labels'] is True
    with pytest.raises(FileExistsError):prepare([row['canonical_identity']],tmp_path/'snapshots')


def test_all_family_original_suite_routes_are_read_only():
    from tools.full_rq1_campaign_v1.training import original_cases
    for f in FAMILIES:
        row=dict(load(RANKED)['ranked_candidates'][f][0],benchmark_family=f)
        assert original_cases(row)


def test_complete_runtime_pin_has_all_three_full_ge_scripts():
    from tools.full_rq1_campaign_v1.dependencies import pinned_dependencies,UPSTREAM
    d=pinned_dependencies()
    assert all(str(UPSTREAM/n) in d for n in ('QuixBugs_GE.py','Codeflaws_GE.py','Introclass_GE.py'))
    assert str(ROOT/'.venv/bin/python') in d


@pytest.mark.parametrize('tamper',[None,'label','authorization'])
def test_cross_family_validation_bundle_replay_no_execution(tmp_path,monkeypatch,tamper):
    from tools.full_rq1_campaign_v1 import validation as v
    from tools.full_rq1_campaign_v1 import verification as verify
    from tools.full_rq1_validation_v4 import verifier as generator
    from tools.full_rq1_collision_v2 import envelope
    raw=tmp_path/'attempt';(raw/'source/calls').mkdir(parents=True)
    domain={'transport':'PYTHON_TYPED_JSON','components':[{'alphabet':string.ascii_lowercase+string.digits,'first_alphabet':string.ascii_lowercase,'min_length':1,'max_length':20}]}
    subject={'canonical_identity':'QuixBugs/synthetic','benchmark_family':'QuixBugs','domain':domain,'output_contract':'PYTHON_TYPED_JSON'}
    for role in ('buggy','golden'):
        source=raw/'source'/(role+'.py');source.write_text('# synthetic, never executed\n')
        subject[role+'_sha256']=sha(source)
    cfg=tmp_path/'config.json';new_json(cfg,{'synthetic':True});subject['envelope_config']={'path':str(cfg),'sha256':sha(cfg)}
    p=tmp_path/'resource.json';new_json(p,policy())
    manifest=tmp_path/'manifest.json'
    new_json(manifest,{'schema':'full-rq1-campaign-validation-source-v1','subject':subject['canonical_identity'],
             'source_sha256':{r:subject[r+'_sha256'] for r in ('buggy','golden')},'domain':domain,
             'output_contract':subject['output_contract'],'proposal_bound':500,'execution_bound':64,
             'output_root':str(tmp_path),'attempt_id':'attempt','resource_policy':{'path':str(p),'sha256':sha(p)},
             'required_confirmation':'SYNTHETIC ONLY','envelope_config_sha256':sha(cfg),'host_binding':{}})
    authorization=tmp_path/'approval.json';new_json(authorization,{'status':'APPROVED_EXECUTABLE_COLLECTION','manifest_sha256':sha(manifest),
               'resource_policy_sha256':sha(p),'researcher_name':'Synthetic','review_date':'2000-01-01','confirmation':'SYNTHETIC ONLY'})
    monkeypatch.setattr(generator,'_replay',lambda identity,index,domain:['input'+str(index%30)])
    monkeypatch.setattr(envelope,'derive_exclusions',lambda config,pool:{'excluded':[]})
    truth={input_identity(['input'+str(i)]):'DEFINED_FAIL' if i<8 else 'DEFINED_PASS' for i in range(30)}
    monkeypatch.setattr(verify,'raw_pairs',lambda *a:(truth,60))
    monkeypatch.setattr(v,'verify_snapshot',lambda *a:None)  # Snapshot logic has its own negative readback tests.
    rows=[]
    for i in range(30):
        value=['input'+str(i)];new_json(raw/'source/calls'/f'{i:03d}'/'pair_result.json',{'input':value})
        rows.append({'input':value,'input_sha256':input_identity(value),'label':truth[input_identity(value)].removeprefix('DEFINED_'),'proposal_index':i})
    new_json(raw/'file_inventory.json',inventory(raw))
    host=tmp_path/'host.json';new_json(host,{'manifest_sha256':sha(manifest),'authorization_sha256':sha(authorization),
                       'attempt_inventory_sha256':sha(raw/'file_inventory.json'),'before':{},'after':{}})
    data={'attempt_path':str(raw),'validation':rows,'raw_provenance':{'manifest':{'path':str(manifest),'sha256':sha(manifest)},
          'authorization':{'path':str(authorization),'sha256':sha(authorization)},'host_run':{'path':str(host),'sha256':sha(host)},
          'file_inventory_sha256':sha(raw/'file_inventory.json')}}
    if tamper=='label':rows[0]['label']='PASS'
    if tamper=='authorization':
        data['raw_provenance']['authorization']['sha256']='0'*64
    if tamper:
        with pytest.raises(CampaignFatal):v.verify_raw_bundle(subject,data)
    else:assert v.verify_raw_bundle(subject,data)['retained']==30


def test_timeout_phase_reporting_keeps_pair_incomplete(tmp_path):
    m=mini();pref=m['plan']['preflight'][0];learn=m['plan']['learning'][0]
    def fake(job,path):
        if job['phase']=='PREFLIGHT':return {'status':'VERIFIED_PREFLIGHT','metrics':None}
        return {'status':'FAILED_EVALUATION','metrics':None,'evaluation':{'timed_out':True,'elapsed_seconds':1.25}}
    root=tmp_path/'campaign';run_core(m,auth([pref['job_id'],learn['job_id']]),policy(),root,fake)
    result=summarize(m,root)
    assert result['timed_out_learning_runs']==1 and result['attempted_learning_runs']==1
    assert result['verified_learning_runs']==result['complete_pairs']==0
    row=next(r for r in result['outcomes'] if r['job_id']==learn['job_id'])
    assert row['metrics'] is None and row['phase_elapsed_seconds']['evaluation']==1.25

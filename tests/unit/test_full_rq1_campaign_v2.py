"""Synthetic-only batch lifecycle and strict integration regressions. No real GE/source/compiler."""
import ast
import copy
import json
import sys
from pathlib import Path
from collections import Counter
import pytest
from tools.full_rq1_campaign_v2.common import *
from tools.full_rq1_campaign_v2.manifest import schedule,phase_authority,validate_policy,job_id
from tools.full_rq1_campaign_v2.runner import run_core,remaining_jobs
from tools.full_rq1_campaign_v2.ledger import Ledger,replay,audit_ledger
from tools.full_rq1_campaign_v2.report import summarize
from tools.full_rq1_campaign_v2.domain import valid_input,c_payload,verify_domain_decision,POLICY
from tools.full_rq1_stage_c3_v1.contract import input_identity


def cohort():return [{'canonical_identity':f'{f}/synthetic-{i}','benchmark_family':f,'rank_in_family':i} for f in FAMILIES for i in (1,2,3)]


def policy():
    p=load(ROOT/'assessments/full-rq1-automated-campaign-v1-20261110/RQ1_RESOURCE_POLICY_PENDING_v1.json')
    p.update(run_wall_seconds=3,learning_wall_seconds_per_run=1,evaluation_wall_seconds_per_run=1,
             verification_wall_seconds_per_run=1,service_seconds_per_job=10,minimum_free_disk_bytes=1,
             c_diagnostic_address_space_bytes=32*2**40,c_diagnostic_dispatch='CONTROLLER_PRIVATE_VALIDATED_RPC_V2')
    return p


def make_manifest(tmp_path):
    subjects=cohort();python=str(ROOT/'.venv/bin/python');pp=tmp_path/'policy.json';new_json(pp,policy())
    m={'subjects':subjects,'plan':schedule(subjects),'output_root':str(tmp_path/'campaign'),
       'resource_policy':{'path':str(pp),'sha256':sha(pp)},'python_path':python,
       'dependencies':{python:sha(python)},'worker_contracts':{},'implementation_sha256':implementation()}
    path=tmp_path/'manifest.json';new_json(path,m)
    return dict(m,_manifest_sha256=sha(path),_manifest_path=str(path)),path


def authority(m,phase,session):
    ids=[j['job_id'] for j in m['plan']['preflight']] if phase=='PREFLIGHT' else m['plan']['pilot_job_ids'] if phase=='PILOT' else [j['job_id'] for j in m['plan']['learning']]
    a={'status':'APPROVED_CAMPAIGN_PHASE','phase':phase,'researcher_name':'SYNTHETIC FIXTURE ONLY','review_date':'2000-01-01',
       'manifest_sha256':m['_manifest_sha256'],'implementation_list_sha256':digest(m['implementation_sha256']),
       'resource_policy_sha256':m['resource_policy']['sha256'],'output_root':m['output_root'],'worker_contracts_sha256':{},
       'permitted_job_ids':ids,'session_id':session,'session_job_limit':len(ids),'session_wall_seconds':len(ids)*10,
       'confirmation':f"I authorize only the exact {phase} jobs and resource policy bound to campaign manifest {m['_manifest_sha256']}; no automatic retry or scientific changes."}
    phase_authority(m,a,m['_manifest_sha256'],phase,policy())
    return dict(a,_authorization_sha256=digest(a))


def resume(m,a,root):
    checkpoint=sha(root/'outcomes.jsonl')
    return {'status':'APPROVED_CAMPAIGN_RESUME','manifest_sha256':m['_manifest_sha256'],'checkpoint_sha256':checkpoint,
            'session_id':a['session_id'],'researcher_name':'SYNTHETIC FIXTURE ONLY','review_date':'2000-01-01',
            'confirmation':f"I authorize resume session {a['session_id']} from exact checkpoint {checkpoint}, without retrying any started or terminal job.",
            'permitted_remaining_job_ids':[j['job_id'] for j in remaining_jobs(m,a['permitted_job_ids'],{r['job_id'] for r in replay(root/'outcomes.jsonl') if r['event']=='START'})]}


def test_end_to_end_authority_schedule_execute_verify_failure_and_checkpoint_resume(tmp_path):
    """Exercise production phase authority + scheduler + journal/report; toy executor is explicitly injected.
    The source/learner/OS are synthetic; raw semantic/graph reconstruction is tested separately below.
    """
    m,_=make_manifest(tmp_path);p=policy();root=Path(m['output_root']);seen=[]
    assert len(m['plan']['preflight'])==12 and len(m['plan']['learning'])==1440 and len(m['plan']['pilot_job_ids'])==16
    selected=[j for j in m['plan']['learning'] if j['job_id'] in m['plan']['pilot_job_ids']]
    failed,interrupted=selected[1]['job_id'],selected[6]['job_id']
    def synthetic(job,folder):
        seen.append(job['job_id'])
        new_json(folder/'raw_synthetic.json',{'job_id':job['job_id'],'input':['toy'], 'not_scientific':True})
        if job['phase']=='PREFLIGHT':return {'status':'VERIFIED_PREFLIGHT','metrics':None}
        if job['job_id']==failed:return {'status':'FAILED_LEARNING','metrics':None,'failure':{'source_outcome':'INVALID_INPUT','stage':'synthetic_domain'}}
        if job['job_id']==interrupted:raise KeyboardInterrupt()
        new_json(folder/'synthetic_predictions.json',[{'truth':'PASS','prediction':'PASS'},{'truth':'FAIL','prediction':'PASS'}])
        return {'status':'VERIFIED','metrics':{'accuracy':.5,'n':2},'dataset_sha256':'d'*64}
    a=authority(m,'PREFLIGHT','session-preflight')
    assert run_core(m,a,p,root,synthetic)['processed']==12
    a=authority(m,'PILOT','session-pilot')
    first=run_core(m,a,p,root,synthetic,resume_record=resume(m,a,root))
    assert first['status']=='STOPPED_FATAL' and first['processed']==7
    second=authority(m,'PILOT','session-resume')
    assert run_core(m,second,p,root,synthetic,resume_record=resume(m,second,root))['processed']==9
    audit=audit_ledger(m,root)
    assert len(seen)==len(set(seen))==28 and len(audit['terminal'])==28
    summary=summarize(m,root)
    assert summary['outcome_counts']=={'VERIFIED':14,'FAILED_LEARNING':1,'INTERRUPTED_INCOMPLETE':1,'NOT_ATTEMPTED':1424}
    assert summary['complete_pairs']==10
    # Independent synthetic-payload reconstruction; no reliance on executor's return status alone.
    for job in selected:
        folder=root/'runs'/job['job_id'];terminal=load(folder/'terminal.json')
        assert load(folder/'raw_synthetic.json')['job_id']==job['job_id']
        if terminal['status']=='VERIFIED':
            rows=load(folder/'synthetic_predictions.json')
            assert terminal['metrics']=={'n':len(rows),'accuracy':sum(r['truth']==r['prediction'] for r in rows)/len(rows)}
        else:assert terminal['metrics'] is None
    # Tampering and implicit resume cannot be accepted.
    with pytest.raises(CampaignFatal,match='resume'):run_core(m,second,p,root,synthetic)
    target=root/'runs'/selected[0]['job_id']/'synthetic_predictions.json';target.write_text('[]')
    with pytest.raises(CampaignFatal,match='evidence changed'):audit_ledger(m,root)


@pytest.mark.parametrize('key,value',[('status','PENDING'),('manifest_sha256','0'*64),('implementation_list_sha256','0'*64),
 ('resource_policy_sha256','0'*64),('output_root','/tmp/different'),('permitted_job_ids',['unexpected']),('review_date',''),
 ('confirmation','invented'),('session_wall_seconds',float('inf')),('session_id','../escape'),('phase','FULL')])
def test_phase_authorization_negative(tmp_path,key,value):
    m,_=make_manifest(tmp_path);a=authority(m,'PREFLIGHT','session-good');a[key]=value
    with pytest.raises(CampaignFatal):phase_authority(m,a,m['_manifest_sha256'],'PREFLIGHT',policy())


@pytest.mark.parametrize('key,value',[('run_wall_seconds',float('nan')),('source_call_wall_seconds',float('inf')),
 ('worker_cpu_hard_seconds',900),('aggregate_fixture_swap_bytes',1),('concurrency',2)])
def test_resource_policy_negative(key,value):
    p=policy();p[key]=value
    with pytest.raises(CampaignFatal):validate_policy(p)


def test_nonfinite_session_rejected(tmp_path):
    m,_=make_manifest(tmp_path);a=authority(m,'PREFLIGHT','session-good');a['session_wall_seconds']=float('nan')
    with pytest.raises(CampaignFatal):phase_authority(m,a,m['_manifest_sha256'],'PREFLIGHT',policy())


def test_ledger_unknown_and_duplicate_start_rejected(tmp_path):
    m,_=make_manifest(tmp_path);root=Path(m['output_root']);root.mkdir();j=m['plan']['preflight'][0]
    l=Ledger(root/'outcomes.jsonl');l.append('START',job_id=j['job_id'],job=j);l.append('START',job_id=j['job_id'],job=j);l.close()
    with pytest.raises(CampaignFatal,match='Duplicate'):audit_ledger(m,root)
    other=tmp_path/'other';other.mkdir();l=Ledger(other/'outcomes.jsonl');l.append('START',job_id='outside',job={});l.close()
    with pytest.raises(CampaignFatal,match='Unknown'):audit_ledger(m,other)


def test_existing_root_and_checkpoint_scope_rejection(tmp_path):
    m,_=make_manifest(tmp_path);a=authority(m,'PREFLIGHT','session-first');a['session_job_limit']=1;root=Path(m['output_root'])
    run_core(m,a,policy(),root,lambda *_:{'status':'FAILED_SOURCE_PREFLIGHT','metrics':None})
    a=authority(m,'PREFLIGHT','session-second');record=resume(m,a,root);record['permitted_remaining_job_ids'].append(m['plan']['preflight'][0]['job_id'])
    with pytest.raises(CampaignFatal,match='retries'):run_core(m,a,policy(),root,lambda *_:pytest.fail('retry'),resume_record=record)


def test_native_fuzz_guard_and_literal_transport_are_explicit(tmp_path):
    d={'components':[{'alphabet':'a()-nEe ','first_alphabet':'a()-nEe ','min_length':0,'max_length':50}],'transport':'GNU_ECHO_LITERAL_EQUIVALENT'}
    assert c_payload(['a-n'],d,{})==b'a-n\n'
    assert not valid_input(['-ne'],d,{}) and valid_input(['-'],d,{})
    assert not valid_input(['a'*10],d,{'scanf_s_requires_token':True,'scanf_s_buffer_bytes':10})
    assert valid_input(['a   aaaaaa'],d,{'scanf_s_requires_token':True,'scanf_s_buffer_bytes':2})
    d['transport']='PYTHON_TYPED_JSON';d['components'][0].update(alphabet='()',first_alphabet='()')
    assert not valid_input(['a(('],d,{})  # Native alphabet remains incompatible until an explicit broader contract.
    with pytest.raises((CampaignFatal,KeyError)):verify_domain_decision({'domain':d},{})


def synthetic_collection_subject(tmp_path):
    sources={}
    for role in ('buggy','golden'):
        path=tmp_path/(role+'.py');path.write_text('# SYNTHETIC NEVER EXECUTED\n');sources[role+'_sha256']=sha(path)
    domain={'transport':'PYTHON_TYPED_JSON','components':[{'alphabet':'ab','first_alphabet':'ab','min_length':6,'max_length':12}]}
    subject={'canonical_identity':'QuixBugs/synthetic','benchmark_family':'QuixBugs','domain':domain,
             'python_return_type':'bool','python_function':'synthetic','python_execution':{'interpreter_path':'SYNTHETIC'},
             'source_guards':{},'output_contract':'PYTHON_BOOL',**sources}
    suite=tmp_path/'suite.json';new_json(suite,{'cases':[[['aaaaaa'],None]]})
    delta=Path('/home/thilina-jayaranga/Documents/grammar2fix/Utils/DeltaMinimize.py')
    cfg={'schema':'full-rq1-query-envelope-v1','canonical_subject':subject['canonical_identity'],'family':'QuixBugs','domain':domain,
         'source_paths':{r:str(tmp_path/(r+'.py')) for r in ('buggy','golden')},
         'source_sha256':{'buggy':sources['buggy_sha256'],'golden':sources['golden_sha256']},'output_contract':'PYTHON_TYPED_JSON',
         'training_suite_path':str(suite),'training_suite_sha256':sha(suite),
         'upstream_delta_path':str(delta),'upstream_delta_sha256':sha(delta),
         'original_suite_inputs':[['aaaaaa']],'training_inputs':[['aaaaaa']],'planned_prescan_inputs':[['aaaaaa']],
         'protected_seed_candidates':[['aaaaaa']]}
    path=tmp_path/'envelope.json';new_json(path,cfg);subject['envelope_config']={'path':str(path),'sha256':sha(path)}
    return subject


def write_python_pair(source,subject,index,value,outcome,resource,*,save=True):
    case=source/'calls'/f'{index:03d}';case.mkdir(parents=True);args=case/'args.json';new_json(args,value);records={};values={}
    for role in ('buggy','golden'):
        result=case/(role+'-result.json');val=(role=='golden' or outcome=='DEFINED_PASS')
        new_json(result,{'status':'RETURNED','type':'bool','value':val});out=case/(role+'.out');err=case/(role+'.err');out.write_bytes(b'');err.write_bytes(b'')
        records[role]={'argv':['SYNTHETIC','-I',str(ROOT/'tools/full_rq1_validation_v4/python_worker.py'),str(source/(role+'.py')),'synthetic',str(args),str(result)],
            'returncode':0,'timed_out':False,'output_cap_hit':False,'wall_limit_seconds':resource['per_call_wall_seconds'],'cgroup_path':resource['cgroup_path'],
            'stdout_path':str(out),'stdout_sha256':sha(out),'stderr_path':str(err),'stderr_sha256':sha(err),
            'result_path':str(result),'result_sha256':sha(result)}
        values[role]={'type':'bool','value':val}
    raw={'canonical_identity':subject['canonical_identity'],'input':value,'input_sha256':input_identity(value),'outcome':outcome,
         'records':records,'values':values,'physical_execution_count':2,'args_path':str(args),'args_sha256':sha(args)}
    if not save:return raw
    path=case/'pair_result.json';new_json(path,raw);return dict(raw,evidence_sha256=sha(path))


def test_batch_collection_independent_replay_and_no_refill(tmp_path):
    from tools.full_rq1_campaign_v2.preparation import preview
    from tools.full_rq1_campaign_v2.validation import reconstruct_plan,reconstruct_collection
    from tools.full_rq1_campaign_v2.executor import resources
    s=synthetic_collection_subject(tmp_path);producer=preview(s);assert producer==reconstruct_plan(s)
    assert len(producer['proposals'])==500 and len(producer['planned'])==64
    raw=tmp_path/'raw';raw.mkdir();source=raw/'source';source.mkdir()
    for role in ('buggy','golden'):(source/(role+'.py')).write_bytes((tmp_path/(role+'.py')).read_bytes())
    new_json(raw/'proposal_plan.json',producer);retained=[];binding={'leaf_cgroups':{'call':'synthetic-call'}};res=resources(policy(),binding,'call')
    for i,row in enumerate(producer['planned']):
        label='DEFINED_PASS' if i%2==0 else 'DEFINED_FAIL';execution=write_python_pair(source,s,i,row['input'],label,res)
        new_json(raw/f'event-{i:03d}.json',{'proposal':row,'execution':execution})
        retained.append({'input':row['input'],'input_sha256':row['input_sha256'],'proposal_index':row['proposal_index'],'label':label.removeprefix('DEFINED_')})
    new_json(raw/'retained.json',retained);check=reconstruct_collection(s,raw,policy(),binding)
    assert check['retained']==64 and check['label_counts']=={'PASS':32,'FAIL':32}
    # Even a label edit without source execution changes is rejected.
    retained[0]['label']='FAIL';(raw/'retained.json').write_text(json.dumps(retained))
    with pytest.raises(CampaignFatal,match='labels/order/refill'):reconstruct_collection(s,raw,policy(),binding)


@pytest.mark.parametrize('outcome',['INVALID_INPUT','UNDEFINED_EXECUTION','CRASH','TIMEOUT','INCONCLUSIVE'])
def test_collection_stops_subject_without_outcome_refill(tmp_path,monkeypatch,outcome):
    from tools.full_rq1_campaign_v2 import preparation,host,adapters
    s=synthetic_collection_subject(tmp_path)
    for role in ('buggy','golden'):s[role+'_program_path']=str(tmp_path/(role+'.py'))
    monkeypatch.setattr(host,'prepare',lambda *_:{'synthetic':True});monkeypatch.setattr(host,'readback',lambda *_,**kw:{'synthetic':True});monkeypatch.setattr(host,'finish',lambda *_:None)
    observed=[]
    class Pair:
        def __init__(self,*_):pass
        def __call__(self,value):observed.append(value);return {'outcome':outcome}
    monkeypatch.setattr(adapters,'SourcePair',Pair)
    folder=tmp_path/'attempt';folder.mkdir();m={'subjects':[s],'host_binding':{'leaf_cgroups':{'call':'toy'}}}
    result=preparation.collect(m,policy(),{'subject':s['canonical_identity']},folder)
    assert len(observed)==1 and result['status']=='FAILED_COLLECTION' and result['metrics'] is None
    assert load(folder/'collection/retained.json')==[] and not (folder/'candidate_dataset.json').exists()


def test_missing_preparation_authority_never_enters_host(tmp_path,monkeypatch):
    from tools.full_rq1_campaign_v2 import preparation
    mp=tmp_path/'m.json';ap=tmp_path/'a.json';pp=tmp_path/'p.json';new_json(pp,policy())
    new_json(mp,{'schema':'full-rq1-preparation-batch-v2','phase':'CALIBRATION','implementation_sha256':implementation(),'resource_policy':{'path':str(pp),'sha256':sha(pp)}})
    new_json(ap,{'status':'PENDING'})
    monkeypatch.setattr(preparation,'host_binding',lambda:pytest.fail('No host path'))
    assert preparation.main(['run','--manifest',str(mp),'--authorization',str(ap)])==2


def test_raw_json_nan_duplicate_and_linked_inventory_rejected(tmp_path):
    for content in ('{"a":NaN}','{"a":1,"a":2}'):
        p=tmp_path/'bad.json';p.write_text(content)
        with pytest.raises(CampaignFatal):load(p)
    (tmp_path/'link').symlink_to(tmp_path/'bad.json')
    with pytest.raises(CampaignFatal):inventory(tmp_path)


def test_shared_failure_stops_no_next_subject(tmp_path):
    m,_=make_manifest(tmp_path);a=authority(m,'PREFLIGHT','session-fatal');seen=[]
    def bad(j,p):seen.append(j);raise CampaignFatal('CONTAINMENT_MISMATCH')
    result=run_core(m,a,policy(),m['output_root'],bad)
    assert len(seen)==1 and result['status']=='STOPPED_FATAL'


def test_existing_namespace_regeneration_does_not_substitute_root():
    text=(PACKAGE/'manifest.py').read_text();assert 'check_root' not in text
    assert 'allow_existing_output=True' in text and "'output_root','host_readiness_root'" in text
    assert 'tools.full_rq1_campaign_v1.' not in '\n'.join(p.read_text() for p in PACKAGE.glob('*.py'))


def test_all_phase_resource_stops_are_campaign_fatal():
    text=(PACKAGE/'executor.py').read_text()
    for phase in ('worker','evaluation','verification'):assert f"if {phase}['resource_stop'] in {{'DISK_RESERVE','EVIDENCE_CAP'}}:raise CampaignFatal" in text


def test_real_campaign_gate_never_accepts_synthetic_cohort(tmp_path):
    from tools.full_rq1_campaign_v2.manifest import create
    with pytest.raises(CampaignFatal,match='outside canonical'):create(cohort(),str(ROOT/'data/full-rq1-campaign-synthetic'),{}, {},'/tmp')


def fake_host_snapshot(binding,p):
    leaf={'procs':[],'memory_max':p['aggregate_fixture_memory_bytes'],'memory_swap_max':0,'pids_max':32}
    return {'service_unit':binding['service_unit'],'uid':1000,'service_owner_uid':1000,'fixture_owner_uid':1000,'fixture_mode':0o700,
      'writable_cgroup_mount':True,'delegated_controllers':['cpu','memory','pids'],'enabled_controllers':['cpu','memory','pids'],
      'systemd_identity':{'ControlGroup':binding['control_group'],'Delegate':'yes','User':'thilina-jayaranga','DelegateSubgroup':'controller','MainPID':'123'},
      'controller_pid':123,'fixture_memory_max':p['aggregate_fixture_memory_bytes'],'fixture_memory_swap_max':0,'fixture_pids_max':32,
      'leaves':{n:copy.deepcopy(leaf) for n in ('worker','call','evaluation')}}


def synthetic_calibration(tmp_path):
    from tools.full_rq1_campaign_v2.calibration import FIXTURES,FLAGS,CASES,values
    p=policy();compiler=tmp_path/'compiler';compiler.write_text('SYNTHETIC NOT EXECUTABLE')
    binding={'service_unit':'synthetic.service','control_group':'/system.slice/synthetic.service','service_uid':1000,
             'leaf_cgroups':{'call':'synthetic-call'}}
    m={'host_binding':binding,'calibration':{'compiler':{'path':str(compiler),'sha256':sha(compiler)},'fixtures':FIXTURES,'flags':FLAGS}}
    folder=tmp_path/'attempt';folder.mkdir();records=[]
    def record(where,argv,code,out,err,space,wall):
        where.mkdir();stdout=where/'stdout.bin';stderr=where/'stderr.bin';stdout.write_bytes(out);stderr.write_bytes(err)
        return {'argv':argv,'returncode':code,'timed_out':False,'output_cap_hit':False,'effective_address_space_bytes':space,
                'wall_limit_seconds':wall,'cgroup_path':'synthetic-call','stdout_path':str(stdout),'stderr_path':str(stderr),
                'stdout_sha256':sha(stdout),'stderr_sha256':sha(stderr)}
    for name,mode in CASES:
        source=folder/(name+'.c');source.write_text(FIXTURES[name]);key=name+'-'+mode;binary=folder/key;binary.write_text('SYNTHETIC NOT EXECUTABLE')
        build=record(folder/(key+'-build'),[str(compiler),*FLAGS[mode],str(source),'-o',str(binary)],0,b'',b'',p['per_process_address_space_bytes'],p['compiler_wall_seconds'])
        execution=record(folder/(key+'-run'),[str(binary)],0 if name=='valid' else -6,b'CALIBRATION_OK\n' if name=='valid' else b'',
                         b'' if name=='valid' else b'ERROR: AddressSanitizer: heap-buffer-overflow',
                         p['c_diagnostic_address_space_bytes'] if mode=='diagnostic' else p['per_process_address_space_bytes'],p['source_call_wall_seconds'])
        records.append({'case':key,'source_sha256':sha(source),'binary':{'path':str(binary),'sha256':sha(binary)},'build':build,'execution':execution})
    new_json(folder/'calibration_raw.json',{'records':records,'resource_values_sha256':digest(values(p)),'compiler':m['calibration']['compiler']})
    new_json(folder/'host_receipt.json',{'before':fake_host_snapshot(binding,p),'after':fake_host_snapshot(binding,p)})
    new_json(folder/'file_inventory.json',inventory(folder));return folder,m,p


def test_calibration_independent_raw_criteria_and_virtual_space_binding(tmp_path):
    from tools.full_rq1_campaign_v2.calibration import verify,FIXTURES
    folder,m,p=synthetic_calibration(tmp_path)
    assert '\\n' in FIXTURES['valid'] and '\n' in FIXTURES['valid']
    check=verify(folder,m,p);assert check['cases']==3 and check['result']=='C_SANITIZER_RAW_RECONCILED'
    p['c_diagnostic_address_space_bytes']//=2
    with pytest.raises(CampaignFatal,match='resource recipe'):verify(folder,m,p)


@pytest.mark.parametrize('change',['oom_without_asan','timeout','wrong_as','escaped','unclean','source','stdout'])
def test_calibration_rejects_invalid_even_rehashed_evidence(tmp_path,change):
    from tools.full_rq1_campaign_v2.calibration import verify
    folder,m,p=synthetic_calibration(tmp_path);raw=load(folder/'calibration_raw.json')
    rec=raw['records'][-1]['execution']
    if change=='oom_without_asan':
        path=Path(rec['stderr_path']);path.write_bytes(b'killed OOM');rec['stderr_sha256']=sha(path)
    elif change=='timeout':rec['timed_out']=True
    elif change=='wrong_as':rec['effective_address_space_bytes']=p['per_process_address_space_bytes']
    elif change=='escaped':rec['cgroup_path']='unrelated'
    elif change=='unclean':
        host=load(folder/'host_receipt.json');host['after']['leaves']['call']['procs']=['999'];(folder/'host_receipt.json').write_text(json.dumps(host))
    elif change=='source':(folder/'oob.c').write_text('int main(){return 0;}')
    elif change=='stdout':
        item=raw['records'][0]['execution'];Path(item['stdout_path']).write_bytes(b'false pass');item['stdout_sha256']=sha(item['stdout_path'])
    (folder/'calibration_raw.json').write_text(json.dumps(raw));(folder/'file_inventory.json').write_text(json.dumps(inventory(folder)))
    with pytest.raises(CampaignFatal):verify(folder,m,p)


def test_calibration_does_not_accept_unexecuted_pass_receipt(tmp_path):
    from tools.full_rq1_campaign_v2.calibration import verify_binding
    path=tmp_path/'fake.json';new_json(path,{'status':'PASS','resource_values_sha256':digest(policy())})
    p=policy();p['c_calibration_receipt']={'path':str(path),'sha256':sha(path)}
    with pytest.raises((CampaignFatal,KeyError)):verify_binding(p)


def test_c_adapter_exact_modes_and_source_defined_stdin(tmp_path,monkeypatch):
    from tools.full_rq1_campaign_v2 import c_adapter
    build={'binaries':{}};seen=[]
    for role in ('buggy','golden'):
        for mode in ('normal','diagnostic'):
            path=tmp_path/(role+'-'+mode);path.write_bytes(b'NEVER EXECUTED');build['binaries'][role+'_'+mode]={'path':str(path),'sha256':sha(path)}
    def execute(argv,cwd,path,res,*args,**kwargs):
        path.mkdir();out=path/'stdout';err=path/'stderr';out.write_bytes(b'bug\n' if 'buggy' in argv[0] else b'ref\n');err.write_bytes(b'');seen.append(res['address_space_bytes'])
        return {'returncode':0,'timed_out':False,'output_cap_hit':False,'stdout_path':str(out),'stderr_path':str(err)}
    monkeypatch.setattr(c_adapter,'run_process',execute)
    d={'transport':'GNU_ECHO_LITERAL_EQUIVALENT','components':[{'alphabet':'abc-','first_alphabet':'abc-','min_length':1,'max_length':20}]}
    res={'address_space_bytes':100,'diagnostic_address_space_bytes':200,'per_call_wall_seconds':2,'call_cpu_soft_seconds':1,'call_cpu_hard_seconds':2}
    result=c_adapter.evaluate({'domain':d},['a-b'],tmp_path,0,build,res,9999999999)
    assert result['outcome']=='DEFINED_FAIL' and seen==[100,200,100,200]
    assert (tmp_path/'calls/000/stdin.bin').read_bytes()==b'a-b\n'


def test_worker_gate_rejects_resource_change_and_no_heldout_labels(tmp_path):
    from tools.full_rq1_campaign_v2.worker_gate import verify_worker_gate
    from tools.full_rq1_campaign_v2.executor import resources
    from tools.full_rq1_campaign_v2.preparation import host_binding
    s={'canonical_identity':'QuixBugs/synthetic'};jid=job_id(s['canonical_identity'],101,'CLEAN');root=tmp_path/'campaign';run=root/'runs'/jid;run.mkdir(parents=True)
    train=run/'training_cases.json';new_json(train,{'cases':[[['seed'],False]]});pp=tmp_path/'p.json';new_json(pp,policy())
    c={'source':s,'allowed_characters':'seed','training_sha256':sha(train),'validation_input_sha256':[digest(i) for i in range(20)],
       'training_input_sha256':[input_identity(['seed'])],'resource_policy':{'path':str(pp),'sha256':sha(pp)},'dependencies':{},'upstream_sha256':{},'host_binding':host_binding()}
    ap=tmp_path/'a.json';a={'status':'APPROVED_CAMPAIGN_PHASE','phase':'PILOT','researcher_name':'SYNTHETIC','review_date':'2000-01-01',
      'manifest_sha256':'a'*64,'implementation_list_sha256':digest(implementation()),'worker_contracts_sha256':{s['canonical_identity']:digest(c)},
      'resource_policy_sha256':sha(pp),'output_root':str(root),'permitted_job_ids':[jid],
      'confirmation':'I authorize only the exact PILOT jobs and resource policy bound to campaign manifest '+ 'a'*64+'; no automatic retry or scientific changes.'}
    new_json(ap,a);settings={'authorization_context':{'authorization_path':str(ap),'contract':c},'source':s,'seed':101,'rate':0,'noise_seed':None,
      'manifest_sha256':'a'*64,'run_id':jid,'working_copy':str(run/'working_copy'),'source_attempt':str(run/'source'),'output':str(run/'worker_output'),
      'training_cases':str(train),'allowed_characters':'seed','upstream_sha256':{},'f':['seed'],
      'split':{'validation_input_sha256':c['validation_input_sha256'],'training_input_sha256':c['training_input_sha256'],'protected_input_sha256':input_identity(['seed'])},
      'call_resources':resources(policy(),c['host_binding'],'call')}
    ledger=Ledger(root/'outcomes.jsonl');ledger.append('START',job_id=jid);ledger.close()
    assert verify_worker_gate(settings,run/'worker_settings.json')
    assert 'PASS' not in json.dumps(settings['split']) and 'validation_path' not in json.dumps(c)
    settings['call_resources']['max_pids']=33
    with pytest.raises(CampaignFatal,match='resource policy'):verify_worker_gate(settings,run/'worker_settings.json')


def test_real_executor_four_arm_source_query_export_evaluation_verification_path_synthetic_only(tmp_path,monkeypatch):
    """Actual executor, adapters, query/noise log, export evaluation and independent verifier.
    Replace ONLY physical source/worker processes + host cgroup operations with synthetic evidence.
    The synthetic graph is not a learned Grammar2Fix result and never enters research output.
    """
    import string
    from tools.full_rq1_campaign_v2 import executor,adapters,host,evaluation,verify_run
    from tools.full_rq1_campaign_v2.verification import verify_campaign
    from tools.full_rq1_campaign_v2.worker_gate import verify_worker_gate
    from tools.full_rq1_stage_c3_v1.contract import FrozenSplit
    from tools.full_rq1_stage_c3_v1.audit import EventLog,AuditedRecorder,StrictExecutionOracle
    from string_isonoise.grammar2fix.complete_oracle import CompleteOracle
    from string_isonoise.grammar2fix.serialization import Serialization
    from string_isonoise.models import Label
    p=policy();pp=tmp_path/'policy.json';new_json(pp,p);base=tmp_path/'bindings';base.mkdir()
    python=str(ROOT/'.venv/bin/python');s={'canonical_identity':'QuixBugs/synthetic','benchmark_family':'QuixBugs',
      'rank_in_family':1,'subject_identifier':'synthetic','python_function':'synthetic','python_return_type':'bool',
      'python_execution':{'interpreter_path':python,'interpreter_sha256':sha(python)},'output_contract':'PYTHON_TYPED_JSON',
      'domain':{'transport':'PYTHON_TYPED_JSON','components':[{'alphabet':string.ascii_lowercase+string.digits,
          'first_alphabet':string.ascii_lowercase,'min_length':1,'max_length':20}]},'source_guards':{},'allowed_characters':string.ascii_lowercase+string.digits}
    for role in ('buggy','golden'):
        path=base/(role+'.py');path.write_text('# SYNTHETIC NEVER EXECUTED\n');s[role+'_program_path']=str(path);s[role+'_sha256']=sha(path)
    train=base/'training.json';new_json(train,{'cases':[[['seed'],False],[['pass'],True]]})
    val=base/'validation.json';new_json(val,{'validation':[{'input':['held'+str(i)],'label':'PASS' if i<10 else 'FAIL'} for i in range(20)]})
    s['training']={'path':str(train),'sha256':sha(train)};s['validation']={'path':str(val),'sha256':sha(val)}
    binding={'service_unit':'synthetic.service','control_group':'/system.slice/synthetic.service','service_uid':1000,
             'leaf_cgroups':{k:'synthetic-'+k for k in ('call','worker','evaluation')}}
    split=FrozenSplit(load(val)['validation'],[('seed',),('pass',)],('seed',))
    c={'source':{k:v for k,v in s.items() if k in executor.SOURCE_KEYS},'allowed_characters':s['allowed_characters'],
       'training_sha256':sha(train),**{k:v for k,v in split.worker_binding().items() if k!='protected_input_sha256'},
       'resource_policy':{'path':str(pp),'sha256':sha(pp)},'host_binding':binding,'dependencies':{},'upstream_sha256':{}}
    m={'subjects':[s],'plan':schedule([s]),'host_binding':binding,'python_path':python,'resource_policy':{'path':str(pp),'sha256':sha(pp)},
       'worker_contracts':{s['canonical_identity']:c},'dependencies':{python:sha(python)},'implementation_sha256':implementation(),
       'output_root':str(tmp_path/'campaign'),'upstream_root':str(tmp_path/'nonexistent-upstream')}
    mp=tmp_path/'manifest.json';new_json(mp,m);m.update(_manifest_sha256=sha(mp),_manifest_path=str(mp))
    monkeypatch.setattr(host,'prepare',lambda *_:fake_host_snapshot(binding,p))
    monkeypatch.setattr(host,'readback',lambda *_,**kw:fake_host_snapshot(binding,p))
    monkeypatch.setattr(host,'finish',lambda *_:None)
    def raw_source(subject,value,folder,index,res,deadline):
        raw=write_python_pair(folder,subject,index,list(value),'DEFINED_FAIL' if value[0]=='seed' or value[0].endswith('1') else 'DEFINED_PASS',res,save=False)
        for rec in raw['records'].values():rec['argv'][0]=python
        return {k:v for k,v in raw.items() if k in {'outcome','records','args_path','args_sha256'}}
    monkeypatch.setattr(adapters,'evaluate_python',raw_source)
    def synthetic_worker(settings_path):
        settings=load(settings_path);assert verify_worker_gate(settings,settings_path)
        f=tuple(settings['f']);out=Path(settings['output']);split=FrozenSplit.from_worker_binding(settings['split'])
        pair=adapters.SourcePair(settings['source'],settings['source_attempt'],settings['call_resources'],settings['deadline'])
        bindings={r:{'path':str(Path(settings['source_attempt'])/(r+'.py')),'sha256':s[r+'_sha256']} for r in ('buggy','golden')}
        bindings['training_suite']={'path':settings['training_cases'],'sha256':sha(settings['training_cases'])}
        backend=adapters.CampaignBackend(domain=s['domain'],split=split,source_bindings=bindings,evaluate_pair=pair)
        log=EventLog(out/'query_events.jsonl');recorder=AuditedRecorder('synthetic',settings['seed'],online_rate=settings['rate'],noise_seed=settings['noise_seed'],split=split,log=log)
        oracle=StrictExecutionOracle(backend,split,log,lambda:'learning')
        for row in load(settings['training_cases'])['cases']:oracle.label(tuple(row[0]))
        recorder.begin(f)
        for value in (('q0',),('q1',),('q2',),('q0',),f):
            truth=oracle.label(value);recorder.record(value,truth,tuple(value) in {tuple(e['input']) for e in recorder.events})
        log.close()
        graph={'schema_version':1,'oracle_kind':'OG_complete_Grammar2Fix','multiple_inputs':False,'parsers':[{
            'fmin':'a','assignment':'All','negative_assignment':[],'start':'s0',
            'states':{'s0':{'start':True,'final':True,'transitions':{'any_o':'self'}}}}]}
        new_json(out/'complete_oracle.json',graph);oracle_graph=CompleteOracle(graph,Serialization(1,s['allowed_characters']))
        new_json(out/'upstream_predictions.json',{'predictions':[{'input':r[0],'label':'Pass' if oracle_graph(tuple(r[0])) is Label.PASS else 'Fail'} for r in load(train)['cases']]})
        new_json(out/'worker_terminal.json',{'status':'SYNTHETIC_GRAPH_NOT_SCIENTIFIC'})
    def child(argv,cwd,output,res,wall,*args,**kwargs):
        output.mkdir();stdout=output/'stdout.bin';stderr=output/'stderr.bin';stdout.write_bytes(b'SYNTHETIC');stderr.write_bytes(b'')
        if argv[2].endswith('.worker'):synthetic_worker(Path(argv[3]))
        elif argv[2].endswith('.evaluation'):
            def flag(k):return argv[argv.index(k)+1]
            evaluation.evaluate(Path(flag('--dataset')),Path(flag('--graph')),Path(flag('--output')),int(flag('--arity')),flag('--allowed'))
        else:
            result=verify_run.verify(Path(argv[argv.index('--manifest')+1]),argv[argv.index('--job-id')+1])
            new_json(Path(output).parent/'independent_verification.json',result)
        return {'argv':argv,'returncode':0,'timed_out':False,'resource_stop':None,'output_cap_hit':False,'elapsed_seconds':.01,
          'wall_limit_seconds':wall,'cgroup_path':res['cgroup_path'],'stdout_path':str(stdout),'stdout_sha256':sha(stdout),'stderr_path':str(stderr),'stderr_sha256':sha(stderr)}
    monkeypatch.setattr(executor,'run_process',child)
    # authority() helper expects empty contracts initially; construct records directly here.
    def make_auth(phase,session):
        ids=[j['job_id'] for j in m['plan']['preflight']] if phase=='PREFLIGHT' else m['plan']['pilot_job_ids']
        a={'status':'APPROVED_CAMPAIGN_PHASE','phase':phase,'researcher_name':'SYNTHETIC ONLY','review_date':'2000-01-01',
         'manifest_sha256':sha(mp),'implementation_list_sha256':digest(implementation()),'worker_contracts_sha256':{s['canonical_identity']:digest(c)},
         'resource_policy_sha256':sha(pp),'output_root':m['output_root'],'permitted_job_ids':ids,'session_id':session,
         'session_job_limit':len(ids),'session_wall_seconds':10*len(ids),
         'confirmation':f'I authorize only the exact {phase} jobs and resource policy bound to campaign manifest {sha(mp)}; no automatic retry or scientific changes.'}
        phase_authority(m,a,sha(mp),phase,p);path=tmp_path/(session+'.json');new_json(path,a)
        return dict(a,_authorization_sha256=sha(path),_authorization_path=str(path)),path
    a,ap=make_auth('PREFLIGHT','session-real-executor-preflight');m['_authorization_path']=str(ap)
    assert run_core(m,a,p,m['output_root'],executor.RealExecutor(m,p,m['output_root']))['processed']==1
    assert verify_campaign(m,m['output_root'],p)['independently_verified_learning_runs']==0
    a,ap=make_auth('PILOT','session-real-executor-pilot');m['_authorization_path']=str(ap)
    a['previous_checkpoint_sha256']=sha(Path(m['output_root'])/'outcomes.jsonl')
    assert run_core(m,a,p,m['output_root'],executor.RealExecutor(m,p,m['output_root']))['processed']==4
    check=verify_campaign(m,m['output_root'],p)
    assert check['independently_verified_learning_runs']==4 and check['summary']['complete_pairs']==3
    assert check['summary']['outcome_counts']=={'VERIFIED':4,'NOT_ATTEMPTED':116}


def test_configuration_receipt_is_reconstructed_not_an_execution_claim(tmp_path):
    from tools.full_rq1_campaign_v2.isolation import configuration_receipt,verify
    s=synthetic_collection_subject(tmp_path);cfg=load(s['envelope_config']['path'])
    s['training']={'path':cfg['training_suite_path'],'sha256':cfg['training_suite_sha256']}
    value=configuration_receipt(s);assert value['actual_prescan_executed'] is False
    path=tmp_path/'isolation.json';new_json(path,value);s['prescan_isolation']={'path':str(path),'sha256':sha(path)}
    assert verify(s)==value
    value['actual_prescan_executed']=True;path.write_text(json.dumps(value));s['prescan_isolation']['sha256']=sha(path)
    with pytest.raises(CampaignFatal,match='does not reconstruct'):verify(s)


@pytest.mark.parametrize('kind',['KeyError','NameError','ImportError','TypeError','CampaignFatal'])
def test_nested_shared_worker_defects_not_disguised_as_invalid_source(kind):
    from tools.full_rq1_campaign_v2.executor import shared_worker_failure
    with pytest.raises(CampaignFatal,match='Shared worker'):
        shared_worker_failure({'error_type':'UnlabelledExecution','source_outcome':'INCONCLUSIVE','backend_error_type':kind})
    shared_worker_failure({'error_type':'UnlabelledExecution','source_outcome':'INVALID_INPUT'})


def test_new_phase_requires_checkpoint_and_cannot_retry_previous_phase(tmp_path):
    m,_=make_manifest(tmp_path);root=Path(m['output_root']);seen=[]
    def execute(j,p):seen.append(j['job_id']);return {'status':'VERIFIED_PREFLIGHT' if j['phase']=='PREFLIGHT' else 'FAILED_LEARNING','metrics':None}
    a=authority(m,'PREFLIGHT','session-pref');run_core(m,a,policy(),root,execute)
    a=authority(m,'PILOT','session-pilot')
    with pytest.raises(CampaignFatal,match='checkpoint'):run_core(m,a,policy(),root,execute)
    a['previous_checkpoint_sha256']=sha(root/'outcomes.jsonl')
    assert run_core(m,a,policy(),root,execute)['processed']==16
    assert len(seen)==len(set(seen))==28


def test_duplicate_original_cases_preserve_order_but_exclusion_union_is_distinct(tmp_path):
    from tools.full_rq1_campaign_v2.isolation import configuration_receipt
    from tools.full_rq1_campaign_v2.preparation import preview
    s=synthetic_collection_subject(tmp_path);cfg=load(s['envelope_config']['path'])
    suite=Path(cfg['training_suite_path']);new_json(tmp_path/'unused.json',{})
    suite.write_text(json.dumps({'cases':[[['aaaaaa'],False],[['aaaaaa'],False]]}))
    cfg['training_suite_sha256']=sha(suite);Path(s['envelope_config']['path']).write_text(json.dumps(cfg));s['envelope_config']['sha256']=sha(s['envelope_config']['path'])
    s['training']={'path':str(suite),'sha256':sha(suite)};receipt=configuration_receipt(s)
    assert len(receipt['ordered_training_and_prescan_input_sha256'])==2 and len(receipt['protected_seed_candidates_sha256'])==1
    assert len(preview(s)['planned'])==64


@pytest.mark.parametrize('text',['a-n','\\path','"quotes"','', '()', '--'])
def test_literal_c_serialization_matches_ubuntu_echo_for_allowed_synthetic_operands(text):
    import subprocess,string
    d={'transport':'GNU_ECHO_LITERAL_EQUIVALENT','components':[{'alphabet':string.ascii_letters+string.digits+string.punctuation+' ',
        'first_alphabet':string.ascii_letters+string.digits+string.punctuation+' ','min_length':0,'max_length':100}]}
    assert subprocess.run(['/usr/bin/echo',text],capture_output=True,timeout=2,env={'LC_ALL':'C','PATH':'/usr/bin:/bin'}).stdout==c_payload([text],d,{})


def test_positive_collection_uses_real_collector_and_independent_source_verifier(tmp_path,monkeypatch):
    from tools.full_rq1_campaign_v2 import preparation,host,adapters
    from tools.full_rq1_campaign_v2.validation import reconstruct_collection
    s=synthetic_collection_subject(tmp_path)
    for role in ('buggy','golden'):s[role+'_program_path']=str(tmp_path/(role+'.py'))
    binding={'leaf_cgroups':{'call':'synthetic-call'}};m={'subjects':[s],'host_binding':binding,'_manifest_sha256':'f'*64}
    monkeypatch.setattr(host,'prepare',lambda *_:{'synthetic':True});monkeypatch.setattr(host,'readback',lambda *_,**kw:{'synthetic':True});monkeypatch.setattr(host,'finish',lambda *_:None)
    def physical(subject,value,source,index,res,deadline):
        outcome='DEFINED_PASS' if int(input_identity(value)[0],16)%2 else 'DEFINED_FAIL'
        raw=write_python_pair(source,subject,index,list(value),outcome,res,save=False)
        return {k:v for k,v in raw.items() if k in {'outcome','records','args_path','args_sha256'}}
    monkeypatch.setattr(adapters,'evaluate_python',physical)
    folder=tmp_path/'collection-attempt';folder.mkdir();result=preparation.collect(m,policy(),{'subject':s['canonical_identity']},folder)
    assert result['status']=='VERIFIED_VALIDATION' and result['retained']==64
    assert load(folder/'candidate_dataset.json')['researcher_acceptance']=='PENDING'
    assert reconstruct_collection(s,folder/'collection',policy(),binding)==load(folder/'independent_validation.json')


def test_calibration_controller_builds_only_three_synthetic_recipes_and_verifies(tmp_path,monkeypatch):
    from tools.full_rq1_campaign_v2 import calibration,host
    from tools.full_rq1_validation_v4 import execution
    folder,m,p=synthetic_calibration(tmp_path);target=tmp_path/'fresh-attempt';target.mkdir();seen=[]
    monkeypatch.setattr(host,'prepare',lambda *_:fake_host_snapshot(m['host_binding'],p))
    monkeypatch.setattr(host,'readback',lambda *_,**kw:fake_host_snapshot(m['host_binding'],p));monkeypatch.setattr(host,'finish',lambda *_:None)
    def process(argv,cwd,path,res,wall,soft,hard):
        seen.append(argv);path.mkdir();out=path/'stdout.bin';err=path/'stderr.bin'
        build=argv[0]==m['calibration']['compiler']['path'];bad=not build and 'oob-diagnostic' in argv[0]
        if build:Path(argv[-1]).write_bytes(b'SYNTHETIC NEVER EXECUTED')
        out.write_bytes(b'CALIBRATION_OK\n' if not build and not bad else b'');err.write_bytes(b'AddressSanitizer heap-buffer-overflow' if bad else b'')
        return {'argv':argv,'returncode':-6 if bad else 0,'timed_out':False,'output_cap_hit':False,'cgroup_path':'synthetic-call',
                'wall_limit_seconds':wall,'stdout_path':str(out),'stdout_sha256':sha(out),'stderr_path':str(err),'stderr_sha256':sha(err)}
    monkeypatch.setattr(execution,'run_process',process)
    result=calibration.execute(m,p,{},target)
    assert len(seen)==6 and result['status']=='VERIFIED_CALIBRATION'
    new_json(target/'file_inventory.json',inventory(target));assert calibration.verify(target,m,p)['cases']==3


def broker_fixture(tmp_path):
    from tools.full_rq1_campaign_v2.diagnostic_broker import ControllerBroker
    from tools.full_rq1_campaign_v2.executor import resources
    p=policy();run=tmp_path/'run';source=run/'source';case=source/'calls/000';case.mkdir(parents=True);(source/'build').mkdir()
    build={'binaries':{}}
    for role in ('buggy','golden'):
        binary=source/'build'/(role+'-diagnostic');binary.write_text('SYNTHETIC NEVER EXECUTED');build['binaries'][role+'_diagnostic']={'path':str(binary),'sha256':sha(binary)}
    stdin=case/'stdin.bin';stdin.write_bytes(b'abc\n')
    domain={'transport':'GNU_ECHO_LITERAL_EQUIVALENT','components':[{'alphabet':'abc','first_alphabet':'abc','min_length':1,'max_length':10}]}
    res=resources(p,{'leaf_cgroups':{'call':'synthetic-call'}},'call',run_dir=run)
    broker=ControllerBroker(run,{'domain':domain},build,res,[],9999999999)
    return broker,res,build,stdin


def test_controller_diagnostic_rpc_preserves_learner_hard_limit_and_raw_integrity(tmp_path,monkeypatch):
    from tools.full_rq1_campaign_v2 import diagnostic_broker as rpc
    from tools.full_rq1_validation_v4 import execution
    broker,res,build,stdin=broker_fixture(tmp_path);observed=[];records={}
    def execute(argv,cwd,output,effective,wall,*args,**kw):
        observed.append(effective['address_space_bytes']);output.mkdir();out=output/'stdout.bin';err=output/'stderr.bin';out.write_bytes(b'ok');err.write_bytes(b'')
        return {'argv':argv,'stdout_path':str(out),'stdout_sha256':sha(out),'stderr_path':str(err),'stderr_sha256':sha(err)}
    monkeypatch.setattr(execution,'run_process',execute)
    for role in ('buggy','golden'):
        key,fingerprint=rpc.submit(res,0,role,build['binaries'][role+'_diagnostic'],stdin)
        broker.poll(2);records[role+'_diagnostic']=rpc.receive(res,key,fingerprint,9999999999)
    broker.complete();assert observed==[policy()['c_diagnostic_address_space_bytes']]*2
    assert res['address_space_bytes']==policy()['per_process_address_space_bytes']
    rpc.verify(broker.source,res,[{'records':records,'stdin_sha256':sha(stdin)}])
    with pytest.raises(FileExistsError):rpc.submit(res,0,'buggy',build['binaries']['buggy_diagnostic'],stdin)
    response=broker.root/'responses/000-buggy.json';value=load(response);value['record']['argv']=['unrelated'];response.write_text(json.dumps(value))
    with pytest.raises(CampaignFatal):rpc.verify(broker.source,res,[{'records':records,'stdin_sha256':sha(stdin)}])


@pytest.mark.parametrize('change',['binary','stdin','role','unknown_field','heldout'])
def test_diagnostic_rpc_rejects_cross_scope_and_validation_access(tmp_path,monkeypatch,change):
    from tools.full_rq1_campaign_v2 import diagnostic_broker as rpc
    from tools.full_rq1_validation_v4 import execution
    broker,res,build,stdin=broker_fixture(tmp_path)
    monkeypatch.setattr(execution,'run_process',lambda *a,**kw:pytest.fail('Rejected request cannot launch any child'))
    key,_=rpc.submit(res,0,'buggy',build['binaries']['buggy_diagnostic'],stdin);path=broker.root/'requests'/(key+'.json');value=load(path)
    if change=='binary':value['binary_sha256']='0'*64
    elif change=='stdin':value['stdin_sha256']='0'*64
    elif change=='role':value['role']='arbitrary'
    elif change=='unknown_field':value['argv']=['/bin/sh']
    else:broker.forbidden=frozenset([input_identity(['abc'])])
    path.write_text(json.dumps(value))
    with pytest.raises(CampaignFatal):broker.poll(2)


def test_supervisor_services_broker_and_stops_if_it_rejects(tmp_path,monkeypatch):
    from tools.full_rq1_campaign_v2 import supervision as sv
    import subprocess
    checks=[]
    monkeypatch.setattr(sv,'verify_cgroup',lambda r:checks.append('checked'))
    class Fake:
        returncode=0
        def poll(self):return None
        def wait(self,timeout=None):raise subprocess.TimeoutExpired('synthetic',timeout)
    monkeypatch.setattr(sv.subprocess,'Popen',lambda *a,**kw:Fake())
    monkeypatch.setattr(sv,'_stop_tree',lambda *a:checks.append('cleaned'))
    def reject(remaining):assert remaining>0;raise CampaignFatal('Rejected diagnostic scope')
    with pytest.raises(CampaignFatal,match='diagnostic scope'):
        sv.run_process(['SYNTHETIC'],ROOT,tmp_path/'out',{'output_cap_bytes':100},1,1,2,tmp_path,policy(),on_poll=reject)
    assert checks==['checked','cleaned']


def test_actual_dependency_file_layout_can_be_pinned_without_running_compilers():
    from tools.full_rq1_campaign_v2.dependencies import pinned_dependencies
    values=pinned_dependencies()
    assert str(Path('/usr/bin/gcc-13').resolve()) in values
    assert any(p.endswith('/13/cc1') for p in values) and any('libasan.so.' in p for p in values)


def test_host_session_preserves_mainpid_and_checks_before_run(tmp_path,monkeypatch):
    from tools.full_rq1_campaign_v2 import host_session,preparation
    mp=tmp_path/'m.json';ap=tmp_path/'a.json';new_json(mp,{'phase':'CALIBRATION'});new_json(ap,{})
    m={'host_readiness_root':str(tmp_path/'readiness')};auth={'session_id':'session-toy'};observed=[]
    for k,v in dict(policy()['thread_environment'],PYTHONHASHSEED='0',PYTHONDONTWRITEBYTECODE='1',LC_ALL='C').items():monkeypatch.setenv(k,v)
    monkeypatch.setattr(preparation,'authorize',lambda *a:(m,auth,policy()))
    monkeypatch.setattr(host_session,'controller_limit',lambda p:observed.append('limited'))
    monkeypatch.setattr(preparation,'main',lambda argv:observed.append(argv[0]) or 0)
    assert host_session.main(['--kind','preparation','--mode','check-and-run','--manifest',str(mp),'--authorization',str(ap)])==0
    assert observed==['limited','host-check','run']
    observed.clear();monkeypatch.setattr(preparation,'main',lambda argv:observed.append(argv[0]) or 2)
    assert host_session.main(['--kind','preparation','--mode','check-and-run','--manifest',str(mp),'--authorization',str(ap)])==2
    assert observed==['limited','host-check']


def test_controller_soft_cap_preserves_hard_ceiling_for_diagnostic_children(monkeypatch):
    from tools.full_rq1_campaign_v2 import host_session as h
    state=[0,h.resource.RLIM_INFINITY]
    monkeypatch.setattr(h.resource,'getrlimit',lambda r:tuple(state))
    monkeypatch.setattr(h.resource,'setrlimit',lambda r,v:state.__setitem__(slice(None),v))
    h.controller_limit(policy());assert state==[policy()['per_process_address_space_bytes'],h.resource.RLIM_INFINITY]
    state[:]=[100,policy()['per_process_address_space_bytes']]
    with pytest.raises(CampaignFatal,match='hard address-space'):h.controller_limit(policy())


@pytest.mark.parametrize('value,compatible',[(['a_b'],False),(['ab'],True),(['a','b'],True),(['a_b','c'],False),([''],False),(['a',''],True)])
def test_native_seed_arity_conflicts_are_detected_without_rewriting_or_resampling(value,compatible):
    from tools.full_rq1_campaign_v2.domain import native_seed_support
    original=copy.deepcopy(value);result=native_seed_support(value)
    assert result['compatible'] is compatible and value==original and result['protected_input']==original

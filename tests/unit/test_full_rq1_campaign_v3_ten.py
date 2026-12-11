"""Synthetic admission/host/journal regressions. No real source, compiler, cgroup or learner."""
import copy
import json
from pathlib import Path
import pytest
from tools.full_rq1_campaign_v3 import common as c,runner
from tools.full_rq1_campaign_v3_ten import admission as a,control,host_session,report


def write(path,value):
    path.write_text(json.dumps(value,sort_keys=True)+'\n')
    return {'path':str(path),'sha256':c.sha(path)}


@pytest.fixture
def fixture(tmp_path,monkeypatch):
    from test_full_rq1_campaign_v2 import policy
    from tools.full_rq1_campaign_v3 import dependencies,eligibility,calibration
    (tmp_path/'data').mkdir();(tmp_path/'.venv/bin').mkdir(parents=True)
    python=tmp_path/'.venv/bin/python';python.write_text('SYNTHETIC NEVER EXECUTED')
    ext=tmp_path/'synthetic_extension.py';ext.write_text('# SYNTHETIC NEVER EXECUTED\n')
    monkeypatch.setattr(a,'ROOT',tmp_path)
    monkeypatch.setattr(a,'extension',lambda:{'synthetic_extension.py':c.sha(ext)})
    upstream=tmp_path/'upstream';upstream.mkdir();monkeypatch.setattr(dependencies,'UPSTREAM',upstream)
    monkeypatch.setattr(dependencies,'pinned_dependencies',lambda:{str(python):c.sha(python)})
    monkeypatch.setattr(eligibility,'executable_eligibility',lambda s:True)
    monkeypatch.setattr(calibration,'verify_compilers',lambda s,p:{'result':'SYNTHETIC_ONLY'})
    monkeypatch.setattr(a,'rank_gate',lambda s:True)
    def qualification(s,canonical):
        approved=c.load(c.bound(s['validation_acceptance']))
        c.require(approved['status']=='ACCEPTED_VALIDATION' and approved['dataset_sha256']==s['validation']['sha256'],'Validation acceptance pending')
    monkeypatch.setattr(a,'subject_preflight',qualification)
    subjects=[]
    for family,n in a.FAMILY_COUNTS.items():
        for rank in range(1,n+1):
            key=f'{len(subjects)}';train=write(tmp_path/f'train{key}.json',{'cases':[[['toy'],False]]})
            val=write(tmp_path/f'val{key}.json',{'validation':[{'input':['heldout'],'label':'PASS'}]})
            accept=write(tmp_path/f'accept{key}.json',{'status':'ACCEPTED_VALIDATION','dataset_sha256':val['sha256']})
            subjects.append({'canonical_identity':f'{family}/SYNTHETIC-{rank}','benchmark_family':family,'rank_in_family':rank,
                             'training':train,'validation':val,'validation_acceptance':accept,'allowed_characters':'toyheldu',
                             'buggy_sha256':'b'*64,'golden_sha256':'c'*64,'original_test_suite_sha256':'d'*64,
                             'configuration_identity':f'SYNTHETIC-{key}'})
    roster=write(tmp_path/'roster.json',{'subjects':subjects});protocol=write(tmp_path/'protocol.json',{'SYNTHETIC':True})
    ap=tmp_path/'scientific.json';write(ap,{'status':'APPROVED_TEN_SUBJECT_RQ1_PROTOCOL_ONLY','researcher_name':'SYNTHETIC','review_date':'2000-01-01','confirmation':'SYNTHETIC','execution_authorized':False,'protocol':protocol,'qualification_roster':roster})
    ep=tmp_path/'engineering.json';write(ep,{'status':'AUTHORIZED_BOUNDED_ADMISSION_REPORTING_AND_SYNTHETIC_VERIFICATION','researcher_name':'SYNTHETIC','confirmation':'SYNTHETIC','source_program_execution_authorized':False,'learning_authorized':False,'protocol_approval':a.reference(ap)})
    monkeypatch.setattr(a,'APPROVAL',ap);monkeypatch.setattr(a,'ENGINEERING',ep)
    monkeypatch.setattr(a,'PROTOCOL_SHA',protocol['sha256']);monkeypatch.setattr(a,'ROSTER_SHA',roster['sha256'])
    ranked=write(tmp_path/'ranked.json',{'ranked_candidates':{f:[s for s in subjects if s['benchmark_family']==f] for f in c.FAMILIES}})
    universe=write(tmp_path/'universe.json',{'SYNTHETIC':True})
    monkeypatch.setattr(a,'RANKED',Path(ranked['path']));monkeypatch.setattr(a,'RANKED_SHA',ranked['sha256']);monkeypatch.setattr(a,'UNIVERSE',Path(universe['path']));monkeypatch.setattr(a,'UNIVERSE_SHA',universe['sha256'])
    pol=policy();pol.update(c_sanitizer_resource_contract='APPROVED_CALIBRATED',c_diagnostic_dispatch='CONTROLLER_PRIVATE_VALIDATED_RPC_V2')
    pp=write(tmp_path/'policy.json',pol)
    deps={str(python):c.sha(python),str(ext):c.sha(ext)}
    def create(subjects_arg=None):return a.create(subjects if subjects_arg is None else subjects_arg,str(tmp_path/'data/full-rq1-campaign-SYNTHETIC'),pp,deps,str(upstream))
    m=create();mp=tmp_path/'manifest.json';write(mp,m)
    def authority(phase='PREFLIGHT',session='session-synthetic',limit=None):
        jobs=[j['job_id'] for j in m['plan']['preflight']] if phase=='PREFLIGHT' else m['plan']['pilot_job_ids'] if phase=='PILOT' else [j['job_id'] for j in m['plan']['learning']]
        n=limit or len(jobs)
        auth={'status':'APPROVED_CAMPAIGN_PHASE','phase':phase,'researcher_name':'SYNTHETIC','review_date':'2000-01-01','manifest_sha256':c.sha(mp),'implementation_list_sha256':c.digest(m['implementation_sha256']),'resource_policy_sha256':pp['sha256'],'output_root':m['output_root'],'worker_contracts_sha256':{s:c.digest(v) for s,v in m['worker_contracts'].items()},'permitted_job_ids':jobs,'session_id':session,'session_job_limit':n,'session_wall_seconds':n*pol['service_seconds_per_job'],'host_setup_authorized':True,'cohort_profile_sha256':c.digest(m['cohort_profile']),'resource_confirmation':a.resource_confirmation(m,phase),'confirmation':f"I authorize only the exact {phase} jobs and resource policy bound to campaign manifest {c.sha(mp)}; no automatic retry or scientific changes."}
        path=tmp_path/(session+'.json');write(path,auth);return path,auth
    return locals()


def test_exact_ten_scheduler_and_phase_authorization(fixture):
    f=fixture;m=f['m'];path,_=f['authority']()
    assert a.authorize(f['mp'],path,'PREFLIGHT')[0]==m
    assert len(m['plan']['learning'])==1200 and len({j['job_id'] for j in m['plan']['learning']})==1200
    assert len(m['plan']['preflight'])==10 and len(m['plan']['pilot_job_ids'])==16
    assert sum(j['arm']=='CLEAN' for j in m['plan']['learning'])==300
    assert a.verify_manifest(m)


@pytest.mark.parametrize('change',['nine','eleven','family','identity','validation_hash','source_hash','training'])
def test_unauthorized_roster_changes_rejected(fixture,change):
    f=fixture;s=copy.deepcopy(f['subjects'])
    if change=='nine':s.pop()
    elif change=='eleven':s.append(copy.deepcopy(s[0]))
    elif change=='family':s[0]['benchmark_family']='QuixBugs'
    elif change=='identity':s[0]['canonical_identity']='UNKNOWN/SYNTHETIC'
    elif change=='validation_hash':s[0]['validation']['sha256']='0'*64
    elif change=='source_hash':s[0]['buggy_sha256']='0'*64
    else:s[0]['training']['sha256']='0'*64
    with pytest.raises(c.CampaignFatal):f['create'](s)


@pytest.mark.parametrize('field',['resource_confirmation','cohort_profile_sha256','confirmation','status','permitted_job_ids'])
def test_phase_approval_is_not_implied(fixture,field):
    f=fixture;path,auth=f['authority']();auth[field]=None;write(path,auth)
    with pytest.raises(c.CampaignFatal):a.authorize(f['mp'],path,'PREFLIGHT')


def test_pending_dataset_cannot_enter(fixture):
    f=fixture;s=f['subjects'][0];path=Path(s['validation_acceptance']['path']);row=c.load(path);row['status']='PENDING';r=write(path,row)
    subjects=copy.deepcopy(f['subjects']);subjects[0]['validation_acceptance']=r
    with pytest.raises(c.CampaignFatal,match='acceptance'):f['create'](subjects)


@pytest.mark.parametrize('change',['profile','extension','plan'])
def test_reconstruction_rejects_manifest_tampering(fixture,change):
    m=copy.deepcopy(fixture['m'])
    if change=='profile':m['cohort_profile']['subject_count']=11
    elif change=='extension':m['admission_extension_sha256']['synthetic_extension.py']='0'*64
    else:m['plan']['learning'].pop()
    with pytest.raises(c.CampaignFatal):a.verify_manifest(m)


def test_old_core_remains_original_fingerprint():
    assert c.digest(c.implementation())==a.CORE_SHA
    assert not set(a.extension()) & set(c.implementation())


def test_family_weighting_missingness_and_shared_seed_denominators(fixture):
    subjects=fixture['subjects'];agg=[]
    means={'Codeflaws':0.,'IntroClass Syllables':0.,'IntroClass Checksum':1.,'QuixBugs':1.}
    for s in subjects:
        for _,rate in c.ARMS[1:]:agg.append({'subject':s['canonical_identity'],'rate':rate,'mean_accuracy_difference':means[s['benchmark_family']],'complete_seeds':30})
    result=report.family_aggregation(subjects,agg)
    assert result[0]['primary_equal_family_mean']==.5 and result[0]['secondary_equal_subject_mean']==.6
    assert sum(r['complete_seed_pairs'] for r in result[0]['families'])==300
    agg[0].update(mean_accuracy_difference=None,complete_seeds=0)
    result=report.family_aggregation(subjects,agg)[0]
    assert result['primary_equal_family_mean'] is None and result['secondary_equal_subject_mean'] is None
    assert result['families'][0]['family_mean'] is None and result['families'][0]['available_subset_mean_explicitly_not_full_roster']==0
    with pytest.raises(c.CampaignFatal):report.family_aggregation(subjects,agg[:-1])


def test_real_host_entrypoint_synthetic_preflight_failure_and_checkpoint_resume(fixture,monkeypatch):
    f=fixture;m=f['m'];path,auth=f['authority'](limit=1);executed=[];events=[]
    from tools.full_rq1_campaign_v3 import host
    for key,value in dict(f['pol']['thread_environment'],PYTHONHASHSEED='0',PYTHONDONTWRITEBYTECODE='1',LC_ALL='C').items():monkeypatch.setenv(key,value)
    monkeypatch.setattr(host_session,'controller_limit',lambda p:events.append('LIMIT'))
    monkeypatch.setattr(host,'prepare',lambda *x:events.append('PREPARE') or {'SYNTHETIC':True})
    monkeypatch.setattr(host,'verify_snapshot',lambda *x:True);monkeypatch.setattr(host,'finish',lambda *x:events.append('FINISH'))
    monkeypatch.setattr(host.checked,'_service_only',lambda *x:True)
    class SyntheticExecutor:
        def __init__(self,*args):pass
        def __call__(self,job,folder):
            executed.append(job['job_id']);(folder/'synthetic.txt').write_text('NO SOURCE EXECUTED')
            return {'status':'FAILED_SOURCE_PREFLIGHT' if len(executed)==2 else 'VERIFIED_PREFLIGHT','metrics':None}
    monkeypatch.setattr(control,'RealExecutor',SyntheticExecutor)
    def launch(path,resume=None):
        args=['--kind','campaign','--mode','check-and-resume' if resume else 'check-and-run','--manifest',str(f['mp']),'--authorization',str(path),'--phase','PREFLIGHT']
        if resume:args+=['--resume-authorization',str(resume)]
        return host_session.main(args)
    assert launch(path)==0 and len(executed)==1
    # Existing namespace may not be run afresh or retry the first subject.
    fresh,_=f['authority'](session='session-forbidden')
    assert launch(fresh)==2 and len(executed)==1
    second,auth2=f['authority'](session='session-resume')
    ledger=Path(m['output_root'])/'outcomes.jsonl';checkpoint=c.sha(ledger)
    resume={'status':'APPROVED_CAMPAIGN_RESUME','manifest_sha256':c.sha(f['mp']),'checkpoint_sha256':checkpoint,'session_id':auth2['session_id'],'researcher_name':'SYNTHETIC','review_date':'2000-01-01','confirmation':f"I authorize resume session {auth2['session_id']} from exact checkpoint {checkpoint}, without retrying any started or terminal job.",'permitted_remaining_job_ids':[j['job_id'] for j in m['plan']['preflight'] if j['job_id'] not in executed]}
    rp=f['tmp_path']/'resume.json';write(rp,resume)
    assert launch(second,rp)==0 and len(executed)==len(set(executed))==10
    from tools.full_rq1_campaign_v3.ledger import audit_ledger
    audited=audit_ledger(m,Path(m['output_root']))
    assert sum(r['status']=='VERIFIED_PREFLIGHT' for r in audited['terminal'].values())==9
    assert sum(r['status']=='FAILED_SOURCE_PREFLIGHT' for r in audited['terminal'].values())==1
    pilot,_=f['authority']('PILOT','session-pilot')
    with pytest.raises(c.CampaignFatal,match='All 10'):a.authorize(f['mp'],pilot,'PILOT')
    assert events.count('PREPARE')==2


def test_actual_accepted_roster_static_reconstruction_without_source_processes(tmp_path,monkeypatch):
    import subprocess
    from tools.full_rq1_campaign_v3.dependencies import pinned_dependencies,UPSTREAM
    from tools.full_rq1_campaign_v3 import training,compatibility
    # Earlier synthetic tests can first import training while suite_sha256 is
    # monkeypatched. Restore its captured alias for this real, read-only audit.
    monkeypatch.setattr(training,'suite_sha256',compatibility.suite_sha256)
    for method in ('run','Popen'):monkeypatch.setattr(subprocess,method,lambda *x,**k:pytest.fail('No process permitted in static reconstruction'))
    original=c.load(a.ASSESSMENT/'PROPOSED_TEN_SUBJECT_QUALIFICATION_ROSTER.json')['subjects']
    subjects=copy.deepcopy(original)
    for s in subjects:s['validation_acceptance']['sha256']=c.sha(s['validation_acceptance']['path'])
    policy=c.load(c.ROOT/'assessments/full-rq1-campaign-v3-runtime-recovery-20261117/VALIDATION_RESOURCE_REBIND_PENDING.json')
    pp=write(tmp_path/'policy.json',policy);deps=pinned_dependencies();deps.update(c.load(c.ROOT/'assessments/full-rq1-campaign-v3-runtime-recovery-20261117/C_BUILD_INPUTS.json')['files'])
    deps.update({str(c.ROOT/k):v for k,v in a.extension().items()})
    manifest=a.create(subjects,str(c.ROOT/'data/full-rq1-campaign-SYNTHETIC-STATIC-ONLY-NOT-CREATED'),pp,deps,str(UPSTREAM))
    assert len(manifest['plan']['preflight'])==10 and len(manifest['plan']['learning'])==1200
    assert a.verify_manifest(manifest)


def test_pilot_go_required_and_full_skips_verified_pilot(fixture,monkeypatch):
    f=fixture;m=f['m'];root=Path(m['output_root'])
    from tools.full_rq1_campaign_v3 import verification,pilot_gate
    from tools.full_rq1_campaign_v3.ledger import replay,audit_ledger
    # Fake verifier covers toy records only; real-source independent verifier is tested elsewhere.
    monkeypatch.setattr(verification,'verify_campaign',lambda *x:{'result':'SYNTHETIC_FIXTURE_ONLY'})
    executed=[]
    def execute(phase,session,limit=None,extra=None):
        path,auth=f['authority'](phase,session,limit)
        if root.exists():auth['previous_checkpoint_sha256']=c.sha(root/'outcomes.jsonl')
        if extra:auth.update(extra)
        write(path,auth);a.authorize(f['mp'],path,phase)
        def backend(job,folder):
            executed.append(job['job_id'])
            return {'status':'VERIFIED_PREFLIGHT' if phase=='PREFLIGHT' else 'VERIFIED',
                    'metrics':None if phase=='PREFLIGHT' else {'accuracy':.5},'dataset_sha256':'SYNTHETIC'}
        return runner.run_core(dict(m,_manifest_sha256=c.sha(f['mp']),_manifest_path=str(f['mp'])),
                               dict(auth,_authorization_sha256=c.sha(path),_authorization_path=str(path)),
                               f['pol'],root,backend)
    assert execute('PREFLIGHT','session-pref')['processed']==10
    assert execute('PILOT','session-pilot')['processed']==16
    full,_=f['authority']('FULL','session-full')
    with pytest.raises(c.CampaignFatal,match='review binding'):a.authorize(f['mp'],full,'FULL')
    terminals={r['job_id']:r for r in replay(root/'outcomes.jsonl') if r['event']=='TERMINAL'}
    binding=pilot_gate.binding(m,c.sha(f['mp']),terminals)
    go=write(f['tmp_path']/'go.json',{'status':'APPROVED_PILOT_GO_NO_GO','researcher_name':'SYNTHETIC','review_date':'2000-01-01','confirmation':pilot_gate.GO_CONFIRMATION,'decision':'GO','policy':pilot_gate.POLICY,'binding':binding,'timeout_exception':None})
    assert len(runner.remaining_jobs(m,[j['job_id'] for j in m['plan']['learning']],set(executed)))==1184
    assert execute('FULL','session-full',1,{'pilot_go_no_go':go,'reviewed_pilot_outcomes_sha256':binding['pilot_outcomes_sha256']})['processed']==1
    assert len(executed)==len(set(executed))==27  # ten source jobs + sixteen pilot + one new FULL job
    assert not (set(m['plan']['pilot_job_ids']) & {executed[-1]})
    audit_ledger(m,root)


def test_actual_preflight_preserves_seed_choice_and_rejects_underscore(fixture,monkeypatch):
    import numpy as np
    from tools.full_rq1_campaign_v3 import executor,host
    f=fixture;s=copy.deepcopy(f['subjects'][0]);s['benchmark_family']='IntroClass Checksum'
    for role in ('buggy','golden'):
        file=f['tmp_path']/(role+'.c');file.write_text('/* SYNTHETIC NEVER COMPILED */');s[role+'_program_path']=str(file);s[role+'_sha256']=c.sha(file)
    s['domain']={'transport':'GNU_ECHO_LITERAL_EQUIVALENT','components':[{'alphabet':'safe_b','first_alphabet':'safe_b','min_length':1,'max_length':20}]};s['source_guards']={}
    cases=[[['safe'],False],[['a_b'],False]];s['training']=write(f['tmp_path']/'synthetic_training.json',{'cases':cases})
    monkeypatch.setattr(host,'prepare',lambda *x:{});monkeypatch.setattr(host,'readback',lambda *x,**kw:{});monkeypatch.setattr(host,'finish',lambda *x:None)
    monkeypatch.setattr(executor,'compile_sources',lambda *x:{'status':'BUILT'})
    monkeypatch.setattr(executor,'raw_pairs',lambda *x:({},2))
    class SyntheticPair:
        def __init__(self,*x):pass
        def __call__(self,value):return {'outcome':'DEFINED_FAIL'}
    monkeypatch.setattr(executor,'SourcePair',SyntheticPair)
    monkeypatch.setattr(executor,'run_process',lambda *x,**kw:pytest.fail('No source/worker process allowed'))
    m=dict(f['m'],subjects=[s]);folder=f['tmp_path']/'synthetic-preflight';folder.mkdir()
    result=executor.RealExecutor(m,f['pol'],Path(m['output_root']))({'subject':s['canonical_identity'],'phase':'PREFLIGHT'},folder)
    assert result['status']=='FAILED_SOURCE_PREFLIGHT' and result['failure']['stage']=='NATIVE_SEED_SERIALIZATION_PREFLIGHT'
    truth=c.load(folder/'preflight_truth.json')
    expected={str(seed):cases[int(np.random.RandomState(seed).choice([0,1]))][0] for seed in c.SEEDS}
    assert truth['protected_by_seed']==expected
    conflicts=c.load(folder/'native_seed_conflicts.json')
    assert conflicts and set(conflicts)=={seed for seed,value in expected.items() if value==['a_b']}
    assert all(row['reason']=='PINNED_MINIMIZER_UNDERSCORE_ARITY_CONFLICT' for row in conflicts.values())

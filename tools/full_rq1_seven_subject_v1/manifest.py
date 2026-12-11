"""Static exact-subset release assembly; no validation generation or source calls."""
from pathlib import Path
from tools.full_rq1_campaign_v3.common import ROOT,load,bound,sha,digest,require,new_json,implementation
from tools.full_rq1_campaign_v3.manifest import job_id
from tools.full_rq1_stage_c3_v1.contract import input_identity
from .scope import B,S,inputs,original,decisions,grid,extension,dependencies,host_binding,MODE,APPROVAL_SHA
SCHEMA='seven-failure-aware-native-v1'

def construct():
    i=inputs();old,roster=original();d,c=decisions();g=grid();q=load(bound(i['qualification_manifest']))
    subjects=[dict(s,validation=d['datasets'][sid],validation_acceptance=i['dataset_acceptance']) for sid,s in roster.items()]
    root=ROOT/'data/full-rq1-seven-subject-failure-aware-campaign-v1-001'
    m={'schema':SCHEMA,'kind':'LEARNING','subjects':subjects,'dataset_review':i['dataset_acceptance'],'cohort_review':i['cohort_freeze'],
       'implementation_approval':{'path':str(S/'IMPLEMENTATION_AUTHORIZATION_PENDING.json'),'sha256':APPROVAL_SHA},
       'qualification_manifest':i['qualification_manifest'],'certificate':q['certificate'],'certificate_review':q['certificate_review'],
       'regression_receipt':q['regression_receipt'],'focused_regression':{'manifest':{'path':str(B/'REGRESSION_MANIFEST_PENDING.json'),'sha256':sha(B/'REGRESSION_MANIFEST_PENDING.json')},'receipt_path':str(B/'REGRESSION_VERIFICATION.json')},
       'plan':{'preparation':[],'preflight':[{'job_id':job_id(sid,0,'PREFLIGHT'),'phase':'PREFLIGHT','subject':sid,'family':s['benchmark_family'],'seed':0,'arm':'PREFLIGHT'} for sid,s in roster.items()],
               'learning':g['untouched_jobs'],'pilot_job_ids':[j['job_id'] for j in g['pilot_jobs']]},
       'output_root':str(root),'host_readiness_root':str(root)+'-readiness','host_binding':host_binding(),
       'resource_policy':old['resource_policy'],'implementation_sha256':old['implementation_sha256'],'extension_sha256':extension(),
       'dependencies':dependencies(),'python_path':old['python_path'],'upstream_root':old['upstream_root'],'concurrency':1,'no_automatic_retry':True,
       'planned_learning_runs':832,'planned_comparisons':624,'structural_consumed_cells':8,'all_historical_consumed_cells':12,'worker_contracts':{}}
    from tools.full_rq1_campaign_v3.executor import SOURCE_KEYS
    for s in subjects:
        sid=s['canonical_identity'];data=load(bound(s['validation']))
        m['worker_contracts'][sid]=dict(old['worker_contracts'][sid],source={k:v for k,v in s.items() if k in SOURCE_KEYS},dependencies=m['dependencies'],host_binding=m['host_binding'],
            oracle_replay_mode=MODE,replay_extension=extension(),validation_input_sha256=sorted(input_identity(r['input']) for r in data['validation']))
    return m

def validate(m):
    expected=construct();raw={k:v for k,v in m.items() if k in expected}
    require(set(m)-set(raw)<={'_manifest_path','_manifest_sha256','_authorization_path'},'Unknown manifest field')
    require(raw==expected,'Exact seven-subject manifest/grid/source/worker bindings changed')
    root=Path(m['output_root']);require(root.parent==ROOT/'data' and root.resolve()==root and not root.is_symlink(),'Linked or escaped campaign namespace')
    return True

def pending_authority(m,path,phase,go=None):
    from .admission import permitted,execution_confirmation,resource_confirmation
    require(phase in {'PILOT','FULL'},'No source qualification/collection in subset adapter')
    ids=permitted(m,phase)
    a={'status':'PENDING_CAMPAIGN_PHASE','phase':phase,'manifest_sha256':sha(path),'resource_policy_sha256':m['resource_policy']['sha256'],
       'confirmation':None,'required_confirmation':execution_confirmation(phase,sha(path)),
       'resource_confirmation':None,'required_resource_confirmation':resource_confirmation(phase,m['resource_policy']['sha256']),
       'researcher_name':None,'review_date':None,'host_setup_authorized':False,'metadata_import_only_approved':False,
       'no_automatic_retry':True,'concurrency':1,'extension_sha256':extension(),'implementation_list_sha256':digest(implementation()),
       'output_root':m['output_root'],'session_id':'session-seven-'+phase.lower()+'-v1-001','session_job_limit':len(ids),
       'permitted_job_ids':ids,'worker_contracts_sha256':{k:digest(v) for k,v in m['worker_contracts'].items()},
       'session_wall_seconds':72000 if phase=='PILOT' else 4500*len(ids)}
    if go:a['pilot_go']=go
    return a

def prepare_full(path,go_path):
    from .verification import pilot_go
    m=load(path);g=load(go_path);pilot_go(m,g,sha(path));a=pending_authority(m,path,'FULL',{'path':str(Path(go_path).resolve()),'sha256':sha(go_path)})
    a['previous_checkpoint_sha256']=g['checkpoint_sha256'];new_json(B/'FULL_AUTHORIZATION_PENDING.json',a)
    return {'status':'FULL_READY_FOR_SEPARATE_APPROVAL','learning_jobs':816,'execution_authorized':False}

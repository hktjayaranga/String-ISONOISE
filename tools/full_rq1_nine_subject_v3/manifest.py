"""Static release assembly and exact original-grid verification; no proposal generation."""
from pathlib import Path
from tools.full_rq1_campaign_v3.common import ROOT,load,bound,sha,digest,require
from tools.full_rq1_campaign_v3.manifest import job_id
from .scope import original,jobs,inputs,dependencies,extension,host_binding,MODE

SCHEMA='nine-failure-aware-native-v3'


def make(phase,certificate_ref,review_ref,subjects=None,cohort_ref=None,regression_ref=None):
    old,roster=original();learning=phase=='LEARNING'
    require(phase in {'QUALIFICATION','LEARNING'},'Unknown manifest kind')
    selected=list(roster.values()) if subjects is None else subjects
    root=ROOT/'data'/('full-rq1-nine-subject-failure-aware-'+('campaign' if learning else 'qualification')+'-v3-001')
    planned=jobs() if learning else []
    pref=[{'job_id':job_id(sid,0,'PREFLIGHT'),'phase':'PREFLIGHT','subject':sid,'family':s['benchmark_family'],'seed':0,'arm':'PREFLIGHT'} for sid,s in roster.items()] if learning else []
    prep=[] if learning else [{'job_id':'ninequal-'+digest(sid)[:24],'phase':'VALIDATION','subject':sid,'family':s['benchmark_family']} for sid,s in roster.items()]
    pilot=inputs()['prospective_frame']['pilot_jobs_proposed_not_authorized'] if learning else []
    return {'schema':SCHEMA,'kind':phase,'subjects':selected,'certificate':certificate_ref,'certificate_review':review_ref,
            'regression_receipt':regression_ref,'cohort_review':cohort_ref,'plan':{'preparation':prep,'preflight':pref,'learning':planned,'pilot_job_ids':[j['job_id'] for j in pilot]},
            'output_root':str(root),'host_readiness_root':str(root)+'-readiness','host_binding':host_binding('QUALIFICATION' if not learning else 'PILOT'),
            'resource_policy':old['resource_policy'],'implementation_sha256':old['implementation_sha256'],'extension_sha256':extension(),
            'dependencies':dependencies(),'python_path':old['python_path'],'upstream_root':old['upstream_root'],
            'concurrency':1,'no_automatic_retry':True,'planned_learning_runs':1068 if learning else 0,'planned_comparisons':801 if learning else 0,
            'worker_contracts':{}}


def validate(m):
    old,roster=original();require(m['schema']==SCHEMA and len(m['subjects'])==9,'Wrong profile/roster')
    require([s['canonical_identity'] for s in m['subjects']]==list(roster),'Roster order/substitution')
    for s in m['subjects']:
        expected=dict(roster[s['canonical_identity']])
        if m['kind']=='LEARNING':
            # Only prospective evaluation artifacts differ from the original subject contract.
            for key in ('validation','validation_acceptance'):expected[key]=s[key]
        require(s==expected,'Original source/domain/training/seed contract changed')
    require(m['concurrency']==1 and m['no_automatic_retry'] is True and
            m['resource_policy']==old['resource_policy'] and m['implementation_sha256']==old['implementation_sha256'], 'Base kernel/resource changed')
    expected=make(m['kind'],m['certificate'],m['certificate_review'],m['subjects'],m['cohort_review'],m['regression_receipt'])
    for key in ('plan','output_root','host_readiness_root','host_binding','dependencies','python_path','upstream_root','planned_learning_runs','planned_comparisons'):
        require(m[key]==expected[key],'Manifest identity/schedule mismatch: '+key)
    root=Path(m['output_root']);require(root.parent==ROOT/'data' and root.resolve()==root and not root.is_symlink(),'Output escapes create-only namespace')
    if m['kind']=='LEARNING':
        from tools.full_rq1_campaign_v3.executor import SOURCE_KEYS
        from tools.full_rq1_stage_c3_v1.contract import input_identity
        require(set(m['worker_contracts'])==set(roster),'Extra/missing worker contract')
        for subject in m['subjects']:
            sid=subject['canonical_identity'];data=load(bound(subject['validation']))
            expected_contract=dict(old['worker_contracts'][sid],source={k:v for k,v in subject.items() if k in SOURCE_KEYS},
                dependencies=m['dependencies'],host_binding=m['host_binding'],oracle_replay_mode=MODE,replay_extension=extension(),
                validation_input_sha256=sorted(input_identity(r['input']) for r in data['validation']))
            require(m['worker_contracts'][sid]==expected_contract,'Worker source/isolation/information-flow contract mismatch')
    else:require(m['worker_contracts']=={},'No learning contracts in qualification')
    return True


def learning_release(qualified_subjects,certificate,review,cohort,regression):
    """After all nine datasets and exact cohort acceptance; no learning execution."""
    from tools.full_rq1_campaign_v3.executor import SOURCE_KEYS
    from tools.full_rq1_stage_c3_v1.contract import input_identity
    old,_=original();m=make('LEARNING',certificate,review,qualified_subjects,cohort,regression)
    for s in m['subjects']:
        sid=s['canonical_identity'];data=load(bound(s['validation']));train=load(bound(s['training']))
        m['worker_contracts'][sid]=dict(old['worker_contracts'][sid],source={k:v for k,v in s.items() if k in SOURCE_KEYS},
            dependencies=m['dependencies'],host_binding=m['host_binding'],oracle_replay_mode=MODE,replay_extension=extension(),
            validation_input_sha256=sorted(input_identity(r['input']) for r in data['validation']))
    return m


def pending_authority(m,manifest_path,phase,pilot_go=None):
    from .admission import permitted,execution_confirmation,resource_confirmation
    from tools.full_rq1_campaign_v3.common import implementation
    ids=permitted(m,phase);session='session-nine-'+phase.lower()+'-v3-001'
    a={'status':'PENDING_NINE_QUALIFICATION_ONLY' if phase=='QUALIFICATION' else 'PENDING_CAMPAIGN_PHASE',
       'phase':phase,'manifest_sha256':sha(manifest_path),'resource_policy_sha256':m['resource_policy']['sha256'],
       'confirmation':None,'required_confirmation':execution_confirmation(phase,sha(manifest_path)),
       'resource_confirmation':None,'required_resource_confirmation':resource_confirmation(phase,m['resource_policy']['sha256']),
       'researcher_name':None,'review_date':None,'host_setup_authorized':False,'no_automatic_retry':True,'concurrency':1,
       'extension_sha256':extension(),'implementation_list_sha256':digest(implementation()),'metadata_import_only_approved':False,
       'output_root':m['output_root'],'session_id':session,'session_job_limit':len(ids),'permitted_job_ids':ids,
       'worker_contracts_sha256':{k:digest(v) for k,v in m['worker_contracts'].items()},
       'session_wall_seconds':40500 if phase=='QUALIFICATION' else 72000 if phase=='PILOT' else 4500*len(ids)}
    if pilot_go:a['pilot_go']=pilot_go
    return a


def prepare_admission(qualification_manifest):
    from .analysis import reconcile
    from .scope import B
    from tools.full_rq1_campaign_v3.common import new_json
    m=load(qualification_manifest);result=reconcile(qualification_manifest)
    require(len(result['subjects'])==9 and all(v['status']=='VERIFIED_VALIDATION' for v in result['subjects'].values()),'All nine panels must qualify; no automatic omission')
    data={j['subject']:{'path':str(Path(m['output_root'])/'runs'/j['job_id']/'candidate_dataset.json'),
                       'sha256':sha(Path(m['output_root'])/'runs'/j['job_id']/'candidate_dataset.json')} for j in m['plan']['preparation']}
    new_json(B/'DATASET_ACCEPTANCE_PENDING.json',{'status':'PENDING_PROSPECTIVE_NINE_DATASETS_ONLY','datasets':data,
             'confirmation':None,'required_confirmation':f'I accept only the nine independently verified prospective datasets bound to dataset inventory {digest(data)}; no learning or historical reuse is authorized.',
             'researcher_name':None,'review_date':None,'execution_authorized':False,'qualification_verification':result})
    return {'status':'NINE_DATASETS_READY_FOR_BATCH_ACCEPTANCE','dataset_inventory_sha256':digest(data)}


def prepare_learning(qualification_manifest):
    from .scope import B
    from .verification import accepted_subject
    from tools.full_rq1_campaign_v3.common import new_json
    q=load(qualification_manifest);a=load(B/'DATASET_ACCEPTANCE_PENDING.json');_,roster=original()
    require(len(a['datasets'])==9 and set(a['datasets'])==set(roster),'All-nine dataset acceptance required')
    cert=load(bound(q['certificate']));subjects=[];ar={'path':str(B/'DATASET_ACCEPTANCE_PENDING.json'),'sha256':sha(B/'DATASET_ACCEPTANCE_PENDING.json')}
    for sid,s in roster.items():
        s=dict(s,validation=a['datasets'][sid],validation_acceptance=ar);accepted_subject(s,cert['subjects'][sid]);subjects.append(s)
    coh={'path':str(B/'COHORT_REVIEW_PENDING.json'),'subject_bindings_sha256':digest(subjects)}
    new_json(B/'COHORT_REVIEW_PENDING.json',{'status':'PENDING_EXACT_NINE_FAILURE_AWARE_COHORT_ONLY','subject_bindings_sha256':digest(subjects),
        'confirmation':None,'required_confirmation':f'I freeze only the exact original-nine failure-aware cohort and prospective datasets bound to {digest(subjects)}; no learning or historical reuse is authorized.',
        'researcher_name':None,'review_date':None,'execution_authorized':False})
    m=learning_release(subjects,q['certificate'],q['certificate_review'],coh,q['regression_receipt']);mp=B/'LEARNING_MANIFEST_PENDING.json'
    new_json(mp,m);new_json(B/'PILOT_AUTHORIZATION_PENDING.json',pending_authority(m,mp,'PILOT'))
    return {'status':'FOUR_FAMILY_PILOT_READY_FOR_COHORT_RESOURCE_AND_EXECUTION_APPROVAL','manifest_sha256':sha(mp),'pilot_jobs':16,'source_calls':0}


def prepare_full(manifest_path,go_path):
    from .verification import pilot_go
    from .scope import B
    from tools.full_rq1_campaign_v3.common import new_json
    m=load(manifest_path);g=load(go_path);pilot_go(m,g,sha(manifest_path))
    a=pending_authority(m,manifest_path,'FULL',{'path':str(Path(go_path).resolve()),'sha256':sha(go_path)})
    a['previous_checkpoint_sha256']=g['checkpoint_sha256']
    new_json(B/'FULL_AUTHORIZATION_PENDING.json',a)
    return {'status':'FULL_UNTOUCHED_JOBS_READY_FOR_SEPARATE_APPROVAL','jobs':1052,'execution_authorized':False}

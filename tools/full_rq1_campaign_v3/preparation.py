"""One bounded preparation batch: synthetic C calibration OR prospective validation.

Uses the campaign journal, private host controller, V4 generator/execution and
independent raw reconstruction. No scientific learning path exists here.
"""
import argparse
import json
import math
import re
import shutil
import time
from pathlib import Path
from .common import *
from .manifest import validate_policy
from .domain import subject_approval,verify_domain_decision,valid_input
from .executor import resources,copy_exact
from tools.full_rq1_stage_c3_v1.contract import input_identity


def jobs(manifest):return manifest['plan']['preparation']


def verify_authority(m,a,manifest_sha,phase,p,*,check_resource_hash=True):
    require(phase in {'CALIBRATION','VALIDATION'} and m['phase']==phase and
            m['schema']=='full-rq1-preparation-batch-v3' and m['implementation_sha256']==implementation(), 'Preparation implementation/phase mismatch')
    require(a.get('status')=='APPROVED_PREPARATION_BATCH' and a.get('phase')==phase and
            a.get('researcher_name') and re.fullmatch(r'\d{4}-\d{2}-\d{2}',a.get('review_date','')) and
            a.get('manifest_sha256')==manifest_sha and a.get('implementation_list_sha256')==digest(implementation()) and
            a.get('output_root')==m['output_root'] and a.get('permitted_job_ids')==[j['job_id'] for j in jobs(m)] and
            a.get('confirmation')==f"I authorize only the exact {phase} preparation batch bound to manifest {manifest_sha}, with private containment, no automatic retry and no Grammar2Fix learning.", 'Separate preparation-batch authorization absent')
    require((not check_resource_hash or a.get('resource_policy_sha256')==m['resource_policy']['sha256']) and
            a.get('host_setup_authorized') is True and a.get('session_id') and
            re.fullmatch('session-[a-z0-9-]+',a['session_id']) and
            type(a.get('session_job_limit')) is int and 0<a['session_job_limit']<=len(jobs(m)) and
            type(a.get('session_wall_seconds')) in (int,float) and math.isfinite(a['session_wall_seconds']) and
            p['run_wall_seconds']<=a['session_wall_seconds']<=p['service_seconds_per_job']*a['session_job_limit'], 'Preparation finite resource/session scope missing')
    return True


def source_gate(s):
    """Static source/whole-suite checks precede collection. They do not certify eligibility."""
    from .training import original_cases
    from .compatibility import suite_sha256
    ranked=load(RANKED)['ranked_candidates'];canonical=next((r for r in ranked[s['benchmark_family']] if r['canonical_identity']==s['canonical_identity']),None)
    require(canonical is not None,'Collection subject outside canonical frame')
    for k in ('rank_in_family','buggy_program_path','golden_program_path','buggy_sha256','golden_sha256','original_test_suite_path','original_test_suite_sha256'):
        require(s[k]==canonical[k],'Collection canonical binding changed')
    for role in ('buggy','golden'):require(sha(s[role+'_program_path'])==s[role+'_sha256'],'Collection source changed')
    require(suite_sha256(s)==s['original_test_suite_sha256'],'Collection suite changed')
    tr=load(bound(s['training']));expected=original_cases(dict(canonical,benchmark_family=s['benchmark_family']))
    require(tr['cases']==expected and tr['original_suite_sha256']==s['original_test_suite_sha256'],'Training-only snapshot differs from original suite')
    approval=subject_approval(s,'domain_approval');verify_domain_decision(s,approval)
    require(approval.get('status')=='APPROVED_RQ1_SOURCE_CONTRACT' and approval.get('canonical_identity')==s['canonical_identity'] and
            approval.get('source_sha256')=={r:s[r+'_sha256'] for r in ('buggy','golden')} and
            approval.get('training_sha256')==s['training']['sha256'] and approval.get('output_contract')==s['output_contract'] and
            approval.get('source_guards')==s.get('source_guards',{}) and
            approval.get('execution')==s.get('python_execution',s.get('c_execution')) and
            approval.get('envelope_config_sha256')==s['envelope_config']['sha256'], 'Collection source/suite contract not approved')
    require(s.get('no_confirmed_unsafe_required_input') is True,'Confirmed unsafe required suite input unresolved')
    # Never turn this flag into a source proof: each original identity must satisfy its explicit domain guard.
    require(all(valid_input(r[0],s['domain'],s.get('source_guards',{})) for r in expected),'Original suite violates approved source domain')
    cfg=load(bound(s['envelope_config']));inputs=[list(v) for v in dict.fromkeys(tuple(r[0]) for r in expected)]
    require(cfg['canonical_subject']==s['canonical_identity'] and
            cfg['output_contract']==s['output_contract'] and cfg['source_sha256']=={r:s[r+'_sha256'] for r in ('buggy','golden')} and
            cfg['original_suite_inputs']==inputs and cfg['training_inputs']==inputs and cfg['planned_prescan_inputs']==inputs and
            cfg['protected_seed_candidates']==inputs,'Collection exclusion union incomplete')
    require(s.get('prescan_isolation_kind')=='CONFIGURATION_ONLY_NO_EXECUTION','Training-only isolation evidence absent')
    from .isolation import verify
    verify(s)
    if s['benchmark_family']=='QuixBugs':
        require(s.get('python_function')==s['subject_identifier'] and s.get('python_return_type') in {'bool','int','str'} and
                sha(s['python_execution']['interpreter_path'])==s['python_execution']['interpreter_sha256'],'Collection Python interpreter/function contract missing')
    else:
        require(sha(s['c_execution']['compiler_path'])==s['c_execution']['compiler_sha256'],'Collection compiler changed')
    return True


def authorize(manifest_path,authorization_path,phase):
    m=load(manifest_path);a=load(authorization_path);p=load(bound(m['resource_policy']));validate_policy(p)
    verify_authority(m,a,sha(manifest_path),phase,p)
    require(sha(UNIVERSE)==UNIVERSE_SHA and sha(RANKED)==RANKED_SHA and
            m['candidate_frame_sha256']==UNIVERSE_SHA and m['ranked_metadata_sha256']==RANKED_SHA,'Preparation frame changed')
    root=Path(m['output_root'])
    require(root.is_absolute() and root.parent==ROOT/'data' and root.name.startswith('full-rq1-campaign-preparation-') and
            root.resolve()==root and not root.is_symlink(),'Preparation namespace invalid')
    require(m['python_path'] in m['dependencies'] and all(sha(k)==v for k,v in m['dependencies'].items()), 'Preparation dependency changed')
    expected=make_plan(phase,m['subjects'])
    require(m['plan']==expected and jobs(m) and len(jobs(m))<=12,'Preparation schedule changed or empty')
    require(m['host_binding']==host_binding(),'Preparation service/path identity changed')
    if phase=='CALIBRATION':
        from .calibration import FIXTURES,FLAGS
        require(not m['subjects'] and m['calibration']['fixtures']==FIXTURES and m['calibration']['flags']==FLAGS and
                type(p.get('c_diagnostic_address_space_bytes')) is int and p['c_diagnostic_address_space_bytes']>=p['per_process_address_space_bytes'], 'Calibration recipe missing')
        bound(m['calibration']['compiler'])
    else:
        require(len({s['canonical_identity'] for s in m['subjects']})==len(m['subjects']),'Duplicate collection subject')
        for s in m['subjects']:source_gate(s)
        from .manifest import rank_gate
        context=m.get('rank_context_subjects',m['subjects'])
        require({s['canonical_identity'] for s in m['subjects']}<={s['canonical_identity'] for s in context},'Missing rank context')
        ranked=load(RANKED)['ranked_candidates']
        for s in context:
            require(any(s['canonical_identity']==r['canonical_identity'] and s['rank_in_family']==r['rank_in_family'] for r in ranked[s['benchmark_family']]),'Rank context outside canonical frame')
        rank_gate(context)
        if any(s['benchmark_family']!='QuixBugs' for s in m['subjects']):
            require(p.get('c_sanitizer_resource_contract')=='APPROVED_CALIBRATED' and p.get('c_diagnostic_dispatch')=='CONTROLLER_PRIVATE_VALIDATED_RPC_V2','C calibration not accepted')
            from .calibration import verify_compilers
            verify_compilers(m['subjects'],p)
    return m,a,p


def host_binding():
    import os
    unit='string-isonoise-rq1-preparation-v3.service';cg='/system.slice/'+unit;base='/sys/fs/cgroup'+cg
    return {'service_unit':unit,'control_group':cg,'service_cgroup':base,'controller_cgroup':base+'/controller',
            'fixture_cgroup':base+'/fixture','service_uid':os.getuid(),
            'leaf_cgroups':{k:base+'/fixture/'+k for k in ('worker','call','evaluation')}}


def make_plan(phase,subjects):
    entries=([{'subject':'SYNTHETIC_C_CALIBRATION','rank':0,'family':'SYNTHETIC'}] if phase=='CALIBRATION' else
             [{'subject':s['canonical_identity'],'rank':s['rank_in_family'],'family':s['benchmark_family']} for s in subjects])
    return {'preparation':[dict(j,job_id='prep-'+digest([phase,j['subject']])[:24],phase=phase) for j in entries], 'preflight':[],'learning':[],'pilot_job_ids':[]}


def preview(subject):
    """Class-blind complete 500-proposal plan; no source execution or semantic labels."""
    from tools.full_rq1_validation_v4.contract import generate
    from tools.full_rq1_collision_v2.envelope import derive_exclusions
    cfg=load(bound(subject['envelope_config']));domain=subject.get('validation_domain',subject['domain'])
    pool=[list(generate(subject['canonical_identity'],i,domain)) for i in range(500)]
    unique=list({input_identity(v):v for v in pool}.values())
    exclusions={r['input_sha256'] for r in derive_exclusions(cfg,unique)['excluded']};seen=set();rows=[];planned=[]
    for i,v in enumerate(pool):
        key=input_identity(v)
        why='DUPLICATE' if key in seen else 'EXCLUDED_ENVELOPE' if key in exclusions else 'INVALID_DOMAIN' if not valid_input(v,domain,subject.get('source_guards',{})) else 'PLANNED' if len(planned)<64 else 'CAP_REACHED'
        seen.add(key);row={'proposal_index':i,'input':v,'input_sha256':key,'disposition':why};rows.append(row)
        if why=='PLANNED':planned.append(row)
    return {'proposals':rows,'planned':planned,'proposal_bound':500,'execution_bound':64,'retention':'FIRST_64_DISTINCT_ELIGIBLE_NO_CLASS_REFILL'}


def collect(manifest,policy,job,folder):
    from .adapters import SourcePair,compile_sources
    from . import host
    from .validation import reconstruct_collection
    s=next(s for s in manifest['subjects'] if s['canonical_identity']==job['subject']);folder=Path(folder)
    before=host.prepare(manifest['host_binding'],policy);result=None;deadline=time.monotonic()+policy['run_wall_seconds']
    raw=folder/'collection';raw.mkdir();source=raw/'source';source.mkdir()
    try:
        domain=s.get('validation_domain',s['domain']);execution_subject=dict(s,domain=domain)
        suffix='.py' if s['benchmark_family']=='QuixBugs' else '.c'
        for role in ('buggy','golden'):copy_exact(s[role+'_program_path'],source/(role+suffix),s[role+'_sha256'])
        plan=preview(s);new_json(raw/'proposal_plan.json',plan)
        call=resources(policy,manifest['host_binding'],'call');build=None
        if s['benchmark_family']!='QuixBugs':
            build=compile_sources(s,source,call,deadline);new_json(source/'build_receipt.json',build)
            if build['status']!='BUILT':result={'status':build['status'],'metrics':None,'failure':build}
        if result is None:
            pair=SourcePair(execution_subject,source,call,deadline,build);retained=[]
            for row in plan['planned']:
                require(time.monotonic()<deadline,'Collection deadline exhausted')
                require(shutil.disk_usage(folder).free>=policy['minimum_free_disk_bytes'] and
                        sum(p.stat().st_size for p in folder.rglob('*') if p.is_file())<=policy['maximum_run_evidence_bytes'],'Shared collection disk/evidence cap')
                response=pair(tuple(row['input']))
                new_json(raw/(f"event-{len(retained):03d}.json"),{'proposal':row,'execution':response})
                if response['outcome'] not in {'DEFINED_PASS','DEFINED_FAIL'}:
                    result={'status':'FAILED_COLLECTION','metrics':None,'failure':{'stage':'REQUIRED_PLANNED_EXECUTION',
                            'source_outcome':response['outcome'],'input_sha256':row['input_sha256'],'proposal_index':row['proposal_index']}};break
                retained.append({'input':row['input'],'input_sha256':row['input_sha256'],
                                 'proposal_index':row['proposal_index'],'label':response['outcome'].removeprefix('DEFINED_')})
            new_json(raw/'retained.json',retained)
            if result is None:
                from collections import Counter
                counts=Counter(r['label'] for r in retained)
                if len(retained)<20 or min(counts.get('PASS',0),counts.get('FAIL',0))<5:
                    result={'status':'FAILED_VALIDATION_ADEQUACY','metrics':None,'retained':len(retained),'label_counts':dict(counts)}
                else:result={'status':'VERIFIED_VALIDATION','metrics':None,'retained':len(retained),'label_counts':dict(counts)}
    finally:
        try:after=host.readback(manifest['host_binding'],policy,require_empty=True)
        except BaseException:
            try:host.abort_private(manifest['host_binding'],policy)
            finally:raise CampaignFatal('Collection cleanup failed')
        new_json(folder/'host_receipt.json',{'before':before,'after':after});host.finish(manifest['host_binding'],policy)
    if result['status']=='VERIFIED_VALIDATION':
        check=reconstruct_collection(s,raw,policy,manifest['host_binding'])
        new_json(folder/'independent_validation.json',check)
        dataset={'schema':'rq1-prospective-validation-candidate-v2','canonical_identity':s['canonical_identity'],
                 'source_sha256':{r:s[r+'_sha256'] for r in ('buggy','golden')},'output_contract':s['output_contract'],
                 'validation':load(raw/'retained.json'),'researcher_acceptance':'PENDING',
                 'batch_manifest_sha256':manifest['_manifest_sha256'],'attempt_path':str(folder)}
        new_json(folder/'candidate_dataset.json',dataset);result['candidate_dataset_sha256']=sha(folder/'candidate_dataset.json')
    return result


class PreparationExecutor:
    def __init__(self,m,p):self.m,self.p=m,p
    def __call__(self,job,folder):
        if job['phase']=='CALIBRATION':
            from .calibration import execute
            return execute(self.m,self.p,job,folder)
        return collect(self.m,self.p,job,folder)


def verify_batch(manifest_path,authorization_path):
    m=load(manifest_path)
    m,a,p=authorize(manifest_path,authorization_path,m['phase'])
    from .ledger import audit_ledger
    from . import host
    root=Path(m['output_root']);audit=audit_ledger(m,root);counts={};verified=[]
    for job in jobs(m):
        entry=audit['terminal'].get(job['job_id']);status=entry['status'] if entry else 'INTERRUPTED_UNVERIFIED' if job['job_id'] in audit['started'] else 'NOT_ATTEMPTED'
        counts[status]=counts.get(status,0)+1;folder=root/'runs'/job['job_id']
        if status=='VERIFIED_CALIBRATION':
            from .calibration import verify
            verify(folder,m,p);verified.append(job['job_id'])
        elif status=='VERIFIED_VALIDATION':
            from .validation import reconstruct_collection
            s=next(s for s in m['subjects'] if s['canonical_identity']==job['subject'])
            check=reconstruct_collection(s,folder/'collection',p,m['host_binding'])
            require(check==load(folder/'independent_validation.json'),'Independent collection receipt differs')
            data=load(folder/'candidate_dataset.json');require(data['validation']==load(folder/'collection/retained.json') and
                    data['batch_manifest_sha256']==sha(manifest_path) and data['source_sha256']=={r:s[r+'_sha256'] for r in ('buggy','golden')} and
                    data['output_contract']==s['output_contract'] and data['researcher_acceptance']=='PENDING', 'Candidate dataset differs')
            for snap in load(folder/'host_receipt.json').values():host.verify_snapshot(snap,m['host_binding'],p)
            verified.append(job['job_id'])
    return {'result':'PREPARATION_BATCH_RECONCILED','outcomes':counts,'verified_job_ids':verified,'checkpoint_sha256':audit['checkpoint_sha256'],
            'dataset_acceptance_or_pilot_authorized':False}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('command',choices=['check','host-check','run','resume','verify'])
    parser.add_argument('--manifest',required=True,type=Path);parser.add_argument('--authorization',required=True,type=Path)
    parser.add_argument('--readiness',type=Path);parser.add_argument('--resume-authorization',type=Path);args=parser.parse_args(argv)
    try:
        m=load(args.manifest);phase=m['phase'];m,a,p=authorize(args.manifest,args.authorization,phase)
        if args.command=='check':result={'result':'STATIC_AUTHORIZATION_PASS','phase':phase,'jobs':len(jobs(m))}
        elif args.command=='verify':result=verify_batch(args.manifest,args.authorization)
        elif args.command=='host-check':
            from . import host
            if args.resume_authorization is not None:
                from .runner import validate_resume
                validate_resume(dict(m,_manifest_sha256=sha(args.manifest)),a,load(args.resume_authorization))
            else:
                require(not Path(m['output_root']).exists(),'Preparation already attempted; explicit resume authorization required')
            dest=Path(m['host_readiness_root'])/(a['session_id']+'.json');require(not dest.exists(),'Readiness receipt exists')
            snap=host.prepare(m['host_binding'],p);host.verify_snapshot(snap,m['host_binding'],p);host.finish(m['host_binding'],p)
            result={'status':'HOST_READY_ONLY','manifest_sha256':sha(args.manifest),'authorization_sha256':sha(args.authorization),
                    'session_id':a['session_id'],'unix_time':time.time(),'snapshot':snap,'workloads_executed':0,
                    'resume_authorization_sha256':sha(args.resume_authorization) if args.resume_authorization is not None else None};new_json(dest,result)
        else:
            from . import host
            require((args.command=='resume')==(args.resume_authorization is not None),
                    'Resume command and checkpoint-bound authorization must agree')
            require(args.readiness is not None,'Readiness required');host.verify_readiness(args.readiness,args.manifest,args.authorization,m,p)
            require(load(args.readiness).get('resume_authorization_sha256')==(
                sha(args.resume_authorization) if args.resume_authorization is not None else None),
                'Readiness does not bind this resume authorization')
            host.checked._service_only(m['host_binding'])
            from .runner import run_core
            m=dict(m,_manifest_sha256=sha(args.manifest),_manifest_path=str(args.manifest));a=dict(a,_authorization_sha256=sha(args.authorization),_authorization_path=str(args.authorization))
            import signal
            old=signal.signal(signal.SIGTERM,lambda *_:(_ for _ in ()).throw(KeyboardInterrupt()))
            try:result=run_core(m,a,p,m['output_root'],PreparationExecutor(m,p),resume_record=load(args.resume_authorization) if args.command=='resume' else None)
            finally:signal.signal(signal.SIGTERM,old)
        print(json.dumps(result,sort_keys=True));return 0
    except Exception as exc:
        print(json.dumps({'result':'FAIL_CLOSED','error_type':type(exc).__name__,'reason':str(exc)},sort_keys=True));return 2

if __name__=='__main__':raise SystemExit(main())

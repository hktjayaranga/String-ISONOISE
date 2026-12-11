"""One source-only systemd MainPID; exact finite builds/calls, fail closed, no retries."""
import argparse
import json
import os
from pathlib import Path
import resource
import shutil
import time
from tools.full_rq1_campaign_v3_native_qualification_v1.core import new_json,sha,require,inventory
from tools.full_rq1_ivp_pilot_v2 import host
from tools.full_rq1_validation_v4.execution import run_process
from tools.full_rq1_campaign_v3.adapters import compile_sources
from .contract import authorize,configuration,serialize,resources,host_policy


def decoded(record,mode):
    if record['timed_out']:return 'TIMEOUT',None
    if record['output_cap_hit']:return 'INCONCLUSIVE',None
    if record['returncode']!=0:return ('UNDEFINED_EXECUTION' if mode=='CALIBRATED_C_DIAGNOSTIC' else 'CRASH'),None
    if mode=='CALIBRATED_C_DIAGNOSTIC' and Path(record['stderr_path']).stat().st_size:
        return 'UNDEFINED_EXECUTION',None
    try:value=Path(record['stdout_path']).read_bytes().decode('utf-8').replace('\r\n','\n').replace('\r','\n')
    except UnicodeDecodeError:return 'INCONCLUSIVE',None
    return 'DEFINED',{'type':'str','value':value}


def run(manifest_path,auth_path):
    m,p,plan,subjects,a=authorize(manifest_path,auth_path)
    root=Path(m['output_root']);parent=root.parent
    require(not root.exists() and parent.is_dir() and parent.stat().st_uid==os.getuid() and
            not parent.stat().st_mode & 0o077,'Owner-only create-only parent required')
    require(os.statvfs(parent).f_bavail*os.statvfs(parent).f_frsize>=p['minimum_free_disk_bytes'],'Insufficient free disk')
    # Controller retains a high inherited hard ceiling ONLY to start calibrated ASan children.
    soft,hard=resource.getrlimit(resource.RLIMIT_AS)
    require(hard==resource.RLIM_INFINITY or hard>=p['resources']['diagnostic_address_space_bytes'],'ASan hard ceiling insufficient')
    resource.setrlimit(resource.RLIMIT_AS,(p['resources']['normal_address_space_bytes'],hard))
    hb=m['host_binding'];hp=host_policy(p)
    before=host.prepare(hb,hp)  # requires fresh private service; never creates a service
    root.mkdir(mode=0o700,exist_ok=False)
    new_json(root/'authorization_binding.json',{'path':str(Path(auth_path).resolve()),'sha256':sha(auth_path)})
    new_json(root/'manifest_binding.json',{'path':str(Path(manifest_path).resolve()),'sha256':sha(manifest_path)})
    new_json(root/'host_before.json',before)
    start=time.monotonic();deadline=start+p['resources']['whole_batch_wall_seconds']
    builds={};calls=[];requests=[];pairs=[];failure=None;after=None
    try:
        for index,s in enumerate(subjects):
            folder=root/f'subject-{index:02d}';folder.mkdir()
            for role in ('buggy','golden'):
                source=Path(s[role+'_program_path']);target=folder/(role+'.c')
                require(sha(source)==s[role+'_sha256'],'Source changed before copy')
                with source.open('rb') as src,target.open('xb') as dst:shutil.copyfileobj(src,dst)
                require(sha(target)==s[role+'_sha256'],'Source copy changed')
            subject={'c_execution':m['c_execution']}
            built=compile_sources(subject,folder,resources(p,hb),deadline)
            new_json(folder/'build_receipt.json',built)
            require(built['status']=='BUILT','Compilation incomplete; no source calls permitted')
            builds[s['canonical_identity']]=(folder,built)
            host.readback(hb,hp,require_empty=True)
            require(sum(x.stat().st_size for x in root.rglob('*') if x.is_file())<=p['evidence_cap_bytes'],'Evidence cap exceeded')
        for i,row in enumerate(plan['call_plan']):
            remaining=deadline-time.monotonic();require(remaining>0,'Whole-source qualification deadline')
            before_call=host.readback(hb,hp,require_empty=True)
            folder,built=builds[row['candidate']]
            mode='normal' if row['mode']=='NORMAL' else 'diagnostic'
            binary=built['binaries'][row['program_role']+'_'+mode]
            require(sha(binary['path'])==binary['sha256'],'Pinned compiled binary changed')
            case=root/f'call-{i:03d}';case.mkdir()
            inp=case/'stdin.bin'
            with inp.open('xb') as out:out.write(serialize(row['input']))
            effective=resources(p,hb)
            if mode=='diagnostic':effective['address_space_bytes']=p['resources']['diagnostic_address_space_bytes']
            new_json(case/'request.json',{'index':i,'planned_call':row,'binary':binary,'effective_resources':effective})
            requests.append(i)
            rec=run_process([binary['path']],case,case/'process',effective,
                min(p['resources']['source_wall_seconds'],remaining),
                *p['resources']['source_cpu_soft_hard_seconds'],stdin_path=inp)
            after_call=host.readback(hb,hp,require_empty=True)
            outcome,value=decoded(rec,row['mode'])
            evidence={'index':i,'planned_call':row,'binary':binary,'effective_resources':effective,
                      'record':rec,'outcome':outcome,'typed_output':value,
                      'host_before':before_call,'host_after':after_call}
            new_json(case/'result.json',evidence);calls.append(evidence)
            require(sum(x.stat().st_size for x in root.rglob('*') if x.is_file())<=p['evidence_cap_bytes'],'Evidence cap exceeded')
            require(outcome=='DEFINED','Required source execution '+outcome+' at call '+str(i))
            if i%4==3:
                group=calls[-4:];v=[x['typed_output']['value'] for x in group]
                require(v[0]==v[1] and v[2]==v[3],'INCONCLUSIVE: normal/diagnostic disagreement')
                pair={'candidate':row['candidate'],'input_index':row['input_index'],'input':row['input'],
                      'call_indices':[i-3,i-2,i-1,i], 'outcome':'DEFINED_PASS' if v[0]==v[2] else 'DEFINED_FAIL',
                      'original_suite':row['origin']=='ORIGINAL_SUITE'}
                pairs.append(pair);new_json(root/f'pair-{len(pairs)-1:03d}.json',pair)
        require(len(calls)==96 and len(pairs)==24,'Incomplete fixed matrix')
        for s in subjects:
            require(any(x['candidate']==s['canonical_identity'] and x['original_suite'] and
                        x['outcome']=='DEFINED_FAIL' for x in pairs),
                    'Original-suite semantic FAIL not demonstrated; no seed replacement')
    except BaseException as exc:
        failure={'type':type(exc).__name__,'reason':str(exc)}
    finally:
        try:
            after=host.readback(hb,hp,require_empty=True)
            # Any aggregate OOM/pids event invalidates scientific source qualification.
            for field in ('fixture_memory_events','fixture_pids_events'):
                if before[field]!=after[field]:
                    failure=failure or {'type':'ResourceEvent','reason':'Private '+field+' changed'}
        except BaseException as exc:
            failure={'type':'CleanupFailure','reason':str(exc)}
        if after is not None:new_json(root/'host_after.json',after)
        terminal={'status':'SOURCE_QUALIFICATION_COMPLETED_REQUIRES_VERIFICATION' if failure is None else 'INCOMPLETE',
                  'failure':failure,'planned_calls':96,'attempted_calls':len(requests),'recorded_calls':len(calls),
                  'unattempted_call_indices':list(range(len(requests),96)),'pairs':pairs,
                  'elapsed_seconds':time.monotonic()-start,'metrics':None,'source_eligibility':False,
                  'native_query_support_proven':False,'validation_independence_proven':False,
                  'historical_reuse_authorized':False,'automatic_retry':False}
        new_json(root/'terminal.json',terminal)
        new_json(root/'file_inventory.json',inventory(root))
    return 0 if failure is None else 2


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode',choices=['static-check','run'])
    parser.add_argument('--manifest',required=True);parser.add_argument('--authorization',required=True)
    a=parser.parse_args()
    try:
        if a.mode=='static-check':
            m,p,plan,subjects,auth=authorize(a.manifest,a.authorization)
            print(json.dumps({'status':'STATIC_SOURCE_AUTHORIZATION_PASS','physical_calls':96,'subjects':2}));return 0
        return run(a.manifest,a.authorization)
    except Exception as exc:print(json.dumps({'status':'FAIL_CLOSED','reason':str(exc)}));return 2

if __name__=='__main__':raise SystemExit(main())

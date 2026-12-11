"""Independent raw source/build reconstruction. Never compiles or executes sources."""
import argparse
import json
from pathlib import Path
from tools.full_rq1_campaign_v3_native_qualification_v1.core import load,sha,require,inventory,new_json
from .contract import authorize,serialize,resources


def check_host(h,m,p):
    r=p['resources'];ident=h['systemd_identity']
    require(h['service_unit']==m['service_unit'] and ident['ControlGroup']==m['host_binding']['control_group'] and
            ident['Delegate']=='yes' and ident['DelegateSubgroup']=='controller' and
            ident['User']=='thilina-jayaranga' and ident['MainPID']==str(h['controller_pid']), 'Private identity evidence changed')
    require(h['fixture_memory_max']==r['aggregate_private_memory_bytes'] and h['fixture_memory_swap_max']==0 and
            h['fixture_pids_max']==r['pids'] and set(h['leaves'])=={'worker','call','evaluation'}, 'Private limit readback mismatch')
    for leaf in h['leaves'].values():
        require(not leaf['procs'] and leaf['memory_max']==r['aggregate_private_memory_bytes'] and
                leaf['memory_swap_max']==0 and leaf['pids_max']==r['pids'], 'Incomplete private cleanup/readback')


def check_process(rec,directory,argv,stdin,cgroup,wall,p):
    r=p['resources']
    require(rec['argv']==argv and rec['cgroup_path']==cgroup and
            type(rec['timed_out']) is bool and 0<rec['wall_limit_seconds']<=wall and
            type(rec['elapsed_seconds']) in (int,float) and rec['elapsed_seconds']>=0,
            'Command/time/containment binding changed')
    for stream in ('stdout','stderr'):
        path=directory/(stream+'.bin')
        require(rec[stream+'_path']==str(path) and sha(path)==rec[stream+'_sha256'] and
                path.stat().st_size==rec[stream+'_bytes'], 'Raw process stream changed')
    if stdin is None:require(rec['stdin_path'] is None and rec['stdin_sha256'] is None,'Compiler stdin changed')
    else:require(rec['stdin_path']==str(stdin) and rec['stdin_sha256']==sha(stdin),'Input bytes changed')
    require(rec['output_cap_hit']==any(rec[k+'_bytes']>=r['stream_cap_bytes'] for k in ('stdout','stderr')),
            'Output cap evidence differs')


def classify(rec,mode):
    # Reconstruct separately from controller.decoded; never trust recorded outcomes/labels.
    if rec['timed_out']:return 'TIMEOUT',None
    if rec['output_cap_hit']:return 'INCONCLUSIVE',None
    if rec['returncode']!=0:return ('UNDEFINED_EXECUTION' if mode=='CALIBRATED_C_DIAGNOSTIC' else 'CRASH'),None
    if mode=='CALIBRATED_C_DIAGNOSTIC' and Path(rec['stderr_path']).read_bytes():return 'UNDEFINED_EXECUTION',None
    try:text=Path(rec['stdout_path']).read_bytes().decode('utf-8')
    except UnicodeDecodeError:return 'INCONCLUSIVE',None
    return 'DEFINED',{'type':'str','value':text.replace('\r\n','\n').replace('\r','\n')}


def verify(manifest_path,auth_path):
    m,p,plan,subjects,a=authorize(manifest_path,auth_path)
    root=Path(m['output_root']);expected_root=Path(root)
    require(load(root/'file_inventory.json')==inventory(root),'Raw file inventory changed')
    require(load(root/'authorization_binding.json')=={'path':str(Path(auth_path).resolve()),'sha256':sha(auth_path)} and
            load(root/'manifest_binding.json')=={'path':str(Path(manifest_path).resolve()),'sha256':sha(manifest_path)},'Authority changed since execution')
    t=load(root/'terminal.json');before=load(root/'host_before.json');check_host(before,m,p)
    require(t['planned_calls']==96 and t['metrics'] is None and t['source_eligibility'] is False and
            t['native_query_support_proven'] is False and t['validation_independence_proven'] is False and
            t['automatic_retry'] is False,'Unsupported eligibility/metrics/retry claim')
    after_path=root/'host_after.json';cleanup=after_path.is_file()
    if cleanup:
        after=load(after_path);check_host(after,m,p)
        require(after['controller_pid']==before['controller_pid'],'Controller identity changed')
    n=t['attempted_calls'];k=t['recorded_calls']
    require(type(n) is int and type(k) is int and 0<=k<=n<=96 and n-k<=1 and
            t['unattempted_call_indices']==list(range(n,96)), 'Attempted/unattempted matrix mismatch')
    require(sorted(x.name for x in root.glob('call-*'))==[f'call-{i:03d}' for i in range(n)],'Unplanned source case directory')
    binaries={};compilations=0;all_built=True
    for si,s in enumerate(subjects):
        folder=root/f'subject-{si:02d}'
        if not folder.exists():all_built=False;continue
        for role in ('buggy','golden'):
            require(sha(folder/(role+'.c'))==s[role+'_sha256'],'Copied source changed')
        build_path=folder/'build_receipt.json'
        if not build_path.exists():all_built=False;continue  # failed compilation has raw streams, no semantic result
        build=load(build_path)
        for i,rec in enumerate(build['compilations']):
            require(i<4,'Unexpected extra compiler call')
            role=('buggy','golden')[i//2];mode=('normal','diagnostic')[i%2]
            target=folder/'build'/(role+'-'+mode)
            argv=[m['c_execution']['compiler_path'],*m['c_execution'][mode+'_flags'],str(folder/(role+'.c')),'-o',str(target)]
            check_process(rec,folder/'build'/(role+'-'+mode+'-compile'),argv,None,
                          m['host_binding']['leaf_cgroups']['call'],p['resources']['compiler_wall_seconds'],p)
            compilations+=1
        if build['status']!='BUILT':all_built=False;continue
        require(len(build['compilations'])==4,'Missing mandatory build')
        for key,binary in build['binaries'].items():
            require(set(build['binaries'])=={'buggy_normal','buggy_diagnostic','golden_normal','golden_diagnostic'} and
                    binary['path']==str(folder/'build'/key.replace('_','-')) and sha(binary['path'])==binary['sha256'], 'Build artifact changed')
        require(all(not x['timed_out'] and not x['output_cap_hit'] and x['returncode']==0 for x in build['compilations']), 'Invalid compilation presented as built')
        binaries[s['canonical_identity']]=build['binaries']
    defined=[];unknown=False
    for i in range(n):
        row=plan['call_plan'][i];case=root/f'call-{i:03d}'
        mode='normal' if row['mode']=='NORMAL' else 'diagnostic'
        require(row['candidate'] in binaries,'Source called without mandatory builds')
        binary=binaries[row['candidate']][row['program_role']+'_'+mode]
        effective=resources(p,m['host_binding'])
        if mode=='diagnostic':effective['address_space_bytes']=p['resources']['diagnostic_address_space_bytes']
        require(load(case/'request.json')=={'index':i,'planned_call':row,'binary':binary,'effective_resources':effective} and
                (case/'stdin.bin').read_bytes()==serialize(row['input']),'Unapproved source/input/limits')
        path=case/'result.json'
        if not path.exists():require(i==n-1 and t['status']=='INCOMPLETE','Missing nonterminal result');unknown=True;continue
        e=load(path)
        require(e['index']==i and e['planned_call']==row and e['binary']==binary and e['effective_resources']==effective,'Call result binding changed')
        rec=e['record'];check_process(rec,case/'process',[binary['path']],case/'stdin.bin',
                         effective['cgroup_path'],p['resources']['source_wall_seconds'],p)
        for host in (e['host_before'],e['host_after']):check_host(host,m,p)
        outcome,value=classify(rec,row['mode'])
        require((e['outcome'],e['typed_output'])==(outcome,value),'Invented typed outcome')
        if outcome!='DEFINED':require(i==n-1,'Execution continued after undefined required call');unknown=True
        defined.append((i,outcome,value))
    require(len(defined)==k,'Recorded call count changed')
    pairs=[]
    for offset in range(0,len(defined)-3,4):
        group=defined[offset:offset+4]
        if any(x[1]!='DEFINED' for x in group):unknown=True;break
        v=[x[2]['value'] for x in group]
        if v[0]!=v[1] or v[2]!=v[3]:
            require(offset+4==n,'Continued after normal/diagnostic mismatch');unknown=True;break
        row=plan['call_plan'][offset]
        pair={'candidate':row['candidate'],'input_index':row['input_index'],'input':row['input'],
              'call_indices':list(range(offset,offset+4)),'outcome':'DEFINED_PASS' if v[0]==v[2] else 'DEFINED_FAIL',
              'original_suite':row['origin']=='ORIGINAL_SUITE'}
        require(load(root/f'pair-{len(pairs):03d}.json')==pair,'Semantic label does not reconstruct')
        pairs.append(pair)
    require(t['pairs']==pairs and len(list(root.glob('pair-*.json')))==len(pairs),'Pair denominator/evidence mismatch')
    seed_truth=all(any(x['candidate']==s['canonical_identity'] and x['original_suite'] and
                       x['outcome']=='DEFINED_FAIL' for x in pairs) for s in subjects)
    events_clean=cleanup and all(before[f]==after[f] for f in ('fixture_memory_events','fixture_pids_events'))
    complete=all_built and n==k==96 and len(pairs)==24 and not unknown and seed_truth and events_clean
    if t['status']=='SOURCE_QUALIFICATION_COMPLETED_REQUIRES_VERIFICATION':
        require(complete and t['failure'] is None,'Undefined/incomplete qualification presented as successful')
    else:require(t['status']=='INCOMPLETE' and t['failure'] is not None,'Failure not preserved explicitly')
    require(sum(x.stat().st_size for x in root.rglob('*') if x.is_file())<=p['evidence_cap_bytes'],'Evidence cap exceeded')
    return {'status':'BOUNDED_SOURCE_MATRIX_RECONCILED' if complete and t['failure'] is None else 'INCOMPLETE_SOURCE_MATRIX_RECONCILED',
            'attempted_calls':n,'defined_calls':sum(x[1]=='DEFINED' for x in defined),'pairs':len(pairs),
            'compilations_recorded':compilations,'fixture_cleanup_verified':cleanup,'original_suite_fail_demonstrated':seed_truth,
            'native_query_support_proven':False,'independent_validation_proven':False,'cohort_promotion_authorized':False,
            'manifest_sha256':sha(manifest_path),'authorization_sha256':sha(auth_path),'raw_inventory_sha256':sha(root/'file_inventory.json')}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest',required=True);parser.add_argument('--authorization',required=True)
    parser.add_argument('--receipt',required=True);a=parser.parse_args()
    try:
        require(not Path(a.receipt).exists(),'Create-only verification receipt exists')
        result=verify(a.manifest,a.authorization);new_json(a.receipt,result)
        print(json.dumps(result,sort_keys=True));return 0
    except Exception as exc:print(json.dumps({'status':'VERIFICATION_FAILED','reason':str(exc)}));return 2

if __name__=='__main__':raise SystemExit(main())

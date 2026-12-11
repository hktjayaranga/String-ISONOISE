"""Finite synthetic C sanitizer calibration; only called under batch authorization.

No benchmark input, learner or compiler executes at import or verification time.
A calibration result binds observed raw evidence, not a manually asserted PASS.
"""
import time
from pathlib import Path
from .common import *
from .executor import resources
from . import host

FIXTURES={
 'valid':'#include <stdio.h>\n#include <stdlib.h>\n#include <limits.h>\n_Static_assert(CHAR_MIN < 0, "signed-char ABI required");\nint main(void){char *p=malloc(16); if(!p)return 2; p[0]=42; printf("CALIBRATION_OK\\n"); free(p); return 0;}\n',
 'oob':'#include <stdlib.h>\nint main(int argc,char **argv){volatile int n=argc+7; char *p=malloc(2); if(!p)return 2; p[n]=42; free(p); return 0;}\n'}
FLAGS={'normal':['-O0','-g'], 'diagnostic':['-O0','-g','-fsanitize=address,undefined','-fno-sanitize-recover=all','-fno-omit-frame-pointer']}
CASES=(('valid','normal'),('valid','diagnostic'),('oob','diagnostic'))


def values(policy):
    """Exclude only approval/receipt metadata, avoiding a self-referential hash."""
    keys=('per_process_address_space_bytes','c_diagnostic_address_space_bytes','c_diagnostic_dispatch',
          'aggregate_fixture_memory_bytes','aggregate_fixture_swap_bytes','aggregate_fixture_max_pids',
          'source_call_wall_seconds','source_call_cpu_soft_seconds','source_call_cpu_hard_seconds',
          'compiler_wall_seconds','compiler_cpu_soft_seconds','compiler_cpu_hard_seconds',
          'cleanup_grace_seconds','output_cap_bytes','file_cap_bytes')
    return {k:policy[k] for k in keys}



def execute(manifest,policy,job,folder):
    from tools.full_rq1_validation_v4.execution import run_process
    folder=Path(folder);cfg=manifest['calibration'];compiler=bound(cfg['compiler'])
    require(cfg['fixtures']==FIXTURES and cfg['flags']==FLAGS,'Calibration recipe changed')
    require(type(policy.get('c_diagnostic_address_space_bytes')) is int,'Diagnostic virtual-space candidate missing')
    before=host.prepare(manifest['host_binding'],policy);records=[];bins={}
    start=time.monotonic();limit=start+policy['run_wall_seconds']
    try:
        for name,mode in CASES:
            key=name+'-'+mode;source=folder/(name+'.c')
            if not source.exists():source.write_text(FIXTURES[name])
            binary=folder/key;r=resources(policy,manifest['host_binding'],'call')
            def run(argv,path,wall,soft,hard,effective):
                remaining=limit-time.monotonic();require(remaining>0,'Calibration whole-attempt deadline')
                rec=run_process(argv,folder,path,effective,min(wall,remaining),soft,hard)
                rec['effective_address_space_bytes']=effective['address_space_bytes'];return rec
            build=run([str(compiler),*FLAGS[mode],str(source),'-o',str(binary)],folder/(key+'-build'),r['compiler_wall_seconds'],r['compiler_cpu_soft_seconds'],r['compiler_cpu_hard_seconds'],r)
            item={'case':key,'source_sha256':sha(source),'build':build}
            if build['returncode']!=0 or build['timed_out'] or build['output_cap_hit'] or not binary.is_file():
                records.append(item);break
            item['binary']={'path':str(binary),'sha256':sha(binary)};bins[key]=item['binary']
            effective=dict(r,address_space_bytes=r['diagnostic_address_space_bytes'] if mode=='diagnostic' else r['address_space_bytes'])
            item['execution']=run([str(binary)],folder/(key+'-run'),r['per_call_wall_seconds'],r['call_cpu_soft_seconds'],r['call_cpu_hard_seconds'],effective)
            records.append(item)
        new_json(folder/'calibration_raw.json',{'records':records,'resource_values_sha256':digest(values(policy)),'compiler':cfg['compiler']})
    finally:
        try:after=host.readback(manifest['host_binding'],policy,require_empty=True)
        except BaseException:
            try:host.abort_private(manifest['host_binding'],policy)
            finally:raise CampaignFatal('Calibration cleanup failed')
        new_json(folder/'host_receipt.json',{'before':before,'after':after});host.finish(manifest['host_binding'],policy)
    result=verify(folder,manifest,policy,check_inventory=False)
    new_json(folder/'independent_calibration.json',result)
    return {'status':'VERIFIED_CALIBRATION','metrics':None,'verification':result}


def verify(folder,manifest,policy,*,check_inventory=True):
    folder=Path(folder)
    if check_inventory:require(load(folder/'file_inventory.json')==inventory(folder),'Calibration inventory changed')
    raw=load(folder/'calibration_raw.json');cfg=manifest['calibration'];bound(cfg['compiler'])
    require(raw['compiler']==cfg['compiler'] and raw['resource_values_sha256']==digest(values(policy)) and
            cfg['fixtures']==FIXTURES and cfg['flags']==FLAGS,'Calibration source/resource recipe mismatch')
    require([r['case'] for r in raw['records']]==[n+'-'+m for n,m in CASES],'Incomplete sanitizer calibration')
    for row,(name,mode) in zip(raw['records'],CASES,strict=True):
        source=folder/(name+'.c');binary=folder/(name+'-'+mode);build=row['build'];rec=row['execution']
        require(source.read_text()==FIXTURES[name] and sha(source)==row['source_sha256'] and
                row['binary']=={'path':str(binary),'sha256':sha(binary)},'Calibration source/binary changed')
        require(build['argv']==[cfg['compiler']['path'],*FLAGS[mode],str(source),'-o',str(binary)] and
                build['returncode']==0 and not build['timed_out'] and not build['output_cap_hit'],'Calibration compilation failed')
        require(rec['argv']==[str(binary)] and not rec['timed_out'] and not rec['output_cap_hit'] and
                0<rec['wall_limit_seconds']<=policy['source_call_wall_seconds'] and
                rec['effective_address_space_bytes']==policy['c_diagnostic_address_space_bytes' if mode=='diagnostic' else 'per_process_address_space_bytes'], 'Calibration execution limits differ')
        require(build['effective_address_space_bytes']==policy['per_process_address_space_bytes'] and
                0<build['wall_limit_seconds']<=policy['compiler_wall_seconds'],'Calibration compiler limits differ')
        for item in (build,rec):
            require(item['cgroup_path']==manifest['host_binding']['leaf_cgroups']['call'],'Calibration escaped private call leaf')
            for stream in ('stdout','stderr'):
                path=Path(item[stream+'_path'])
                require(path.resolve()==path and path.is_relative_to(folder.resolve()) and sha(path)==item[stream+'_sha256'],'Calibration raw stream changed')
        stderr=Path(rec['stderr_path']).read_text(errors='replace');stdout=Path(rec['stdout_path']).read_bytes()
        if name=='valid':require(rec['returncode']==0 and stdout==b'CALIBRATION_OK\n' and not stderr,'Valid C/ASan program did not execute normally')
        else:require(rec['returncode'] not in (0,None) and 'AddressSanitizer' in stderr and 'heap-buffer-overflow' in stderr,'Intentional synthetic OOB not diagnosed')
    receipt=load(folder/'host_receipt.json')
    for snap in (receipt['before'],receipt['after']):host.verify_snapshot(snap,manifest['host_binding'],policy)
    return {'result':'C_SANITIZER_RAW_RECONCILED','cases':3,'resource_values_sha256':digest(values(policy)),
            'claim':'Valid normal+ASan startup and synthetic heap OOB detection; not proof of source UB absence or 2 GiB parent OOM enforcement.'}


def verify_binding(policy):
    """Approval must bind an actually verified calibration, its authority and raw inventory."""
    ref=policy.get('c_calibration_receipt');require(isinstance(ref,dict),'Missing calibration evidence binding')
    receipt=load(bound(ref));m=load(bound(receipt['manifest']));a=load(bound(receipt['authorization']))
    from .preparation import verify_authority
    verify_authority(m,a,receipt['manifest']['sha256'],'CALIBRATION',policy,check_resource_hash=True)
    from .preparation import authorize
    authorize(receipt['manifest']['path'],receipt['authorization']['path'],'CALIBRATION')
    require(digest(values(load(bound(m['resource_policy']))))==digest(values(policy)), 'Calibrated numerical limits differ')
    folder=Path(receipt['attempt_path'])
    require(folder==Path(m['output_root'])/'runs'/m['plan']['preparation'][0]['job_id'] and
            sha(folder/'file_inventory.json')==receipt['file_inventory_sha256'], 'Calibration receipt attempt differs')
    result=verify(folder,m,policy)
    require(receipt['verification']==result and load(folder/'terminal.json')['status']=='VERIFIED_CALIBRATION','Calibration receipt does not reconstruct')
    return result


def verify_compilers(subjects,policy):
    result=verify_binding(policy);receipt=load(bound(policy['c_calibration_receipt']));m=load(bound(receipt['manifest']));cfg=m['calibration']
    for s in subjects:
        if s['benchmark_family']=='QuixBugs':continue
        c=s['c_execution']
        require(c['compiler_path']==cfg['compiler']['path'] and c['compiler_sha256']==cfg['compiler']['sha256'] and
                all(c[mode+'_flags']==FLAGS[mode] for mode in ('normal','diagnostic')),'Subject C compiler/flags differ from calibration')
    return result


def receipt(manifest_path,authorization_path,output):
    from .preparation import verify_batch
    result=verify_batch(manifest_path,authorization_path);m=load(manifest_path);folder=Path(m['output_root'])/'runs'/m['plan']['preparation'][0]['job_id']
    require(result['outcomes']=={'VERIFIED_CALIBRATION':1},'Calibration incomplete or failed')
    p=load(bound(m['resource_policy']));value={'manifest':{'path':str(Path(manifest_path).resolve()),'sha256':sha(manifest_path)},
      'authorization':{'path':str(Path(authorization_path).resolve()),'sha256':sha(authorization_path)},
      'attempt_path':str(folder),'file_inventory_sha256':sha(folder/'file_inventory.json'),'verification':verify(folder,m,p),
      'production_resource_approval':'PENDING_SEPARATE_RESEARCHER_DECISION'}
    new_json(output,value);return value

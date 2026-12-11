"""Prospective finite orchestration; unchanged official authorization/worker dispatch.
Only independently verified whole-unit TIMEOUTs may continue. No retry/resume.
"""
import argparse,os,signal,sys,time,shutil
from pathlib import Path
from tools.expanded_v9.common import read,sha,create,append
from tools.final_95.authorization import authorize as official_authorize
from tools.final_95.controller import perform
from tools.expanded_v10.controller import approved_batch
from tools.expanded_v11.supervision import run as supervise
from host_check import snapshot
from operational_safety import enable_subreaper,cleanup_barrier,health
P=Path(__file__).resolve().parent

def require(ok,reason):
    if not ok:raise ValueError(reason)

def authorize(c):
    record=official_authorize(c)
    for k in ['continuation_manifest','protocol_amendment','analysis_amendment','operational_limits','qualification_reuse','historical_evidence']:
        b=record['bindings'].get(k,{})
        require(b.get('approval_status')=='APPROVED' and b.get('path')==c[k] and sha(c[k])==b.get('sha256'),'Unapproved/mismatched '+k)
    m=read(c['continuation_manifest']);g=read(c['unit_manifest'])['units'];inventory=read(m['status_inventory']['path'])
    require(sha(m['status_inventory']['path'])==m['status_inventory']['sha256'],'Status inventory changed')
    require(sha(m['original_grid']['path'])==m['original_grid']['sha256'] and m['original_grid']['path']==c['unit_manifest'],'Original grid changed')
    expected={u['unit_id'] for u in inventory['units'] if u['status']=='UNATTEMPTED'}
    require(m['unit_count']==len(m['units'])==len(expected)==8486,'Bad finite count')
    require({u['unit_id'] for u in m['units']}==expected,'Not exact unattempted complement')
    batch=approved_batch(record,P/'FINITE_BATCH_PENDING.json',g)
    require([u['unit_id'] for u in batch]==[u['unit_id'] for u in m['units']],'Batch/order mismatch')
    lookup={u['unit_id']:u for u in g}
    for u in m['units']:
        require(all(u[k]==v for k,v in lookup[u['unit_id']].items()),'Coordinate changed')
        require(u['output']==str(Path(c['output'])/u['unit_id']),'Output changed')
        require(sha(u['noise_evidence']['path'])==u['noise_evidence']['sha256'],'Noise evidence changed')
    return m

def historical_gate():
    for f in read(P/'HISTORICAL_EVIDENCE_FINGERPRINTS.json'):require(sha(f['path'])==f['sha256'],'Historical evidence changed: '+f['path'])
    b=read(P/'CHECKPOINT_PREFIX.json');import hashlib
    with Path(b['path']).open('rb') as f:require(hashlib.sha256(f.read(b['bytes'])).hexdigest()==b['sha256'],'Historical checkpoint prefix changed')

def drive(units,execute,verify,gate,record):
    last=None
    for u in units:
        if not gate(u):return 'OPERATIONAL_STOP'
        if u['stage']!=last:record({'event':'STAGE_START','stage':u['stage']});last=u['stage']
        r=execute(u);record({'event':'UNIT_TERMINAL','unit_id':u['unit_id'],'status':r['status']})
        if r['status'] not in {'COMPLETED','TIMEOUT'}:return 'TERMINAL_FAILURE'
        if not verify(u,r):return 'INDEPENDENT_VERIFICATION_OR_SAFETY_FAILURE'
        if r['status']=='TIMEOUT':record({'event':'VERIFIED_TIMEOUT_CONTINUE','unit_id':u['unit_id'],'quality_metrics_available':False})
    return 'FINITE_GRID_ATTEMPTS_COMPLETE'

def execute_campaign(c):
    m=authorize(c);historical_gate();limits=read(c['operational_limits']);a=Path(m['administrative_output'])
    require(not a.exists(),'Existing claim: no retry or automatic resume')
    require(all(not Path(u['output']).exists() for u in m['units']),'An identity is already attempted')
    host=snapshot();own={os.getpid(),os.getppid()}
    require(host['host_pid_namespace_confirmed'] and not host['errors'] and not [x for x in host['matching_processes'] if x['pid'] not in own],'Other controller/worker or restricted namespace')
    initial=health(limits);require(initial['safe'],'Unsafe initial system health')
    require(shutil.disk_usage(c['output']).free>=limits['min_free_disk_bytes'],'Insufficient free disk')
    a.mkdir(parents=True,exist_ok=False);create(a/'claim.json',{'campaign':c,'manifest_sha256':sha(c['continuation_manifest']),'status':'CLAIMED'});create(a/'host_process_snapshot.json',host);create(a/'initial_health.json',initial)
    started=time.monotonic();size=0;stage=None;counts={'COMPLETED_VERIFIED':0,'TIMEOUT_EVIDENCE_VERIFIED':0};status='INTERRUPTED_OR_EXCEPTION'
    def log(x):append(a/'execution_journal.jsonl',dict(elapsed_seconds=time.monotonic()-started,**x))
    def safety_gate():
        clean=cleanup_barrier(limits['cleanup_barrier_seconds']);h=health(limits,initial['oom_kill_counter']);log({'event':'SYSTEM_SAFETY','cleanup':clean,'health':h})
        return clean['clear'] and h['safe']
    def gate(u):
        nonlocal stage
        if not safety_gate():return False
        if u['stage']!=stage:historical_gate();stage=u['stage']
        authorize(c);require(not Path(u['output']).exists(),'Identity consumed: no retry')
        free=shutil.disk_usage(c['output']).free;elapsed=time.monotonic()-started
        if free<limits['min_free_disk_bytes'] or size>=limits['max_new_output_bytes'] or elapsed+1020>=limits['overall_live_process_seconds']:
            log({'event':'RESOURCE_STOP','new_output_bytes':size,'free_disk_bytes':free});return False
        return True
    subjects={(s['benchmark_family'],s['subject_identifier']):s for s in read(c['cohort'])['subjects']};packages={(s['family'],s['subject_id']):s for s in read(c['production_dataset'])['subjects']}
    def execute(u):
        key=(u['family'],u['subject_id']);d=packages[key]
        settings=dict(scope='APPROVED_FINAL',campaign=c,subject=subjects[key],receipt=d['receipt'],evidence=d['evidence'],validation=d['validation'],build=d['build'],seed=u['seed'],rate=u['rate'],unit_id=u['unit_id'],output=u['output'],unit_timeout=900,algorithm_sha256=c['algorithm_sha256'],environment_sha256=c['environment_sha256'])
        r=perform(settings,timeout=900);append(Path(c['output'])/'campaign_checkpoints.jsonl',r);return r
    def verify(u,r):
        nonlocal size
        # Complete/timeout raw evidence is preserved even if cleanup/health prevents continuation.
        safe=safety_gate();receipt=a/(u['unit_id']+'.verification.json')
        proc=supervise([sys.executable,str(P/'verify_terminal.py'),u['output'],str(receipt)],a/(u['unit_id']+'.verification.log'),120)
        create(a/(u['unit_id']+'.verifier_process.json'),proc)
        ok=proc['status']=='COMPLETED' and receipt.exists() and read(receipt)['status']=='PASS'
        ok=ok and read(receipt)['completion_sha256']==sha(Path(u['output'])/'completion.json')
        if ok:counts['COMPLETED_VERIFIED' if r['status']=='COMPLETED' else 'TIMEOUT_EVIDENCE_VERIFIED']+=1
        log({'event':'INDEPENDENT_VERIFICATION','unit_id':u['unit_id'],'status':r['status'],'passed':ok,'safe_after_worker':safe})
        size+=sum(p.stat().st_size for p in Path(u['output']).rglob('*') if p.is_file())
        # Admin receipts are separately bounded by current directory bytes at each unit.
        total=size+sum(p.stat().st_size for p in a.iterdir() if p.is_file())
        return safe and ok and safety_gate() and total<limits['max_new_output_bytes'] and shutil.disk_usage(c['output']).free>=limits['min_free_disk_bytes']
    try:
        # Original synthetic runtime qualification is reused only at the exact environment.
        binding=read(c['qualification_reuse'])
        for x in [binding['qualification'],binding['qualification_process']]:require(sha(x['path'])==x['sha256'],'Saved runtime qualification changed')
        q=read(binding['qualification']['path']);qp=read(binding['qualification_process']['path'])
        require(q['status']=='PASS' and all(t['passed'] for t in q['tests']) and qp['status']=='COMPLETED' and qp['returncode']==0 and q['environment']==read(c['environment']),'Qualified runtime mismatch')
        create(a/'qualification_reuse_receipt.json',binding)
        proc=supervise([sys.executable,str(P/'qualify_operational.py'),str(a/'operational_qualification.json')],a/'operational_qualification.log',30);create(a/'operational_qualification_process.json',proc)
        require(proc['status']=='COMPLETED' and read(a/'operational_qualification.json')['status']=='PASS','New synthetic operational qualification failed')
        enable_subreaper()
        status=drive(m['units'],execute,verify,gate,log)
    except BaseException as exc:log({'event':'STOP_EXCEPTION','error_type':type(exc).__name__,'reason':str(exc)});raise
    finally:create(a/'campaign_terminal.json',{'status':status,'elapsed_seconds':time.monotonic()-started,'counts':counts,'no_retry':True,'scientific_favorability_gate':False})
    return status

def main():
    p=argparse.ArgumentParser();p.add_argument('command',choices=['check','run']);p.add_argument('campaign');args=p.parse_args();c=read(args.campaign)
    signal.signal(signal.SIGTERM,lambda *_:(_ for _ in ()).throw(KeyboardInterrupt('Termination requested')))
    if args.command=='check':authorize(c);historical_gate();print('EXACT APPROVAL/INTEGRITY CHECK PASS; no scientific execution');return
    status=execute_campaign(c);print(status);raise SystemExit(0 if status=='FINITE_GRID_ATTEMPTS_COMPLETE' else 1)
if __name__=='__main__':main()

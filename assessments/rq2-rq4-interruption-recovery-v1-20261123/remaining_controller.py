"""Finite stage/audit adapter around unchanged official final_95 dispatch and worker.

inspect performs no scientific execution; check/run require external approval.
"""
import argparse,signal,sys,time,shutil
from pathlib import Path
import json
from host_check import snapshot
from tools.expanded_v9.common import read,sha,digest,create,append,ROOT
from tools.final_95.authorization import static_check,authorize as inherited_authorize
from tools.final_95.controller import perform
from tools.expanded_v11.supervision import run as supervise


def require(value,message):
    if not value: raise ValueError(message)


def inspect(c):
    static_check(c)
    m=read(c['continuation_manifest']); batch=read(Path(c['approval']).parent/'FINITE_BATCH_PENDING.json')
    require(m['unit_count']==len(m['units'])==747,'Wrong finite count')
    require([u['unit_id'] for u in m['units']]==batch['unit_ids'],'Wrong ordered batch')
    require(len(set(batch['unit_ids']))==747,'Duplicate IDs')
    for key in ['environment','environment_amendment','analysis','operational_limits','resource_policy','original_grid','candidate_manifest','original_matched_proposal']:
        b=m[key];require(sha(b['path'])==b['sha256'],'Manifest fingerprint mismatch: '+key)
    grid={u['unit_id']:u for u in read(c['unit_manifest'])['units']}
    for u in m['units']:
        require(u['unit_id'] in grid,'Unknown unit')
        require(all(u[k]==v for k,v in grid[u['unit_id']].items()),'Grid coordinate mismatch')
        require(u['output']==str(Path(c['output'])/u['unit_id']),'Output mismatch')
    original_binding=m['original_authorized_manifest']
    require(sha(original_binding['path'])==original_binding['sha256'],'Original authorized manifest changed')
    original=read(original_binding['path'])
    inventory=read(m['interruption_inventory']['path'])
    require(sha(m['interruption_inventory']['path'])==m['interruption_inventory']['sha256'],'Interruption inventory changed')
    expected=[u for u,r in zip(original['units'],inventory['units']) if r['status']=='UNATTEMPTED' and u['unit_id']==r['unit_id']]
    require(m['units']==expected,'Not the exact original unattempted subsequence')
    from reconcile import historical_gate
    # Called only before a new claim; later unit gates retain immutable evidence checks below.
    for f in read(Path(c['approval']).parent/'HISTORICAL_EVIDENCE_FINGERPRINTS.json'):
        require(sha(f['path'])==f['sha256'],'Historical evidence changed')
    env=read(c['environment_amendment']);require(sha(env['historical_environment']['path'])==env['historical_environment']['sha256'],'Historical environment changed')
    require(env['prospective_environment']['sha256']==sha(c['environment']),'Unbound amendment environment')
    require(set(env['differences'])=={'platform'},'Unexpected environment change')
    return dict(status='STATIC_INPUTS_PASS_AUTHORIZATION_REQUIRED',unit_count=747,stages=m['stages'])


def authorize(c):
    inspect(c);record=inherited_authorize(c)
    for key in ['continuation_manifest','environment_amendment','analysis_contract','operational_limits','qualification_reuse','historical_evidence']:
        b=record['bindings'].get(key,{})
        require(b.get('approval_status')=='APPROVED' and b.get('path')==c[key] and sha(c[key])==b.get('sha256'),'Pending/mismatched '+key)
    from tools.expanded_v10.controller import approved_batch
    approved_batch(record,Path(c['approval']).parent/'FINITE_BATCH_PENDING.json',read(c['unit_manifest'])['units'])
    return record


def integrity_files(folder):
    completion=read(folder/'completion.json')
    for item in completion['artifacts']:require(sha(item['path'])==item['sha256'],'Completed artifact mismatch')


def drive(units,execute,verify,gate,record):
    """Pure control flow, independently exercised using synthetic functions only."""
    last=None
    for u in units:
        if not gate(u):return 'OPERATIONAL_STOP'
        if u['stage']!=last:
            record(dict(event='STAGE_START',stage=u['stage']));last=u['stage']
        outcome=execute(u)
        record(dict(event='UNIT_TERMINAL',unit_id=u['unit_id'],status=outcome['status']))
        if outcome['status']!='COMPLETED':return 'TERMINAL_FAILURE'
        if not verify(u):return 'INDEPENDENT_VERIFICATION_FAILURE'
    return 'FINITE_CAMPAIGN_COMPLETE'


def execute_campaign(c):
    authorize(c)  # Never creates admin or unit outputs before genuine authorization.
    from reconcile import historical_gate
    historical_gate()
    host=snapshot(); own={__import__('os').getpid(),__import__('os').getppid()}
    require(host['host_pid_namespace_confirmed'] and not host['errors'] and not [p for p in host['matching_processes'] if p['pid'] not in own],'Host controller absence not established')
    m=read(c['continuation_manifest']);limits=read(c['operational_limits']); admin=Path(m['administrative_output'])
    require(not admin.exists(),'Existing campaign claim; no automatic resume or retry')
    require(all(not Path(u['output']).exists() for u in m['units']),'Consumed/existing unit directory')
    require(shutil.disk_usage(c['output']).free>=limits['min_free_disk_bytes'],'Insufficient free disk')
    admin.mkdir(parents=True,exist_ok=False)
    create(admin/'host_process_snapshot.json',host)
    create(admin/'claim.json',dict(campaign=c,manifest_sha256=sha(c['continuation_manifest']),status='CLAIMED'))
    started=time.monotonic(); root=Path(c['approval']).parent
    def log(v):append(admin/'execution_journal.jsonl',dict(elapsed_seconds=time.monotonic()-started,**v))
    subjects={(s['benchmark_family'],s['subject_identifier']):s for s in read(c['cohort'])['subjects']}
    packages={(s['family'],s['subject_id']):s for s in read(c['production_dataset'])['subjects']}
    def gate(u):
        elapsed=time.monotonic()-started
        size=sum(p.stat().st_size for d in [admin,*[Path(v['output']) for v in m['units'] if Path(v['output']).exists()]] for p in d.rglob('*') if p.is_file())
        okay=elapsed+limits['whole_unit_seconds']+limits['independent_verifier_seconds_per_unit']<limits['overall_live_process_seconds'] and shutil.disk_usage(c['output']).free>=limits['min_free_disk_bytes'] and size<limits['max_new_output_bytes']
        if not okay:log(dict(event='RESOURCE_STOP',output_bytes=size));return False
        authorize(c);require(not Path(u['output']).exists(),'Existing unit; no retry');return True
    def execute(u):
        key=(u['family'],u['subject_id']);d=packages[key]
        settings=dict(scope='APPROVED_FINAL',campaign=c,subject=subjects[key],receipt=d['receipt'],evidence=d['evidence'],validation=d['validation'],build=d['build'],seed=u['seed'],rate=u['rate'],unit_id=u['unit_id'],output=u['output'],unit_timeout=900,algorithm_sha256=c['algorithm_sha256'],environment_sha256=c['environment_sha256'])
        result=perform(settings,timeout=900)
        append(Path(c['output'])/'campaign_checkpoints.jsonl',result)
        return result
    def verify(u):
        folder=Path(u['output']);integrity_files(folder)
        receipt=admin/(u['unit_id']+'.verification.json')
        result=supervise([sys.executable,str(root/'verify_completed_unit.py'),str(folder),str(receipt)],admin/(u['unit_id']+'.verification.log'),limits['independent_verifier_seconds_per_unit'])
        create(admin/(u['unit_id']+'.verifier_process.json'),result)
        okay=result['status']=='COMPLETED' and receipt.exists() and read(receipt)['status']=='PASS'
        log(dict(event='INDEPENDENT_VERIFICATION',unit_id=u['unit_id'],passed=okay))
        return okay
    status='INTERRUPTED_OR_EXCEPTION'
    try:
        binding=read(root/'QUALIFICATION_REUSE.json')
        for item in [binding['qualification'],binding['qualification_process']]:
            require(sha(item['path'])==item['sha256'],'Saved qualification changed')
        q=read(binding['qualification']['path']); qp=read(binding['qualification_process']['path'])
        require(q['status']=='PASS' and all(t['passed'] for t in q['tests']) and qp['status']=='COMPLETED' and qp['returncode']==0,'Saved qualification not passed')
        require(q['environment']==read(c['environment']),'Qualification/runtime binding mismatch')
        create(admin/'qualification_reuse_receipt.json',binding)
        status=drive(m['units'],execute,verify,gate,log)
    except BaseException as exc:
        log(dict(event='STOP_EXCEPTION',error_type=type(exc).__name__,reason=str(exc)));raise
    finally:create(admin/'campaign_terminal.json',dict(status=status,elapsed_seconds=time.monotonic()-started,no_retry=True,scientific_favorability_gate=False))
    return status


def main():
    p=argparse.ArgumentParser();p.add_argument('command',choices=['inspect','check','run']);p.add_argument('campaign');a=p.parse_args();c=read(a.campaign)
    signal.signal(signal.SIGTERM,lambda *_:(_ for _ in ()).throw(KeyboardInterrupt('Termination requested')))
    if a.command=='inspect':print(inspect(c))
    elif a.command=='check':authorize(c);print('EXACT FINITE AUTHORIZATION PASS; no scientific unit started')
    else:
        status=execute_campaign(c);print(status)
        raise SystemExit(0 if status=='FINITE_CAMPAIGN_COMPLETE' else 1)
if __name__=='__main__':main()

"""Operator status; PAUSED is always re-proved rather than inferred from counts."""
import json
from tools.final_grid_v2.common import read
from tools.final_grid_resumable_v1.ledger import summary
from tools.final_grid_resourcewait_v1.transport import snapshot
from . import control,clearance

def status(c):
    result=summary(c['ledger_root']);counts=result['counts'];rows=control.journal(c)
    req=control.pending(c);alive=[r for r in rows if r['kind']=='ACTOR_BEGIN' and control.alive(r['evidence']['owner'])]
    phases=[r['evidence']['phase'] for r in rows if r['kind']=='PHASE'];phase=phases[-1] if phases else 'STARTING' if alive else 'STOPPED'
    phase='RUNNING' if counts.get('ACTIVE',0) else phase
    if req:
        phase='VERIFYING_BEFORE_PAUSE' if phases and phases[-1]=='VERIFYING' and alive else 'FINISHING_ACTIVE_UNIT' if counts.get('ACTIVE',0) or counts.get('CLAIMED',0) else 'PAUSE_REQUESTED'
    safe=False;reason=None
    if req and not alive:
        try:
            proof=clearance.prove(c,write=False)
            certificates=[r for r in rows if r['kind']=='SHUTDOWN_CLEARANCE' and r['evidence']['request_sha256']==req['sha256'] and r['evidence']['ledger_head']==proof['ledger_head']]
            if certificates:phase='PAUSED';safe=True
        except Exception as exc:phase='STOPPED';reason=str(exc)
    if not req and not alive and counts.get('UNATTEMPTED',0)==0:phase='COMPLETED'
    elif not req and not alive:phase='STOPPED'
    sample=snapshot(c);p=control.plan(c)
    resource=read(p['status_path']) if __import__('pathlib').Path(p['status_path']).exists() else {}
    result.update(lifecycle_state=phase,safe_to_shutdown=safe,pause_pending=bool(req),pause_request_sha256=req['sha256'] if req else None,
        available_ram_bytes=sample['available_memory_bytes'],required_ram_bytes=read(c['execution_controls'])['start_available_memory_bytes'],
        resource_wait_seconds=resource.get('elapsed_wait_seconds',0),cumulative_resource_sleep_seconds=resource.get('cumulative_sleep_seconds',0),
        active_units=sum(counts.get(k,0) for k in ('CLAIMED','ACTIVE','COMPLETED_UNVERIFIED')),
        verified_percent=100*counts.get('VERIFIED',0)/result['total'],attempted_percent=100*(result['total']-counts.get('UNATTEMPTED',0))/result['total'],
        clearance_blocker=reason)
    return result

def render(c):
    r=status(c);n=r['counts']
    print(f"Total {r['total']} | Verified {n.get('VERIFIED',0)} | Failed {n.get('FAILED',0)} | Remaining {n.get('UNATTEMPTED',0)}")
    print('Interrupted',n.get('INTERRUPTED_UNRESOLVED',0),'Attempted unverified',n.get('ATTEMPTED_UNVERIFIED',0),'Completed unverified',n.get('COMPLETED_UNVERIFIED',0),'Terminal timeout',n.get('TERMINAL_TIMEOUT',0),'Active',r['active_units'])
    print(f"Verified {r['verified_percent']:.2f}% | Attempted {r['attempted_percent']:.2f}%")
    print(r['lifecycle_state'],'| pause pending:',r['pause_pending'],'| SAFE TO SHUT DOWN:',r['safe_to_shutdown'])
    print(f"RAM {r['available_ram_bytes']/1024**3:.2f} / {r['required_ram_bytes']/1024**3:.2f} GiB | boundary wait {r['resource_wait_seconds']:.1f}s | cumulative sleep {r['cumulative_resource_sleep_seconds']:.1f}s")
    if r['clearance_blocker']:print('Blocker:',r['clearance_blocker'])

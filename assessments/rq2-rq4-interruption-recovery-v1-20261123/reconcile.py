"""Read-only saved-evidence reconciliation. Never imports experiment controllers."""
import hashlib,json,sys
from pathlib import Path
P=Path(__file__).resolve().parent

def read(p):return json.loads(Path(p).read_text())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def inventory(manifest):
    a=Path(manifest['administrative_output']); rows=[]
    for u in manifest['units']:
        d=Path(u['output']);v=a/(u['unit_id']+'.verification.json');pr=a/(u['unit_id']+'.verifier_process.json');comp=d/'completion.json';status='UNATTEMPTED';issues=[]
        if d.exists():
            status='INTERRUPTED_UNRESOLVED'
            if comp.exists():
                try:
                    co=read(comp)
                    if co.get('unit_id')!=u['unit_id']:issues.append('COMPLETION_ID_MISMATCH')
                    if co.get('status')!='COMPLETED':status='TERMINAL_FAILURE'
                    for f in co['artifacts']:
                        if sha(f['path'])!=f['sha256']:issues.append('ARTIFACT_MISMATCH:'+f['path'])
                    if co.get('status')=='COMPLETED' and v.exists() and pr.exists():
                        ve=read(v);pe=read(pr)
                        if ve.get('completion_sha256')!=sha(comp) or ve.get('status')!='PASS' or ve.get('unit_id')!=u['unit_id'] or ve.get('gate',{}).get('status')!='PASS' or pe.get('status')!='COMPLETED' or pe.get('returncode')!=0:issues.append('VERIFICATION_MISMATCH')
                        if not issues:status='VERIFIED'
                except Exception as exc:issues.append(str(exc))
            elif (d/'failed_result.json').exists() or (d/'execution_failure.json').exists():status='RECORDED_FAILURE'
        if issues:status='INTEGRITY_FAILURE'
        rows.append(dict(unit_id=u['unit_id'],original_order=u['order'],stage=u['stage'],status=status,issues=issues))
    return {'administrative_output':str(a),'terminal':read(a/'campaign_terminal.json') if (a/'campaign_terminal.json').exists() else None,'units':rows,'counts':{s:sum(x['status']==s for x in rows) for s in sorted({x['status'] for x in rows})}}

def historical_gate():
    for f in read(P/'HISTORICAL_EVIDENCE_FINGERPRINTS.json'):
        if sha(f['path'])!=f['sha256']:raise ValueError('Historical evidence changed: '+f['path'])
    b=read(P/'CHECKPOINT_PREFIX.json');data=Path(b['path']).read_bytes()
    if hashlib.sha256(data[:b['bytes']]).hexdigest()!=b['sha256']:raise ValueError('Historical checkpoint prefix changed')
    old=read(read(P/'ORDERED_REMAINING_MANIFEST.json')['original_authorized_manifest']['path']);snap=read(P/'UNIT_INVENTORY.json');now=inventory(old)
    if [(r['unit_id'],r['status']) for r in now['units']]!=[(r['unit_id'],r['status']) for r in snap['units']]:raise ValueError('Old campaign state changed: new reconciliation and approval needed')
    for u in read(P/'ORDERED_REMAINING_MANIFEST.json')['units']:
        if Path(u['output']).exists():raise ValueError('Proposed unit now attempted: '+u['unit_id'])
    return True
if __name__=='__main__':
    if sys.argv[1:] == ['gate']:historical_gate();print('HISTORICAL EVIDENCE AND REMAINING ABSENCE PASS')
    else:
        m=read(P/'ORDERED_REMAINING_MANIFEST.json');old=read(m['original_authorized_manifest']['path'])
        attempted={r['unit_id'] for r in read(P/'UNIT_INVENTORY.json')['units'] if r['status']!='UNATTEMPTED'}
        old['units']=[u for u in old['units'] if u['unit_id'] in attempted]
        print(json.dumps({'original_snapshot_inventory':str(P/'UNIT_INVENTORY.json'),'original_campaign_attempts_rechecked':inventory(old),'new_remaining_campaign':inventory(m)},indent=2))

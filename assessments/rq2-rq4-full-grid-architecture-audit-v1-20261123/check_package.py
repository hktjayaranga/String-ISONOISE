"""Read-only audit-package verification. No controller, fit, source execution or signal."""
import argparse,hashlib,json,statistics
from pathlib import Path
P=Path(__file__).resolve().parent

def read(p):return json.loads(Path(p).read_text())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True,ensure_ascii=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()

def check():
    inv=read(P/'ORIGINAL_GRID_INVENTORY.json');m=read(P/'PROPOSED_FULL_GRID_REMAINING.json');g=read(inv['original_manifest']['path']);st=read(P/'PROPOSED_EXECUTION_STAGES.json')
    assert sha(inv['original_manifest']['path'])==inv['original_manifest']['sha256']
    assert len(g['units'])==len(inv['units'])==8550 and len({u['unit_id'] for u in g['units']})==8550
    for u in g['units']:assert digest({k:v for k,v in u.items() if k!='unit_id'})==u['unit_id']
    assert m['unit_ids']==[r['unit_id'] for r in inv['units'] if r['status']=='UNATTEMPTED']
    assert len(m['unit_ids'])==8486 and len(set(m['unit_ids']))==8486
    assert [i for s in st['stages'] for i in s['unit_ids']]==m['unit_ids']
    assert len(st['stages'])==36 and sum(s['unit_count'] for s in st['stages'])==8486
    for r in read(P/'INPUT_FINGERPRINTS.json'):assert sha(r['path'])==r['sha256'],r['path']
    obs=read(P/'RUNTIME_UNIT_OBSERVATIONS.json');summary=read(P/'RUNTIME_SUMMARY.json')
    assert len(obs)==62 and statistics.median(r['worker_wall_seconds'] for r in obs)==summary['successful_worker_wall_seconds']['median']
    assert all(not Path(r['output']).exists() for r in inv['units'] if r['status']=='UNATTEMPTED'),'Historical unattempted snapshot has changed; create a new status assessment, never overwrite this version'
    assert read(P/'EXISTING_PRIMITIVE_TEST_RECEIPT.json')['passed'] is True
    return {'status':'PASS','scope':'SAVED_EVIDENCE_AND_PLAN_ARITHMETIC_ONLY','counts':inv['counts'],'scientific_units_executed':0,'installed_execution_policy_changed':False,'new_architecture_acceptance':'NOT_RUN','new_execution_approval':'ABSENT'}
if __name__=='__main__':print(json.dumps(check(),indent=2))

"""Independent saved-evidence verification: completed quality OR incomplete timeout.
A TIMEOUT PASS is evidence consistency, never a scientific-quality PASS.
"""
import json,hashlib,sys
from pathlib import Path
from verify_completed_unit import verify as verify_completed

def read(p):return json.loads(Path(p).read_text())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def verify_timeout(folder):
    folder=Path(folder);co=read(folder/'completion.json');f=read(folder/'failed_result.json');q=read(folder/'request.json');e=co['execution']
    assert co['unit_id']==f['unit_id']==q['unit_id']==folder.name
    assert co['status']==f['status']==e['status']=='TIMEOUT'
    assert e['timeout_seconds']==q['unit_timeout']==900 and e['runtime_seconds']>=900 and e['returncode']==-9
    assert co['metrics_available'] is False and f['metrics'] is None
    assert f['requested_rate']==q['rate'] and f['seed']==q['seed']
    assert f['source_sha256']==q['subject']['buggy_sha256'] and f['reference_sha256']==q['subject']['golden_sha256']
    assert f['algorithm_sha256']==q['campaign']['algorithm_sha256'] and f['environment_sha256']==q['campaign']['environment_sha256']
    assert e['argv'][1:3]==['-m','tools.final_95.worker'] and e['argv'][3]==str(folder/'request.json')
    for p,h in e['final_95_dispatch_implementation'].items():assert sha(p)==h
    paths={x['path'] for x in co['artifacts']}
    for n in ['claim.json','request.json','failed_result.json','worker.log']:assert str(folder/n) in paths
    for x in co['artifacts']:assert sha(x['path'])==x['sha256']
    for method in ['NC','RND','SISON','FULL']:
        v=f['conditions'][method];assert v['status']=='INCOMPLETE' and v['metrics'] is None and v['actual_trusted_queries'] is None
        p=folder/(method+'_trusted_calls.jsonl');calls=[json.loads(x) for x in p.read_text().splitlines()] if p.exists() else []
        assert v['attempted_calls']==sum(x['event']=='STARTED' for x in calls)
        assert v['partial_completed_trusted_queries']==sum(x['event']=='RETURNED' for x in calls)
    return {'status':'PASS','verification_kind':'TIMEOUT_EVIDENCE_ONLY_NO_QUALITY','unit_id':folder.name,'completion_sha256':sha(folder/'completion.json'),'metrics_available':False,'wall_deadline_enforced':True}
if __name__=='__main__':
    folder=Path(sys.argv[1]);co=read(folder/'completion.json')
    if co['status']=='COMPLETED':r=verify_completed(folder);r['verification_kind']='COMPLETED_SCIENTIFIC_EVIDENCE'
    else:r=verify_timeout(folder)
    with Path(sys.argv[2]).open('x') as f:json.dump(r,f,indent=2)

"""Stdlib-only saved-evidence checker. No controller/learner/qualification imports."""
import argparse,hashlib,json,xml.etree.ElementTree as ET
from pathlib import Path
P=Path(__file__).resolve().parent
ROOT=P.parents[1]
def read(p):return json.loads(Path(p).read_text())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def check(v,why):
    if not v:raise RuntimeError(why)
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--output',required=True);a=ap.parse_args()
    baseline=read(P/'PRESERVATION_BASELINE.json')
    for row in baseline:check(sha(row['path'])==row['sha256'],'Preserved v1 changed: '+row['path'])
    c=read(P/'CONSENT_CAMPAIGN.json')
    hist=read(c['historical_fingerprints'])['files']
    for row in hist:check(sha(row['path'])==row['sha256'],'Historical scientific evidence changed')
    for row in read(c['implementation']):check(sha(row['path'])==row['sha256'],'Implementation changed')
    xml=ET.parse(P/'TEST_RESULTS_06.xml');s=xml.findall('.//testsuite')
    counts={k:sum(int(t.get(k,0)) for t in s) for k in ['tests','failures','errors','skipped']}
    check(counts==dict(tests=141,failures=0,errors=0,skipped=0),'Acceptance tests not all passing')
    guard=read(P/'TEST_GUARD_06.json');check(guard['attempts']==[] and guard['executed_learner_fits']==guard['final_campaign_calls']==0,'Scientific activity forbidden')
    original=read(c['unit_manifest'])['units'];scope=read(c['remaining_manifest'])['unit_ids'];history=read(c['history_inventory'])['units']
    check(len(original)==8550 and len(scope)==len(set(scope))==8486,'Wrong grid count')
    selected=set(scope);check(scope==[r['unit_id'] for r in original if r['unit_id'] in selected],'Scope/order differs')
    check(scope==[r['unit_id'] for r in history if r['status']=='UNATTEMPTED'],'Attempted unit included')
    statuses={k:sum(r['status']==k for r in history) for k in set(r['status'] for r in history)}
    check(statuses==dict(VERIFIED=62,UNATTEMPTED=8486,INTERRUPTED_UNRESOLVED=1,TERMINAL_TIMEOUT=1),'Historical inventory differs')
    check(not Path(c['researcher_consent']).exists(),'Do not generate acceptance over an uninspected actual consent')
    result=dict(status='PASS',scope='DISPOSABLE_AUTHORIZATION_MODEL_ACCEPTANCE_NOT_HOST_QUALIFICATION',implementation_sha256=sha(c['implementation']),tests=counts,scientific_baseline_files=len(hist),preserved_v1_files=len(baseline),counts=statuses,final_units_executed=0,learner_fits=0,current_host_qualified=False,researcher_consent_recorded=False,execution_authorized=False,checker_sha256=sha(__file__))
    out=Path(a.output)
    with out.open('x') as f:json.dump(result,f,indent=2,sort_keys=True);f.write('\n')
    print(json.dumps(result,sort_keys=True))
if __name__=='__main__':main()

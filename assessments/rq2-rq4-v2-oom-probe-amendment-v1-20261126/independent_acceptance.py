"""Stdlib-only preservation, source and targeted-test acceptance checker."""
import argparse,hashlib,json,xml.etree.ElementTree as ET
from pathlib import Path
P=Path(__file__).resolve().parent
def read(p):return json.loads(Path(p).read_text())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def need(ok,why):
    if not ok:raise RuntimeError(why)
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--output',required=True);a=ap.parse_args()
    c=read(P/'CONSENT_CAMPAIGN.json')
    baseline=read(P/'PRESERVATION_BASELINE.json')
    for r in baseline:need(sha(r['path'])==r['sha256'],'Old V2/consent/qualification changed')
    history=read(c['historical_fingerprints'])['files']
    for r in history:need(sha(r['path'])==r['sha256'],'Historical scientific evidence changed')
    for r in read(c['implementation']):need(sha(r['path'])==r['sha256'],'Implementation mismatch')
    suites=ET.parse(P/'TEST_RESULTS.xml').findall('.//testsuite')
    counts={k:sum(int(s.get(k,0)) for s in suites) for k in ('tests','failures','errors','skipped')}
    need(counts==dict(tests=23,failures=0,errors=0,skipped=0),'Targeted tests incomplete')
    guard=read(P/'TEST_GUARD.json');need(guard['attempts']==[] and guard['executed_learner_fits']==guard['final_campaign_calls']==0,'Scientific activity')
    old=read(P.parent/'rq2-rq4-consent-runtime-separation-v2-20261124/CONSENT_CAMPAIGN.json')
    stable=[k for k in old if k not in ('implementation','acceptance_receipt','approval','host_qualification','researcher_consent','consent_terms','consent_request','approval_template','runtime_bindings_root')]
    need(all(c[k]==old[k] for k in stable),'Scope or scientific/production controls changed')
    oldconsent=read(old['researcher_consent']);need(oldconsent['status']=='CONSENT_RECORDED_NOT_RUNTIME_AUTHORITY','Original consent missing')
    units=read(c['history_inventory'])['units'];statuses={k:sum(r['status']==k for r in units) for k in set(r['status'] for r in units)}
    need(statuses==dict(VERIFIED=62,INTERRUPTED_UNRESOLVED=1,TERMINAL_TIMEOUT=1,UNATTEMPTED=8486),'Wrong inventory')
    scope=read(c['remaining_manifest'])['unit_ids'];need(len(scope)==len(set(scope))==8486 and scope==[r['unit_id'] for r in units if r['status']=='UNATTEMPTED'],'Changed remaining scope')
    out=dict(status='PASS',scope='EXISTING_V2_ACCEPTANCE_PLUS_TARGETED_QUALIFIER_FIX_NOT_HOST_QUALIFICATION',implementation_sha256=sha(c['implementation']),tests=counts,original_v2_acceptance_sha256=sha(old['acceptance_receipt']),preserved_v2_files=len(baseline),historical_scientific_files=len(history),counts=statuses,final_units_executed=0,learner_fits=0,real_host_oom_qualification_executed=False,new_amendment_approved=False,checker_sha256=sha(__file__))
    with Path(a.output).open('x') as f:json.dump(out,f,indent=2,sort_keys=True);f.write('\n')
    print(json.dumps(out,sort_keys=True))
if __name__=='__main__':main()

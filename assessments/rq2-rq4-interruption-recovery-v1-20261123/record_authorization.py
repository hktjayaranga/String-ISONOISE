"""Record a future explicit external attestation through the existing approval schema.
Never grants approval during preparation; never edits a historical approval.
"""
import argparse,datetime,hashlib,json
from pathlib import Path
P=Path(__file__).resolve().parent

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def read(p):return json.loads(Path(p).read_text())
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--evidence',required=True,type=Path);ap.add_argument('--researcher',required=True);args=ap.parse_args()
    request=P/'RESEARCHER_AUTHORIZATION_REQUEST.md'; line='I approve the remaining-747 recovery request SHA-256 '+sha(request)+', retain D1-D7 and GC_ONLY, approve the additive adapter and saved qualification reuse with exact environment matching, and authorize only the listed 747 unattempted units under its renewed 216-hour administrative ceiling and first-failure/no-retry rules.'
    evidence=args.evidence.resolve();text=evidence.read_text()
    if line not in text or args.researcher not in text:raise ValueError('Missing exact explicit researcher authorization; do not use an unsigned template as evidence')
    target=P/'RESEARCHER_APPROVAL.json'
    if target.exists():raise ValueError('Existing approval never overwritten')
    r=read(P/'RESEARCHER_APPROVAL_TEMPLATE.json');ev={'path':str(evidence),'sha256':sha(evidence)}
    for b in r['bindings'].values():
        if sha(b['path'])!=b['sha256']:raise ValueError('Binding changed: '+b['path'])
        b['approval_status']='APPROVED'
    for d in r['decisions']:d.update(researcher_approval_status='APPROVED',human_authorization_evidence=ev)
    for b in r['batches']:b['approval_status']='APPROVED'
    r.update(signature={'format':'external-human-attestation-v1','researcher':args.researcher,'evidence_path':str(evidence),'sha256':ev['sha256']},final_execution_authorized=True,final_execution_authorization=ev,authorization_recorded_at_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
    with target.open('x') as f:json.dump(r,f,indent=2,sort_keys=True);f.write('\n')
    print('Recorded external authorization; no controller or scientific subject started:',target)

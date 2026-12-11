"""Record actual external consent into a NEW official-schema approval only."""
import argparse
from pathlib import Path
from .common import read, sha, require, utc
from .evidence_store import create

def record(campaign_path, request_path, template_path, evidence_path, researcher):
    c=read(campaign_path)
    template=read(template_path)
    acceptance=read(c['acceptance_receipt'])
    require(acceptance['status']=='PASS' and acceptance['implementation_sha256']==sha(c['implementation']), 'Independent acceptance incomplete or stale')
    from .resources import validate_qualification
    validate_qualification(c,read(c['execution_controls']))
    count=read(c['remaining_manifest'])['unit_count']
    phrase=f'I approve final-grid execution request SHA-256 {sha(request_path)}, including exactly {count} listed identities and all bound continuation, resource, stage and analysis terms; retain D1-D7 and GC_ONLY; no retries or substitutions.'
    evidence=Path(evidence_path).resolve()
    require(evidence.is_file() and phrase in evidence.read_text() and researcher in evidence.read_text(), 'Missing actual explicit external authorization')
    require(template['bindings']['campaign']['path']==str(Path(campaign_path).resolve()) and template['bindings']['campaign']['sha256']==sha(campaign_path), 'Wrong approval template campaign')
    for b in template['bindings'].values():
        require(sha(b['path'])==b['sha256'], 'Stale approval binding')
        b['approval_status']='APPROVED'
    ev=dict(path=str(evidence),sha256=sha(evidence))
    for d in template['decisions']:
        d.update(researcher_approval_status='APPROVED',human_authorization_evidence=ev)
    for b in template.get('batches',[]):b['approval_status']='APPROVED'
    template.update(final_execution_authorized=True,execution_amendments_authorized=True,
                    final_execution_authorization=ev,authorization_recorded_at_utc=utc(),
                    signature=dict(format='external-human-attestation-v1',researcher=researcher,evidence_path=str(evidence),sha256=ev['sha256']))
    create(c['approval'],template)
    return c['approval']

def main():
    p=argparse.ArgumentParser()
    for name in ['campaign','request','template','evidence','researcher']:p.add_argument('--'+name,required=True)
    a=p.parse_args()
    print(record(a.campaign,a.request,a.template,a.evidence,a.researcher))

if __name__=='__main__':main()

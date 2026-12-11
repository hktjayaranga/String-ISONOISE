"""Explicit, create-only current-host binding, delegated by exact v2 consent."""
import argparse
from pathlib import Path
from .common import read,sha,require,utc,identity
from .evidence_store import create
from .consent import validate_consent
from .resources import validate_qualification,host_snapshot,check_health

RUNTIME_FIELDS={'approval','host_qualification','consent_campaign'}

def validate_projection(c):
    require('consent_campaign' in c, 'No runtime execution binding: consent alone is not execution authority')
    base=read(c['consent_campaign'])
    require({k:v for k,v in c.items() if k not in RUNTIME_FIELDS}==
            {k:v for k,v in base.items() if k not in RUNTIME_FIELDS}, 'Runtime binding changed approved study')
    validate_consent(base)
    return base

def live_checks(c):
    validate_qualification(c,read(c['execution_controls']))
    check_health(host_snapshot(c['output']),read(c['execution_controls']),initial=True)

def bind(base_path,qualification,output):
    base=read(base_path);consent=validate_consent(base)
    out=Path(output).resolve()
    require(out.parent==Path(base['runtime_bindings_root']).resolve(), 'Wrong runtime-binding namespace')
    require(not out.exists(),'Runtime binding already exists; never overwrite')
    c=dict(base,consent_campaign=str(Path(base_path).resolve()),host_qualification=str(Path(qualification).resolve()),approval=str(out/'EXECUTION_APPROVAL.json'))
    from .authorization import inspect,preflight_absence
    inspect(c);live_checks(c);preflight_absence(c)
    require(read(c['acceptance_receipt'])['status']=='PASS' and read(c['acceptance_receipt'])['implementation_sha256']==sha(c['implementation']), 'Acceptance pending/stale')
    template=read(base['approval_template'])
    campaign_path=out/'RUNTIME_CAMPAIGN.json'
    out.mkdir(parents=True,exist_ok=False)
    create(campaign_path,c)
    for name,b in template['bindings'].items():
        path=str(campaign_path) if name=='campaign' else c.get(name,b['path'])
        b.update(path=path,sha256=sha(path),approval_status='APPROVED')
    ev=consent['evidence']
    for d in template['decisions']:d.update(researcher_approval_status='APPROVED',human_authorization_evidence=ev)
    for b in template.get('batches',[]):b['approval_status']='APPROVED'
    template.update(execution_amendments_authorized=True,final_execution_authorized=True,
        final_execution_authorization=ev,signature=dict(format='external-human-attestation-v1',researcher=consent['researcher'],evidence_path=ev['path'],sha256=ev['sha256']),
        runtime_binding=dict(model='scientific-consent-runtime-binding-v2',consent_sha256=sha(base['researcher_consent']),qualification_sha256=sha(c['host_qualification']),boot_id=identity()['boot_id'],recorded_utc=utc()))
    create(c['approval'],template)
    return str(campaign_path)

def main():
    p=argparse.ArgumentParser()
    for n in ('campaign','qualification','output'):p.add_argument('--'+n,required=True)
    a=p.parse_args();print(bind(a.campaign,a.qualification,a.output))
if __name__=='__main__':main()

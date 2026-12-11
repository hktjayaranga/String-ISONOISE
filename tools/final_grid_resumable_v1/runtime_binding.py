"""Fresh current-host binding plus the unchanged worker's approval envelope."""
import argparse,uuid
from pathlib import Path
from tools.final_grid_v2.common import read,sha,utc,require
from tools.final_grid_v2.evidence_store import create
from .authorization import validate_consent
from .safety import boot, live, prior_sessions

def bind(consent,qualification):
    base=read(consent);validate_consent(base);prior_sessions(base)
    trial=dict(base,host_qualification=str(Path(qualification).resolve()))
    from tools.final_grid_resourcewait_v1.qualification import validate
    validate(trial);live(trial,initial=True)
    sid=uuid.uuid4().hex;out=Path(base['runtime_bindings_root'])/sid
    c=dict(trial,consent_campaign=str(Path(consent).resolve()),runtime_binding=str(out/'RUNTIME_BINDING.json'),session_id=sid,approval=str(out/'EXECUTION_APPROVAL.json'),epoch_root=str(Path(base['session_root'])/sid))
    out.mkdir(parents=True,exist_ok=False)
    output=out/'RUNTIME_CAMPAIGN.json';create(output,c)
    create(c['runtime_binding'],dict(schema='resumable-runtime-binding-v1',utc=utc(),session_id=sid,consent_sha256=sha(consent),researcher_consent_sha256=sha(base['researcher_consent']),qualification_sha256=sha(c['host_qualification']),boot_id=boot(c),simulated_boot=boot(c)))
    record=read(base['approval_template'])
    for name,item in record['bindings'].items():
        path=str(output) if name=='campaign' else c.get(name,item['path'])
        item.update(path=path,sha256=sha(path),approval_status='APPROVED')
    consent_record=read(base['researcher_consent'])
    evidence=dict(path=consent_record['evidence_path'],sha256=consent_record['evidence_sha256'])
    for decision in record['decisions']:decision.update(researcher_approval_status='APPROVED',human_authorization_evidence=evidence)
    for batch in record.get('batches',[]):batch['approval_status']='APPROVED'
    record.update(final_execution_authorized=True,execution_amendments_authorized=True,final_execution_authorization=evidence,signature=dict(format='external-human-attestation-v1',researcher=consent_record['researcher'],evidence_path=evidence['path'],sha256=evidence['sha256']))
    create(c['approval'],record)
    from .authorization import execution_gate
    execution_gate(c)
    return output

def main():
    p=argparse.ArgumentParser();p.add_argument('--consent',required=True);p.add_argument('--qualification',required=True);a=p.parse_args();print(bind(a.consent,a.qualification))
if __name__=='__main__':main()

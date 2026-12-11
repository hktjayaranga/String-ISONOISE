"""Additive exact-scope release assembly. Does not record researcher consent."""
import argparse
from datetime import datetime,timedelta
from pathlib import Path
from tools.final_grid_v2.common import ROOT,read,sha,require
from tools.final_grid_v2.evidence_store import create
from .inventory import OUT,PARENT
from .resource_wait import POLICY
from .domain import VERSION,VERIFIER

def freeze():
    c=read(PARENT);out=OUT/'release-authorizable';out.mkdir(parents=True,exist_ok=True)
    files={r['path'] for r in read(c['implementation'])}
    files.update(str(p.resolve()) for p in Path(__file__).parent.iterdir() if p.suffix in {'.py','.sh'})
    create(out/'IMPLEMENTATION_FINGERPRINTS.json',[dict(path=p,sha256=sha(p)) for p in sorted(files)])
    create(out/'RESOURCE_WAIT_POLICY.json',POLICY)
    controls=read(c['execution_controls']);epoch=Path(c['epoch_root'])
    claimed=read(epoch/'claim.json')
    service_path=ROOT/'results/expanded-fixed-v9/v11/standalone-full-grid-launches/launch-mIkjju/service.txt'
    service=service_path.read_text().strip()
    # This timestamp was created before controller startup. Using that lower
    # bound is conservative: claim/event publication happens AFTER Deadline()
    # construction, so claim/event timestamps could extend the old cap slightly.
    launched=datetime.strptime(service.split('-grid-')[1].split('-')[0],'%Y%m%dT%H%M%SZ').replace(tzinfo=datetime.fromisoformat(claimed['utc']).tzinfo)
    events=[read(p) for p in sorted((epoch/'events').glob('*.json'))]
    require([e['payload']['stage'] for e in events if e['kind']=='STAGE_START']==[1],'Unexpected stage lineage; this exact continuation must be reassessed')
    require(launched<=datetime.fromisoformat(claimed['utc']),'Invalid service time provenance')
    stage_ends={str(e['payload']['stage']):(launched+timedelta(seconds=controls['stage_seconds'])).isoformat() for e in events if e['kind']=='STAGE_START'}
    create(out/'DEADLINE_LINEAGE.json',dict(campaign_end_utc=(launched+timedelta(seconds=controls['campaign_seconds'])).isoformat(),
        stage_end_utc=stage_ends,source_claim=dict(path=str(epoch/'claim.json'),sha256=sha(epoch/'claim.json')),
        source_service=dict(path=str(service_path),sha256=sha(service_path)),
        rule='Conservative earlier caps from service-creation timestamp, which precedes original Deadline construction. Exact original monotonic endpoints were not saved. Waiting never extends them; unstarted stages retain unchanged duration.'))

def finish():
    prior=read(PARENT);out=OUT/'release-authorizable';acceptance=OUT/'ACCEPTANCE_RECEIPT.json'
    require(read(acceptance)['status']=='PASS' and read(acceptance)['implementation_sha256']==sha(out/'IMPLEMENTATION_FINGERPRINTS.json'),'Acceptance pending/stale')
    c=dict(prior,remaining_manifest=str(OUT/'REMAINING_8425.json'),stage_manifest=str(OUT/'STAGES_8425.json'),
        history_inventory=str(OUT/'CURRENT_8550_INVENTORY.json'),historical_fingerprints=str(OUT/'PRESERVATION_BASELINE.json'),
        implementation=str(out/'IMPLEMENTATION_FINGERPRINTS.json'),acceptance_receipt=str(acceptance),
        researcher_consent=str(out/'RESEARCHER_CONSENT.json'),consent_terms=str(out/'CONSENT_TERMS.json'),
        consent_request=str(out/'RESEARCHER_AUTHORIZATION_REQUEST.md'),approval_template=str(out/'RUNTIME_APPROVAL_TEMPLATE.json'),
        runtime_bindings_root=str(out/'runtime-bindings'),routing_version=VERSION,verifier_module=VERIFIER,
        epoch_root=str(ROOT/'results/expanded-fixed-v9/v11/full-grid-8425-resourcewait-v1-20261126'),
        resource_wait_policy=str(out/'RESOURCE_WAIT_POLICY.json'),deadline_lineage=str(out/'DEADLINE_LINEAGE.json'))
    # Immutable consent is not the historical runtime projection.
    c.pop('consent_campaign',None)
    oldbase=read(prior['consent_campaign'])
    c['approval']=oldbase['approval'];c['host_qualification']=oldbase['host_qualification']
    create(out/'CONSENT_CAMPAIGN.json',c)
    template=read(prior['approval_template'])
    for name in ('campaign','remaining_manifest','stage_manifest','history_inventory','historical_fingerprints','implementation','acceptance_receipt','resource_wait_policy','deadline_lineage'):
        path=str(out/'CONSENT_CAMPAIGN.json') if name=='campaign' else c[name]
        template['bindings'][name]=dict(path=path,sha256=sha(path),approval_status='PENDING')
    create(c['approval_template'],template)
    terms=dict(model='scientific-consent-runtime-binding-v3',campaign=c,
        bindings={k:dict(path=v,sha256=sha(v)) for k,v in c.items() if isinstance(v,str) and Path(v).is_file() and k not in {'consent_terms','consent_request','researcher_consent','approval','host_qualification'}},
        invariants=dict(decisions='D1-D7',memory_management='GC_ONLY',retries=False,substitutions=False),
        amendment='Exact 8425 unattempted continuation; boundary-only bounded resource wait, unchanged thresholds and running-worker safety; elapsed study/stage deadlines preserved.')
    create(c['consent_terms'],terms)
    request='''# Prospective resource-wait amendment and exact 8,425-unit continuation

CONSENT_TERMS_SHA256: TERMS

Approve the exact unchanged original-order 8,425 unattempted identities, the
filtered original stages, and this versioned execution-only implementation.
Preserve all 123 verified outcomes, the interruption, timeout, and recovery
overlay. No attempted identity is retried or substituted.

Approve resource checks every 60 seconds only before a new unit intent, with no
active scientific/audit process tree: at most 1,800 seconds per boundary and
86,400 seconds across this continuation. Waiting may occur for the unchanged
3 GiB startup-memory, 10 GiB disk, or 100,000 free-inode requirement. Below the
unchanged 512 MiB ongoing-memory reserve, on new OOM/boot events, integrity or
authorization failures, active-worker violations, or exhausted waiting/deadline
allowances, stop. Record every sample, exact shortage, wait, and recovery.
Conservative original-study and started-stage caps use the earlier saved service
creation timestamp; exact monotonic endpoints were not saved. Waiting never
pauses or extends these clocks. Other scientific and execution controls,
GC_ONLY, D1-D7, frozen methods, inputs, seeds, parameters, and analysis are unchanged.

The namespace copy preserves sealed releases and uses explicit authorization
routes at every controller/dispatcher/worker/verifier boundary. Its only substantive
operational additions are the resource gate, finite wait policy, deadline lineage,
and exact continuation scope. Disposable acceptance does not qualify the host.
Fresh external researcher consent, current-boot qualification, runtime binding,
and live startup gates remain mandatory. Nothing has been self-authorized.

Save this exact wording in a separate researcher-owned file, replacing
REQUEST_SHA256 with this request's SHA-256:

I approve scientific consent and authorization-model amendment SHA-256 REQUEST_SHA256, for exactly 8425 listed unattempted identities and all bound implementation, scientific, continuation, resource, stage and analysis terms; retain D1-D7 and GC_ONLY; no retries or substitutions. I delegate only fresh runtime binding under the specified v3 gates; consent alone does not permit execution.
Researcher: H.K.T.Jayaranga
'''.replace('SHA256: TERMS','SHA256: '+sha(c['consent_terms']))
    with Path(c['consent_request']).open('x') as f:f.write(request)
    print('Request SHA-256:',sha(c['consent_request']))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('phase',choices=['freeze','finish']);a=p.parse_args()
    freeze() if a.phase=='freeze' else finish()

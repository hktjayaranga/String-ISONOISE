"""Freeze new routing bindings; no approvals, qualification or dispatch."""
import argparse
from pathlib import Path
from tools.final_grid_v2.common import ROOT,read,sha,require
from tools.final_grid_v2.evidence_store import create
from .domain import VERSION,VERIFIER
from .disposable import PARENT

OUT=ROOT/'assessments/rq2-rq4-v3-routing-correction-v1-20261126'

def freeze():
    parent=read(PARENT); paths={r['path'] for r in read(parent['implementation'])}
    paths.update(str(p.resolve()) for p in Path(__file__).parent.iterdir() if p.suffix in {'.py','.sh'})
    create(OUT/'release-final/IMPLEMENTATION_FINGERPRINTS.json',[dict(path=p,sha256=sha(p)) for p in sorted(paths)])

def finish():
    out=OUT/'release-final';prior=read(PARENT);acceptance=OUT/'ACCEPTANCE_RECEIPT_FINAL.json'
    require(read(acceptance)['status']=='PASS' and read(acceptance)['implementation_sha256']==sha(out/'IMPLEMENTATION_FINGERPRINTS.json'),'Acceptance pending')
    c=dict(prior,implementation=str(out/'IMPLEMENTATION_FINGERPRINTS.json'),
        historical_fingerprints=str(OUT/'PRESERVATION_BASELINE.json'),acceptance_receipt=str(acceptance),
        researcher_consent=str(out/'RESEARCHER_CONSENT.json'),consent_terms=str(out/'CONSENT_TERMS.json'),
        consent_request=str(out/'RESEARCHER_AUTHORIZATION_REQUEST.md'),approval_template=str(out/'RUNTIME_APPROVAL_TEMPLATE.json'),
        runtime_bindings_root=str(out/'runtime-bindings'),routing_version=VERSION,verifier_module=VERIFIER,
        epoch_root=str(ROOT/'results/expanded-fixed-v9/v11/full-grid-8485-v3-routes-v1-20261126'))
    recovery=ROOT/'assessments/rq2-rq4-v3-recovery-operation-v1-20261126/RECOVERY_RECORD.json'
    if recovery.is_file():c['recovery_record']=str(recovery)
    create(out/'CONSENT_CAMPAIGN.json',c)
    template=read(prior['approval_template'])
    template['bindings']['campaign']=dict(path=str(out/'CONSENT_CAMPAIGN.json'),sha256=sha(out/'CONSENT_CAMPAIGN.json'),approval_status='PENDING')
    create(c['approval_template'],template)
    terms=dict(model='scientific-consent-runtime-binding-v3',campaign=c,
        bindings={k:dict(path=v,sha256=sha(v)) for k,v in c.items() if isinstance(v,str) and Path(v).is_file() and k not in {'consent_terms','consent_request','researcher_consent','approval','host_qualification'}},
        invariants=dict(decisions='D1-D7',memory_management='GC_ONLY',retries=False,substitutions=False),
        amendment='Explicit V3 authorization routes including failure auditor; unchanged frozen scientific kernel and resource policy')
    create(c['consent_terms'],terms)
    text='''# Prospective explicit V3 routing amendment and exact continuation\n\nCONSENT_TERMS_SHA256: TERMS\n\nApprove the new implementation inventory IMPL, the exact unchanged 8,485-unit\nmanifest REMAINING and its existing stages, analysis and resource controls.\nThis amendment replaces V3 release3 routing through V2 live authorization with\nexplicit local V3 gates at controller, dispatcher, guard, verifier and failure\nauditor. It adds no scientific identity, fit, retry, substitution, parameter,\nresource or failure-policy change. All sealed releases and consent remain intact.\n\nSynthetic /tmp signed fixtures are strictly inert and cannot reach the final\nscientific worker. Their compatibility acceptance does not qualify this host.\nThe unchanged scientific worker, live systemd/cgroup boundaries and a real\nproduction signed runtime remain unexecuted. Fresh current-boot qualification,\nexact consent, resource checks and runtime binding remain mandatory.\n\nThe existing additive recovery record is preserved and the recovered unit is\nexcluded from continuation. Frozen inventory and original failure remain intact.\n\nAfter reading the route table and acceptance evidence, place this exact text\nin a separate researcher-owned consent file, replacing REQUEST_SHA256 with the\nSHA-256 of this request:\n\nI approve scientific consent and authorization-model amendment SHA-256 REQUEST_SHA256, for exactly 8485 listed unattempted identities and all bound implementation, scientific, continuation, resource, stage and analysis terms; retain D1-D7 and GC_ONLY; no retries or substitutions. I delegate only fresh runtime binding under the specified v3 gates; consent alone does not permit execution.\nResearcher: H.K.T.Jayaranga\n'''
    text=text.replace('SHA256: TERMS','SHA256: '+sha(c['consent_terms'])).replace('inventory IMPL','inventory '+sha(c['implementation'])).replace('manifest REMAINING','manifest '+sha(c['remaining_manifest']))
    # Exclusive write; the request is deliberately not edited after consent.
    with Path(c['consent_request']).open('x') as f:f.write(text)
    print('Request SHA-256:',sha(c['consent_request']))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('phase',choices=['freeze','finish']);a=p.parse_args()
    freeze() if a.phase=='freeze' else finish()

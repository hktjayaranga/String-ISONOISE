"""Immutable scientific consent; deliberately no live host imports or checks."""
from pathlib import Path
from .common import read, sha, require, utc
from .evidence_store import create

MODEL = 'scientific-consent-runtime-binding-v2'

def validate_terms(c):
    acceptance=read(c['acceptance_receipt'])
    require(acceptance['status']=='PASS' and acceptance['implementation_sha256']==sha(c['implementation']), 'Independent acceptance pending/stale')
    terms=read(c['consent_terms'])
    require(('CONSENT_TERMS_SHA256: '+sha(c['consent_terms'])) in Path(c['consent_request']).read_text(), 'Request terms fingerprint mismatch')
    require(terms['model']==MODEL and terms['campaign']==c, 'Consent campaign differs')
    for b in terms['bindings'].values():
        require(sha(b['path'])==b['sha256'], 'Changed consent binding: '+b['path'])
    for row in read(c['implementation']):
        require(sha(row['path'])==row['sha256'], 'Changed implementation')
    # Full frozen evidence preservation without probing available RAM or boot.
    baseline=read(c['historical_fingerprints'])
    for row in baseline['files']:
        require(sha(row['path'])==row['sha256'], 'Changed scientific/historical evidence')
    manifest=read(c['remaining_manifest']); grid=read(c['unit_manifest'])['units']
    ids=manifest['unit_ids']; history=read(c['history_inventory'])['units']
    require(len(ids)==len(set(ids))==manifest['unit_count']==8486, 'Wrong finite scope')
    selected=set(ids)
    require(ids==[r['unit_id'] for r in grid if r['unit_id'] in selected], 'Wrong original ordering')
    require(ids==[r['unit_id'] for r in history if r['status']=='UNATTEMPTED'], 'Historical identity in scope')
    require(terms['invariants']=={'decisions':'D1-D7','memory_management':'GC_ONLY','retries':False,'substitutions':False}, 'Wrong invariants')
    return terms

def phrase(request_path):
    return ('I approve scientific consent and authorization-model amendment SHA-256 '+sha(request_path)+
            ', for exactly 8486 listed unattempted identities and all bound implementation, scientific, continuation, resource, stage and analysis terms; retain D1-D7 and GC_ONLY; no retries or substitutions. I delegate only fresh runtime binding under the specified v2 gates; consent alone does not permit execution.')

def validate_consent(c):
    validate_terms(c)
    r=read(c['researcher_consent'])
    require(r['model']==MODEL and r['status']=='CONSENT_RECORDED_NOT_RUNTIME_AUTHORITY', 'Invalid consent')
    require(r['terms_sha256']==sha(c['consent_terms']) and r['request_sha256']==sha(c['consent_request']), 'Consent terms changed')
    evidence=r['evidence']; require(sha(evidence['path'])==evidence['sha256'], 'Consent evidence changed')
    text=Path(evidence['path']).read_text()
    require(phrase(c['consent_request']) in text and r['researcher'] and r['researcher'] in text, 'Missing explicit consent')
    return r

def record(campaign_path,evidence_path,researcher):
    c=read(campaign_path);validate_terms(c)
    evidence=Path(evidence_path).resolve();text=evidence.read_text()
    require(researcher and researcher in text and phrase(c['consent_request']) in text, 'Missing actual external researcher consent')
    r=dict(model=MODEL,status='CONSENT_RECORDED_NOT_RUNTIME_AUTHORITY',researcher=researcher,
           terms_sha256=sha(c['consent_terms']),request_sha256=sha(c['consent_request']),
           evidence=dict(path=str(evidence),sha256=sha(evidence)),recorded_utc=utc(),final_execution_authorized=False)
    create(c['researcher_consent'],r)
    return c['researcher_consent']

"""V3 scientific consent: same immutable model, exact reconciled 8,485 scope."""
from pathlib import Path
from tools.final_grid_v2.common import read, sha, require, utc
from tools.final_grid_v2.evidence_store import create

MODEL = 'scientific-consent-runtime-binding-v3'
UNIT_COUNT = 8425

def validate_terms(c):
    acceptance = read(c['acceptance_receipt'])
    require(acceptance['status'] == 'PASS' and acceptance['implementation_sha256'] == sha(c['implementation']), 'Independent acceptance pending/stale')
    terms = read(c['consent_terms'])
    require(('CONSENT_TERMS_SHA256: ' + sha(c['consent_terms'])) in Path(c['consent_request']).read_text(), 'Request terms fingerprint mismatch')
    require(terms['model'] == MODEL and terms['campaign'] == c, 'Consent campaign differs')
    require(c.get('verifier_module') == 'tools.final_grid_resourcewait_v1.verification', 'Wrong V3 verifier')
    for binding in terms['bindings'].values():
        require(sha(binding['path']) == binding['sha256'], 'Changed consent binding: ' + binding['path'])
    for row in read(c['implementation']):
        require(sha(row['path']) == row['sha256'], 'Changed implementation')
    for row in read(c['historical_fingerprints'])['files']:
        require(sha(row['path']) == row['sha256'], 'Changed scientific/historical evidence')
    manifest = read(c['remaining_manifest']); grid = read(c['unit_manifest'])['units']; history = read(c['history_inventory'])['units']
    ids = manifest['unit_ids']
    from .domain import count
    require(len(ids) == len(set(ids)) == manifest['unit_count'] == count(c), 'Wrong finite scope')
    require(ids == [row['unit_id'] for row in grid if row['unit_id'] in set(ids)], 'Wrong original ordering')
    require(ids == [row['unit_id'] for row in history if row['status'] == 'UNATTEMPTED'], 'Historical identity in scope')
    require(terms['invariants'] == {'decisions':'D1-D7','memory_management':'GC_ONLY','retries':False,'substitutions':False}, 'Wrong invariants')
    return terms

def phrase(request_path, *, disposable_only=False):
    if disposable_only:
        return 'DISPOSABLE ROUTING TEST ONLY; no scientific execution authority; request SHA-256 '+sha(request_path)
    return ('I approve scientific consent and authorization-model amendment SHA-256 ' + sha(request_path) +
            ', for exactly 8425 listed unattempted identities and all bound implementation, scientific, continuation, resource, stage and analysis terms; retain D1-D7 and GC_ONLY; no retries or substitutions. I delegate only fresh runtime binding under the specified v3 gates; consent alone does not permit execution.')

def validate_consent(c):
    validate_terms(c); record = read(c['researcher_consent'])
    require(record['model'] == MODEL and record['status'] == 'CONSENT_RECORDED_NOT_RUNTIME_AUTHORITY', 'Invalid consent')
    require(record['terms_sha256'] == sha(c['consent_terms']) and record['request_sha256'] == sha(c['consent_request']), 'Consent terms changed')
    evidence = record['evidence']; require(sha(evidence['path']) == evidence['sha256'], 'Consent evidence changed')
    text = Path(evidence['path']).read_text()
    from .domain import disposable
    require(phrase(c['consent_request'],disposable_only=disposable(c)) in text and record['researcher'] in text, 'Missing explicit consent')
    return record

def record(campaign_path, evidence_path, researcher):
    campaign = read(campaign_path); validate_terms(campaign)
    evidence = Path(evidence_path).resolve(); text = evidence.read_text()
    from .domain import disposable
    require(researcher and researcher in text and phrase(campaign['consent_request'],disposable_only=disposable(campaign)) in text, 'Missing actual external researcher consent')
    result = dict(model=MODEL, status='CONSENT_RECORDED_NOT_RUNTIME_AUTHORITY', researcher=researcher,
                  terms_sha256=sha(campaign['consent_terms']), request_sha256=sha(campaign['consent_request']),
                  evidence=dict(path=str(evidence), sha256=sha(evidence)), recorded_utc=utc(), final_execution_authorized=False)
    create(campaign['researcher_consent'], result)
    return campaign['researcher_consent']

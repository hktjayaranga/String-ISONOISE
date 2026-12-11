"""Seal the corrected V6 candidate additively after the acceptance cycle."""
from collections import Counter
from pathlib import Path
from tools.final_grid_v2.common import ROOT,read,sha,require,artifact_list
from tools.final_grid_v2.evidence_store import create
from .authorization import MODEL

BASE=ROOT/'assessments/rq2-rq4-resumable-execution-v6-20261127'
OUT=BASE/'release-final'
PARENT=ROOT/'assessments/rq2-rq4-resource-wait-continuation-v1-20261126/release-authorizable/CONSENT_CAMPAIGN.json'
RW=ROOT/'results/expanded-fixed-v9/v11/full-grid-8425-resourcewait-v1-20261126'

def source_inventory():
    c=read(PARENT);files={r['path'] for r in read(c['implementation'])}
    files.update(str(p.resolve()) for p in Path(__file__).parent.iterdir() if p.suffix in {'.py','.sh'})
    return [dict(path=p,sha256=sha(p)) for p in sorted(files)]

def inventory():
    old=read(ROOT/'assessments/rq2-rq4-resource-wait-continuation-v1-20261126/CURRENT_8550_INVENTORY.json')
    rows=[dict(r) for r in old['units']];by={r['unit_id']:r for r in rows}
    for unit in sorted((RW/'units').glob('*')):
        uid=unit.name
        if (unit/'disposition.json').exists() and read(unit/'disposition.json')['status']=='VERIFIED_SUCCESS':
            by[uid]['status']='VERIFIED';by[uid]['resumable_evidence']=dict(epoch=str(RW),disposition_sha256=sha(unit/'disposition.json'))
        elif (unit/'observed.json').exists():
            by[uid]['status']='ATTEMPTED_UNVERIFIED';by[uid]['resumable_evidence']=dict(epoch=str(RW),observed_sha256=sha(unit/'observed.json'))
    require(rows==read(BASE/'CURRENT_8550_LEDGER_INVENTORY.json')['units'],'Historical inventory changed')
    return rows

def main():
    OUT.mkdir(parents=True,exist_ok=False)
    rows=inventory();counts=dict(Counter(r['status'] for r in rows))
    require(counts==dict(VERIFIED=126,INTERRUPTED_UNRESOLVED=1,ATTEMPTED_UNVERIFIED=1,TERMINAL_TIMEOUT=1,UNATTEMPTED=8421),'Inventory differs')
    implementation=source_inventory();fp=OUT/'IMPLEMENTATION_FINGERPRINTS.json';create(fp,implementation)
    accepted=read(BASE/'acceptance-cycle/FINAL_ACCEPTANCE.json')
    require(accepted['status']=='PASS' and accepted['implementation']==implementation,'Acceptance does not seal these sources')
    parent=read(BASE/'CONSENT_CAMPAIGN.json')
    c=dict(parent,implementation=str(fp),acceptance_receipt=str(BASE/'acceptance-cycle/FINAL_ACCEPTANCE.json'),researcher_consent=str(OUT/'RESEARCHER_CONSENT.json'),consent_terms=str(OUT/'CONSENT_TERMS.json'),consent_request=str(OUT/'RESEARCHER_AUTHORIZATION_REQUEST.md'),runtime_bindings_root=str(OUT/'runtime-bindings'))
    bootstrap=Path(c['ledger_root'])/'LEDGER_BOOTSTRAP.json';b=read(bootstrap)
    require(b['units']==rows,'Bootstrap status mismatch')
    create(OUT/'CONSENT_CAMPAIGN.json',c)
    bindings={k:dict(path=v,sha256=sha(v)) for k,v in c.items() if isinstance(v,str) and Path(v).is_file() and k not in {'host_qualification','approval','consent_terms','consent_request','researcher_consent'}}
    terms=dict(model=MODEL,campaign=c,bindings=bindings,bootstrap_sha256=sha(bootstrap),invariants=dict(D1_D7=True,GC_ONLY=True,no_retries=True,no_substitutions=True,population=8421,resource_wait=dict(interval_seconds=60,per_boundary_seconds=1800,total_campaign_seconds=86400),deadlines='INHERITED_ABSOLUTE_WALL_TIME_CONTINUES_ACROSS_SESSIONS',prohibited_stop='LATCHED_REQUIRES_NEW_EXPLICIT_DECISION',recovery='SAVED_EVIDENCE_ONLY_UNDER_FRESH_SESSION_AUTHORITY'))
    create(c['consent_terms'],terms)
    wording='''# Corrected V6 one-time resumable execution policy\n\nCONSENT_TERMS_SHA256: TERMS\n\nAuthorize exactly the bound 8,421 originally unattempted identities in original order. Preserve all 126 verified results, both excluded interruption/unverified identities, the timeout, and the full 8,550 grid. Authorize the corrected V6 execution implementation, permanent append-only ledger and new current-boot qualification/binding sessions under unchanged scientific consent. Permit independent saved-output recovery only under fresh session authority, preserving original requests, failed audits and all historical evidence. Never rerun, substitute or reset any consumed identity.\n\nRetain D1-D7, GC_ONLY, frozen algorithms/data/seeds/conditions/query budgets/analysis, single concurrency, 3 GiB pre-unit RAM, 512 MiB running reserve, unchanged containment/resource limits, independent success/failure audits, original failure-continuation whitelist, and inherited absolute campaign/stage deadlines. Permit only safe idle boundary waiting every 60 seconds, at most 1,800 seconds per boundary and 86,400 seconds cumulatively across sessions. Waiting and reboot never extend deadlines. Ordinary interruption and exhausted boundary waiting may resume under all gates; integrity, unexplained safety, verification and other prohibited study stops remain latched.\n\nThis consent survives unchanged across reboots but is never runtime authority. Every session requires qualification, exact environment/source/data checks, host readiness, mutual exclusion and a fresh derived worker-authorization envelope. No production execution occurred during acceptance.\n\nRecord the following exact researcher statement in a researcher-owned file, replacing REQUEST_HASH and TERMS_HASH with the SHA-256 values of this file and CONSENT_TERMS.json:\n\nI approve resumable execution policy REQUEST_HASH and immutable terms TERMS_HASH for exactly the 8,421 bound originally unattempted identities, including all conditions above and the corrected V6 implementation. I authorize fresh runtime bindings and saved-output verification under those terms, with no scientific retries or substitutions.\nResearcher: H.K.T.Jayaranga\n'''.replace('SHA256: TERMS','SHA256: '+sha(c['consent_terms']))
    create(OUT/'SEAL_RECEIPT.json',dict(status='PASS',counts=counts,bootstrap_sha256=sha(bootstrap),implementation_sha256=sha(fp),acceptance_sha256=sha(c['acceptance_receipt']),scientific_workers=0,learner_fits=0))
    with Path(c['consent_request']).open('x') as f:f.write(wording)
    print('Request:',sha(c['consent_request']));print('Terms:',sha(c['consent_terms']))
if __name__=='__main__':main()

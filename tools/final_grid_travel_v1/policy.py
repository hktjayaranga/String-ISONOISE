"""A separately attested resource amendment; inherits the exact sampler recovery."""
from pathlib import Path
from tools.final_grid_v2.common import read,sha,require,utc
from tools.final_grid_v2.evidence_store import create
from tools.final_grid_resumable_v1.ledger import replay
from tools.final_grid_resourcewait_v1.domain import disposable

KEY='resource_autowait_amendment'
MODEL='consolidated-resource-autowait-graceful-travel-v1'

def source_inventory():
    return [dict(path=str(p.resolve()),sha256=sha(p)) for p in sorted([*Path(__file__).parent.iterdir(), *Path(__file__).parent.with_name('final_grid_autowait_v1').iterdir()]) if p.suffix in {'.py','.sh'}]

def base(c):
    return read(c['consent_campaign']) if 'consent_campaign' in c else c

def inherited_view(c):
    """Exact parent projection only; full new authorization surrounds old gates.

    Avoid replaying the entire ledger for every internal sampler base lookup.
    The outer terms/consent/runtime checks still perform full inspect/authority.
    """
    b=base(c);p=read(b[KEY]);parent=read(p['parent_campaign'])
    require(sha(p['parent_campaign'])==p['bindings']['parent']['sha256'],'Changed inherited resource parent')
    require(b==dict(parent,**{KEY:b[KEY],'runtime_bindings_root':p['runtime_bindings_root']}),'Resource projection changed inherited study')
    return parent

def inspect(c):
    b=base(c);require(KEY in b,'Missing automatic resource wait amendment')
    p=read(b[KEY]);require(p['model']==MODEL,'Wrong resource amendment model')
    for row in p['bindings'].values():require(sha(row['path'])==row['sha256'],'Changed resource amendment evidence: '+row['path'])
    parent=inherited_view(c)
    require(Path(p['runtime_bindings_root']).resolve()==Path(b[KEY]).resolve().parent/'runtime-bindings','Wrong resource runtime namespace')
    require(Path(p['control_root']).resolve()==Path(b[KEY]).resolve().parent/'control','Wrong travel control namespace')
    if p['implementation']!=source_inventory():
        from .startup_recovery import inspect_release
        inspect_release(c,p)
    a=read(p['acceptance_receipt'])
    require(a['status']=='PASS' and a['implementation']==p['implementation'] and a['production_learner_fits']==0 and a['production_identities_consumed']==0,'Resource implementation not accepted')
    s=replay(b['ledger_root']);n=p['ledger_sequence']
    require(n<=s['sequence'] and s['events'][n-1]['event_sha256']==p['ledger_head'],'Resource amendment ledger prefix changed')
    ids=[u['unit_id'] for u in s['bootstrap']['units'] if p['snapshot_statuses'][u['unit_id']]=='UNATTEMPTED']
    require(ids==p['remaining_ids'] and len(ids)==len(set(ids)),'Resource amendment scope/order changed')
    allowed=set(ids)
    for uid,status in p['snapshot_statuses'].items():
        if uid not in allowed:require(s['statuses'][uid]==status,'Historical consumed identity changed')
    for e in s['events'][n:]:require(e.get('unit_id') is None or e['unit_id'] in allowed,'Resource continuation outside exact scope')
    if p['implementation']!=source_inventory():
        from .startup_recovery import preserve_scope
        preserve_scope(c,s)
    return p,parent

def wording(c,researcher):
    p,_=inspect(c)
    return (f"I approve consolidated resource-wait and graceful-travel amendment {sha(base(c)[KEY])} and request {sha(p['request_path'])}, "
            f"bound to ledger head {p['ledger_head']}, for the {len(p['remaining_ids'])} remaining identities in existing order. "
            "I authorize automatic idle resource waiting at a 60-second cadence until unchanged gates pass, "
            "bounded only by the inherited absolute stage/study deadlines and their execution/reconciliation reserves. "
            "The former 1800-second boundary and 86400-second cumulative waiting limits no longer terminate idle waiting. "
            "I authorize durable graceful pause requests serialized against claims, completion and independent auditing of already claimed units, verified shutdown clearance, and repeated fresh-qualified resume across boots without repeated consent. All scientific settings, 900-second worker timeout, RAM thresholds, D1-D7, GC_ONLY, sampler correction, "
            "independent verification, no-retry policy and future unexplained-failure/integrity STOP policy remain unchanged. "
            "I retain the prior specific sampler recovery authorization and every historical prohibited-stop record. "
            "This decision permits fresh qualification and runtime binding; it does not launch a session or extend deadlines.\n"
            f"Researcher: {researcher}\n")

def authority(c):
    p,parent=inspect(c);r=read(p['decision_path'])
    require(r['model']==MODEL and r['status']=='RESEARCHER_DECISION_NOT_RUNTIME_AUTHORITY','Explicit resource authorization absent')
    require(r['amendment_sha256']==sha(base(c)[KEY]) and r['request_sha256']==sha(p['request_path']),'Unbound resource authorization')
    require(sha(r['evidence_path'])==r['evidence_sha256'] and Path(r['evidence_path']).read_text()==wording(c,r['researcher']),'Exact resource attestation absent')
    expected='Synthetic Fixture Researcher' if disposable(parent) else read(parent['researcher_consent'])['researcher']
    require(r['researcher']==expected,'Different approved researcher')
    if p['implementation']!=source_inventory():
        from .startup_recovery import authority as recovery_authority
        recovery_authority(c)
    return p,parent

def record(campaign,evidence,researcher):
    c=read(campaign);p,parent=inspect(c)
    require(Path(evidence).read_text()==wording(c,researcher),'Exact researcher wording required')
    expected='Synthetic Fixture Researcher' if disposable(parent) else read(parent['researcher_consent'])['researcher']
    require(researcher==expected,'Different approved researcher')
    create(p['decision_path'],dict(model=MODEL,status='RESEARCHER_DECISION_NOT_RUNTIME_AUTHORITY',researcher=researcher,utc=utc(),amendment_sha256=sha(base(c)[KEY]),request_sha256=sha(p['request_path']),evidence_path=str(Path(evidence).resolve()),evidence_sha256=sha(evidence)))

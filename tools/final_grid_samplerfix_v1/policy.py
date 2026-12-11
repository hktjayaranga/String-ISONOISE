"""Exact historical-stop exception, separately attested; never clears old records."""
from pathlib import Path
from collections import Counter
from tools.final_grid_v2.common import read, sha, require, utc
from tools.final_grid_v2.evidence_store import create
from tools.final_grid_resumable_v1.ledger import replay
from tools.final_grid_resourcewait_v1.domain import disposable

KEY='sampler_recovery_amendment'
MODEL='timed-sampler-specific-recovery-v1'
CRASH='c0b7375547d69fe12adf805f656766383a5702fb2c766c8841136e8c8e95c574'
SESSION='eccdd9f8758d48c694467f42c0a74808'


def source_inventory():
    return [dict(path=str(p.resolve()),sha256=sha(p)) for p in sorted(Path(__file__).parent.iterdir()) if p.suffix in {'.py','.sh'}]


def base(c):
    if 'consent_campaign' in c:
        return read(c['consent_campaign'])
    return c


def inspect(c):
    b=base(c);require(KEY in b,'Missing specific sampler recovery amendment')
    plan=read(b[KEY]);require(plan['model']==MODEL,'Wrong recovery model')
    for item in plan['bindings'].values():
        require(sha(item['path'])==item['sha256'],'Changed recovery evidence: '+item['path'])
    parent=read(plan['parent_campaign'])
    require(b==dict(parent,**{KEY:b[KEY],'runtime_bindings_root':plan['runtime_bindings_root']}),'Recovery changed inherited campaign')
    require(Path(plan['runtime_bindings_root']).resolve()==Path(b[KEY]).resolve().parent/'runtime-bindings','Wrong amendment runtime namespace')
    require(plan['implementation']==source_inventory(),'Changed additive implementation')
    acceptance=read(plan['acceptance_receipt'])
    require(acceptance['status']=='PASS' and acceptance['implementation']==plan['implementation'],'Unaccepted additive implementation')
    if not disposable(parent):
        require(acceptance.get('disposable_only') is True and acceptance.get('production_identities_consumed')==0,'Invalid preparation acceptance')
        require(plan['unit_id']==CRASH and plan['session_id']==SESSION,'Exception is not the diagnosed SIGSEGV')
        require(plan['snapshot_counts']==dict(VERIFIED=5270,FAILED=129,INTERRUPTED_UNRESOLVED=2,ATTEMPTED_UNVERIFIED=1,TERMINAL_TIMEOUT=1,UNATTEMPTED=3147),'Wrong recovery population baseline')
    state=replay(parent['ledger_root']);n=plan['ledger_sequence']
    require(n<=state['sequence'] and state['events'][n-1]['event_sha256']==plan['ledger_head'],'Historical ledger prefix differs')
    require(plan['remaining_ids']==[r['unit_id'] for r in read(parent['unit_manifest'])['units'] if plan['snapshot_statuses'][r['unit_id']]=='UNATTEMPTED'],'Wrong original remaining order')
    require(len(set(plan['remaining_ids']))==plan['snapshot_counts']['UNATTEMPTED'],'Wrong remaining identity count')
    allowed=set(plan['remaining_ids'])
    for uid,status in plan['snapshot_statuses'].items():
        if uid not in allowed:require(state['statuses'][uid]==status,'Historical consumed state changed')
    for e in state['events'][n:]:
        require(e.get('unit_id') is None or e['unit_id'] in allowed,'Post-amendment transition outside remaining scope')
    stop=state['events'][plan['stop_sequence']-1]
    require(stop['event_sha256']==plan['stop_event_sha256'] and stop['kind']=='SESSION_TERMINAL' and stop['session_id']==plan['session_id'] and stop['evidence']['resume_allowed'] is False,'Wrong historical prohibited stop')
    term=read(plan['terminal_path']);audit=read(plan['audit_path']);completion=read(plan['completion_path'])
    require(term['status']=='STUDY_STOP' and term['resume_allowed'] is False,'Historical stop lost')
    require(audit['unit_id']==plan['unit_id'] and audit['status']=='STOP' and audit['policy_class']=='UNKNOWN_WORKER_FAILURE','Wrong audited failure')
    require(audit['completion_sha256']==sha(plan['completion_path']),'Unbound historical completion')
    disposition=read(plan['bindings']['disposition']['path'])
    require(disposition['status']=='STOP' and disposition['unit_id']==plan['unit_id']
            and disposition['audit_sha256']==sha(plan['audit_path'])
            and disposition['completion_sha256']==sha(plan['completion_path']),
            'Wrong historical STOP disposition')
    require(completion['execution']['returncode']==(-11 if not disposable(parent) else plan['fixture_returncode']),'Wrong historical signal evidence')
    require(plan['snapshot_statuses'][plan['unit_id']]=='FAILED','Crash must remain consumed')
    return plan,parent


def wording(c,researcher):
    p,_=inspect(c)
    return (f"I approve specific timed-sampler recovery amendment {sha(base(c)[KEY])} "
            f"and request {sha(p['request_path'])} for historical SIGSEGV unit {p['unit_id']} "
            f"and STOP session {p['session_id']}, bound to ledger head {p['ledger_head']}. "
            f"I accept the documented residual uncertainty and authorize only the sealed timed-sampler correction "
            f"and continuation of the {len(p['remaining_ids'])} bound unattempted identities in existing order, "
            "with no retries, substitutions, timeout increase, scientific or library changes. "
            "The original STOP records remain immutable; this exception applies only to that exact historical stop. "
            "Every future unexplained failure or integrity violation must still STOP. "
            "D1-D7, GC_ONLY, RAM gates, bounded waits, independent verification and absolute deadlines remain unchanged. "
            "This decision permits fresh qualification and session binding; it is not itself runtime authority.\n"
            f"Researcher: {researcher}\n")


def authority(c):
    p,parent=inspect(c);record=read(p['decision_path'])
    require(record['model']==MODEL and record['status']=='RESEARCHER_DECISION_NOT_RUNTIME_AUTHORITY','Explicit recovery authorization absent')
    require(record['amendment_sha256']==sha(base(c)[KEY]) and record['request_sha256']==sha(p['request_path']),'Recovery decision not bound')
    require(record['researcher'] and sha(record['evidence_path'])==record['evidence_sha256'],'Researcher evidence changed')
    require(Path(record['evidence_path']).read_text()==wording(c,record['researcher']),'Exact explicit researcher attestation absent')
    if disposable(parent):require(record['researcher']=='Synthetic Fixture Researcher','Fixture researcher mismatch')
    else:require(record['researcher']==read(parent['researcher_consent'])['researcher'],'Different approved researcher')
    return p,parent


def record(campaign,evidence,researcher):
    c=read(campaign);p,parent=inspect(c)
    require(Path(evidence).read_text()==wording(c,researcher),'Researcher must supply exact recovery wording')
    if disposable(parent):require(researcher=='Synthetic Fixture Researcher','Fixture researcher mismatch')
    else:require(researcher==read(parent['researcher_consent'])['researcher'],'Different approved researcher')
    create(p['decision_path'],dict(model=MODEL,status='RESEARCHER_DECISION_NOT_RUNTIME_AUTHORITY',utc=utc(),researcher=researcher,amendment_sha256=sha(c[KEY]),request_sha256=sha(p['request_path']),evidence_path=str(Path(evidence).resolve()),evidence_sha256=sha(evidence)))


def prior_sessions(c):
    p,parent=authority(c)
    # Independently retain every historical/future latch except the exact pinned one.
    for path in sorted(Path(c['session_root']).glob('*/TERMINAL.json')):
        r=read(path)
        if r.get('resume_allowed') is not True:
            require(str(path.resolve())==str(Path(p['terminal_path']).resolve()) and sha(path)==p['bindings']['terminal']['sha256'],'Unapproved prohibited session stop')
    for path in Path(c['session_root']).glob('*/ERROR.json'):
        terminal=path.parent/'TERMINAL.json'
        require(terminal.exists(),'Unresolved session error')
        if read(terminal).get('resume_allowed') is not True:
            require(str(path.resolve())==p['error_path'] and sha(path)==p['bindings']['error']['sha256'],'Unapproved prohibited error')
    for e in replay(c['ledger_root'])['events']:
        if e['kind']=='SESSION_TERMINAL' and e['evidence'].get('resume_allowed') is not True:
            require(e['sequence']==p['stop_sequence'] and e['event_sha256']==p['stop_event_sha256'],'Unapproved prohibited ledger stop')

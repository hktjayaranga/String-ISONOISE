"""Create a non-authorizing, additive candidate from an exact stopped ledger."""
from pathlib import Path
from collections import Counter
from tools.final_grid_v2.common import read, sha, require
from tools.final_grid_v2.evidence_store import create
from tools.final_grid_resumable_v1.ledger import replay
from tools.final_grid_resourcewait_v1.domain import disposable
from . import policy


def prepare(parent_path,out,acceptance,diagnosis,session_id,unit_id):
    out=Path(out).resolve();out.mkdir(parents=True,exist_ok=False)
    parent=read(parent_path);state=replay(parent['ledger_root']);session=Path(parent['session_root'])/session_id
    terminal=session/'TERMINAL.json';error=session/'ERROR.json';audit=session/'units'/unit_id/'audit.json'
    completion=Path(parent['output'])/unit_id/'completion.json'
    stop=next(e for e in state['events'] if e['kind']=='SESSION_TERMINAL' and e['session_id']==session_id and e['evidence']['resume_allowed'] is False)
    fp=out/'IMPLEMENTATION_FINGERPRINTS.json';create(fp,policy.source_inventory())
    scope=out/'REMAINING_IDENTITIES.json';ids=[r['unit_id'] for r in state['bootstrap']['units'] if state['statuses'][r['unit_id']]=='UNATTEMPTED']
    create(scope,dict(unit_count=len(ids),unit_ids=ids,ledger_head=state['chain_sha256'],event_count=state['sequence']))
    request=out/'RECOVERY_REQUEST.txt'
    request.write_text('Specific timed-background-traceback instrumentation recovery.\n'
        'The original UNKNOWN_WORKER_FAILURE and prohibited STOP remain immutable.\n'
        'The additive worker suppresses only dump_traceback_later; fatal reporting, phase/fit/matrix logging, scientific arguments, learners and independent audits remain unchanged.\n'
        'No causal claim that the sampler is the only possible defect; residual memory-corruption uncertainty remains.\n'
        'Removing sampling can reduce overhead and change wall-time completion near 900 seconds; it cannot restore consumed outcomes.\n'
        'No scientific/library changes, retries, substitutions, broader SIGSEGV whitelist or deadline reset.\n'
        'Existing D1-D7, GC_ONLY, 3 GiB startup RAM, 512 MiB running reserve, 60-second bounded waits (1800/boundary,86400 total), single concurrency and 900-second timeout remain.\n'
        'All future unexplained worker failures and integrity/verification errors must STOP.\n'
        'Only a new explicit researcher-owned attestation can authorize this exact historical-stop exception.\n'
        'Review the SHA-bound plan, implementation, acceptance, diagnosis and remaining identity list before attesting.\n')
    disposition=session/'units'/unit_id/'disposition.json'
    paths=dict(parent=str(Path(parent_path).resolve()),terminal=str(terminal.resolve()),error=str(error.resolve()),audit=str(audit.resolve()),disposition=str(disposition.resolve()),completion=str(completion.resolve()),acceptance=str(Path(acceptance).resolve()),diagnosis=str(Path(diagnosis).resolve()),implementation=str(fp),scope=str(scope),request=str(request))
    if not disposable(parent):
        for name in ('crash-provenance.json','gdb-core.txt','gdb-watchdog.txt','native-environment.json','verified-saved-data-check.json','sealed-file-check.json'):
            paths['diagnosis_'+name]=str(Path(diagnosis).resolve().parent/name)
    plan=dict(model=policy.MODEL,parent_campaign=paths['parent'],runtime_bindings_root=str(out/'runtime-bindings'),acceptance_receipt=paths['acceptance'],request_path=str(request),decision_path=str(out/'RESEARCHER_RECOVERY_DECISION.json'),implementation=policy.source_inventory(),unit_id=unit_id,session_id=session_id,terminal_path=paths['terminal'],error_path=paths['error'],audit_path=paths['audit'],completion_path=paths['completion'],stop_sequence=stop['sequence'],stop_event_sha256=stop['event_sha256'],ledger_sequence=state['sequence'],ledger_head=state['chain_sha256'],snapshot_counts=dict(Counter(state['statuses'].values())),snapshot_statuses=state['statuses'],remaining_ids=ids,bindings={k:dict(path=v,sha256=sha(v)) for k,v in paths.items()})
    if disposable(parent):plan['fixture_returncode']=read(completion)['execution']['returncode']
    create(out/'RECOVERY_AMENDMENT.json',plan)
    c=dict(parent,**{policy.KEY:str(out/'RECOVERY_AMENDMENT.json'),'runtime_bindings_root':plan['runtime_bindings_root']})
    campaign=out/'CONSENT_CAMPAIGN.json';create(campaign,c)
    policy.inspect(c)
    return campaign

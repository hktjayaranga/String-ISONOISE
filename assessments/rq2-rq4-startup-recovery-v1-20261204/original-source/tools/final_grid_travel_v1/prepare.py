"""Non-authorizing candidate, preserving the existing ledger and original seals."""
from pathlib import Path
from tools.final_grid_v2.common import read,sha
from tools.final_grid_v2.evidence_store import create
from tools.final_grid_resumable_v1.ledger import replay
from . import policy

def prepare(parent_path,out,acceptance,diagnosis):
    out=Path(out).resolve();out.mkdir(parents=True,exist_ok=False)
    c=read(parent_path);s=replay(c['ledger_root'])
    ids=[u['unit_id'] for u in s['bootstrap']['units'] if s['statuses'][u['unit_id']]=='UNATTEMPTED']
    create(out/'REMAINING_IDENTITIES.json',dict(unit_count=len(ids),unit_ids=ids,ledger_head=s['chain_sha256']))
    request=out/'TRAVEL_REQUEST.txt'
    request.write_text('Consolidate pending resource waiting and graceful travel pause under one new decision; preserve the approved sampler exception.\n'
        'Serialize pause acceptance and identity claims; drain active scientific/audit work; independently prove shutdown clearance.\n'
        'Reuse existing launcher, qualification, binding, ledger and supervisor. No scientific checkpointing or retries.\n'
        'Replace only idle resource waiting allowances with the inherited absolute deadlines.\n'
        'Poll at a 60-second cadence; do not claim identities while waiting.\n'
        'Startup/pre-unit RAM gates remain 3 GiB; all disk/inode, boot, OOM, authorization and idle-process checks remain.\n'
        'Idle RAM alone can wait below the active-worker reserve; unchanged active-worker and after-audit safety checks still apply.\n'
        '1800-second boundary and 86400-second cumulative allowances become historical statistics, not termination conditions.\n'
        'Preserve the sampler correction and the separately approved exact historical SIGSEGV STOP exception.\n'
        'No science, fits, seeds, timeout, retry, library, deadline, ledger root or unexpected-failure policy changes.\n'
        'Cumulative sleep accounting is conservative across abrupt death; normal sleep interruptions are reconciled exactly.\n'
        'No authorization or production launch occurs during preparation.\n')
    paths=dict(parent=str(Path(parent_path).resolve()),acceptance=str(Path(acceptance).resolve()),diagnosis=str(Path(diagnosis).resolve()),scope=str(out/'REMAINING_IDENTITIES.json'),request=str(request))
    p=dict(model=policy.MODEL,parent_campaign=paths['parent'],acceptance_receipt=paths['acceptance'],request_path=str(request),decision_path=str(out/'RESEARCHER_RESOURCE_DECISION.json'),runtime_bindings_root=str(out/'runtime-bindings'),status_path=str(out/'RESOURCE_STATUS.json'),control_root=str(out/'control'),implementation=policy.source_inventory(),ledger_sequence=s['sequence'],ledger_head=s['chain_sha256'],snapshot_statuses=s['statuses'],remaining_ids=ids,bindings={k:dict(path=v,sha256=sha(v)) for k,v in paths.items()})
    create(out/'TRAVEL_AMENDMENT.json',p)
    result=out/'CONSENT_CAMPAIGN.json';create(result,dict(c,**{policy.KEY:str(out/'TRAVEL_AMENDMENT.json'),'runtime_bindings_root':p['runtime_bindings_root']}))
    policy.inspect(read(result));return result

"""Immutable consent, current runtime authority, and historical output provenance."""
from pathlib import Path
import re
from tools.final_grid_v2.common import read, require, sha, digest
from tools.final_grid_resourcewait_v1.domain import disposable
from .ledger import replay
from .safety import boot, static, live, prior_sessions

MODEL='resumable-final-grid-consent-v1'
RUNTIME_FIELDS={'consent_campaign','host_qualification','runtime_binding','session_id','approval','epoch_root'}

def consent_campaign(c):
    return read(c['consent_campaign']) if 'consent_campaign' in c else c

def validate_terms(base):
    terms=read(base['consent_terms'])
    require(terms['model']==MODEL and terms['campaign']==base,'Consent campaign/model differs')
    for item in terms['bindings'].values():
        require(sha(item['path'])==item['sha256'],'Changed immutable binding: '+item['path'])
    sources=read(base['implementation'])
    require(len({r['path'] for r in sources})==len(sources),'Duplicate implementation binding')
    for row in sources:require(sha(row['path'])==row['sha256'],'Changed executable source: '+row['path'])
    required={str(p.resolve()) for p in Path(__file__).parent.iterdir() if p.suffix in {'.py','.sh'}}
    require(required <= {r['path'] for r in sources},'Incomplete resumable implementation sealing')
    acceptance=read(base['acceptance_receipt'])
    require(acceptance['status']=='PASS','Acceptance receipt failed')
    if not disposable(base):
        require(acceptance.get('implementation')==sources,'Acceptance does not seal this implementation')
    ledger=replay(base['ledger_root']);b=ledger['bootstrap'];history=read(base['history_inventory'])
    require(sha(Path(base['ledger_root'])/'LEDGER_BOOTSTRAP.json')==terms['bootstrap_sha256'],'Ledger bootstrap fingerprint differs')
    require(b['units']==history['units'] and b['total']==len(history['units']),'Ledger historical statuses differ')
    require(b['inventory_sha256']==sha(base['history_inventory']) and b['remaining_manifest_sha256']==sha(base['remaining_manifest']),'Ledger inventory/scope binding differs')
    m=read(base['remaining_manifest']);ids=m['unit_ids'];grid=read(base['unit_manifest'])['units']
    require(b['original_grid_sha256']==sha(base['unit_manifest']) and [r['unit_id'] for r in b['units']]==[u['unit_id'] for u in grid],'Bootstrap original-grid binding differs')
    require(ids==[r['unit_id'] for r in b['units'] if r['status']=='UNATTEMPTED'],'Eligible identity population differs')
    require(len(set(ids))==m['unit_count']==len(ids),'Duplicate/count mismatch')
    require(m['units']==[u for u in grid if u['unit_id'] in set(ids)],'Manifest records/order differ')
    require([u for s in read(base['stage_manifest'])['stages'] for u in s['unit_ids']]==ids,'Stage population differs')
    static(base)
    return terms

def validate_consent(c):
    base=consent_campaign(c);validate_terms(base)
    record=read(base['researcher_consent'])
    require(record.get('model')==MODEL and record.get('status')=='CONSENT_RECORDED_NOT_RUNTIME_AUTHORITY','Valid researcher consent absent')
    require(record['consent_terms_sha256']==sha(base['consent_terms']) and record['consent_request_sha256']==sha(base['consent_request']),'Consent terms/request changed')
    require(sha(record['evidence_path'])==record['evidence_sha256'],'Researcher evidence changed')
    return base

def projection(c):
    require('consent_campaign' in c,'Consent alone is not execution authority')
    base=validate_consent(c)
    require(re.fullmatch(r'[0-9a-f]{32}',c['session_id']) is not None,'Invalid session identity')
    require({k:v for k,v in c.items() if k not in RUNTIME_FIELDS}=={k:v for k,v in base.items() if k not in RUNTIME_FIELDS},'Runtime projection changed approved study')
    root=Path(base['runtime_bindings_root']).resolve()/c['session_id']
    require(Path(c['runtime_binding']).resolve()==root/'RUNTIME_BINDING.json' and Path(c['approval']).resolve()==root/'EXECUTION_APPROVAL.json','Wrong runtime binding namespace')
    require(Path(c['epoch_root']).resolve()==Path(base['session_root']).resolve()/c['session_id'],'Session root redirected')
    binding=read(c['runtime_binding'])
    require(binding['schema']=='resumable-runtime-binding-v1' and binding['session_id']==c['session_id'],'Wrong binding model/session')
    require(binding['consent_sha256']==sha(c['consent_campaign']) and binding['researcher_consent_sha256']==sha(base['researcher_consent']),'Runtime consent differs')
    require(binding['qualification_sha256']==sha(c['host_qualification']),'Runtime qualification changed')
    return base

def validate_runtime(c):
    base=projection(c);binding=read(c['runtime_binding'])
    require(binding['boot_id']==boot(c),'Runtime binding from another boot')
    from tools.final_grid_resourcewait_v1.qualification import validate
    validate(c)
    if disposable(c):
        require(binding.get('simulated_boot')==boot(c),'Simulated boot differs')
        require(read(c['host_qualification']).get('simulated_boot')==boot(c),'Qualification belongs to another simulated boot')
    else:
        from tools.final_95.authorization import authorize
        authorize(c)
    prior_sessions(c)
    return base

def settings_check(c,uid,settings):
    require(uid in read(c['remaining_manifest'])['unit_ids'],'Unit outside approved scope')
    require(settings['unit_id']==uid and Path(settings['output']).resolve()==Path(c['output']).resolve()/uid,'Wrong request ID/output')
    from tools.final_grid_resourcewait_v1.domain import scope
    require(settings['scope']==scope(c),'Wrong scientific request scope')
    subjects={(r['benchmark_family'],r['subject_identifier']):r for r in read(c['cohort'])['subjects']}
    packages={(r['family'],r['subject_id']):r for r in read(c['production_dataset'])['subjects']}
    unit=next(u for u in read(c['remaining_manifest'])['units'] if u['unit_id']==uid);key=(unit['family'],unit['subject_id'])
    require(settings['subject']==subjects[key] and settings['seed']==unit['seed'] and settings['rate']==unit['rate'],'Subject/coordinates differ')
    for k in ('receipt','evidence','validation','build'):require(settings[k]==packages[key][k],'Dataset setting differs: '+k)
    for k in ('algorithm_sha256','environment_sha256'):require(settings[k]==c[k],'Scientific fingerprint differs')
    from tools.expanded_v9.controller import verify_final_settings
    verify_final_settings(settings)

def authorize_unit(c,unit_id,settings):
    validate_runtime(c);settings_check(c,unit_id,settings)
    require(settings['campaign']==c,'Request campaign differs')
    require(replay(c['ledger_root'])['statuses'][unit_id] in {'CLAIMED','ACTIVE','COMPLETED_UNVERIFIED','FAILED'},'No consumed ledger claim')

def authorize_historical_output(c,saved,uid,completed=True):
    validate_runtime(c);old=saved['campaign'];projection(old);settings_check(c,uid,saved)
    require(old['consent_campaign']==c['consent_campaign'],'Historical request from another consent')
    require(replay(c['ledger_root'])['statuses'][uid] in ({'COMPLETED_UNVERIFIED'} if completed else {'CLAIMED','ACTIVE','FAILED'}),'Recovery requires appropriate consumed state')
    session=Path(old['epoch_root']);meta=read(session/'SESSION.json')
    require(meta['runtime_campaign_sha256']==sha(Path(old['runtime_binding']).parent/'RUNTIME_CAMPAIGN.json'),'Historical session/runtime fingerprint differs')
    require(read(Path(old['runtime_binding']).parent/'RUNTIME_CAMPAIGN.json')==old,'Historical runtime/request differs')
    intent=read(session/'units'/uid/'intent.json')
    require(intent['settings_sha256']==digest(saved) and intent==read(Path(c['consumed_root'])/(uid+'.json')),'Historical consumed intent differs')
    ticket=read(session/'units'/uid/'ticket.json')
    require(ticket['request_sha256']==sha(Path(c['output'])/uid/'request.json') and ticket['campaign_sha256']==digest(old),'Historical request/ticket differs')

def execution_gate(c):
    validate_runtime(c);live(c,initial=True)
    ledger=replay(c['ledger_root'])
    for uid,status in ledger['statuses'].items():
        if status=='UNATTEMPTED':
            require(not (Path(c['output'])/uid).exists() and not (Path(c['consumed_root'])/(uid+'.json')).exists(),'Unattempted ledger conflicts with consumed artifact')
    return ledger

"""Independent raw-source, query/noise and complete-oracle reconstruction."""
from __future__ import annotations
import json
from pathlib import Path
from tools.full_rq1_campaign_v3.common import *
from tools.full_rq1_validation_v4.verifier import _semantic_from_raw
from tools.full_rq1_stage_c3_v1.contract import FrozenSplit, input_identity
from tools.full_rq1_stage_c3_v1.verification import verify_event_log, verify_noise, verify_query_accounting, verify_graph, verify_predictions
from string_isonoise.grammar2fix.complete_oracle import CompleteOracle
from string_isonoise.grammar2fix.serialization import Serialization
from string_isonoise.models import Label


from tools.full_rq1_campaign_v3.verification import raw_pairs

def verify_completed(run_dir, job, subject, validation, training, f, *, check_inventory=True):
    run_dir=Path(run_dir)
    if check_inventory:
        inventory_saved=load(run_dir/'file_inventory.json')
        require(inventory_saved==inventory(run_dir),'Run evidence inventory changed')
    split=FrozenSplit(validation['validation'],[tuple(row[0]) for row in training['cases']],tuple(f))
    settings=load(run_dir/'worker_settings.json')
    from tools.full_rq1_campaign_v3.worker_gate import verify_worker_gate
    verify_worker_gate(settings,run_dir/'worker_settings.json',require_inflight=False)
    from .admission import verify_replay_worker
    verify_replay_worker(settings)
    require(settings['split']==split.worker_binding() and settings['rate']==job['rate'] and
            settings['noise_seed']==job['noise_seed'] and settings['seed']==job['seed'] and
            settings['f']==f and 'validation' not in settings and
            not {'validation','validation_acceptance','envelope_config'}.intersection(settings['source']),
            'Worker pairing/noise/split information flow mismatch')
    from tools.full_rq1_campaign_v3.executor import SOURCE_KEYS
    require(settings['source']=={k:v for k,v in subject.items() if k in SOURCE_KEYS}, 'Worker source contract changed')
    event=verify_event_log(run_dir/'worker_output/query_events.jsonl',split.validation_ids)
    require(not any(r['event']=='BLOCKED_VALIDATION_COLLISION' for r in event['rows']), 'Completed run has collision')
    truth,physical=raw_pairs(run_dir/'source',subject,settings['call_resources'])
    pair_hashes={sha(p) for p in (run_dir/'source/calls').glob('*/pair_result.json')}
    require(all(row.get('evidence_sha256') in pair_hashes for row in event['rows'] if row['event']=='ROLE_REQUEST_FINISHED'),
            'Query log not bound to raw pair evidence')
    noise=verify_noise(event['rows'],protected_id=split.protected_id,rate=job['rate'],noise_seed=job['noise_seed'] or 0)
    accounting=verify_query_accounting(event['rows'])
    require(accounting['physical_executions']==physical and accounting['invalid_or_blocked']==0,
            'Physical calls/query accounting mismatch')
    directions={'PASS_TO_FAIL':0,'FAIL_TO_PASS':0}
    for row in event['rows']:
        if row['event']=='LOGICAL_HUMAN_QUERY':
            require(truth.get(row['input_sha256'])=='DEFINED_'+row['true_label'].upper(), 'Logical true label differs from raw source truth')
            if row['injected_now']:
                directions['PASS_TO_FAIL' if row['true_label']=='Pass' else 'FAIL_TO_PASS']+=1
    graph=load(run_dir/'worker_output/complete_oracle.json'); structure=verify_graph(graph)
    from tools.full_rq1_oracle_replay_v2.model import verify_model_evidence
    metrics=verify_model_evidence(run_dir,validation,training,subject['allowed_characters'])
    from tools.full_rq1_campaign_v3.metrics import classes
    return {'status':'VERIFIED','metrics':metrics,'class_metrics':classes(metrics['confusion']),
            'noise':dict(noise,**directions,assigned_probability=job['rate'],
                         realized_noise_rate=noise['realized_noise_rate'] if noise['eligible_unique_inputs'] else None,
                         realized_noise_rate_defined=bool(noise['eligible_unique_inputs'])),
            'queries':dict(accounting,new_unique_active_labels=noise['eligible_unique_inputs']),
            'grammar':structure,'graph_sha256':sha(run_dir/'worker_output/complete_oracle.json'),
            'dataset_sha256':subject['validation']['sha256']}



def raw_observation(pair,subject,source,resources):
    """Reconstruct defined/undefined outcomes; never label a failed process."""
    from tools.full_rq1_validation_v4.execution import _process_state
    from tools.full_rq1_campaign_v3.domain import valid_input,c_payload
    require(pair['canonical_identity']==subject['canonical_identity'] and pair['input_sha256']==input_identity(pair['input']),'Raw identity mismatch')
    require(valid_input(pair['input'],subject['domain'],subject['source_guards']),'Raw execution outside source contract')
    for role in ('buggy','golden'):
        suffix='.py' if subject['benchmark_family']=='QuixBugs' else '.c'
        require(sha(source/(role+suffix))==subject[role+'_sha256'],'Private source fingerprint mismatch')
    if subject['benchmark_family']=='QuixBugs':
        args=Path(pair['args_path']);require(args.is_relative_to(source.resolve()) and sha(args)==pair['args_sha256'] and load(args)==pair['input'],'Python argument identity mismatch')
    else:
        payload=Path(pair['stdin_path']);require(payload.is_relative_to(source.resolve()) and sha(payload)==pair['stdin_sha256'] and payload.read_bytes()==c_payload(pair['input'],subject['domain'],subject['source_guards']),'C payload identity mismatch')
        build=load(source/'build_receipt.json');require(build['status']=='BUILT' and len(build['compilations'])==4,'C build provenance incomplete')
        for index,(role,mode) in enumerate((r,m) for r in ('buggy','golden') for m in ('normal','diagnostic')):
            binary=build['binaries'][role+'_'+mode];rec=build['compilations'][index];config=subject['c_execution']
            require(rec['argv']==[config['compiler_path'],*config[mode+'_flags'],str(source/(role+'.c')),'-o',binary['path']] and rec['returncode']==0 and not rec['timed_out'] and not rec['output_cap_hit'],'C compilation flags/source mismatch')
    records=pair['records'];require(pair['physical_execution_count']==len(records),'Physical count mismatch')
    expected=['buggy','golden'] if subject['benchmark_family']=='QuixBugs' else ['buggy_normal','buggy_diagnostic','golden_normal','golden_diagnostic']
    require(list(records)==expected[:len(records)] or set(records)==set(expected[:len(records)]),'Non-prefix physical execution')
    for name,rec in records.items():
        require(rec['cgroup_path']==resources['cgroup_path'] and 0<rec['wall_limit_seconds']<=resources['per_call_wall_seconds'],'Raw resource scope mismatch')
        for k in ('stdout','stderr','result'):
            if k+'_path' in rec:
                path=Path(rec[k+'_path']);require(path.resolve()==path and path.is_relative_to(source.resolve()) and sha(path)==rec[k+'_sha256'],'Raw stream path/hash mismatch')
        if subject['benchmark_family']=='QuixBugs':
            require(rec['argv'][0]==subject['python_execution']['interpreter_path'] and rec['argv'][3]==str(source/(name+'.py')) and
                    rec['argv'][4]==subject['python_function'],'Raw interpreter/function/source mismatch')
        else:
            role,mode=name.split('_');binary=load(source/'build_receipt.json')['binaries'][name]
            require(rec['argv']==[binary['path']] and sha(binary['path'])==binary['sha256'] and
                    rec['effective_address_space_bytes']==resources['diagnostic_address_space_bytes' if mode=='diagnostic' else 'address_space_bytes'],'Raw binary/AS mismatch')
    if pair['outcome'] in {'DEFINED_PASS','DEFINED_FAIL'}:
        require(set(records)==set(expected),'Incomplete defined source roles')
        result=_semantic_from_raw({'input':pair['input'],'execution':pair},subject,source)
        if subject['benchmark_family']=='QuixBugs':
            for role in ('buggy','golden'):
                item=load(records[role]['result_path']);require(item['type']==subject['python_return_type'] and type(item['value']).__name__==item['type'] and pair['values'][role]=={'type':item['type'],'value':item['value']},'Typed output/value contract mismatch')
        else:
            for role in ('buggy','golden'):
                value=Path(records[role+'_normal']['stdout_path']).read_text().replace('\r\n','\n').replace('\r','\n')
                require(pair['values'][role]==value,'Saved comparable stdout differs from raw evidence')
        require(result==pair['outcome'],'Raw comparison label mismatch')
        return result
    # Independently derive the first stopping cause and prohibit later roles.
    cause=None;stop_at=None;wrong_type=False
    for index,name in enumerate(expected):
        if name not in records:break
        rec=records[name];state=_process_state(rec)
        if state:
            cause='UNDEFINED_EXECUTION' if name.endswith('diagnostic') and state=='CRASH' else state;stop_at=index;break
        if subject['benchmark_family']=='QuixBugs':
            item=load(rec['result_path'])
            if item.get('status')!='RETURNED' or item.get('type') not in {'bool','int','str'}:
                cause='CRASH' if item.get('status')=='EXCEPTION' else 'INCONCLUSIVE';stop_at=index;break
            if item.get('type')!=subject['python_return_type'] or type(item.get('value')).__name__!=subject['python_return_type']:wrong_type=True
        elif name.endswith('diagnostic'):
            if Path(rec['stderr_path']).stat().st_size:cause='UNDEFINED_EXECUTION';stop_at=index;break
            normal=name.replace('_diagnostic','_normal')
            norm=lambda n:Path(records[n]['stdout_path']).read_text().replace('\r\n','\n').replace('\r','\n')
            if norm(normal)!=norm(name):cause='INCONCLUSIVE';stop_at=index;break
    if cause is None and wrong_type and set(records)==set(expected):cause='INCONCLUSIVE';stop_at=len(expected)-1
    require(cause==pair['outcome'] and stop_at is not None and len(records)==stop_at+1,'Undefined outcome/first-stop cause does not reconstruct')
    return cause


def verify_panel(s,folder,m,*,check_inventory=True):
    from . import validation,certificates
    from tools.full_rq1_campaign_v3.executor import resources
    folder=Path(folder)
    if check_inventory:
        require(load(folder/'file_inventory.json')==inventory(folder),'Panel inventory changed')
        from tools.full_rq1_campaign_v3 import host
        h=load(folder/'host_receipt.json');p=load(bound(m['resource_policy']))
        require(h['cleanup_verified'] is True,'Panel cleanup not independently verified')
        for snapshot in (h['before'],h['after']):host.verify_snapshot(snapshot,m['host_binding'],p)
    entry=load(Path(m['output_root'])/'all_subject_plans.json')[s['canonical_identity']]
    cert=load(bound(m['certificate']))['subjects'][s['canonical_identity']]
    require(entry['proposals']==list(validation.proposals(s)),'Proposal stream differs from precommitted seed/distribution')
    plan=validation.freeze(entry['proposals'],s,cert,certificates.exclusion_ids(s))
    require(plan==entry['plan']==load(folder/'plan.json'),'Independent plan differs')
    rows=[load(p) for p in sorted((folder/'observations').glob('*.json'))]
    for index,row in enumerate(rows):
        pairpath=folder/'source/calls'/f'{index:03d}'/'pair_result.json'
        require(dict(load(pairpath),evidence_sha256=sha(pairpath))==row,'Observation not bound to raw pair')
        raw_observation(row,s,folder/'source',resources(load(bound(m['resource_policy'])),m['host_binding'],'call'))
    result=validation.admit(plan,rows)
    if result['status']=='VERIFIED_VALIDATION':raw_pairs(folder/'source',s,resources(load(bound(m['resource_policy'])),m['host_binding'],'call'))
    require(result==load(folder/'admission.json'),'Panel counts/definedness mismatch')
    return dict(result,plan_sha256=digest(plan),raw_observations_sha256=digest(rows),acceptance_pending=True)


def accepted_subject(s,c):
    data=load(bound(s['validation']));a=load(bound(s['validation_acceptance']))
    require(a.get('status')=='APPROVED_PROSPECTIVE_NINE_DATASETS_ONLY' and
            a.get('datasets',{}).get(s['canonical_identity'])==s['validation'] and
            a.get('execution_authorized') is False and a.get('researcher_name') and a.get('review_date') and
            a.get('confirmation')==f"I accept only the nine independently verified prospective datasets bound to dataset inventory {digest(a['datasets'])}; no learning or historical reuse is authorized.", 'Exact batch dataset acceptance pending')
    cm=load(data['collection_manifest_path']);require(sha(data['collection_manifest_path'])==data['collection_manifest_sha256'],'Collection manifest changed')
    from .scope import original
    original_subject=original()[1][s['canonical_identity']]
    result=verify_panel(original_subject,Path(data['collection_path']),cm)
    raw=[load(p) for p in sorted((Path(data['collection_path'])/'observations').glob('*.json'))]
    expected=[{'input':r['input'],'input_sha256':r['input_sha256'],'label':r['outcome'].removeprefix('DEFINED_')} for r in raw]
    require(result['status']=='VERIFIED_VALIDATION' and data['validation']==expected and
            data['source_sha256']=={r:s[r+'_sha256'] for r in ('buggy','golden')},'Accepted data not raw verified panel')
    return True


def verify_local_failure(run,job,s,m):
    from .certificates import contains
    from tools.full_rq1_campaign_v3.domain import valid_input
    from tools.full_rq1_nine_subject_v2.failure import native_delimiter_failure
    from tools.full_rq1_campaign_v3.executor import resources
    run=Path(run);settings=load(run/'worker_settings.json')
    from tools.full_rq1_campaign_v3.worker_gate import verify_worker_gate
    from .admission import verify_replay_worker
    from tools.full_rq1_campaign_v3.manifest import job_id
    verify_worker_gate(settings,run/'worker_settings.json',require_inflight=False);verify_replay_worker(settings)
    truth=load(Path(m['output_root'])/'runs'/job_id(s['canonical_identity'],0,'PREFLIGHT')/'preflight_truth.json')
    require(settings['seed']==job['seed'] and settings['rate']==job['rate'] and settings['noise_seed']==job['noise_seed'] and
            settings['f']==truth['protected_by_seed'][str(job['seed'])],'Failed-run seed/noise/protected-input mismatch')
    terminal=load(run/'worker_output/worker_terminal.json') if (run/'worker_output/worker_terminal.json').exists() else {}
    cert=load(bound(m['certificate']))['subjects'][s['canonical_identity']]
    first=run/'worker_output/first_failed_query.json';events=run/'worker_output/query_events.jsonl'
    log=verify_event_log(events,set(settings['split']['validation_input_sha256'])) if events.exists() else {'rows':[]}
    require(not any(r['event']=='BLOCKED_VALIDATION_COLLISION' for r in log['rows']),'Training/validation collision is global fatal')
    for r in log['rows']:
        if r['event']=='QUERY_INPUT':require(contains(r['input'],cert),'Attempted-query certificate contradiction')
    pairs=sorted((run/'source/calls').glob('*/pair_result.json'))
    for p in pairs:raw_observation(load(p),s,run/'source',settings['call_resources'])
    if terminal.get('source_outcome'):
        require(first.is_file(),'Undefined query lacks first-input evidence');q=load(first)
        require(contains(q['input'],cert),'Undefined query outside support certificate')
        if terminal['source_outcome']=='INVALID_INPUT':require(not valid_input(q['input'],s['domain'],s['source_guards']),'False INVALID_INPUT classification')
        else:require(any(load(p)['input_sha256']==q['input_sha256'] and load(p)['outcome'] not in {'DEFINED_PASS','DEFINED_FAIL'} for p in pairs),'Undefined failure lacks raw source record')
        # No later physical/logical query may continue past the first undefined one.
        finished=[r for r in log['rows'] if r['event']=='ROLE_REQUEST_FINISHED' and r.get('outcome')!='RETURNED']
        require(finished and not any(r['sequence']>finished[0]['sequence'] and r['event'] in {'ROLE_REQUEST_STARTED','LOGICAL_HUMAN_QUERY'} for r in log['rows']),'Continued training after undefined query')
    elif terminal.get('status')=='COMPLETE_UPSTREAM_GE':
        from tools.full_rq1_oracle_replay_v2.model import artifacts
        artifacts(run/'worker_output')
        require(load(run/'worker_process_receipt.json')['returncode']==0,'False complete worker')
        failures=[load(run/name) for name in ('evaluation_process_receipt.json','verification_process_receipt.json') if (run/name).exists()]
        require(any(r['timed_out'] or r['output_cap_hit'] for r in failures),'Unexplained evaluator/verifier failure is global fatal')
    elif terminal:
        require(native_delimiter_failure(terminal,settings,m['upstream_root']),'Unclassified native/wrapper failure is global fatal')
    else:
        process=load(run/'worker_process_receipt.json')
        require(process['timed_out'] and process['returncode']!=0,'Unexplained worker termination')
    observed={load(p)['input_sha256']:load(p)['outcome'] for p in pairs}
    for r in log['rows']:
        if r['event']=='LOGICAL_HUMAN_QUERY':require(observed.get(r['input_sha256'])=='DEFINED_'+r['true_label'].upper(),'Failed-run logical label lacks defined raw truth')
    noise=verify_noise(log['rows'],protected_id=settings['split']['protected_input_sha256'],rate=job['rate'],noise_seed=job['noise_seed'] or 0)
    queries={'role_requests_started':sum(r['event']=='ROLE_REQUEST_STARTED' for r in log['rows']),
             'role_requests_finished':sum(r['event'] in {'ROLE_REQUEST_FINISHED','ROLE_REQUEST_ERROR'} for r in log['rows']),
             'logical_human_queries':sum(r['event']=='LOGICAL_HUMAN_QUERY' for r in log['rows']),
             'invalid_or_blocked':sum(r['event']=='ROLE_REQUEST_ERROR' or r['event']=='ROLE_REQUEST_FINISHED' and r.get('outcome')!='RETURNED' for r in log['rows'])}
    return {'status':'LOCAL_SCIENTIFIC_FAILURE_RECONCILED','metrics':None,'noise':noise,'queries':queries}


def verify_job(manifest_path,jid):
    from .admission import verify_replay_manifest
    from tools.full_rq1_campaign_v3.manifest import job_id
    from .certificates import contains
    m=load(manifest_path);verify_replay_manifest(m);j=next(j for j in m['plan']['learning'] if j['job_id']==jid)
    s=next(s for s in m['subjects'] if s['canonical_identity']==j['subject']);run=Path(m['output_root'])/'runs'/jid
    pref=Path(m['output_root'])/'runs'/job_id(j['subject'],0,'PREFLIGHT')
    require(load(pref/'file_inventory.json')==inventory(pref),'Metadata truth import changed')
    f=load(pref/'preflight_truth.json')['protected_by_seed'][str(j['seed'])]
    r=verify_completed(run,j,s,load(bound(s['validation'])),load(bound(s['training'])),f,check_inventory=False)
    cert=load(bound(m['certificate']))['subjects'][j['subject']]
    require(all(contains(load(p)['input'],cert) for p in (run/'source/calls').glob('*/pair_result.json')),'Actual source query outside certificate')
    for row in verify_event_log(run/'worker_output/query_events.jsonl',set(load(run/'worker_settings.json')['split']['validation_input_sha256']))['rows']:
        if row['event']=='QUERY_INPUT':require(contains(row['input'],cert),'Direct query outside certificate')
    return r


def pilot_go(m,review,manifest_sha):
    from tools.full_rq1_campaign_v3.ledger import audit_ledger
    require(review.get('status')=='APPROVED_FAILURE_AWARE_TECHNICAL_GO_ONLY' and review.get('researcher_name') and review.get('review_date') and
            review.get('manifest_sha256')==manifest_sha and review.get('confirmation')==f'I approve failure-aware technical GO for manifest {manifest_sha}, acknowledging completion-only evidence wherever no verified oracle is available; no FULL execution is authorized by this decision.', 'Explicit failure-aware GO pending')
    ledger=audit_ledger(m,m['output_root'])
    import hashlib
    prefix=hashlib.sha256();found=False
    for line in (Path(m['output_root'])/'outcomes.jsonl').read_bytes().splitlines(keepends=True):
        prefix.update(line)
        if prefix.hexdigest()==review['checkpoint_sha256']:found=True;break
    require(found and sha(review['manifest_path'])==manifest_sha,'GO checkpoint is not an immutable ledger prefix')
    for jid in m['plan']['pilot_job_ids']:
        require(jid in ledger['terminal'],'Pilot missing a terminal')
        term=load(Path(m['output_root'])/'runs'/jid/'terminal.json')
        if term['status']=='VERIFIED':verify_job(review['manifest_path'],jid)
        else:
            j=term['job'];s=next(s for s in m['subjects'] if s['canonical_identity']==j['subject'])
            verify_local_failure(Path(m['output_root'])/'runs'/jid,j,s,m)
    return True


def main():
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--manifest',required=True);p.add_argument('--job-id',required=True)
    a=p.parse_args();m=load(a.manifest);out=Path(m['output_root'])/'runs'/a.job_id/'independent_verification.json'
    try:new_json(out,verify_job(a.manifest,a.job_id));return 0
    except Exception as exc:print({'status':'VERIFICATION_FAILED','reason':str(exc)});return 2

if __name__=='__main__':raise SystemExit(main())

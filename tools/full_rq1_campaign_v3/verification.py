"""Independent raw-source, query/noise and complete-oracle reconstruction."""
from __future__ import annotations
import json
from pathlib import Path
from .common import *
from tools.full_rq1_validation_v4.verifier import _semantic_from_raw
from tools.full_rq1_stage_c3_v1.contract import FrozenSplit, input_identity
from tools.full_rq1_stage_c3_v1.verification import verify_event_log, verify_noise, verify_query_accounting, verify_graph, verify_predictions
from string_isonoise.grammar2fix.complete_oracle import CompleteOracle
from string_isonoise.grammar2fix.serialization import Serialization
from string_isonoise.models import Label


def verify_validation(subject, data):
    require(data.get('canonical_identity') == subject['canonical_identity'], 'Validation subject mismatch')
    if subject.get('validation_kind')=='CAMPAIGN_RAW_PAIRS_V2':
        from .validation import verify_raw_bundle
        return verify_raw_bundle(subject,data)
    if subject.get('validation_kind') == 'IVP_ENVELOPE_ACCEPTED':
        from tools.full_rq1_ivp_pilot_v3 import dataset as d
        require(subject['validation']['path'] == str(d.DATASET) and subject['validation']['sha256'] == d.DATASET_SHA,
                'Wrong accepted IVP set')
        d.require_acceptance(); d.verify_dataset()
        return
    from tools.full_rq1_validation_v4.verifier import verify_attempt
    raw = Path(data['attempt_path']); result = verify_attempt(raw)
    saved = load(bound(subject['validation_verification']))
    require(result == saved and result['result'] == 'PASS', 'Independent source validation receipt failed')
    summary = load(raw/'summary.json')
    expected = [{'input':row['input'],'input_sha256':row['input_sha256'],
                 'label':row['outcome'].removeprefix('DEFINED_'),'proposal_index':row['proposal_index']}
                for row in summary['retained']]
    require(data['validation'] == expected, 'Accepted validation labels differ from raw records')
    host = load(bound(subject['validation_host_verification']))
    readiness = load(bound(subject['validation_host_readiness']))
    run = load(bound(subject['validation_host_run']))
    require(host['result'] == 'HOST_AND_VALIDATION_RECONCILED' and
            host['source_inventory_sha256'] == result['file_inventory_sha256'] and
            run['attempt_inventory_sha256'] == result['file_inventory_sha256'] and
            run['host_readiness_sha256'] == sha(subject['validation_host_readiness']['path']),
            'Independent host-validation provenance not bound')
    # Reconstruct readbacks rather than trusting a PASS string.
    resources = load(raw/'bindings/manifest.json')['resources']
    for snapshot in (readiness['snapshot'],run['before'],run['after']):
        require(snapshot['fixture_procs'] == [] and snapshot['unrelated_service_processes'] == 0 and
                snapshot['fixture_memory_max'] == resources['aggregate_memory_bytes'] and
                snapshot['fixture_pids_max'] == resources['max_pids'] and
                str(snapshot['fixture_memory_swap_max']) == '0' and snapshot['fixture_kill_writable'],
                'Validation host isolation/cleanup evidence failed')


def raw_pairs(source_dir, subject, resources=None):
    truth, calls = {}, 0
    source_dir = Path(source_dir)
    files = sorted((source_dir/'calls').glob('*/pair_result.json'))
    if subject['benchmark_family']!='QuixBugs':
        build=load(source_dir/'build_receipt.json');compiler=subject['c_execution']
        require(build.get('status')=='BUILT' and len(build['compilations'])==4 and len(build['binaries'])==4, 'Incomplete C compilation provenance')
        for index,(role,mode) in enumerate((r,m) for r in ('buggy','golden') for m in ('normal','diagnostic')):
            binary=build['binaries'][role+'_'+mode];rec=build['compilations'][index]
            require(sha(binary['path'])==binary['sha256'] and
                    rec['argv']==[compiler['compiler_path'],*compiler[mode+'_flags'],str(source_dir/(role+'.c')),'-o',binary['path']] and
                    rec['returncode']==0 and not rec['timed_out'] and not rec['output_cap_hit'], 'C build does not reconstruct')
    for index, path in enumerate(files):
        require(path.parent.name == f'{index:03d}', 'Missing/out-of-order source pair')
        pair = load(path)
        require(pair['canonical_identity'] == subject['canonical_identity'] and
                pair['input_sha256'] == input_identity(pair['input']), 'Source pair identity changed')
        expected_roles={'buggy','golden'} if subject['benchmark_family']=='QuixBugs' else {r+'_'+m for r in ('buggy','golden') for m in ('normal','diagnostic')}
        require(set(pair['records'])==expected_roles and pair.get('physical_execution_count',len(expected_roles))==len(expected_roles),'Unexpected physical role records')
        from .domain import valid_input
        require(valid_input(pair['input'],subject['domain'],subject.get('source_guards',{})),'Semantic label outside approved source domain')
        for rec in pair['records'].values():
            require(all(k in rec for k in ('stdout_path','stdout_sha256','stderr_path','stderr_sha256')),'Missing raw execution streams')
            for key in ('stdout','stderr','result'):
                if key+'_path' in rec:
                    file = Path(rec[key+'_path'])
                    require(file.resolve() == file and file.is_relative_to(source_dir.resolve()) and
                            sha(file) == rec[key+'_sha256'], 'Raw source evidence path/hash changed')
            if subject.get('python_execution'):
                require(rec['argv'][0]==subject['python_execution']['interpreter_path'] and
                        rec['argv'][4]==subject['python_function'] and len(rec['argv'])==7 and
                        rec['argv'][1]=='-I' and rec['argv'][2]==str(ROOT/'tools/full_rq1_validation_v4/python_worker.py') and
                        rec['argv'][6]==rec['result_path'], 'Python interpreter/function not bound')
        if resources:
            for mode,rec in pair['records'].items():
                require(rec['cgroup_path']==resources['cgroup_path'] and
                        0 < rec['wall_limit_seconds'] <= resources['per_call_wall_seconds'], 'Source-call resource binding changed')
                if subject['benchmark_family']!='QuixBugs':
                    require(rec['effective_address_space_bytes']==resources['diagnostic_address_space_bytes' if mode.endswith('diagnostic') else 'address_space_bytes'],
                            'C diagnostic/normal virtual-space limit differs')
        require(pair['outcome'] in {'DEFINED_PASS','DEFINED_FAIL'}, 'Nonsemantic source execution in completed run')
        event = {'input':pair['input'],'execution':pair}
        require(_semantic_from_raw(event,subject,source_dir) == pair['outcome'], 'Raw label does not reconstruct')
        if subject['benchmark_family']=='QuixBugs':
            for role in ('buggy','golden'):
                item=load(pair['records'][role]['result_path'])
                require(item['type']==subject['python_return_type'] and type(item['value']).__name__==item['type'],
                        'Subject-specific Python output type violated')
                require(pair['values'][role] == {'type':item['type'],'value':item['value']}, 'Saved comparable value changed')
        else:
            for role in ('buggy','golden'):
                value=Path(pair['records'][role+'_normal']['stdout_path']).read_text().replace('\r\n','\n').replace('\r','\n')
                require(pair['values'][role] == value, 'Saved stdout comparable value changed')
        key=pair['input_sha256']
        require(key not in truth or truth[key]==pair['outcome'], 'Conflicting source truth')
        truth[key]=pair['outcome']; calls+=len(pair['records'])
    if resources and 'diagnostic_broker_root' in resources:
        from .diagnostic_broker import verify
        verify(source_dir,resources,[load(path) for path in files])
    return truth,calls


def verify_completed(run_dir, job, subject, validation, training, f, *, check_inventory=True):
    run_dir=Path(run_dir)
    if check_inventory:
        inventory_saved=load(run_dir/'file_inventory.json')
        require(inventory_saved==inventory(run_dir),'Run evidence inventory changed')
    split=FrozenSplit(validation['validation'],[tuple(row[0]) for row in training['cases']],tuple(f))
    settings=load(run_dir/'worker_settings.json')
    from .worker_gate import verify_worker_gate
    verify_worker_gate(settings,run_dir/'worker_settings.json',require_inflight=False)
    require(settings['split']==split.worker_binding() and settings['rate']==job['rate'] and
            settings['noise_seed']==job['noise_seed'] and settings['seed']==job['seed'] and
            settings['f']==f and 'validation' not in settings and
            not {'validation','validation_acceptance','envelope_config'}.intersection(settings['source']),
            'Worker pairing/noise/split information flow mismatch')
    from .executor import SOURCE_KEYS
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
    predictions=load(run_dir/'held_out_evaluation/predictions.json')
    metrics=verify_predictions(graph,validation['validation'],predictions,allowed_characters=subject['allowed_characters'])
    require(metrics==load(run_dir/'held_out_evaluation/metrics.json') and metrics['n']==len(validation['validation']),
            'Held-out metrics/denominator changed')
    original=load(run_dir/'worker_output/upstream_predictions.json')['predictions']
    oracle=CompleteOracle(graph,Serialization(len(f),subject['allowed_characters']))
    require(len(original)==len(training['cases']),'Live upstream prediction count changed')
    for case,row in zip(training['cases'],original,strict=True):
        require(row['input']==case[0] and row['label']==('Pass' if oracle(tuple(case[0])) is Label.PASS else 'Fail'),
                'Complete grammar export differs from live upstream oracle')
    from .metrics import classes
    return {'status':'VERIFIED','metrics':metrics,'class_metrics':classes(metrics['confusion']),
            'noise':dict(noise,**directions,assigned_probability=job['rate'],
                         realized_noise_rate=noise['realized_noise_rate'] if noise['eligible_unique_inputs'] else None,
                         realized_noise_rate_defined=bool(noise['eligible_unique_inputs'])),
            'queries':dict(accounting,new_unique_active_labels=noise['eligible_unique_inputs']),
            'grammar':structure,'graph_sha256':sha(run_dir/'worker_output/complete_oracle.json'),
            'dataset_sha256':subject['validation']['sha256']}


def verify_campaign(manifest, root, policy):
    """Read-only reconstruction: inventories plus actual raw labels, graphs, predictions and cleanup."""
    from .report import summarize
    from .manifest import job_id
    from .host import verify_snapshot
    root=Path(root); summary=summarize(manifest,root)
    verified=0
    for job in manifest['plan']['preflight']+manifest['plan']['learning']:
        path=root/'runs'/job['job_id']
        if not (path/'terminal.json').exists(): continue
        terminal=load(path/'terminal.json')
        require(load(path/'file_inventory.json') == inventory(path), 'Terminal attempt changed')
        if terminal['status']=='CAMPAIGN_FATAL' or terminal['status']=='INTERRUPTED_INCOMPLETE':
            continue  # Explicitly not accepted; missing cleanup remains a blocker.
        host=load(path/'host_receipt.json')
        for snapshot in (host['before'],host['after']): verify_snapshot(snapshot,manifest['host_binding'],policy)
        s=next(s for s in manifest['subjects'] if s['canonical_identity']==job['subject'])
        for role in ('buggy','golden'):
            require(sha(path/'source'/(role+('.py' if s['benchmark_family']=='QuixBugs' else '.c'))) == s[role+'_sha256'], 'Private source changed')
        if terminal['status']=='VERIFIED_PREFLIGHT':
            from .executor import resources
            truth,_=raw_pairs(path/'source',s,resources(policy,manifest['host_binding'],'call'))
            record=load(path/'preflight_truth.json')
            training=load(bound(s['training']))
            require([r['input'] for r in record['truth']]==[r[0] for r in training['cases']] and
                    [load(p)['input'] for p in sorted((path/'source/calls').glob('*/pair_result.json'))]==[r[0] for r in training['cases']], 'Preflight omitted/reordered original cases')
            require(all(truth.get(input_identity(row['input'])) == row['outcome'] for row in record['truth']), 'Preflight truth changed')
            import numpy as np
            from .domain import native_seed_support
            require(all(native_seed_support(v)['compatible'] for v in record['protected_by_seed'].values()), 'Verified preflight contains an unsupported protected seed')
            fail=[i for i,r in enumerate(record['truth']) if r['outcome']=='DEFINED_FAIL']
            require(fail and record['protected_by_seed']=={str(seed):record['truth'][int(np.random.RandomState(seed).choice(fail))]['input'] for seed in SEEDS}, 'Per-seed protection changed')
        elif terminal['status']=='VERIFIED':
            for kind,wall in (('worker',policy['learning_wall_seconds_per_run']),('evaluation',policy['evaluation_wall_seconds_per_run']),
                              ('verification',policy['verification_wall_seconds_per_run'])):
                rec=load(path/(kind+'_process_receipt.json'))
                require(rec['returncode']==0 and not rec['timed_out'] and not rec['output_cap_hit'] and
                        rec['resource_stop'] is None and rec['wall_limit_seconds']==wall and
                        rec['cgroup_path']==manifest['host_binding']['leaf_cgroups']['evaluation' if kind=='verification' else kind] and
                        rec['argv'][0]==manifest['python_path'], 'Process provenance failed')
                for stream in ('stdout','stderr'):
                    require(sha(rec[stream+'_path'])==rec[stream+'_sha256'], 'Process stream changed')
            train=load(bound(s['training']));val=load(bound(s['validation']))
            pref=root/'runs'/job_id(job['subject'],0,'PREFLIGHT')
            f=load(pref/'preflight_truth.json')['protected_by_seed'][str(job['seed'])]
            check=verify_completed(path,job,s,val,train,f)
            require(all(terminal[k]==check[k] for k in check), 'Independent completed result mismatch')
            verified+=1
        else:
            require(terminal.get('metrics') is None, 'Incomplete attempt has measured metrics')
    return {'result':'CAMPAIGN_EVIDENCE_RECONCILED','independently_verified_learning_runs':verified,
            'ledger_sha256':sha(root/'outcomes.jsonl'),'summary':summary}

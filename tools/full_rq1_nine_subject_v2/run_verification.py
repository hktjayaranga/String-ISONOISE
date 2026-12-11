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


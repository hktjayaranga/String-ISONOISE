"""Ordered native oracle export and exact, isolated post-learning RNG replay."""
from pathlib import Path
from tools.full_rq1_campaign_v3.common import load,new_json,digest,require
from tools.full_rq1_stage_c3_v1.contract import input_identity
from tools.full_rq1_stage_c3_v1.verification import verify_graph,verify_predictions
from string_isonoise.grammar2fix.complete_oracle import CompleteOracle,dump_parsers
from string_isonoise.grammar2fix.serialization import Serialization
from string_isonoise.models import Label
from .contract import capture_rng,order_binding,restore_order,isolated_rng


def finish_export(namespace,cases,codec,output):
    """Called only after unchanged learning. Preserve its original three predictions."""
    out=Path(output)
    graph=dump_parsers(namespace['parser_list'],namespace['multiple_inputs'])
    new_json(out/'complete_oracle.json',graph)
    order=order_binding(graph);new_json(out/'oracle_order.json',order)
    before=capture_rng()  # Observes state; no seed/reset or additional prediction.
    predictions=[{'input':case[0], 'label':'Pass' if namespace['evaluate_tcase'](
        namespace['parser_list'],codec.serialize(tuple(case[0]))) else 'Fail'} for case in cases]
    after=capture_rng()
    new_json(out/'upstream_predictions.json',{'predictions':predictions})
    new_json(out/'oracle_replay_training.json',{'schema':'native-oracle-replay-v2',
        'graph_sha256':digest(graph),'order_sha256':digest(order),
        'input_ids':[input_identity(case[0]) for case in cases],
        'rng_before':before,'rng_after':after,'new_evaluation_seed':False})


def artifacts(output):
    out=Path(output);graph=load(out/'complete_oracle.json');order=load(out/'oracle_order.json')
    proof=load(out/'oracle_replay_training.json');verify_graph(graph)
    require(proof['schema']=='native-oracle-replay-v2' and proof['new_evaluation_seed'] is False and
            proof['graph_sha256']==digest(graph) and proof['order_sha256']==digest(order),
            'Training replay artifact binding mismatch')
    return restore_order(graph,order),proof


def verify_training(output,training,allowed):
    out=Path(output);graph,proof=artifacts(out);cases=training['cases']
    original=load(out/'upstream_predictions.json')['predictions']
    require(proof['input_ids']==[input_identity(c[0]) for c in cases] and len(original)==len(cases),
            'Original training sequence changed')
    oracle=CompleteOracle(graph,Serialization(len(cases[0][0]),allowed))
    with isolated_rng(proof['rng_before']):
        for case,row in zip(cases,original,strict=True):
            predicted='Pass' if oracle(tuple(case[0])) is Label.PASS else 'Fail'
            require(row['input']==case[0] and row['label']==predicted,
                    'Ordered export differs from live upstream prediction under identical RNG')
        require(capture_rng()==proof['rng_after'],'Training replay consumed a different RNG sequence')
    return graph,proof


def evaluate(dataset,output,training_output,allowed,arity):
    data=load(dataset);out=Path(output);out.mkdir(exist_ok=False)
    graph,training=artifacts(training_output)
    require(arity==len(data['validation'][0]['input']),'Evaluation arity changed')
    oracle=CompleteOracle(graph,Serialization(arity,allowed))
    # The continuation is the native post-check stream, never a newly chosen seed.
    before=training['rng_after']
    with isolated_rng(before):
        rows=[{'input_sha256':input_identity(r['input']),
               'predicted_label':'PASS' if oracle(tuple(r['input'])) is Label.PASS else 'FAIL'}
              for r in data['validation']]
        after=capture_rng()
    # Preserve the complete raw pass BEFORE any independent assertion can fail.
    new_json(out/'predictions.json',rows)
    new_json(out/'oracle_replay_evaluation.json',{'graph_sha256':training['graph_sha256'],
        'input_ids':[r['input_sha256'] for r in rows], 'rng_before':before,'rng_after':after,
        'new_evaluation_seed':False})
    with isolated_rng(before):
        metrics=verify_predictions(graph,data['validation'],rows,allowed_characters=allowed)
        require(capture_rng()==after,'Independent evaluation consumed a different RNG sequence')
    require(metrics['n']==len(data['validation']),'Validation denominator changed')
    new_json(out/'metrics.json',metrics)
    return metrics


def verify_model_evidence(run_dir,validation,training,allowed):
    run=Path(run_dir);graph,trainproof=verify_training(run/'worker_output',training,allowed)
    out=run/'held_out_evaluation';proof=load(out/'oracle_replay_evaluation.json')
    predictions=load(out/'predictions.json')
    require(proof['graph_sha256']==trainproof['graph_sha256'] and proof['new_evaluation_seed'] is False and
            proof['rng_before']==trainproof['rng_after'] and
            proof['input_ids']==[input_identity(r['input']) for r in validation['validation']],
            'Evaluation replay did not continue the captured native stream')
    with isolated_rng(proof['rng_before']):
        metrics=verify_predictions(graph,validation['validation'],predictions,allowed_characters=allowed)
        require(capture_rng()==proof['rng_after'],'Evaluation RNG transcript mismatch')
    require(metrics==load(out/'metrics.json') and metrics['n']==len(validation['validation']),
            'Held-out metrics/denominator changed')
    return metrics

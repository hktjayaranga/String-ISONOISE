"""A small predeclared development-subject integration suite, never final units."""
import json
from pathlib import Path

from tools.expanded_v7.common import create_json, read, sha
from tools.expanded_v7.bounded_quix import StrictQuixOracle
from .audit_run import ROOT, OUT
from .full_learning import export, audit


def main():
    from string_isonoise.configuration import load_config
    from string_isonoise.grammar2fix.complete_oracle import CompleteOracle
    from string_isonoise.grammar2fix.serialization import Serialization
    from tools.expanded_v7.metrics import recovery
    pilot=load_config(ROOT/'config/subjects.yaml')['pilot_subjects']
    subject='lcs_length'
    if subject not in pilot: raise ValueError('Integration subject is not designated development')
    source=ROOT/'assessments/expanded-experiment-preparation-v7-20261104/provisional_package_manifests_200.json'
    receipt=next(x for x in read(source)['subjects'] if x['subject_identifier']==subject)
    plan=dict(scope='DISPOSABLE_NONFINAL_DEVELOPMENT_INTEGRATION',subject=subject, designation_path=str(ROOT/'config/subjects.yaml'),
        designation_sha256=sha(ROOT/'config/subjects.yaml'),seed=17,noise_seed=13,online_rate=.10,
        failing_seed=receipt['protected_seed'],validation_inputs=receipt['validation_inputs'],
        source_mirror=receipt['mirror_root'],source_files=receipt['files'],
        whole_run_timeout_seconds=60,direct_oracle_timeout_seconds=2,
        executions=['clean','clean_repeat','noisy','noisy_repeat','forced_timeout'])
    create_json(OUT/'integration_plan_before_execution.json',plan)
    benchmark=Path(receipt['original_root'])
    HR=StrictQuixOracle(benchmark,subject,timeout_seconds=2)
    validation=[]
    for value in receipt['validation_inputs']:
        labels=[HR(tuple(value)).value for _ in range(2)]
        if labels[0]!=labels[1]:raise ValueError('Unstable trusted held-out label')
        validation.append(dict(input=value,label=labels[0]))
    create_json(OUT/'independently_labelled_validation_before_learning.json',validation)
    reports=[]
    for name in plan['executions']:
        rate=.10 if name.startswith('noisy') else 0.0
        destination=OUT/'full_grammar_integration'/name
        result=export(receipt,destination,seed=17,noise_seed=13,online_rate=rate,
                      timeout=.02 if name=='forced_timeout' else 60,oracle_timeout=2)
        record=dict(name=name,output=str(destination),execution=result)
        try:
            record['audit']=audit(destination,receipt)
            if result['status']=='COMPLETED':
                graph=read(destination/'complete_oracle.json')
                OG=CompleteOracle(graph,Serialization(2))
                predictions=[dict(input=r['input'],label=OG(tuple(r['input'])).value) for r in validation]
                live=[json.loads(x) for x in (destination/'upstream_predictions.jsonl').read_text().splitlines()]
                if any(OG(tuple(r['input'])).value!=r['label'] for r in live):
                    raise ValueError('Exported DFA differs from live upstream predictions')
                scores=recovery(predictions,validation)
                # Store only integration validity, not comparative benchmark scores.
                record['independent_evaluation']=dict(status='PASS',validation_count=len(validation),
                    fail_support=scores['FAIL']['support'],pass_support=scores['PASS']['support'],
                    complete_grammar_graph_roundtrip_matches_live=True)
                create_json(destination/'held_out_predictions_INTEGRATION_ONLY.json',predictions)
        except Exception as exc:
            record['audit']=dict(status='FAIL',reason=str(exc),error_type=type(exc).__name__)
        reports.append(record)
    by_name={r['name']:r for r in reports}
    replay={}
    for a,b in [('clean','clean_repeat'),('noisy','noisy_repeat')]:
        passed=all(by_name[n]['audit']['status']=='PASS' for n in (a,b))
        hashes=['grammar_sha256','evidence_sha256','online_events_sha256']
        replay[a]=dict(status='PASS' if passed and all(by_name[a]['audit'][k]==by_name[b]['audit'][k] for k in hashes) else 'FAIL')
    complete=all(r['execution']['status']=='COMPLETED' and r['audit']['status']=='PASS' for r in reports[:4])
    timeout=by_name['forced_timeout']['execution']['status']=='TIMEOUT' and by_name['forced_timeout']['audit']['metrics'] is None
    noisy_verified=complete and by_name['noisy']['audit']['injected_mistakes']>0
    result=dict(status='PASS' if complete and timeout and noisy_verified and all(x['status']=='PASS' for x in replay.values()) else 'FAIL',
        scope='DEVELOPMENT_INTEGRATION_ONLY',subject=subject,executions=reports,deterministic_repeats=replay,
        timeout_is_unlabelled=timeout,online_corruption_observed=noisy_verified,
        trajectories_may_differ=True,new_reserved_final_units_executed=0)
    create_json(OUT/'full_grammar2fix_integration_test_report.json',result)
    print(json.dumps(result,indent=2))
    if result['status']!='PASS': raise SystemExit(1)


if __name__=='__main__':main()

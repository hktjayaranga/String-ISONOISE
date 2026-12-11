"""Re-evaluate unchanged completed graphs after correcting query-audit classification."""
import json
from pathlib import Path

from tools.expanded_v7.common import create_json, read, sha
from tools.expanded_v7.metrics import recovery
from .audit_run import ROOT, OUT
from .full_learning import audit


def main():
    from string_isonoise.grammar2fix.complete_oracle import CompleteOracle
    from string_isonoise.grammar2fix.serialization import Serialization
    path=OUT/'full_grammar2fix_integration_test_report.json'
    initial=read(path)
    create_json(OUT/'full_grammar_initial_audit_failure.json',initial)
    receipt=next(x for x in read(ROOT/'assessments/expanded-experiment-preparation-v7-20261104/provisional_package_manifests_200.json')['subjects'] if x['subject_identifier']=='lcs_length')
    validation=read(OUT/'independently_labelled_validation_before_learning.json')
    reports=[]
    raw_fingerprints={}
    for prior in initial['executions']:
        directory=Path(prior['output'])
        report={'name':prior['name'],'output':prior['output'],'execution':read(directory/'execution_receipt.json')}
        report['audit']=audit(directory,receipt)
        if report['execution']['status']=='COMPLETED':
            for name in ['complete_oracle.json','evidence.jsonl','online_noise.jsonl','actual_oracle_calls.jsonl']:
                raw_fingerprints[str(directory/name)]=sha(directory/name)
            OG=CompleteOracle(read(directory/'complete_oracle.json'),Serialization(2))
            live=[json.loads(x) for x in (directory/'upstream_predictions.jsonl').read_text().splitlines()]
            assert all(OG(tuple(r['input'])).value==r['label'] for r in live)
            pred=[dict(input=r['input'],label=OG(tuple(r['input'])).value) for r in validation]
            scores=recovery(pred,validation)
            report['independent_evaluation']={'status':'PASS','validation_count':len(validation),
                'fail_support':scores['FAIL']['support'],'pass_support':scores['PASS']['support'],
                'complete_grammar_graph_roundtrip_matches_live':True}
            create_json(directory/'held_out_predictions_INTEGRATION_ONLY.json',pred)
        reports.append(report)
    by={r['name']:r for r in reports};repeat={}
    for first,again in [('clean','clean_repeat'),('noisy','noisy_repeat')]:
        repeat[first]={'status':'PASS' if all(by[first]['audit'][k]==by[again]['audit'][k]
            for k in ['grammar_sha256','evidence_sha256','online_events_sha256']) else 'FAIL'}
    complete=all(r['audit']['status']=='PASS' for r in reports[:4])
    assert complete and all(r['status']=='PASS' for r in repeat.values())
    assert by['forced_timeout']['audit']['metrics'] is None
    result={'status':'PASS','scope':'DEVELOPMENT_INTEGRATION_ONLY','subject':'lcs_length',
        'executions':reports,'deterministic_repeats':repeat,'online_corruption_observed':by['noisy']['audit']['injected_mistakes']>0,
        'timeout_is_unlabelled':True,'new_reserved_final_units_executed':0,
        'audit_correction':'Initial audit incorrectly counted buggy-only grammar-extension probes as label-request executions. '
                           'The extra run_test call is in pinned QuixBugs_GE.py line 268. Raw runs were not regenerated or altered.',
        'initial_failed_audit':str(OUT/'full_grammar_initial_audit_failure.json'),
        'raw_run_fingerprints':raw_fingerprints,'trajectory_identity_required':False}
    # This is a new assessment report revision, not a historical scientific result rewrite.
    path.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k not in ['executions','raw_run_fingerprints']},indent=2))
    print([(r['name'],r['audit'].get('actual_learning_label_queries'),r['audit'].get('auxiliary_buggy_only_program_probes')) for r in reports])


if __name__=='__main__':main()

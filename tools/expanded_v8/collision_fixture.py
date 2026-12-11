"""Negative development fixture: stop before answering a held-out identity."""
from tools.expanded_v7.common import read, create_json
from .audit_run import ROOT, OUT
from .full_learning import export


def main():
    from string_isonoise.io import read_labels
    receipt = next(x for x in read(ROOT/'assessments/expanded-experiment-preparation-v7-20261104/provisional_package_manifests_200.json')['subjects'] if x['subject_identifier']=='lcs_length')
    source=OUT/'full_grammar_integration/clean'
    training={tuple(x) for x in receipt['training_inputs']}
    held={tuple(x) for x in receipt['validation_inputs']}
    candidate=next(x for x in read_labels(source/'evidence.jsonl') if x not in training|held)
    modified={**receipt, 'validation_inputs':receipt['validation_inputs']+[list(candidate)]}
    create_json(OUT/'collision_negative_fixture_plan.json',dict(scope='NEGATIVE_FIXTURE_NOT_NEW_VALIDATION_DATA',
        candidate=list(candidate), provenance=str(source/'evidence.jsonl'),
        purpose='Force a known development learning query into forbidden inputs; no label may be returned'))
    destination=OUT/'full_grammar_integration/intentional_collision'
    result=export(modified,destination,seed=17,noise_seed=13,online_rate=0,timeout=60,oracle_timeout=2)
    assert result['status']=='BLOCKED_VALIDATION_COLLISION'
    blocked=read(destination/'blocked_validation_query.json')
    assert tuple(blocked['input'])==candidate and blocked['label'] is None
    import json
    calls=[json.loads(x) for x in (destination/'actual_oracle_calls.jsonl').read_text().splitlines()]
    assert not any(tuple(x['input'])==candidate for x in calls)
    create_json(OUT/'validation_collision_guard_test.json',dict(status='PASS',scope='NEGATIVE_DEVELOPMENT_FIXTURE',
        execution=result, blocked_input=list(candidate), no_oracle_call_or_label_supplied=True,
        metrics=None, new_reserved_final_units_executed=0))
    print('PASS: collision stopped before any program or label request for forbidden input')


if __name__=='__main__':main()

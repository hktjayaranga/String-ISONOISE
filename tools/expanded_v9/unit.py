"""All four paired conditions on fixed evidence, with independent saved-data metrics."""
import json
from pathlib import Path
import time

from .common import create,append,digest,sha,configuration,oracle


def execute(settings):
    from string_isonoise.grammar2fix.evidence_loader import load_evidence
    from string_isonoise.core.trusted_set import general_inputs
    from string_isonoise.core.algorithm import string_isonoise
    from string_isonoise.core.detection_oracle import build_detection_oracle,detection_learner_metadata
    from string_isonoise.models import Label,LabelledTest
    from string_isonoise.io import evidence_rows,evidence_digest,json_value
    from string_isonoise.randomness import derive_seed,rng_for
    from string_isonoise.experiment.noise_injection import plan_noise,apply_manifest
    from string_isonoise.experiment.random_relabelling import random_relabelling
    from string_isonoise.evaluation.detection_metrics import predicted_noisy_set
    from string_isonoise.oracle.trusted_oracle import UnitDeadline
    from tools.expanded_v7.packaging import validate_generated_evidence,verify_mirror
    from tools.expanded_v7.metrics import report_unit,from_counts,query_yield
    from tools.expanded_v7.query_recording import audit_actual_queries
    from .schema import validate
    output=Path(settings['output']);start=time.monotonic()
    subject,receipt=settings['subject'],settings['receipt']
    verify_mirror(receipt)
    validate_generated_evidence(settings['evidence'],receipt)
    e=load_evidence(Path(settings['evidence']))
    val=settings['validation'];truth={tuple(x['input']):Label(x['label']) for x in val}
    if len(truth)!=len(val) or set(truth)&set(e.T):raise ValueError('Duplicated or leaked validation')
    for p,k in [('buggy_program_path','buggy_sha256'),('golden_program_path','golden_sha256')]:
        if sha(subject[p])!=subject[k]:raise ValueError('Source hash changed')
    seed,rate=settings['seed'],settings['rate']
    noise_seed=derive_seed(seed,'noise',evidence_digest(e.T),rate)
    manifest=plan_noise(e.T,e.context,subject=subject['subject_identifier'],run_id=e.metadata['run_id'],rate=rate,seed=noise_seed)
    noisy=apply_manifest(e.T,e.context,manifest)
    eligible=list(general_inputs(e.T,e.context));actual={x for x in noisy if noisy[x]!=e.T[x]}
    deadline=UnitDeadline(time.monotonic()+settings['unit_timeout'])
    backends={c:oracle(subject,receipt,settings['build'],deadline) for c in ['SISON','RND']}
    calls={c:[] for c in backends}
    def tracked(c):
        def HR(x):
            row=dict(input=list(x),status='STARTED');calls[c].append(row)
            append(output/(c+'_trusted_calls.jsonl'),dict(event='STARTED',**row))
            try:
                deadline.remaining();new=backends[c](x)
                row.update(status='LABELLED',label=new.value)
                if x not in e.T or new is not e.T[x]:raise ValueError('Trusted oracle disagrees with clean evidence')
                append(output/(c+'_trusted_calls.jsonl'),dict(event='RETURNED',**row))
                return new
            except BaseException as exc:
                row.update(status='UNLABELLED_EXECUTION',reason=type(exc).__name__)
                append(output/(c+'_trusted_calls.jsonl'),dict(event='ERROR',**row));raise
        return HR
    times={};before=time.monotonic()
    s=string_isonoise(dict(noisy),LabelledTest(e.context.f,Label.FAIL),22,30,tracked('SISON'),e.context,rng_for(seed,'sison'))
    times['SISON']=time.monotonic()-before;before=time.monotonic()
    r=random_relabelling(noisy,e.context,tracked('RND'),s.QR,rng_for(seed,'random'))
    times['RND']=time.monotonic()-before
    budget=audit_actual_queries(calls['SISON'],calls['RND'],reported_sison=s.QR,reported_rnd=r.QR,eligible=list(eligible))
    suites=dict(NC=dict(noisy),RND=r.T,SISON=s.T,FULL=dict(e.T))
    predictions={}
    for c,T in suites.items():
        deadline.remaining();t=time.monotonic()
        OD=build_detection_oracle(T,e.context)
        predictions[c]=[dict(input=list(x),label=OD(x).value) for x in sorted(truth)]
        times[c]=times.get(c,0)+time.monotonic()-t
    predicted=list(predicted_noisy_set(s,'union_suspicious'))
    bundle=dict(status='COMPLETED',clean_training=evidence_rows(e.T),validation=val,
        context=dict(f=list(e.context.f),fmin=e.context.fmin,allowed_characters=e.metadata.get('allowed_characters')),
        corruption_manifest=json_value(manifest),eligible=[list(x) for x in eligible],
        predicted_noisy=[list(x) for x in predicted],queries={c:[x['input'] for x in calls[c]] for c in calls},
        conditions={c:evidence_rows(T) for c,T in suites.items()},validation_predictions=predictions)
    measured=report_unit(bundle)
    create(output/'raw_evidence_bundle.json',bundle)
    create(output/'trace.json',json_value(s.trace))
    directions={d:{x for x in actual if e.T[x].value==old} for d,old in [('FAIL_TO_PASS','Fail'),('PASS_TO_FAIL','Pass')]}
    directions_metrics={}
    for d,positive in directions.items():
        # Direction strata are defined by CLEAN truth, including false-positive opportunities.
        old='Fail' if d=='FAIL_TO_PASS' else 'Pass'
        universe={x for x in eligible if e.T[x].value==old};selected=set(predicted)&universe
        directions_metrics[d]=from_counts(len(selected&positive),len(selected-positive),len(positive-selected),
            support=len(positive),predicted_count=len(selected),total=len(universe))
    result=dict(schema_version=9,scope=settings['scope'],unit_id=settings['unit_id'],
        subject_id=subject['subject_identifier'],family=subject['benchmark_family'],configuration=configuration(subject),
        source_sha256=subject['buggy_sha256'],reference_sha256=subject['golden_sha256'],suite_sha256=subject['original_suite_sha256'],
        requested_rate=rate,mutable_count=len(eligible),flipped_count=len(actual),realized_fraction=len(actual)/len(eligible),
        flip_directions={d:len(xs) for d,xs in directions.items()},seed=seed,noise_seed=noise_seed,
        evidence_sha256=evidence_digest(e.T),validation_sha256=digest(val),algorithm_sha256=settings['algorithm_sha256'],
        environment_sha256=settings['environment_sha256'],status='COMPLETED',runtime_seconds=time.monotonic()-start,
        N=30,D=22,conditions={},direction_detection=directions_metrics,
        raw_evidence=dict(path=str(output/'raw_evidence_bundle.json'),sha256=sha(output/'raw_evidence_bundle.json')),
        query_budget=budget,detector=detection_learner_metadata(),failure_reason=None)
    for c in suites:
        count=s.QR if c=='SISON' else r.QR if c=='RND' else None if c=='FULL' else 0
        confirmed=len(s.C) if c=='SISON' else len(r.C) if c=='RND' else None
        qinputs={tuple(x['input']) for x in calls.get(c,[])}
        result['conditions'][c]=dict(name=c,status='COMPLETED',actual_trusted_queries=count,
            confirmed_noisy=confirmed,corrected_noisy=sum(suites[c][x]==e.T[x] for x in actual) if c!='NC' else 0,
            detection=measured['detection'] if c=='SISON' else None,
            detection_reason=None if c=='SISON' else 'CONDITION_DOES_NOT_PERFORM_DETECTION',
            selection_yield=query_yield(count, len(qinputs&actual)) if c in ('SISON','RND') else None,
            recovery=measured['recovery'][c],validation_count=len(truth),runtime_seconds=times[c],failure_reason=None,
            reference_cost_policy='OFFLINE_CLEAN_REFERENCE_NOT_COST_FREE_HUMAN_INTERVENTION' if c=='FULL' else None)
        create(output/(c+'.condition.json'),dict(summary=result['conditions'][c],training=bundle['conditions'][c],
            validation_predictions=predictions[c],raw_evidence=result['raw_evidence']))
    validate(result,raw=bundle)
    create(output/'result.json',result)
    return result

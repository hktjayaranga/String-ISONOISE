"""Bounded per-subject engineering smoke; never final experimental allocation."""
import argparse
from concurrent.futures import ThreadPoolExecutor,as_completed
import json
from pathlib import Path
import sys
import time
import traceback

from .common import *


def worker(request):
    worker_limits(240)
    from tools.expanded_v7.packaging import prepare_subject,source_input,generate_disposable,validate_generated_evidence
    from string_isonoise.models import Label
    from string_isonoise.oracle.trusted_oracle import UnitDeadline
    settings=read(request);subject,split=settings['subject'],settings['split'];out=Path(settings['output'])
    report=dict(subject_id=subject['subject_identifier'],family=subject['benchmark_family'],status='FAIL',
        engineering_status='FAIL',scope='DISPOSABLE_NONFINAL_SMOKE',stages={},output=str(out),
        policy_status='BLOCKED_PENDING_APPROVAL',failure_reason=None)
    stage='source_split'
    try:
        from .packaging import prepare,generate
        receipt=prepare(subject,split,out/'source_mirror');report['stages'][stage]='PASS'
        create(out/'receipt.json',receipt)
        from string_isonoise.oracle.c_trusted_oracle import build_c_subject,resolve_c_subject,c_test_cases
        if subject['benchmark_family']!='QuixBugs':
            spec=resolve_c_subject(family_type(subject),receipt['mirror_root'],subject['subject_identifier'],
                build_root=out/'build',require_binaries=False,kill_grace_seconds=2)
            build_c_subject(spec,timeout_seconds=20)
            original_spec=resolve_c_subject(family_type(subject),receipt['original_root'],subject['subject_identifier'],
                build_root=out/'original_build',require_binaries=False,kill_grace_seconds=2)
            build_c_subject(original_spec,timeout_seconds=20)
            original=[tuple(x[0]) for x in c_test_cases(original_spec)]
        else:
            rows=[json.loads(x) for x in Path(subject['original_test_suite_path']).read_text().splitlines()]
            original=[tuple(x[0]) if isinstance(x[0],list) else (x[0],) for x in rows]
        report['stages']['compiler_runtime']='PASS'
        # Original inputs and proposed heldouts all attempted, without inferring labels for errors.
        stage='original_and_proposed_inputs'
        deadline=UnitDeadline(time.monotonic()+180)
        backend=oracle(subject,receipt,out/'build',deadline,timeout=2)
        proposals={source_input(x):x['label'].upper() for x in split['training']+split['validation']}
        inputs=list(dict.fromkeys(original+list(proposals)));errors=[];classes=set()
        for value in inputs:
            try:
                label=backend(value).value;classes.add(label)
                row=dict(input=list(value),status='LABELLED',label=label,
                    original=value in original,proposed=value in proposals)
                if value in proposals and label.upper()!=proposals[value]:
                    row['status']='LABEL_DISAGREEMENT';errors.append(row)
            except Exception as exc:
                row=dict(input=list(value),status='UNLABELLED_EXECUTION',label=None,
                    error_type=type(exc).__name__,reason=str(exc),original=value in original,proposed=value in proposals)
                errors.append(row)
            append(out/'original_and_proposed_probe.jsonl',row)
        report['stages'][stage]='PASS' if not errors else 'FAIL'
        report['original_distinct_inputs']=len(set(original));report['all_distinct_inputs_probed']=len(inputs)
        report['execution_errors']=errors;report['semantic_classes']=sorted(classes)
        if classes!={'Pass','Fail'}:raise ValueError('Both genuine semantic classes not established')
        # Continue independent stages even when excluded slow original cases are unlabelled.
        if any(x.get('proposed') for x in errors):raise ValueError('Proposed train/validation labels not reliably executable')
        stage='fresh_clean_generation'
        result=generate(receipt,out/'fresh_clean')
        if result.get('status')!='PASS':raise RuntimeError('Clean generation '+str(result))
        check=validate_generated_evidence(out/'fresh_clean',receipt)
        report['stages'][stage]='PASS';report['clean_check']=check
        from string_isonoise.grammar2fix.evidence_loader import load_evidence
        from tools.expanded_v7.noise import audit_evidence
        stage='noise_replay'
        replay=audit_evidence(load_evidence(out/'fresh_clean'),subject=subject['subject_identifier'],seeds=[101*i for i in range(1,31)])
        create(out/'all_90_noise_manifests_replay.json',replay);report['stages'][stage]='PASS'
        validation=[dict(input=list(source_input(x)),label=Label.PASS.value if x['label'].upper()=='PASS' else Label.FAIL.value) for x in split['validation']]
        create(out/'validation.json',validation)
        unit=dict(subject=subject,receipt=receipt,evidence=str(out/'fresh_clean'),validation=validation,build=str(out/'build'),
            unit_id=digest(['DISPOSABLE_NONFINAL_SMOKE',subject['benchmark_family'],subject['subject_identifier'],7601,.1]),
            scope='DISPOSABLE_NONFINAL_SMOKE',seed=7601,rate=.1,unit_timeout=60,
            algorithm_sha256=settings['algorithm_sha256'],environment_sha256=settings['environment_sha256'],output=str(out/'conditions'))
        stage='four_conditions';create(out/'unit_request.json',unit)
        from .controller import perform
        result=perform(unit,timeout=65)
        create(out/'conditions_execution.json',result)
        if result['status']!='COMPLETED':raise RuntimeError('Conditions '+result['status'])
        from .schema import validate
        validate(read(out/'conditions/result.json'))
        report['stages'][stage]='PASS';report['stages']['query_budget']='PASS';report['stages']['metrics_serialization']='PASS'
        report['engineering_status']='PASS_WITH_ORIGINAL_UNLABELLED_CASES' if errors else 'PASS'
        report['status']='BLOCKED_PENDING_APPROVAL'
    except Exception as exc:
        report['failure_reason']=dict(stage=stage,error_type=type(exc).__name__,reason=str(exc))
        report['stages'][stage]='FAIL';(out/'failure_traceback.log').write_text(traceback.format_exc())
    finally:
        create(out/'compatibility.json',report)
    print(json.dumps({k:v for k,v in report.items() if k not in ('execution_errors',)}),flush=True)


def one(index,subject,split,algorithm,environment):
    out=OUT/'subject_smokes'/f'{index:03d}';out.mkdir(parents=True,exist_ok=False)
    request=dict(subject=subject,split=split,output=str(out),algorithm_sha256=algorithm,environment_sha256=environment)
    create(out/'request.json',request)
    execution=run([sys.executable,'-m','tools.expanded_v9.compatibility','--worker',str(out/'request.json')],out/'smoke.log',240)
    create(out/'execution.json',execution)
    if not (out/'compatibility.json').is_file():
        create(out/'compatibility.json',dict(subject_id=subject['subject_identifier'],family=subject['benchmark_family'],status='FAIL',
            engineering_status='INCOMPLETE',policy_status='BLOCKED_PENDING_APPROVAL',stages={},output=str(out),
            failure_reason=dict(stage='supervised_smoke',reason=execution['status'])))
    return read(out/'compatibility.json')


def main():
    p=argparse.ArgumentParser();p.add_argument('--worker');args=p.parse_args()
    if args.worker:return worker(args.worker)
    cohort=read(COHORT)['subjects'];splits=read(SPLIT)['subjects'];mapping={(x['benchmark_family'],x['subject_identifier']):x for x in splits}
    algorithm=digest({str(p.relative_to(ROOT)):sha(p) for p in sorted((ROOT/'src').rglob('*.py'))})
    environment=digest(dict(python=sys.version,executable=sys.executable))
    create(OUT/'compatibility_plan_before_execution.json',dict(scope='DISPOSABLE_NONFINAL_SMOKE',count=200,cohort_sha256=sha(COHORT),
        split_sha256=sha(SPLIT),concurrency=3,whole_subject_seconds=240,clean_generation_seconds=60,condition_seconds=60,
        seed=7601,rate=.1,N=30,D=22,policy_approval=False,algorithm_sha256=algorithm,environment_sha256=environment,
        scope_limit='One non-final four-condition smoke per identity; not all rates/repetitions or final limits'))
    results=[]
    with ThreadPoolExecutor(max_workers=3) as pool:
        futures=[pool.submit(one,i,s,mapping[s['benchmark_family'],s['subject_identifier']],algorithm,environment) for i,s in enumerate(cohort)]
        for f in as_completed(futures):
            r=f.result();results.append(r);append(OUT/'compatibility_progress.jsonl',r)
            print(len(results),r['family'],r['subject_id'],r['status'],r.get('failure_reason'),flush=True)
    results.sort(key=lambda x:(x['family'],x['subject_id']))
    create(OUT/'compatibility_matrix_200.json',dict(subjects=results))
    import csv
    with (OUT/'compatibility_matrix_200.csv').open('x') as f:
        w=csv.DictWriter(f,fieldnames=['family','subject_id','status','engineering_status','policy_status','output','failure_reason']);w.writeheader()
        for r in results:w.writerow({k:json.dumps(r[k]) if isinstance(r.get(k),dict) else r.get(k) for k in w.fieldnames})


if __name__=='__main__':main()

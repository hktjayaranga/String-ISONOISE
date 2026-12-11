"""Bounded clean screening, with final-subject access gated by an approved policy.

Uses existing evidence/benchmark/learner adapters. No injected noise, neighbour
generation, relabelling, tuning or complete Grammar2Fix learning occurs here.
"""
import argparse
from collections import Counter
import csv
import fcntl
import json
import math
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import traceback

from ..core.trusted_set import general_inputs, trusted_inputs
from ..evaluation.clean_validation import validate_clean, validate_acceptance_config
from ..exceptions import (ConfigurationError, InvalidEvidence, RepresentationError,
                          UnsuitableValidation, UpstreamError, OracleExecutionTimeout)
from ..experiment.runner import load_training, load_unit, source_identity
from ..grammar2fix.dfa_adapter import verify_upstream
from ..io import read_json, write_jsonl, evidence_rows, evidence_digest
from ..models import Label
from ..oracle.c_trusted_oracle import CProgramTrustedOracle, resolve_c_subject
from ..oracle.trusted_oracle import QuixBugsOracle
from ..runtime_environment import current_environment
from ..stage4.common import atomic, digest, fingerprint, hashes, now
from ..stage4.verification import raw_label
from .allocation import load_allocation
from .handoff import read_handoff, require, subject_key, verify_entry


def assess(T, context, validation, criteria=None):
    """Pure assessment; suitability takes precedence over learner rejection."""
    counts = Counter(y.value for y in T.values())
    result = dict(training_size=len(T), training_labels=dict(counts), one_class_training=len(counts)==1,
                  validation_candidates=len(validation), overlap_removed=len(set(validation) & set(T)),
                  acceptance_policy=criteria, policy_pending=criteria is None,
                  protected_inputs=[list(x) for x in sorted(trusted_inputs(T, context))],
                  noise_eligible_count=len(general_inputs(T, context)), accepted=None)
    remaining = {x:y for x,y in validation.items() if x not in T}
    result.update(validation_size=len(remaining), validation_support=dict(Counter(y.value for y in remaining.values())))
    before = evidence_digest(T)
    try:
        gate, suite = validate_clean(T, context, validation, criteria, final=criteria is not None)
    except UnsuitableValidation as exc:
        result.update(outcome='INSUFFICIENT_VALIDATION', reason=str(exc))
        return result
    require(evidence_digest(T)==before and not set(suite)&set(T), 'Training/validation isolation violated')
    metrics=gate['metrics']
    result.update(metrics=metrics, predicted_class_counts={k:metrics[k]['tp']+metrics[k]['fp'] for k in ('Pass','Fail')},
                  one_class_collapse=metrics['one_class_collapse'], reasons=gate['reasons'])
    if result['one_class_training']:
        outcome='ONE_CLASS_TRAINING'
    elif metrics['one_class_collapse']:
        outcome='ONE_CLASS_COLLAPSE'
    elif not gate['accepted']:
        outcome='CLEAN_F1_BELOW_THRESHOLD'
    elif criteria is None:
        outcome='DEVELOPMENT_METRICS_RECORDED'
    else:
        outcome='CLEAN_VALIDATION_ACCEPTED'
    result.update(outcome=outcome, accepted=gate['accepted'] if criteria is not None else None,
                  operational_noncollapse=not metrics['one_class_collapse'])
    return result


def screen_one(request, output):
    output=Path(output); entry=request['entry']; settings=entry['settings']
    started=time.perf_counter()
    result=dict(subject_key=subject_key(entry), benchmark=entry['benchmark'], subject_id=entry['subject_id'],
                allocation=request['allocation'], started=now(), phase='handoff', accepted=None)
    def phase(value):
        result['phase']=value
        atomic(output/'progress.json', result)
    try:
        admission=verify_entry(entry,request['campaign_identity'])
        result.update(training_labels=admission['training_labels'], one_class_training=admission['one_class_training'])
        phase('validation')
        evidence,context,validation=load_unit(settings)
        # load_unit uses the verified benchmark suite and trusted oracle. A second
        # independent raw check detects exceptions/nondeterministic outputs too.
        suite={x:y for x,y in validation.items() if x not in evidence.T}
        write_jsonl(output/'validation-candidates.jsonl',evidence_rows(validation))
        write_jsonl(output/'held-out.jsonl',evidence_rows(suite))
        family=settings['benchmark_type']
        if family=='QuixBugs':
            oracle=QuixBugsOracle(Path(settings['benchmark']),settings['subject'],
                                 timeout_seconds=settings['oracle_execution_timeout_seconds'])
        else:
            spec=resolve_c_subject(family,Path(settings['benchmark']),settings['subject'],build_root=settings['c_build_root'],
                                   kill_grace_seconds=settings.get('c_kill_grace_seconds', 0.1))
            oracle=CProgramTrustedOracle(spec,timeout_seconds=settings['oracle_execution_timeout_seconds'])
        for x,label in sorted(suite.items()):
            if raw_label(oracle,x,family,repeats=2)!=label:
                raise UpstreamError(f'Independent held-out trusted label mismatch: {x!r}')
        result['trusted_validation']=dict(held_out_labels_checked=len(suite), raw_repeats=2,
                                         benchmark_identity=entry['source_reference_identity'],
                                         oracle_timeout_seconds=settings['oracle_execution_timeout_seconds'],
                                         c_kill_grace_seconds=settings.get('c_kill_grace_seconds') if family!='QuixBugs' else None)
        phase('clean_learner')
        result.update(assess(evidence.T,context,validation,request['criteria']))
        result['training_sha256']=evidence_digest(evidence.T)
        # Recheck source/build/evidence after the run without additional queries.
        load_training(settings)
    except (FileNotFoundError,ConfigurationError,InvalidEvidence,RepresentationError,ValueError) as exc:
        result.update(outcome=('BENCHMARK_UNAVAILABLE' if isinstance(exc,FileNotFoundError) else 'HANDOFF_INVALID')
                      if result['phase']=='handoff' else 'VALIDATION_EXECUTION_FAILED', reason=f'{type(exc).__name__}: {exc}')
        traceback.print_exc()
    except (UpstreamError,OracleExecutionTimeout) as exc:
        result.update(outcome='VALIDATION_EXECUTION_FAILED',reason=f'{type(exc).__name__}: {exc}')
        if isinstance(exc,OracleExecutionTimeout):result['timeout']=exc.as_record()
        traceback.print_exc()
    except Exception as exc:
        # Worker boundary: retain unexpected defects distinctly, never fake labels.
        result.update(outcome='INTERNAL_ERROR',reason=f'{type(exc).__name__}: {exc}')
        traceback.print_exc()
    if result['outcome'] in {'HANDOFF_INVALID','BENCHMARK_UNAVAILABLE','VALIDATION_EXECUTION_FAILED','INTERNAL_ERROR'}:
        result['accepted']=None
        if 'metrics' in result:
            result['invalidated_metrics']=result.pop('metrics')
    result.update(completed=now(),runtime_seconds=time.perf_counter()-started)
    atomic(output/'result.json',result)
    return result


def policy_for(path, allocation_path):
    if path is None:return None
    path=Path(path); policy=read_json(path)
    require(read_json(path.parent/'receipt.json')['policy_sha256']==digest(path),'Clean policy hash mismatch')
    require(policy['status']=='FROZEN_APPROVED_CLEAN_POLICY' and policy['approval']['approved_by']=='researcher'
            and bool(policy['approval']['statement']), 'Explicit clean-policy approval required')
    require(policy['allocation_sha256']==digest(allocation_path),'Policy belongs to another allocation')
    require(policy['source_sha256']==source_identity(),'Screening implementation changed after policy freeze')
    validate_acceptance_config(policy['criteria'],final=True)
    return policy['criteria']


def bounded_screen(request, output, timeout):
    atomic(output/'request.json',request)
    env=dict(os.environ,PYTHONHASHSEED=str(request['entry']['settings']['seed']),PYTHONDONTWRITEBYTECODE='1')
    command=[sys.executable,'-m','string_isonoise.stage5.screening','worker','--request',str(output/'request.json')]
    with (output/'execution.log').open('w') as log:
        process=subprocess.Popen(command,stdout=log,stderr=subprocess.STDOUT,env=env,start_new_session=True)
        expired=False
        try:
            try:code=process.wait(timeout=timeout)
            except subprocess.TimeoutExpired:expired=True;code=None
        finally:
            try:os.killpg(process.pid,signal.SIGKILL)
            except ProcessLookupError:pass
            process.wait()
    if expired or code!=0 or not (output/'result.json').exists():
        prior=read_json(output/'progress.json') if (output/'progress.json').exists() else {}
        atomic(output/'result.json',dict(prior,subject_key=subject_key(request['entry']),
               benchmark=request['entry']['benchmark'],subject_id=request['entry']['subject_id'],
               allocation=request['allocation'],outcome='VALIDATION_EXECUTION_FAILED' if expired else 'INTERNAL_ERROR',
               reason=f'Screening worker deadline {timeout}s' if expired else f'Screening worker exit {code}',
               timeout=expired,accepted=None,completed=now()))
    return read_json(output/'result.json')


def attempt_hashes(path):
    return {k:v for k,v in hashes(path).items() if k!='completion.json'}


def completed_attempt(path, identity):
    receipt=read_json(path/'completion.json')
    require(receipt['identity']==identity and receipt['artifacts']==attempt_hashes(path),'Screening attempt hash mismatch')
    return read_json(path/'result.json')


def revalidate_cached(request):
    """A receipt does not authorize reuse after benchmark or executable drift."""
    verify_entry(request['entry'],request['campaign_identity'])


def summary(output, *, write=True, revalidate=False):
    manifest=read_json(output/'manifest.json'); records=[]
    require(fingerprint(manifest['configuration'])==manifest['identity'], 'Screening manifest identity mismatch')
    require(fingerprint(manifest['allocation_subjects'])==manifest['configuration']['allocation_subjects_sha256'],
            'Screening manifest allocation changed')
    for row in manifest['allocation_subjects']:
        directory=output/'subjects'/fingerprint(row['subject_key'])[:24]/'attempts'
        attempts=sorted(directory.glob('*'))
        result=None
        if attempts and (attempts[-1]/'completion.json').exists():
            result=completed_attempt(attempts[-1],manifest['identity'])
            require(result['subject_key']==row['subject_key'],'Result subject mismatch')
            if revalidate and result['outcome'] not in {'HANDOFF_INVALID','BENCHMARK_UNAVAILABLE','INTERNAL_ERROR'}:
                revalidate_cached(read_json(attempts[-1]/'request.json'))
        if result is None:
            result=dict(subject_key=row['subject_key'],benchmark=row['benchmark'],subject_id=row['subject_id'],
                        allocation=row['allocation'],outcome='INTERRUPTED' if attempts else 'NOT_SCREENED',accepted=None)
        records.append(dict(result,attempt=str(attempts[-1]) if attempts else None))
    report=dict(total=len(records),counts=dict(Counter(r['outcome'] for r in records)),subjects=records,
                by_benchmark={b:dict(Counter(r['outcome'] for r in records if r['benchmark']==b))
                              for b in sorted({r['benchmark'] for r in records})},
                final_performance_evaluated=any(r['allocation']=='reserved_final' and r['outcome']!='NOT_SCREENED' for r in records))
    if write:
        atomic(output/'summary.json',report)
        with (output/'summary.csv').open('w',newline='') as stream:
            writer=csv.DictWriter(stream,fieldnames=['subject_key','benchmark','allocation','outcome','reason','attempt'])
            writer.writeheader();writer.writerows({k:r.get(k) for k in writer.fieldnames} for r in records)
    return report


def run(handoff_path, allocation_path, output, *, group='development', policy=None,
        timeout=180, resume=False, retry_failed=False):
    require(type(timeout) in (int,float) and math.isfinite(timeout) and timeout>0,'Finite positive screening bound required')
    require(group in {'development','reserved_final','all'},'Unknown screening group')
    allocation=load_allocation(allocation_path,handoff_path)
    criteria=policy_for(policy,allocation_path)
    require(group=='development' or criteria is not None,'Final-subject screening requires an approved frozen clean policy')
    verify_upstream()
    entries={subject_key(e):e for e in read_handoff(handoff_path)}
    rows=allocation['proposal']['subjects']
    identity_data=dict(handoff_sha256=digest(handoff_path),allocation_sha256=digest(allocation_path),
                       allocation_subjects_sha256=fingerprint(rows),
                       group=group,policy_sha256=digest(policy) if policy else None,criteria=criteria,
                       timeout_seconds=timeout,source_sha256=source_identity(),environment=current_environment(),
                       validation_protocol='existing_benchmark_suite; exact_overlap_removal; heldout_raw_repeat2; no_generated_inputs')
    identity=fingerprint(identity_data)
    output=Path(output).resolve()
    for entry in entries.values():
        require(not output.is_relative_to(Path(entry['evidence']).parent.resolve()),'Output must not modify Stage 4 attempts')
    output.mkdir(parents=True,exist_ok=True)
    with (output/'.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if (output/'manifest.json').exists():
            require(resume and read_json(output/'manifest.json')['identity']==identity,'Use a fresh output or matching resume')
            summary(output,write=False)
        else:
            require(set(p.name for p in output.iterdir())=={'.lock'},'Output must be empty')
            atomic(output/'manifest.json',dict(identity=identity,configuration=identity_data,
                     allocation_subjects=rows,started=now(),source_handoff=str(Path(handoff_path).resolve())))
        selected=[r for r in rows if group=='all' or r['allocation']==group]
        for i,row in enumerate(selected,1):
            parent=output/'subjects'/fingerprint(row['subject_key'])[:24]/'attempts'
            parent.mkdir(parents=True,exist_ok=True)
            attempts=sorted(parent.iterdir())
            old=completed_attempt(attempts[-1],identity) if attempts and (attempts[-1]/'completion.json').exists() else None
            failures={'HANDOFF_INVALID','BENCHMARK_UNAVAILABLE','VALIDATION_EXECUTION_FAILED','INTERNAL_ERROR'}
            if old and (not retry_failed or old['outcome'] not in failures):
                if old['outcome'] not in {'HANDOFF_INVALID','BENCHMARK_UNAVAILABLE','INTERNAL_ERROR'}:
                    revalidate_cached(read_json(attempts[-1]/'request.json'))
                print(f'{i}/{len(selected)} {row["subject_key"]} REUSED {old["outcome"]}',flush=True)
                continue
            attempt=parent/f'{len(attempts)+1:04d}';attempt.mkdir()
            entry=entries[row['subject_key']]
            campaign_identity=read_json(Path(entry['completion_manifest']))['campaign_identity']
            request=dict(entry=entry,allocation=row['allocation'],criteria=criteria,campaign_identity=campaign_identity,
                         retry_reason='explicit_retry_failed' if old else 'recover_partial_attempt' if attempts else 'first_attempt')
            result=bounded_screen(request,attempt,timeout)
            atomic(attempt/'completion.json',dict(identity=identity,artifacts=attempt_hashes(attempt)))
            print(f'{i}/{len(selected)} {row["subject_key"]} {result["outcome"]}',flush=True)
            summary(output)
        return summary(output)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    subs=parser.add_subparsers(dest='command',required=True)
    p=subs.add_parser('run');p.add_argument('--handoff',type=Path,required=True)
    p.add_argument('--allocation',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--group',choices=['development','reserved_final','all'],default='development')
    p.add_argument('--policy',type=Path);p.add_argument('--timeout-seconds',type=float,required=True)
    p.add_argument('--resume',action='store_true');p.add_argument('--retry-failed',action='store_true')
    p=subs.add_parser('worker');p.add_argument('--request',type=Path,required=True)
    for name in ('summary','check'):
        p=subs.add_parser(name);p.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    if args.command=='worker':screen_one(read_json(args.request),args.request.parent);return
    if args.command=='run':
        result=run(args.handoff,args.allocation,args.output,group=args.group,policy=args.policy,
                   timeout=args.timeout_seconds,resume=args.resume,retry_failed=args.retry_failed)
    else:
        with (args.output/'.lock').open() as lock:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            result=summary(args.output,write=args.command!='check',revalidate=args.command=='check')
    print(json.dumps({k:v for k,v in result.items() if k!='subjects'},indent=2))


if __name__=='__main__':main()

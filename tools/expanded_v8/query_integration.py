"""Real frozen-algorithm development smoke plus explicit accounting seam fixtures."""
import argparse
import json
import os
from pathlib import Path
from random import Random
import signal
import subprocess
import sys

from tools.expanded_v7.common import create_json, read
from tools.expanded_v7.query_recording import RecordingOracle, audit_actual_queries
from .audit_run import ROOT, OUT


def actual_worker():
    from string_isonoise.grammar2fix.evidence_loader import load_evidence
    from string_isonoise.core.algorithm import string_isonoise
    from string_isonoise.core.trusted_set import general_inputs
    from string_isonoise.experiment.random_relabelling import random_relabelling
    from string_isonoise.experiment.noise_injection import plan_noise, apply_manifest
    from string_isonoise.models import Label, LabelledTest
    from string_isonoise.io import evidence_digest
    from string_isonoise.randomness import derive_seed, rng_for
    from tools.expanded_v7.bounded_quix import StrictQuixOracle
    v7=ROOT/'assessments/expanded-experiment-preparation-v7-20261104'
    subject=next(x for x in read(v7/'exact_cohort_manifest_PROPOSED.json')['subjects'] if x['subject_identifier']=='lcs_length')
    e=load_evidence(Path(subject['clean_evidence_path']))
    m=plan_noise(e.T,e.context,subject='lcs_length',run_id=e.metadata['run_id'],rate=.2,
                 seed=derive_seed(101,'noise',evidence_digest(e.T),.2))
    noisy=apply_manifest(e.T,e.context,m)
    benchmark=Path(subject['buggy_program_path']).parents[1]
    backends=[StrictQuixOracle(benchmark,'lcs_length',timeout_seconds=2) for _ in range(2)]
    sHR,rHR=[RecordingOracle(b) for b in backends]
    try:
        s=string_isonoise(dict(noisy),LabelledTest(e.context.f,Label.FAIL),22,30,sHR,e.context,rng_for(101,'sison'))
        r=random_relabelling(noisy,e.context,rHR,s.QR,rng_for(101,'random'))
        check=audit_actual_queries(sHR.calls,rHR.calls,reported_sison=s.QR,reported_rnd=r.QR,
                                  eligible=list(general_inputs(e.T,e.context)))
        assert len(s.V)==s.QR
        assert len(backends[0].records)==2*s.QR and len(backends[1].records)==2*r.QR
        row=dict(status='PASS',scope='DEVELOPMENT_FROZEN_ALGORITHM_INTEGRATION',subject='lcs_length',
                 N=30,D=22,seed=101,requested_noise=.2,budget_check=check,
                 actual_sison_calls=sHR.calls,actual_rnd_calls=rHR.calls,verified_cache_count=len(s.V),
                 sison_cache_hit_decisions=sum(d.get('cache_hit',False) for t in s.trace for d in t.decisions),
                 physical_program_executions=[len(b.records) for b in backends],
                 same_corrupted_evidence=True,protected_seed_unchanged=s.T[e.context.f] is Label.FAIL,
                 new_reserved_final_units_executed=0)
    except Exception as exc:
        row=dict(status='INCOMPLETE',scope='DEVELOPMENT_FROZEN_ALGORITHM_INTEGRATION',
                 reason=str(exc),error_type=type(exc).__name__,actual_sison_calls=sHR.calls,
                 actual_rnd_calls=rHR.calls,paired_metrics=None)
    create_json(OUT/'actual_frozen_query_smoke.json',row)


def accounting_fixtures():
    from string_isonoise.core.algorithm import string_isonoise
    from string_isonoise.core.context import Grammar2FixContext
    from string_isonoise.experiment.random_relabelling import random_relabelling
    from string_isonoise.models import Label, LabelledTest
    from string_isonoise.exceptions import OracleExecutionTimeout
    context=Grammar2FixContext.from_input(('aa',),'a')
    noisy={('aa',):Label.FAIL,('a',):Label.FAIL,('b',):Label.PASS,('c',):Label.FAIL}
    truth={**noisy,('b',):Label.FAIL,('c',):Label.PASS}
    learner=lambda T,c: lambda x: Label.FAIL
    score=lambda t,*args,**kwargs:3 if t.input==('b',) else 2
    sHR=RecordingOracle(lambda x:truth[x]); rHR=RecordingOracle(lambda x:truth[x])
    s=string_isonoise(dict(noisy),LabelledTest(context.f,Label.FAIL),0,3,sHR,context,Random(0),learner=learner,disagreement=score)
    r=random_relabelling(noisy,context,rHR,s.QR,Random(1))
    budget=audit_actual_queries(sHR.calls,rHR.calls,reported_sison=s.QR,reported_rnd=r.QR,eligible=[['b'],['c']])
    hits=sum(d.get('cache_hit',False) for t in s.trace for d in t.decisions)
    assert s.QR==len(s.V)==len(sHR.calls)==2 and hits>0 and r.QR==2
    no_calls=RecordingOracle(lambda x:(_ for _ in ()).throw(AssertionError('Unexpected query')))
    z=string_isonoise(dict(noisy),LabelledTest(context.f,Label.FAIL),0,1,no_calls,context,Random(0),
                     learner=learner,disagreement=lambda *a,**k:0)
    zr=random_relabelling(noisy,context,no_calls,z.QR,Random(1))
    assert z.QR==zr.QR==0 and not no_calls.calls
    failing=RecordingOracle(lambda x:(_ for _ in ()).throw(OracleExecutionTimeout('fixture','buggy',x,2)))
    try:
        string_isonoise(dict(noisy),LabelledTest(context.f,Label.FAIL),0,3,failing,context,Random(0),learner=learner,disagreement=score)
    except OracleExecutionTimeout:
        incomplete=dict(status='INCOMPLETE',reported_QR=None,attempted_calls=len(failing.calls),
                        completed_calls=sum(x['status']=='LABELLED' for x in failing.calls),
                        RND='NOT_RUN',paired_metrics=None)
    else:raise AssertionError('Timeout was not propagated')
    try:
        audit_actual_queries(failing.calls,[],reported_sison=0,reported_rnd=0,eligible=[['b'],['c']])
    except ValueError: pass
    else:raise AssertionError('Incomplete comparison accepted')
    return dict(status='PASS',scope='SCRIPTED_SCORING_SEAMS_ACCOUNTING_ONLY_NOT_PERFORMANCE',
                cache=dict(actual_calls=2,cache_hits=hits,budget_check=budget),
                zero=dict(sison_queries=0,rnd_queries=0,actual_calls=0),incomplete=incomplete)


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--worker',action='store_true');args=parser.parse_args()
    if args.worker:return actual_worker()
    create_json(OUT/'query_integration_plan_before_execution.json',dict(scope='DISPOSABLE_NONFINAL',
                subject='lcs_length',designation='config/subjects.yaml pilot_subjects',
                N=30,D=22,base_seed=101,requested_rate=.2,whole_timeout_seconds=60,
                direct_oracle_timeout_seconds=2,accounting_seams='scripted fixture; no model-performance claim'))
    env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1')
    env['PYTHONPATH']=str(ROOT/'src')+os.pathsep+str(ROOT)+os.pathsep+env.get('PYTHONPATH','')
    with (OUT/'query_integration_worker.log').open('wb') as stream:
        child=subprocess.Popen([sys.executable,'-m','tools.expanded_v8.query_integration','--worker'],
                               env=env,stdout=stream,stderr=stream,start_new_session=True)
        try:
            child.wait(timeout=60)
            completed=child.returncode==0
        except subprocess.TimeoutExpired:completed=False
        finally:
            try:os.killpg(child.pid,signal.SIGKILL)
            except ProcessLookupError:pass
            child.wait()
    path=OUT/'actual_frozen_query_smoke.json'
    actual=read(path) if completed and path.is_file() else dict(status='INCOMPLETE',reason='Worker timeout/failure',paired_metrics=None)
    fixtures=accounting_fixtures()
    result=dict(status='PASS' if actual['status']=='PASS' and fixtures['status']=='PASS' else 'FAIL',
                scope='DEVELOPMENT_INTEGRATION_AND_SCRIPTED_SEAMS',actual_frozen_algorithm=actual,
                accounting_seams=fixtures,production_final_units='NOT_TESTED',new_reserved_final_units_executed=0)
    create_json(OUT/'query_budget_integration_test_report.json',result)
    print(json.dumps(result,indent=2))
    if result['status']!='PASS':raise SystemExit(1)


if __name__=='__main__':main()

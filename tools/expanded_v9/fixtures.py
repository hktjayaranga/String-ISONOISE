"""Deterministic, conspicuously synthetic data. Never scientific results."""
import argparse
from pathlib import Path

from .common import *


def build(output):
    from string_isonoise.core.context import Grammar2FixContext
    from string_isonoise.models import Label
    from string_isonoise.io import evidence_rows,evidence_digest,json_value
    from string_isonoise.experiment.noise_injection import plan_noise,apply_manifest
    from tools.expanded_v7.metrics import report_unit,query_yield,from_counts
    from .schema import validate
    from string_isonoise.randomness import derive_seed
    output=Path(output);output.mkdir(parents=True,exist_ok=False);index=[]
    subjects=[('Codeflaws','toy_c1','cfg1'),('Codeflaws','toy_c2','cfg2'),('IntroClass Syllables','toy_s1','cfg3'),
        ('IntroClass Syllables','toy_s2','cfg3'),('IntroClass Checksum','toy_h','cfg4'),('QuixBugs','toy_q','cfg5')]
    for si,(family,sid,cfg) in enumerate(subjects):
        for seed in (17,29):
            for rate in (.05,.1,.2):
                uid=digest(['SYNTHETIC_TEST_DATA',sid,seed,rate]);directory=output/uid;directory.mkdir()
                context=Grammar2FixContext.from_input(('seed',),'s')
                T={('seed',):Label.FAIL,('s',):Label.FAIL,**{(f'x{i}',):Label.FAIL if i%2 else Label.PASS for i in range(20)}}
                noise_seed=derive_seed(seed,'noise',evidence_digest(T),rate)
                m=plan_noise(T,context,subject=sid,run_id='SYNTHETIC_ONLY',rate=rate,seed=noise_seed)
                noisy=apply_manifest(T,context,m);eligible=list(m.eligible);flips={c.input for c in m.selected}
                qcount=0 if si==0 and seed==17 else 2
                s_queries=sorted(flips)[:qcount]
                s_queries+=(sorted(set(eligible)-set(s_queries)))[:qcount-len(s_queries)]
                r_queries=sorted(eligible,reverse=True)[:qcount]
                suites=dict(NC=dict(noisy),FULL=dict(T),SISON=dict(noisy),RND=dict(noisy))
                for c,qs in [('SISON',s_queries),('RND',r_queries)]:
                    for x in qs:suites[c][x]=T[x]
                val=[dict(input=['held_pass'],label='Pass')]
                if not(si==5 and seed==17):val.append(dict(input=['held_fail'],label='Fail'))
                predicted=[] if qcount==0 else list(flips)[:1]+[x for x in eligible if x not in flips][:1]
                predictions={}
                for c in suites:
                    predictions[c]=[dict(input=x['input'],label=x['label'] if c=='FULL' or (si+seed)%2 else 'Pass') for x in val]
                raw=dict(status='COMPLETED',clean_training=evidence_rows(T),validation=val,corruption_manifest=json_value(m),
                    context=dict(f=list(context.f),fmin=context.fmin),
                    eligible=[list(x) for x in eligible],predicted_noisy=[list(x) for x in predicted],
                    queries={'SISON':[list(x) for x in s_queries],'RND':[list(x) for x in r_queries]},
                    conditions={c:evidence_rows(v) for c,v in suites.items()},validation_predictions=predictions)
                measured=report_unit(raw);create(directory/'raw.json',raw)
                row=dict(schema_version=9,scope='SYNTHETIC_TEST_DATA',unit_id=uid,subject_id=sid,family=family,
                    configuration=digest(cfg),source_sha256=digest(cfg+'bug'),reference_sha256=digest(cfg+'gold'),suite_sha256=digest(cfg+'suite'),
                    seed=seed,requested_rate=rate,mutable_count=len(eligible),flipped_count=len(flips),realized_fraction=len(flips)/len(eligible),
                    noise_seed=noise_seed,evidence_sha256=evidence_digest(T),validation_sha256=digest(val),algorithm_sha256=digest('SYNTHETIC'),
                    environment_sha256=digest('SYNTHETIC'),status='COMPLETED',runtime_seconds=1+si/10,N=30,D=22,
                    raw_evidence=dict(path=str(directory/'raw.json'),sha256=sha(directory/'raw.json')),conditions={},
                    query_budget=measured['queries'],direction_detection={},flip_directions={},failure_reason=None)
                for direction,old in [('FAIL_TO_PASS',Label.FAIL),('PASS_TO_FAIL',Label.PASS)]:
                    universe={x for x in eligible if T[x] is old};truth=flips&universe;p=set(predicted)&universe
                    row['flip_directions'][direction]=len(truth)
                    row['direction_detection'][direction]=from_counts(len(p&truth),len(p-truth),len(truth-p),support=len(truth),predicted_count=len(p),total=len(universe))
                for c in suites:
                    qs=s_queries if c=='SISON' else r_queries if c=='RND' else []
                    row['conditions'][c]=dict(name=c,status='COMPLETED',actual_trusted_queries=len(qs) if c!='FULL' else None,
                        confirmed_noisy=len(set(qs)&flips) if c in ('RND','SISON') else None,
                        corrected_noisy=sum(suites[c][x]==T[x] for x in flips),detection=measured['detection'] if c=='SISON' else None,
                        recovery=measured['recovery'][c],validation_count=len(val),runtime_seconds=.25,failure_reason=None,
                        selection_yield=query_yield(len(qs),len(set(qs)&flips)) if c in ('RND','SISON') else None,
                        reference_cost_policy='OFFLINE_CLEAN_REFERENCE_NOT_COST_FREE_HUMAN_INTERVENTION' if c=='FULL' else None)
                if si==1 and seed==29 and rate==.2:
                    row.update(status='TIMEOUT',failure_reason='SYNTHETIC timeout fixture',metrics=None,conditions={})
                elif si==2 and seed==29 and rate==.1:
                    row.update(status='INTERRUPTED',failure_reason='SYNTHETIC interruption fixture',metrics=None,conditions={})
                validate(row);create(directory/'result.json',row);index.append(dict(path=str(directory/'result.json'),sha256=sha(directory/'result.json')))
    result=dict(scope='SYNTHETIC_TEST_DATA',warning=SYNTHETIC,results=index,expected_subjects=[dict(family=f,subject_id=s,configuration=digest(c)) for f,s,c in subjects])
    create(output/'index.json',result);return output/'index.json'


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('output');print(build(p.parse_args().output))

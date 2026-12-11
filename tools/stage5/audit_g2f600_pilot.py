#!/usr/bin/env python3
"""Independent read-only reconstruction from persisted pilot datasets and traces."""
from collections import Counter,defaultdict
from pathlib import Path
import argparse
import statistics
from string_isonoise.io import read_json,read_labels,evidence_digest,json_value
from string_isonoise.models import Label,canonical_id
from string_isonoise.experiment.audited_unit import verify
from string_isonoise.experiment.runner import load_training,source_identity
from string_isonoise.experiment.noise_injection import load_manifest,plan_noise,apply_manifest
from string_isonoise.randomness import derive_seed,rng_for
from string_isonoise.core.trusted_set import general_inputs
from string_isonoise.core.detection_oracle import build_detection_oracle
from string_isonoise.stage4.common import atomic,digest,now
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'results/stage5/g2f600'


def set_metrics(predicted,truth):
    tp=len(predicted&truth);fp=len(predicted-truth);fn=len(truth-predicted)
    p=tp/(tp+fp) if tp+fp else 0.;r=tp/(tp+fn) if tp+fn else 0.
    return dict(tp=tp,fp=fp,fn=fn,precision=p,recall=r,f1=2*p*r/(p+r) if p+r else 0.,support=len(truth))


def recovery(T,context,validation,cache):
    key=(evidence_digest(T),evidence_digest(validation),context.f,context.fmin)
    if key not in cache:
        model=build_detection_oracle(T,context)
        predicted={x:model(x) for x in validation}
        values={l.value:set_metrics({x for x in predicted if predicted[x]==l},{x for x in validation if validation[x]==l}) for l in Label}
        values.update(one_class_collapse=len(set(predicted.values()))<2,validation_classes=sorted({l.value for l in validation.values()}),validation_size=len(validation),accuracy=sum(predicted[x]==validation[x] for x in validation)/len(validation))
        cache[key]=values
    return cache[key]


def audit_unit(u,paired,cache,training_cache):
    assert u['source_sha256']==source_identity()
    assert 'B' not in u and u['protocol_version']=='uncapped-query-matched-v1'
    p=Path(u['unit_output']);r=verify(p,u,600)
    if r['outcome']!='completed':
        return dict(subject=u['subject_key'],N=u['N'],D=u['D'],seed=u['seed'],rate=u['rate'],outcome=r['outcome'],reason=r.get('reason'),unit=str(p),result_sha256=digest(p/'result.json'))
    if u['subject_key'] not in training_cache:training_cache[u['subject_key']]=load_training(u)
    evidence,context=training_cache[u['subject_key']];clean=evidence.T
    eligible=general_inputs(clean,context)
    m=load_manifest(Path(r['noise_manifest']))
    expected_seed=derive_seed(u['seed'],'noise',evidence_digest(clean),u['rate'])
    expected_manifest=plan_noise(clean,context,subject=u['subject_key'],run_id=evidence.metadata['run_id'],rate=u['rate'],seed=expected_seed)
    assert m==expected_manifest and r['noise_seed']==expected_seed
    noisy=apply_manifest(clean,context,m);truth={c.input for c in m.selected}
    assert truth=={x for x in clean if noisy[x]!=clean[x]} and len(truth)==max(1,round(u['rate']*len(eligible)))
    pair=(u['subject_key'],u['seed'],u['rate'])
    manifest_hash=digest(r['noise_manifest'])
    if pair in paired:assert paired[pair]==manifest_hash
    paired[pair]=manifest_hash
    suites={n:read_labels(p/(n+'.jsonl')) for n in ['NC','RND','SISON','FULL']}
    assert all(set(T)==set(clean) for T in suites.values())
    assert suites['NC']==noisy and suites['FULL']==clean
    trace=read_json(p/'trace.json');predicted={tuple(x) for t in trace for x in t['suspicious']}
    detection=set_metrics(predicted,truth)
    assert detection==r['detection'] and predicted=={tuple(x) for x in r['predicted_noisy_inputs']}
    current=dict(noisy);verified={};corrections=[];qr=0;hits=0
    for i,t in enumerate(trace):
        assert t['iteration']==i+1
        assert set(t['scores'])=={canonical_id(x) for x in eligible}
        assert all(type(score)==int and 0<=score<=u['N'] for score in t['scores'].values())
        suspicious=[x for x in eligible if t['scores'][canonical_id(x)]>u['D']]
        assert set(suspicious)=={tuple(x) for x in t['suspicious']}
        ranked=sorted(suspicious,key=lambda x:(-t['scores'][canonical_id(x)],context.serialize(x)))
        assert ranked==[tuple(x) for x in t['ranked']]
        for j,decision in enumerate(t['decisions']):
            x=tuple(decision['input']);assert x==ranked[j] and decision['old']==current[x].value
            assert decision['candidate']==(decision['predicted']=='Fail' or decision['predicted']!=decision['old'])
            if not decision['candidate']:
                assert decision['QR']==qr;continue
            assert decision['cache_hit']==(x in verified)
            assert 'budget_blocked' not in decision
            if x in verified:hits+=1
            else:qr+=1;verified[x]=clean[x]
            assert decision['new']==clean[x].value and decision['QR']==qr
            assert decision['corrected']==(current[x]!=clean[x])
            if current[x]!=clean[x]:
                corrections.append(dict(input=list(x),old=current[x].value,new=clean[x].value));current[x]=clean[x]
    assert current==suites['SISON'] and {tuple(v['input']):Label(v['label']) for v in read_json(p/'verified_cache.json')}==verified
    assert read_json(p/'confirmed_noise.json')==corrections
    assert r['algorithm_status']=='completed'
    assert not trace[-1]['suspicious'] or not any(d.get('corrected') for d in trace[-1]['decisions'])
    selected=[tuple(x) for x in read_json(p/'random_selected.json')]
    assert selected==rng_for(u['seed'],'random').sample(eligible,min(qr,len(eligible)))
    assert len(selected)==qr and len(set(selected))==qr
    rnd=dict(noisy)
    for x in selected:rnd[x]=clean[x]
    assert rnd==suites['RND']
    for method,q,c in [('SISON',qr,len(corrections)),('RND',len(selected),sum(noisy[x]!=clean[x] for x in selected))]:
        assert 0<=c<=q<=len(eligible)
        assert r['query'][method]==dict(trusted_relabelling_queries=q,confirmed_noisy_labels=c,noisy_labels_per_query=c/q if q else 0.)
    validation=read_labels(p/'validation.jsonl');assert not set(validation)&set(clean)
    accepted=read_json(OUT/'corpus-report/clean-accepted-subjects.json')['subjects']
    entry=next(e for e in accepted if e['benchmark']+':'+e['subject_id']==u['subject_key'])
    assert entry['allocation']=='development'
    assert validation==read_labels(Path(entry['screening_attempt'])/'held-out.jsonl')
    for name,T in suites.items():assert recovery(T,context,validation,cache)==r['recovery'][name]
    assert r['full_reference_new_queries']==r['additional_grammar2fix_queries']==0
    return dict(subject=u['subject_key'],group=entry['group_id'],benchmark=entry['benchmark'],N=u['N'],D=u['D'],seed=u['seed'],rate=u['rate'],outcome='completed',detection=detection,query=r['query'],cache_hits=hits,recovery=r['recovery'],runtime_seconds=r['runtime_seconds'],noise_count=len(truth),eligible_count=len(eligible),realized_eligible_rate=len(truth)/len(eligible),realized_total_rate=len(truth)/len(clean),noise_sha256=manifest_hash,unit=str(p),result_sha256=digest(p/'result.json'))


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--smoke',action='store_true');ap.add_argument('--output',type=Path);args=ap.parse_args()
    root=OUT/('uncapped-pilot-smoke' if args.smoke else 'uncapped-pilot-experiment')
    units=read_json(OUT/('uncapped-pilot-smoke/plan.json' if args.smoke else 'uncapped-pilot-preparation/experiment-plan.json'))['units']
    expected_units=8 if args.smoke else 2700;assert len(units)==expected_units
    paired={};cache={};training={};rows=[]
    if not args.smoke:
        assert len({u['unit_output'] for u in units})==2700
        accepted=read_json(OUT/'corpus-report/clean-accepted-subjects.json')['subjects']
        development={e['benchmark']+':'+e['subject_id'] for e in accepted if e['allocation']=='development'}
        assert len(development)==12 and {u['subject_key'] for u in units}==development
        for row in read_json(OUT/'uncapped-pilot-preparation/noise-preflight.json')['rows']:
            u=next(u for u in units if (u['subject_key'],u['seed'],u['rate'])==(row['subject'],row['seed'],row['rate']))
            if u['subject_key'] not in training:training[u['subject_key']]=load_training(u)
            evidence,context=training[u['subject_key']]
            m=load_manifest(Path(row['path']))
            expected_manifest=plan_noise(evidence.T,context,subject=u['subject_key'],run_id=evidence.metadata['run_id'],rate=u['rate'],seed=derive_seed(u['seed'],'noise',evidence_digest(evidence.T),u['rate']))
            assert m==expected_manifest and digest(row['path'])==row['sha256']
            assert set(apply_manifest(evidence.T,context,m))==set(evidence.T)
            paired[(u['subject_key'],u['seed'],u['rate'])]=row['sha256']
    for i,u in enumerate(units):
        rows.append(audit_unit(u,paired,cache,training))
        if i%100==0:print('AUDIT',i+1,'/',expected_units,flush=True)
    if args.smoke:
        for i in range(0,len(rows),2):
            a,b=rows[i:i+2]
            for key in ['detection','query','cache_hits','recovery','noise_sha256']:assert a[key]==b[key]
            for filename in ['NC.jsonl','RND.jsonl','SISON.jsonl','FULL.jsonl','trace.json','confirmed_noise.json','verified_cache.json','random_selected.json','validation.jsonl']:
                assert digest(Path(a['unit'])/filename)==digest(Path(b['unit'])/filename)
    else:
        assert len(paired)==108
        assert set(Counter((r['N'],r['D']) for r in rows).values())=={108}
    atomic(args.output or root/'independent-audit.json',dict(verdict='PASS',completed=now(),planned=expected_units,checked=len(rows),outcomes=dict(Counter(r['outcome'] for r in rows)),noise_instances=len(paired),source_sha256=source_identity(),auditor_sha256=digest(__file__),rows=rows,scope='Direct set/confusion arithmetic; persisted trace/query/label reconstruction; deterministic noise replanning; fresh frozen-tree recovery fits (memoized identical datasets); labels compared with independently audited clean execution evidence. No claim to rerun every trusted process.'))
    print('PASS',expected_units,dict(Counter(r['outcome'] for r in rows)),flush=True)

if __name__=='__main__':main()

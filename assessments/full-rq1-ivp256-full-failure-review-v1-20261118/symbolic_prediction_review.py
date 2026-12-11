"""Read-only finite artifact analysis, not learner/source execution or a new run.
Enumerates all fallback transition choices for saved inputs. Singleton outcomes
are a sufficient RNG-invariance proof for that finite input/model combination.
Ambiguous sets are a sound nondeterministic overapproximation, not probabilities.
"""
from collections import Counter
from itertools import combinations, permutations
from pathlib import Path
import json,hashlib
ROOT=Path(__file__).resolve().parents[2]
BASE=ROOT/'data/full-rq1-campaign-ivp256-case-study-v1-001'

def load(f):return json.loads(Path(f).read_text())
def sha(f):return hashlib.sha256(Path(f).read_bytes()).hexdigest()

def assignments(branch,text,multiple):
    counts=Counter(branch['fmin']);ic=Counter(text)
    if multiple:counts.pop('_',None);ic.pop('_',None)
    if branch['assignment']!='All':return branch['assignment']
    freq=list(counts.values());out=[]
    for combo in combinations(ic,len(counts)):
        if ' ' in counts and ' ' not in combo:continue
        if any(ic[c]<min(freq) for c in combo):continue
        for perm in permutations(combo):
            rest=text;linear=True
            for c in perm:
                i=rest.find(c)
                if i<0:linear=False;break
                rest=rest[i+1:]
            if not linear or list(perm) in branch['negative_assignment']:continue
            if any(ic[c]<freq[i] for i,c in enumerate(perm)):continue
            out.append(perm)
    return out

def branch_options(branch,text,multiple):
    outcomes={False};witnesses=[]
    for combo in assignments(branch,text,multiple):
        mapping={c:'all_fmin'+str(i+1) for i,c in enumerate(combo)}
        active={branch['start']};dead=False
        for pos,c in enumerate(text):
            following=set()
            for state in active:
                tr=branch['states'][state]['transitions']
                if tr is None:dead=True;continue
                if c in mapping:keys=[mapping[c] if mapping[c] in tr else 'any_o']
                elif multiple and c=='_':keys=['_' if '_' in tr else 'any_o']
                elif c in tr:keys=[c]
                else:
                    keys=[k for k in tr if k not in mapping.values() and k!='any_o' and not(multiple and k=='_')]
                    if len(keys)>1:witnesses.append({'position':pos,'state':state,'character':c,'keys':keys,'targets':[tr[k] for k in keys]})
                    if not keys:keys=['any_o']
                for k in keys:
                    target=tr.get(k)
                    if target is None:dead=True
                    else:following.add(state if target=='self' else target)
            active=following
        result={branch['states'][s]['final'] for s in active}
        if dead:result.add(False)
        outcomes={a or z for a in outcomes for z in result}
    return outcomes,witnesses

def possibilities(graph,value):
    text='_'.join(value) if len(value)>1 else value[0]
    outcome={False};witness=[]
    for i,b in enumerate(graph['parsers']):
        bs,ws=branch_options(b,text,graph['multiple_inputs'])
        outcome={x or y for x in outcome for y in bs}
        witness.extend(dict(w,branch=i) for w in ws)
    return sorted('FAIL' if x else 'PASS' for x in outcome),witness

def main():
    m=load(ROOT/'assessments/full-rq1-ivp-256-admission-pilot-v1-20261118/PILOT_MANIFEST_PENDING.json')
    data=load(m['subjects'][0]['validation']['path'])['validation'];train=load(m['subjects'][0]['training']['path'])['cases'];rows=[]
    for job in m['plan']['learning']:
        folder=BASE/'runs'/job['job_id']
        if not (folder/'terminal.json').exists():continue
        terminal=load(folder/'terminal.json');g=load(folder/'worker_output/complete_oracle.json')
        upstream=load(folder/'worker_output/upstream_predictions.json')['predictions']
        saved=load(folder/'held_out_evaluation/predictions.json') if (folder/'held_out_evaluation/predictions.json').exists() else None
        ambiguous=[];saved_mismatch=[];training=[];choice_inputs=0
        for idx,row in enumerate(data):
            opts,ws=possibilities(g,row['input']);choice_inputs+=bool(ws)
            if len(opts)>1:ambiguous.append({'index':idx,'input_sha256':row['input_sha256'],'options':opts,'witness':ws[:3]})
            if saved and (len(opts)!=1 or saved[idx]['predicted_label']!=opts[0]):saved_mismatch.append(idx)
        for idx,case in enumerate(train):
            opts,ws=possibilities(g,case[0]);training.append({'input':case[0],'options':opts,'saved_live':upstream[idx]['label'],'witness':ws[:3]})
        rows.append(dict(job=job,status=terminal['status'],graph_sha256=sha(folder/'worker_output/complete_oracle.json'),heldout_inputs_checked=len(data),heldout_ambiguous_count=len(ambiguous),heldout_ambiguous_examples=ambiguous[:3],heldout_choices_reachable_inputs=choice_inputs,heldout_saved_noninvariant_or_mismatch=saved_mismatch,training=training,finite_rng_invariance_certified=not ambiguous and not saved_mismatch and all(len(t['options'])==1 and t['options'][0].lower()==t['saved_live'].lower() for t in training)))
    print(json.dumps({'method':'Finite saved-model/input symbolic fallback reachability. No source execution or learning; ambiguity is not a probability. Does not certify unseen queries or the live object before export.','runs':rows},sort_keys=True,indent=2))
if __name__=='__main__':main()

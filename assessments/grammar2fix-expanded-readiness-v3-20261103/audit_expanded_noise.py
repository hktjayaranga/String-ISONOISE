#!/usr/bin/env python3
"""Audit every disposable v3 clean run and plan rates; no comparison condition executes."""
import hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'src'))
from string_isonoise.grammar2fix.evidence_loader import load_evidence
from string_isonoise.core.trusted_set import general_inputs
from string_isonoise.experiment.noise_injection import plan_noise,apply_manifest
from string_isonoise.randomness import derive_seed
from string_isonoise.io import evidence_digest
from string_isonoise.models import Label

def main():
    plan=json.loads((OUT/'expanded_clean_preflight_plan.json').read_text())
    all_results={x['benchmark_family']+':'+x['subject_identifier']:x for x in
                 (json.loads(s) for s in (OUT/'expanded_clean_preflight_results.jsonl').read_text().splitlines())}
    out=[]
    for p in plan['subjects']:
        key=p['benchmark_family']+':'+p['subject_identifier'];r=all_results[key]
        record={'benchmark_family':p['benchmark_family'],'subject_identifier':p['subject_identifier'],
                'clean_run_outcome':r['outcome'],'evidence_path':r['output'],
                'protected_f_matches_plan':r.get('protected_f_matches_plan'),
                'validation_overlap_count':r.get('validation_overlap_count'),
                'clean_run_elapsed_seconds':r['elapsed_seconds']}
        if r['outcome']!='EVIDENCE_LOADED':
            record.update({'failure_type':r.get('exception_type'),'failure_reason':r.get('exception')})
            out.append(record);continue
        try:
            e=load_evidence(Path(r['output']));eligible=general_inputs(e.T,e.context)
            record.update({'training_count':len(e.T),'mutable_count':len(eligible),
                           'clean_pass_count':sum(x is Label.PASS for x in e.T.values()),
                           'clean_fail_count':sum(x is Label.FAIL for x in e.T.values()),
                           'evidence_jsonl_sha256':r['evidence_jsonl_sha256']})
            rates=[]
            for rate in (.05,.10,.20):
                seed=derive_seed(17,'v3-expanded-nonfinal-noise',evidence_digest(e.T),rate)
                m=plan_noise(e.T,e.context,subject=p['subject_identifier'],run_id=e.metadata['run_id'],rate=rate,seed=seed)
                replay=plan_noise(e.T,e.context,subject=p['subject_identifier'],run_id=e.metadata['run_id'],rate=rate,seed=seed)
                noisy=apply_manifest(e.T,e.context,m)
                protected=set(e.T)-set(eligible)
                rates.append({'requested_rate':rate,'requested_flips':m.number_requested,
                              'realized_flips':m.number_applied,'realized_rate_over_mutable':m.number_applied/len(eligible),
                              'realized_rate_over_all_training':m.number_applied/len(e.T),
                              'noise_seed':seed,
                              'selected_input_sha256':[hashlib.sha256(repr(c.input).encode()).hexdigest() for c in m.selected],
                              'deterministic_replay':m==replay,
                              'protected_inputs_unchanged':all(noisy[x]==e.T[x] for x in protected),
                              'fixed_training_identity':set(noisy)==set(e.T)})
            record.update({'noise_outcome':'PLAN_AND_APPLY_SUCCEEDED','rates':rates,
                           'three_distinct_flip_counts':len({x['realized_flips'] for x in rates})==3})
        except Exception as exc:
            record.update({'noise_outcome':'FAILED','noise_exception_type':type(exc).__name__,
                           'noise_exception':str(exc)})
        out.append(record)
    (OUT/'expanded_noise_preflight_audit.json').write_text(json.dumps(out,indent=2)+'\n')
    print('total',len(out),'clean loaded',sum(x['clean_run_outcome']=='EVIDENCE_LOADED' for x in out),
          'noise applicable',sum(x.get('noise_outcome')=='PLAN_AND_APPLY_SUCCEEDED' for x in out),
          'three distinct',sum(x.get('three_distinct_flip_counts',False) for x in out))
if __name__=='__main__':main()

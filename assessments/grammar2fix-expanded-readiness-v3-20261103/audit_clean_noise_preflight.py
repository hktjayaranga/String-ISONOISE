#!/usr/bin/env python3
"""Read isolated clean evidence; plan deterministic noise without any final condition."""
import hashlib
import json
from collections import Counter
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2]; OUT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'src'))
from string_isonoise.grammar2fix.evidence_loader import load_evidence
from string_isonoise.core.trusted_set import general_inputs
from string_isonoise.experiment.noise_injection import plan_noise, apply_manifest
from string_isonoise.randomness import derive_seed
from string_isonoise.io import evidence_digest
from string_isonoise.models import Label

def main():
    successful=[]
    for r in json.loads((OUT/'clean_preflight_results.json').read_text()):
        if r['outcome']=='EVIDENCE_LOADED': successful.append(r)
    for r in json.loads((OUT/'quix_clean_followup_results.json').read_text()):
        if r['outcome']=='EVIDENCE_LOADED':successful.append({'benchmark_family':'QuixBugs',**r})
    for f,family,sid in [('quix_ivp_clean_preflight_result.json','QuixBugs','is_valid_parenthesization'),
                         ('checksum_data_gap_historical_build_result.json','IntroClass Checksum',
                          'checksum/3b2376ab97bb5d1a5dbbf2b45cf062db320757549c761936d19df05e856de894e45695014cd8063cdc22148b13fa1803b3c9e77356931d66f4fbec0efacf7829/006')]:
        r=json.loads((OUT/f).read_text())
        if r['outcome']=='EVIDENCE_LOADED':successful.append({'benchmark_family':family,'subject_identifier':sid,**r})
    output=[]
    for r in successful:
        e=load_evidence(Path(r['output']))
        eligible=general_inputs(e.T,e.context)
        rates=[]
        for rate in (.05,.10,.20):
            seed=derive_seed(17,'v3-nonfinal-noise',evidence_digest(e.T),rate)
            m=plan_noise(e.T,e.context,subject=r['subject_identifier'],run_id=e.metadata['run_id'],rate=rate,seed=seed)
            same=plan_noise(e.T,e.context,subject=r['subject_identifier'],run_id=e.metadata['run_id'],rate=rate,seed=seed)
            applied=apply_manifest(e.T,e.context,m)
            assert m==same and len(applied)==len(e.T) and all(applied[x]==e.T[x] for x in set(e.T)-set(eligible))
            rates.append({'requested_rate':rate,'eligible_mutable_count':len(eligible),
                          'requested_flips':m.number_requested,'realized_flips':m.number_applied,
                          'realized_rate_over_mutable':m.number_applied/len(eligible),
                          'realized_rate_over_all_training':m.number_applied/len(e.T),
                          'noise_seed':seed,'selected_input_sha256':[hashlib.sha256(repr(x).encode()).hexdigest() for x in (c.input for c in m.selected)],
                          'protected_input_unchanged':True,'deterministic_replay':m==same})
        output.append({'benchmark_family':r['benchmark_family'],'subject_identifier':r['subject_identifier'],
                       'evidence_path':r['output'],'evidence_sha256':r['evidence_jsonl_sha256'],
                       'training_count':len(e.T),'mutable_count':len(eligible),
                       'clean_label_counts':{'PASS':sum(v is Label.PASS for v in e.T.values()),
                                             'FAIL':sum(v is Label.FAIL for v in e.T.values())},
                       'validation_overlap_count':r['validation_overlap_count'],
                       'distinct_realized_flip_counts':len({x['realized_flips'] for x in rates})==3,
                       'rates':rates})
    path=OUT/'clean_noise_preflight_audit.json';path.write_text(json.dumps(output,indent=2)+'\n')
    print('audited',len(output),'distinct flip counts',sum(x['distinct_realized_flip_counts'] for x in output))
if __name__=='__main__':main()

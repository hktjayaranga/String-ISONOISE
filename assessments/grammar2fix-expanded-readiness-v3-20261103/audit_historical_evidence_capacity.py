#!/usr/bin/env python3
"""Read-only capacity audit of earlier Stage 4 evidence; never treat it as v3 prospective evidence."""
import json
from collections import Counter
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'src'))
from string_isonoise.grammar2fix.evidence_loader import load_evidence
from string_isonoise.core.trusted_set import general_inputs
from string_isonoise.models import Label

def main():
    handoff=json.loads((ROOT/'results/stage4/final-audit-g2f600/corpus/stage5-handoff.json').read_text())
    splits={(x['benchmark_family'],x['subject_identifier']):x for x in json.loads((OUT/'prospective_train_validation_splits.json').read_text())['subjects']}
    out=[]
    for h in handoff:
        family={'codeflaws':'Codeflaws','introclass':'IntroClass Checksum' if h['subject_id'].startswith('checksum/') else 'IntroClass Syllables',
                'quixbugs':'QuixBugs'}[h['benchmark']]
        sid=h['subject_id'];sp=splits.get((family,sid));record={'benchmark_family':family,'subject_identifier':sid,
                'historical_evidence_path':h['evidence'],'stage4_completion_sha256':h['completion_sha256']}
        try:
            e=load_evidence(Path(h['evidence']))
            val={tuple(x['input_components']) if family=='QuixBugs' else (Path(x['input_path']).read_text().rstrip('\n'),) for x in sp['validation']}
            train={tuple(x['input_components']) if family=='QuixBugs' else (Path(x['input_path']).read_text().rstrip('\n'),) for x in sp['training']}
            m=len(general_inputs(e.T,e.context))
            record.update({'outcome':'LOADED_HISTORICAL','training_count':len(e.T),'mutable_count':m,
                           'historical_training_labels':{'PASS':sum(x is Label.PASS for x in e.T.values()),'FAIL':sum(x is Label.FAIL for x in e.T.values())},
                           'protected_f_in_prospective_training':e.context.f in train,
                           'prospective_validation_overlap_count':len(set(e.T)&val),
                           'distinct_5_10_20_flip_counts':len({max(1,round(r*m)) for r in (.05,.10,.20)})==3 if m else False})
        except Exception as exc:
            record.update({'outcome':'LOAD_FAILED','exception_type':type(exc).__name__,'exception':str(exc)})
        out.append(record)
    (OUT/'historical_evidence_capacity_audit.json').write_text(json.dumps(out,indent=2)+'\n')
    print('records',len(out),'loaded',sum(x['outcome']=='LOADED_HISTORICAL' for x in out),
          'distinct noise',sum(x.get('distinct_5_10_20_flip_counts',False) for x in out),
          'no overlap',sum(x.get('prospective_validation_overlap_count')==0 for x in out))
if __name__=='__main__':main()

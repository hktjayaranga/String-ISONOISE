#!/usr/bin/env python3
"""Read-only identity, receipt and independently recomputed clean-decision audit.

Uses fresh frozen-tree fits and direct confusion counts, not stored F1 decisions.
Does not generate validation inputs, run tuning, or inject any label noise.
"""
from collections import Counter
from pathlib import Path
import json

from string_isonoise.core.detection_oracle import build_detection_oracle
from string_isonoise.core.trusted_set import general_inputs,trusted_inputs
from string_isonoise.experiment.runner import load_training,source_identity
from string_isonoise.grammar2fix.dfa_adapter import verify_upstream
from string_isonoise.io import read_json,read_labels,evidence_digest
from string_isonoise.models import Label
from string_isonoise.stage4.common import atomic,digest,hashes,now
from string_isonoise.stage5.allocation import load_allocation
from string_isonoise.stage5.handoff import audit_handoff,subject_key
from string_isonoise.stage5.screening import policy_for,summary

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'results/stage5/g2f600'
HANDOFF=ROOT/'results/stage4/final-audit-g2f600/corpus/stage5-handoff.json'
CAMPAIGN=ROOT/'results/stage4/campaigns/full-gi-seed17-g2f600'


def main():
    destination=OUT/'independent-screening-audit.json'
    assert not destination.exists(),'Preserve previous audit; no overwrite'
    verify_upstream()
    initial=read_json(OUT/'initial-audit.json')
    assert hashes(ROOT/'results/stage4')==initial['stage4_hashes'],'Stage 4 artifacts changed'
    report=audit_handoff(HANDOFF,CAMPAIGN);assert report['counts']=={'HANDOFF_VALID':245}
    allocation=load_allocation(OUT/'allocation/subject-allocation.json',HANDOFF)
    criteria=policy_for(OUT/'policy/clean-policy.json',OUT/'allocation/subject-allocation.json')
    assert criteria==dict(policy='per_class_min_f1',min_f1={'Pass':0.5,'Fail':0.5})
    entries={subject_key(e):e for e in read_json(HANDOFF)}
    rows={r['subject_key']:r for r in allocation['proposal']['subjects']}
    consolidated=read_json(OUT/'corpus-report/screening-report.json')
    consolidated_rows={r['subject_key']:r for r in consolidated['subjects']}
    checked=[]
    for group,folder in [('development','development-screening'),('reserved_final','reserved-final-screening')]:
        root=OUT/folder
        frozen=read_json(root/'manifest.json')['configuration']
        assert frozen['source_sha256']==source_identity() and frozen['group']==group
        assert frozen['handoff_sha256']==digest(HANDOFF) and frozen['policy_sha256']==digest(OUT/'policy/clean-policy.json')
        status=summary(root,write=False,revalidate=True)
        selected=[r for r in status['subjects'] if r['allocation']==group]
        assert len(selected)==allocation['proposal']['counts'][group]
        for r in selected:
            key=r['subject_key'];entry=entries[key];evidence,context=load_training(entry['settings'])
            attempt=Path(r['attempt']);request=read_json(attempt/'request.json')
            assert request['entry']==entry and request['retry_reason']=='first_attempt'
            assert len(list(attempt.parent.iterdir()))==1,'Unexpected additional attempts'
            assert r['outcome'] not in {'HANDOFF_INVALID','BENCHMARK_UNAVAILABLE','VALIDATION_EXECUTION_FAILED','INTERNAL_ERROR','INTERRUPTED','NOT_SCREENED'}
            candidates=read_labels(attempt/'validation-candidates.jsonl')
            held=read_labels(attempt/'held-out.jsonl');assert held=={x:y for x,y in candidates.items() if x not in evidence.T}
            assert not set(held)&set(evidence.T)
            assert r['training_sha256']==evidence_digest(evidence.T)
            assert r['training_labels']==dict(Counter(y.value for y in evidence.T.values()))
            support=dict(Counter(y.value for y in held.values()));assert support==r['validation_support']
            assert len(held)==r['validation_size'] and r['overlap_removed']==len(candidates)-len(held)
            assert r['protected_inputs']==[list(x) for x in sorted(trusted_inputs(evidence.T,context))]
            assert r['noise_eligible_count']==len(general_inputs(evidence.T,context))
            receipt=r['trusted_validation'];assert receipt['raw_repeats']==2 and receipt['held_out_labels_checked']==len(held)
            assert receipt['benchmark_identity']==entry['source_reference_identity']
            assert receipt['oracle_timeout_seconds']==2
            if entry['benchmark']!='quixbugs':assert receipt['c_kill_grace_seconds']==entry['settings']['c_kill_grace_seconds']==2
            if set(held.values())!={Label.PASS,Label.FAIL}:
                expected='INSUFFICIENT_VALIDATION';assert 'metrics' not in r and r['accepted'] is None
            else:
                model=build_detection_oracle(evidence.T,context)
                predictions={x:model(x) for x in held}
                metrics={}
                for label in Label:
                    tp=sum(predictions[x]==label and held[x]==label for x in held)
                    fp=sum(predictions[x]==label and held[x]!=label for x in held)
                    fn=sum(predictions[x]!=label and held[x]==label for x in held)
                    precision=tp/(tp+fp) if tp+fp else 0.0;recall=tp/(tp+fn) if tp+fn else 0.0
                    metrics[label.value]=dict(precision=precision,recall=recall,f1=2*precision*recall/(precision+recall) if precision+recall else 0.0,tp=tp,fp=fp,fn=fn,support=tp+fn)
                collapse=len(set(predictions.values()))<2
                metrics.update(one_class_collapse=collapse,validation_classes=['Fail','Pass'],validation_size=len(held),accuracy=sum(predictions[x]==held[x] for x in held)/len(held))
                assert metrics==r['metrics'],f'Independent metric mismatch: {key}'
                assert dict(Counter(v.value for v in predictions.values()))=={k:v for k,v in r['predicted_class_counts'].items() if v}
                expected=('ONE_CLASS_TRAINING' if len(set(evidence.T.values()))==1 else 'ONE_CLASS_COLLAPSE' if collapse else 'CLEAN_F1_BELOW_THRESHOLD' if min(metrics['Pass']['f1'],metrics['Fail']['f1'])<0.5 else 'CLEAN_VALIDATION_ACCEPTED')
                assert r['accepted']==(expected=='CLEAN_VALIDATION_ACCEPTED')
            assert r['outcome']==consolidated_rows[key]['outcome']==expected
            assert rows[key]['group_id']==consolidated_rows[key]['group_id']
            checked.append(dict(subject_key=key,outcome=expected,allocation=group,held_out=len(held),result_sha256=digest(attempt/'result.json')))
    accepted=read_json(OUT/'corpus-report/clean-accepted-subjects.json')
    assert accepted['status']=='CLEAN_GATE_ACCEPTED_NOT_STAGE6_READY'
    expected={r['subject_key'] for r in checked if r['outcome']=='CLEAN_VALIDATION_ACCEPTED'}
    assert len(accepted['subjects'])==len(expected) and {subject_key(e) for e in accepted['subjects']}==expected
    assert accepted['approved_screening_report_sha256']==digest(OUT/'corpus-report/screening-report.json')
    assert len(checked)==len({r['subject_key'] for r in checked})==245
    changed=[p for p,sha in initial['protected_source_hashes'].items() if digest(ROOT/p)!=sha]
    assert set(changed)=={'src/string_isonoise/experiment/runner.py','src/string_isonoise/stage5/handoff.py','src/string_isonoise/stage5/screening.py'}
    assert hashes(ROOT/'results/stage4')==initial['stage4_hashes']
    verify_upstream()
    atomic(destination,dict(outcome='PASS',completed=now(),verified_subjects=len(checked),accepted=len(expected),records=checked,
        handoff_sha256=digest(HANDOFF),policy_sha256=digest(OUT/'policy/clean-policy.json'),allocation_sha256=digest(OUT/'allocation/subject-allocation.json'),stage4_unchanged=True,protected_algorithms_unchanged=True,changed_adapters=changed,
        method='Fresh frozen-tree predictions; direct confusion counts; receipt/source/build checks; exact held-out subtraction. No extra trusted executions are claimed beyond the screening raw-repeat receipts.',source_sha256=source_identity(),auditor_sha256=digest(__file__)))
    print('PASS:',len(checked),'subjects;',len(expected),'accepted; metrics/decisions/receipts/source integrity verified')


if __name__=='__main__':main()

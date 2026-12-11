"""Read-only reconstruction of the 191 unaffected V9 engineering successes."""
import json
from pathlib import Path
from .common import *


def main():
    from tools.expanded_v9.schema import validate
    from tools.expanded_v9.controller import verify_source
    from string_isonoise.grammar2fix.evidence_loader import load_evidence
    cohort={(s['benchmark_family'],s['subject_identifier']):s for s in read(COHORT)['subjects']}
    rows=[]
    for r in read(V9/'compatibility_matrix_200_FINAL.json')['subjects']:
        if r['status']=='FAIL':continue
        verify_source(cohort[r['family'],r['subject_id']]);folder=Path(r['evidence'])/'final_controller_revision_check'
        completion=read(folder/'completion.json')
        assert completion['status']=='COMPLETED'
        for a in completion['artifacts']:assert sha(a['path'])==a['sha256']
        value=validate(read(folder/'result.json'));raw=read(value['raw_evidence']['path'])
        for c in ['SISON','RND']:
            log=folder/(c+'_trusted_calls.jsonl')
            returned=[json.loads(x) for x in log.read_text().splitlines() if json.loads(x).get('event')=='RETURNED'] if log.exists() else []
            assert len(returned)==value['conditions'][c]['actual_trusted_queries']
            assert [x['input'] for x in returned]==raw['queries'][c]
        T=load_evidence(Path(r['evidence'])/'fresh_clean').T
        probes=[json.loads(x) for x in (Path(r['evidence'])/'independent_clean_label_probe.jsonl').read_text().splitlines()]
        assert len(probes)==len(T) and len({tuple(x['input']) for x in probes})==len(T)
        assert all(p['status']=='MATCH' and p['observed_label']==T[tuple(p['input'])].value for p in probes)
        heldout=[json.loads(x) for x in (Path(r['evidence'])/'heldout_repeat_probe.jsonl').read_text().splitlines()]
        assert len(heldout)==len(raw['validation']) and all(p['status']=='MATCH' and p['labels']==[p['expected']]*2 for p in heldout)
        rows.append(dict(family=r['family'],subject_id=r['subject_id'],technical_status='TECHNICALLY_COMPATIBLE',
            approval_status='PENDING_RESEARCHER_APPROVAL',evidence=str(folder),
            result_sha256=sha(folder/'result.json'),scope='RECONSTRUCTED_RETAINED_DISPOSABLE_SMOKE_NOT_ALL_FINAL_SEEDS'))
    assert len(rows)==191
    create(OUT/'retained_191_independent_reconstruction.json',dict(status='PASS',subjects=rows,expensive_reexecutions=0))
    print('191 technical successes independently reconstructed from raw outcomes, labels and actual call logs; approvals still pending')


if __name__=='__main__':main()

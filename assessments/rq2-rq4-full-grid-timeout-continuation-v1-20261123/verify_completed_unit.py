"""Unchanged saved-evidence gate plus separate arithmetic; never refits or executes sources."""
import sys
from pathlib import Path
from tools.expanded_v9.common import read,sha,create
from tools.expanded_v10.verification import audit_completed

def verify(folder):
    folder=Path(folder); gate=audit_completed(folder);c=read(folder/'completion.json')
    assert c['status']=='COMPLETED'
    for a in c['artifacts']:assert sha(a['path'])==a['sha256']
    r=read(folder/'result.json');raw=read(folder/'raw_evidence_bundle.json')
    flips={tuple(x['input']) for x in raw['corruption_manifest']['selected']};pred={tuple(x) for x in raw['predicted_noisy']}
    assert (len(flips&pred),len(pred-flips),len(flips-pred))==tuple(r['conditions']['SISON']['detection'][k] for k in ['tp','fp','fn'])
    truth={tuple(x['input']):x['label'] for x in raw['validation']}
    for name in ['NC','RND','SISON','FULL']:
        predictions={tuple(x['input']):x['label'] for x in raw['validation_predictions'][name]}
        assert predictions.keys()==truth.keys()
        assert sum(truth[k]==predictions[k] for k in truth)==sum(r['conditions'][name]['recovery'][k]['tp'] for k in ['PASS','FAIL'])
    return dict(status='PASS',gate=gate,unit_id=r['unit_id'],completion_sha256=sha(folder/'completion.json'),independent_detection_and_accuracy_tally=True)
if __name__=='__main__':create(Path(sys.argv[2]),verify(sys.argv[1]))

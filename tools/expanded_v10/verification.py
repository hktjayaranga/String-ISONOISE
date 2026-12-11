"""Additional saved-record/call-log reconciliation; delegates all V9 raw metric checks."""
import json
import math
from pathlib import Path

from tools.expanded_v9.schema import validate as legacy_validate
from .common import read


def validate_record(row, *, raw=None):
    legacy_validate(row,raw=raw)
    if row['status']!='COMPLETED':return row
    if raw is None:raw=read(row['raw_evidence']['path'])
    clean={tuple(r['input']):r['label'] for r in raw['clean_training']}
    flipped={tuple(r['input']) for r in raw['corruption_manifest']['selected']}
    for c,summary in row['conditions'].items():
        runtime=summary['runtime_seconds']
        if type(runtime) not in (int,float) or not math.isfinite(runtime) or runtime<0:raise ValueError('Invalid condition runtime')
        T={tuple(r['input']):r['label'] for r in raw['conditions'][c]}
        correct=sum(T[x]==clean[x] for x in flipped) if c!='NC' else 0
        if summary['corrected_noisy']!=correct:raise ValueError('Correction count differs from raw training')
        if c in ('SISON','RND'):
            queries={tuple(x) for x in raw['queries'][c]}
            if summary['confirmed_noisy']!=len(queries&flipped):raise ValueError('Confirmed count differs from queried corruptions')
        elif summary['confirmed_noisy'] is not None:raise ValueError('Invented confirmation count')
    return row


def audit_completed(folder):
    folder=Path(folder);row=validate_record(read(folder/'result.json'))
    raw=read(row['raw_evidence']['path'])
    truth={tuple(r['input']):r['label'] for r in raw['clean_training']}
    for c in ('SISON','RND'):
        path=folder/(c+'_trusted_calls.jsonl')
        calls=[json.loads(s) for s in path.read_text().splitlines()] if path.exists() else []
        started=[v['input'] for v in calls if v['event']=='STARTED']
        returned=[v['input'] for v in calls if v['event']=='RETURNED']
        if any(v['event']=='ERROR' for v in calls):raise ValueError('Incomplete trusted call in completed unit')
        if started!=returned or returned!=raw['queries'][c]:raise ValueError('Actual trusted-call event mismatch')
        if len(returned)!=row['conditions'][c]['actual_trusted_queries']:raise ValueError('Trusted cost mismatch')
        if any(v.get('status')!='LABELLED' or v.get('label')!=truth[tuple(v['input'])] for v in calls if v['event']=='RETURNED'):
            raise ValueError('Completed trusted call label differs from independent clean truth')
    for c in row['conditions']:
        artifact=read(folder/(c+'.condition.json'))
        if artifact['summary']!=row['conditions'][c] or artifact['training']!=raw['conditions'][c] or artifact['validation_predictions']!=raw['validation_predictions'][c]:
            raise ValueError('Paired condition artifact mismatch')
    return dict(status='PASS',unit_id=row['unit_id'],actual_queries=row['query_budget'],
        raw_metrics_reconstructed=True,correction_counts_reconstructed=True,actual_events_reconciled=True)

"""Fail-closed results reconstruction; no legacy result rewriting."""
import math
from .common import digest,read,sha

CONDITIONS={'NC','RND','SISON','FULL'}


def validate(row,*,raw=None):
    if row.get('schema_version')!=9 or row.get('scope') not in ('DISPOSABLE_NONFINAL_SMOKE','SYNTHETIC_TEST_DATA','APPROVED_FINAL'):
        raise ValueError('Wrong schema or scope')
    for k in ['unit_id','subject_id','family','configuration','source_sha256','reference_sha256','suite_sha256',
        'seed','requested_rate','algorithm_sha256','environment_sha256','status','runtime_seconds']:
        if k not in row:raise ValueError('Missing '+k)
    if row['status'] not in ('COMPLETED','TIMEOUT','PROCESS_FAILED','INTERRUPTED','FAILED','INCOMPLETE'):
        raise ValueError('Unknown execution status')
    if not math.isfinite(row['runtime_seconds']) or row['runtime_seconds']<0:raise ValueError('Invalid runtime')
    if row['status']!='COMPLETED':
        if not row.get('failure_reason') or row.get('metrics') is not None:raise ValueError('Failed unit has fabricated metrics')
        return row
    from tools.expanded_v7.metrics import report_unit,from_counts
    if row.get('N')!=30 or row.get('D')!=22:raise ValueError('Frozen parameters changed')
    if row.get('requested_rate') not in (.05,.1,.2):raise ValueError('Bad requested rate')
    for k in ['mutable_count','flipped_count']:
        if type(row.get(k)) is not int or row[k]<1:raise ValueError('Bad count '+k)
    if row['flipped_count']!=max(1,round(row['requested_rate']*row['mutable_count'])):raise ValueError('Wrong noise count')
    if row['realized_fraction']!=row['flipped_count']/row['mutable_count']:raise ValueError('Wrong noise fraction')
    if sum(row['flip_directions'].values())!=row['flipped_count']:raise ValueError('Direction count mismatch')
    if set(row.get('conditions',{}))!=CONDITIONS:raise ValueError('Missing paired conditions')
    if raw is None:
        artifact=row['raw_evidence']
        if sha(artifact['path'])!=artifact['sha256']:raise ValueError('Raw evidence fingerprint mismatch')
        raw=read(artifact['path'])
    measured=report_unit(raw)
    if row['validation_sha256']!=digest(raw['validation']):raise ValueError('Validation fingerprint mismatch')
    from string_isonoise.io import evidence_digest
    from string_isonoise.models import Label
    truth={tuple(x['input']):Label(x['label']) for x in raw['clean_training']}
    if row['evidence_sha256']!=evidence_digest(truth):raise ValueError('Training fingerprint mismatch')
    if row['flipped_count']!=raw['corruption_manifest']['number_applied'] or row['mutable_count']!=len(raw['eligible']):
        raise ValueError('Noise/raw evidence mismatch')
    manifest=raw['corruption_manifest']
    if manifest['seed']!=row['noise_seed'] or manifest['rate']!=row['requested_rate']:
        raise ValueError('Noise seed/rate metadata disagree')
    if 'context' in raw:
        from string_isonoise.core.context import Grammar2FixContext
        from string_isonoise.experiment.noise_injection import apply_manifest
        from string_isonoise.models import NoiseManifest,Correction
        from string_isonoise.randomness import derive_seed
        context=Grammar2FixContext.from_input(tuple(raw['context']['f']),raw['context']['fmin'],raw['context'].get('allowed_characters'))
        if row['noise_seed']!=derive_seed(row['seed'],'noise',evidence_digest(truth),row['requested_rate']):raise ValueError('Noise seed derivation mismatch')
        m=dict(manifest);m['eligible']=tuple(tuple(x) for x in m['eligible'])
        m['selected']=tuple(Correction(tuple(c['input']),Label(c['old']),Label(c['new'])) for c in m['selected'])
        apply_manifest(truth,context,NoiseManifest(**m))
    elif row['scope']=='APPROVED_FINAL':raise ValueError('Production raw evidence lacks trusted context/noise replay')
    for c,value in row['conditions'].items():
        if value['name']!=c or value['status']!='COMPLETED':raise ValueError('Incomplete condition in completed unit')
        if c!='SISON' and value['detection'] is not None:raise ValueError('Invented detection metric')
        if c=='SISON' and value['detection']!=measured['detection']:raise ValueError('Detection metrics disagree with raw evidence')
        if value['recovery']!=measured['recovery'][c]:raise ValueError('Recovery metrics disagree with raw evidence')
        if value['validation_count']!=len(raw['validation']):raise ValueError('Validation sample count mismatch')
        if c in ('RND','SISON'):
            if value['actual_trusted_queries']!=measured['queries'][c]:raise ValueError('Query count mismatch')
            flips={tuple(x['input']) for x in raw['corruption_manifest']['selected']}
            queries={tuple(x) for x in raw['queries'][c]}
            from tools.expanded_v7.metrics import query_yield
            if value['selection_yield']!=query_yield(len(queries),len(queries&flips)):raise ValueError('Query yield mismatch')
        if c=='FULL' and (value['actual_trusted_queries'] is not None or not value['reference_cost_policy']):
            raise ValueError('FULL misrepresented as free human intervention')
    if row['conditions']['NC']['actual_trusted_queries']!=0:raise ValueError('NC must not query')
    if row['query_budget']!=measured['queries']:raise ValueError('Budget metadata mismatch')
    # Reconstruct direction-stratified detection without assigning an invented direction to false alarms.
    predicted={tuple(x) for x in raw['predicted_noisy']};flips={tuple(x['input']) for x in raw['corruption_manifest']['selected']}
    for direction,old in [('FAIL_TO_PASS',Label.FAIL),('PASS_TO_FAIL',Label.PASS)]:
        universe={tuple(x) for x in raw['eligible'] if truth[tuple(x)] is old}
        positive=flips&universe;p=predicted&universe
        expected=from_counts(len(p&positive),len(p-positive),len(positive-p),support=len(positive),predicted_count=len(p),total=len(universe))
        if row['direction_detection'][direction]!=expected or row['flip_directions'][direction]!=len(positive):
            raise ValueError('Direction metrics mismatch')
    return row

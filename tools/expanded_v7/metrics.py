"""Independent V7 reporting. Never reads labels into a learner or edits raw results."""
from .common import InvalidEvidence, labelled, unique


def unavailable(status, reason):
    return {'status': status, 'metrics': None, 'reason': reason}


def from_counts(tp, fp, fn, *, support, predicted_count, total=None):
    vals = [tp, fp, fn, support, predicted_count] + ([] if total is None else [total])
    if any(type(x) is not int or x < 0 for x in vals):
        raise InvalidEvidence('Counts must be nonnegative integers, excluding bool')
    if support != tp + fn or predicted_count != tp + fp:
        raise InvalidEvidence('Inconsistent support/predicted count')
    if total is not None and tp + fp + fn > total:
        raise InvalidEvidence('Confusion counts exceed observation universe')
    pd, rd, fd = tp + fp, tp + fn, 2 * tp + fp + fn
    return {
        'status': 'COMPLETED', 'tp': tp, 'fp': fp, 'fn': fn, 'support': support,
        'predicted_count': predicted_count, 'total': total,
        'precision': tp / pd if pd else None,
        'precision_reason': None if pd else 'ZERO_PREDICTED_POSITIVES',
        'recall': tp / rd if rd else None,
        'recall_reason': None if rd else 'NO_POSITIVE_TRUTH_SUPPORT',
        'f1': 2 * tp / fd if rd and fd else None,
        'f1_reason': None if rd and fd else 'NO_POSITIVE_TRUTH_SUPPORT',
    }


def detection(predicted, truth, *, universe):
    p, t, u = unique(predicted), unique(truth), unique(universe)
    if not p <= u or not t <= u:
        raise InvalidEvidence('Prediction or corruption outside fixed training universe')
    return from_counts(len(p & t), len(p - t), len(t - p),
                       support=len(t), predicted_count=len(p), total=len(u))


def recovery(predictions, held_out, *, status='COMPLETED'):
    if status != 'COMPLETED':
        return unavailable(status, 'EXECUTION_NOT_COMPLETED')
    p, t = labelled(predictions), labelled(held_out)
    if not t or set(p) != set(t):
        raise InvalidEvidence('Missing or additional held-out predictions')
    result = {}
    for value in ('PASS', 'FAIL'):
        pos = {x for x in p if p[x] == value}
        truth = {x for x in t if t[x] == value}
        result[value] = from_counts(len(pos & truth), len(pos - truth), len(truth - pos),
                                   support=len(truth), predicted_count=len(pos), total=len(t))
    return result


def query_yield(queries, confirmed):
    if any(type(x) is not int or x < 0 for x in (queries, confirmed)) or confirmed > queries:
        raise InvalidEvidence('Invalid actual query/correction counts')
    return {'queries': queries, 'confirmed': confirmed,
            'yield': confirmed / queries if queries else None,
            'reason': None if queries else 'ZERO_ACTUAL_TRUSTED_QUERIES'}


def matched_queries(sison_inputs, rnd_inputs, *, eligible):
    s, r, e = unique(sison_inputs), unique(rnd_inputs), unique(eligible)
    if not s <= e or not r <= e or len(s) != len(r):
        raise InvalidEvidence('Actual trusted-query budgets differ or include protected inputs')
    return {'status': 'PASS', 'SISON': len(s), 'RND': len(r)}


def report_unit(bundle):
    """New reporting schema; saved predictions are required, never inferred from scores."""
    if bundle.get('status') != 'COMPLETED':
        return unavailable(bundle.get('status', 'INCOMPLETE'), bundle.get('reason', 'INCOMPLETE_UNIT'))
    required = {'NC', 'RND', 'SISON', 'FULL'}
    if set(bundle['conditions']) != required:
        raise InvalidEvidence('Four paired conditions required')
    training = labelled(bundle['clean_training'])
    validation = labelled(bundle['validation'])
    if training.keys() & validation.keys():
        raise InvalidEvidence('Training/held-out overlap')
    corrupted = bundle['corruption_manifest']['selected']
    flips = unique([x['input'] for x in corrupted])
    if not flips <= unique(bundle['eligible']):
        raise InvalidEvidence('Corruption includes a protected or ineligible input')
    expected_noisy = dict(training)
    for row in corrupted:
        from .common import identity, label
        ident = identity(row['input'])
        if ident not in training or label(row['old']) != training[ident] or label(row['new']) == label(row['old']):
            raise InvalidEvidence('Corruption does not flip the declared clean label')
        expected_noisy[ident] = label(row['new'])
    if len(flips) != bundle['corruption_manifest']['number_applied']:
        raise InvalidEvidence('Corruption count mismatch')
    budgets = matched_queries(bundle['queries']['SISON'], bundle['queries']['RND'], eligible=bundle['eligible'])
    for name, rows in bundle['conditions'].items():
        condition = labelled(rows)
        if condition.keys() != training.keys():
            raise InvalidEvidence('Condition changes fixed training identities: ' + name)
        if name in ('RND', 'SISON'):
            queried = unique(bundle['queries'][name])
            for ident in condition:
                if condition[ident] != expected_noisy[ident] and (ident not in queried or condition[ident] != training[ident]):
                    raise InvalidEvidence('Condition changes an unqueried label or contradicts clean truth')
    if labelled(bundle['conditions']['FULL']) != training:
        raise InvalidEvidence('FULL does not restore clean labels')
    if labelled(bundle['conditions']['NC']) != expected_noisy:
        raise InvalidEvidence('NC does not share the declared corruption')
    measured_detection = detection(bundle['predicted_noisy'], [x['input'] for x in corrupted],
                                   universe=bundle['eligible'])
    if 'reported_counts' in bundle:
        for name in ('tp', 'fp', 'fn', 'support', 'predicted_count'):
            if bundle['reported_counts'].get(name) != measured_detection[name]:
                raise InvalidEvidence('Saved counts disagree with independent prediction reconstruction')
    return {'schema_version': 7, 'status': 'COMPLETED', 'queries': budgets,
            'detection': measured_detection,
            'recovery': {name: recovery(bundle['validation_predictions'][name], bundle['validation'])
                         for name in sorted(required)}}

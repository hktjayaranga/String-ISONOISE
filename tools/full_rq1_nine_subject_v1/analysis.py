"""Descriptive aggregation of independently supplied metrics, never pooled inputs.

Missing runs and pairs remain in denominators. No significance inference, metric
imputation, dataset acceptance, or historical reuse authorization is performed.
"""
from collections import Counter
from statistics import mean, stdev
from tools.full_rq1_campaign_v3.common import require, SEEDS, ARMS


def description(values):
    return {'n': len(values), 'mean': mean(values) if values else None,
            'sd': stdev(values) if len(values) > 1 else None,
            'min': min(values) if values else None, 'max': max(values) if values else None}


def analyse(jobs, terminals, dataset_counts, dataset_bindings):
    require(len({j['job_id'] for j in jobs}) == len(jobs), 'Duplicate job')
    index = {j['job_id']: j for j in jobs}
    require(set(terminals) <= set(index), 'Unknown terminal')
    for key, row in terminals.items():
        require(row['job'] == index[key], 'Terminal job changed')
        require(row['status'] == 'VERIFIED' or row.get('metrics') is None,
                'Failed run cannot contribute measured metrics')
        if row['status'] == 'VERIFIED':
            m = row['metrics']; require(type(m) is dict, 'Verified metrics absent')
            sid = row['job']['subject']
            require(row.get('dataset_sha256') == dataset_bindings[sid] and
                    m.get('n') == sum(dataset_counts[sid].values()),
                    'Verified run uses another dataset or denominator')
            require(all(type(m.get(k)) in (int, float) and 0 <= m[k] <= 1
                        for k in ('accuracy', 'fail_recall')), 'Invalid accuracy/recall')
            for k in ('fail_precision', 'fail_f1'):
                require(m.get(k) is None or type(m[k]) in (int, float) and 0 <= m[k] <= 1,
                        'Invalid precision/F1')
    subjects = {}
    for sid in dict.fromkeys(j['subject'] for j in jobs):
        group = [j for j in jobs if j['subject'] == sid]
        counts = dataset_counts[sid]
        require(set(counts) == {'PASS', 'FAIL'} and all(type(v) is int and v >= 5 for v in counts.values()),
                'Missing valid dataset class counts')
        arms = {}
        for arm, _ in ARMS:
            current = [j for j in group if j['arm'] == arm]
            measured = []
            for j in current:
                if terminals.get(j['job_id'], {}).get('status') != 'VERIFIED': continue
                row = terminals[j['job_id']]
                noise, queries, runtime = (row.get(k) or {} for k in ('noise', 'queries', 'runtime'))
                measured.append(dict(row['metrics'],
                    realized_noise=noise.get('realized_noise_rate') if noise.get('realized_noise_rate_defined') else None,
                    queries=queries.get('logical_human_queries'),
                    cached_queries=queries.get('cached_pair_role_requests'),
                    invalid_queries=queries.get('invalid_or_blocked'),
                    unique_labels=queries.get('new_unique_active_labels'),
                    physical_executions=queries.get('physical_executions'),
                    learning_seconds=runtime.get('worker')))
            arms[arm] = {'intended': len(current), 'verified': len(measured),
                         'missing': len(current) - len(measured),
                         'metrics': {k: description([m[k] for m in measured if m.get(k) is not None])
                                     for k in ('accuracy', 'fail_recall', 'fail_precision', 'fail_f1',
                                               'realized_noise', 'queries', 'cached_queries', 'invalid_queries',
                                               'unique_labels', 'physical_executions', 'learning_seconds')}}
        pairs = {}
        for arm, _ in ARMS[1:]:
            deltas = []
            for seed in SEEDS:
                js = [j for j in group if j['seed'] == seed and j['arm'] in {'CLEAN', arm}]
                if len(js) == 2 and all(terminals.get(j['job_id'], {}).get('status') == 'VERIFIED' for j in js):
                    values = {j['arm']: terminals[j['job_id']]['metrics']['accuracy'] for j in js}
                    deltas.append(values[arm] - values['CLEAN'])
            n = sum(j['arm'] == arm for j in group); missing = n - len(deltas)
            pairs[arm] = {'observed_noisy_minus_clean': description(deltas), 'intended': n,
                          'missing': missing,
                          'full_grid_mean_bounds': [(sum(deltas) - missing) / n,
                                                    (sum(deltas) + missing) / n] if n else None}
        subjects[sid] = {'family': group[0]['family'], 'validation_counts': counts,
                         'majority_pass_baseline': counts['PASS'] / sum(counts.values()),
                         'arms': arms, 'pairs': pairs}
    aggregate = {}
    for arm, _ in ARMS[1:]:
        values = {sid: s['pairs'][arm]['observed_noisy_minus_clean']['mean'] for sid, s in subjects.items()}
        family = {f: [values[sid] for sid, s in subjects.items() if s['family'] == f and values[sid] is not None]
                  for f in dict.fromkeys(s['family'] for s in subjects.values())}
        family_means = {f: mean(v) if v else None for f, v in family.items()}
        aggregate[arm] = {'available_subject_macro_mean': mean([v for v in values.values() if v is not None])
                          if any(v is not None for v in values.values()) else None,
                          'family_means': family_means,
                          'available_family_macro_mean': mean([v for v in family_means.values() if v is not None])
                          if any(v is not None for v in family_means.values()) else None,
                          'missing_subjects': [k for k, v in values.items() if v is None],
                          'not_pooled_input_accuracy': True}
    return {'intended': len(jobs), 'attempted': len(terminals),
            'unattempted': len(jobs) - len(terminals),
            'terminal_counts': dict(Counter(r['status'] for r in terminals.values())),
            'subjects': subjects, 'cross_subject_descriptive_only': aggregate,
            'independent_run_verification_required': True}

"""Small deterministic analysis primitives for future saved, completed outcomes."""
from collections import defaultdict
from random import Random
from statistics import mean
import math

from .common import InvalidEvidence


def subject_summaries(rows, *, value='difference', collapse_realized_doses=True):
    cells, seen = defaultdict(list), set()
    for row in rows:
        unit = (row['subject'], row['rate'], row['seed'])
        if unit in seen:
            raise InvalidEvidence('Duplicate repeated-unit observation')
        seen.add(unit)
        if row['status'] != 'COMPLETED' or row[value] is None:
            continue
        if type(row[value]) not in (int, float) or not math.isfinite(row[value]):
            raise InvalidEvidence('Nonfinite or malformed measured outcome')
        dose = row['realized_dose'] if collapse_realized_doses else row['rate']
        cells[(row['family'], row['configuration'], row['subject'], row['seed'], dose)].append(row[value])
    per_dose, per_subject = defaultdict(list), defaultdict(list)
    for (family, config, subject, seed, dose), values in cells.items():
        per_dose[(family, config, subject, dose)].append(mean(values))
    for (family, config, subject, dose), values in per_dose.items():
        per_subject[(family, config, subject)].append(mean(values))
    return [{'family': f, 'configuration': c, 'subject': s, 'value': mean(values)}
            for (f, c, s), values in sorted(per_subject.items())]


def aggregate(subjects, *, configuration_weighted=False):
    groups = defaultdict(list)
    for row in subjects:
        group = row['configuration'] if configuration_weighted else row['subject']
        groups[(row['family'], group)].append(row['value'])
    families = defaultdict(list)
    for (family, _), values in groups.items():
        families[family].append(mean(values))
    means = {family: mean(values) for family, values in families.items()}
    return {'families': means, 'family_balanced_mean': mean(means.values()) if means else None}


def cluster_interval(subjects, *, seed, resamples=10000, configuration_weighted=False):
    if not subjects or type(resamples) is not int or resamples < 2:
        raise InvalidEvidence('No subject outcomes or insufficient bootstrap replicates')
    clusters = defaultdict(lambda: defaultdict(list))
    for row in subjects:
        clusters[row['family']][row['configuration']].append(row)
    rng, estimates = Random(seed), []
    for _ in range(resamples):
        sampled = []
        for family, configs in sorted(clusters.items()):
            keys = sorted(configs)
            for index, chosen in enumerate(rng.choices(keys, k=len(keys))):
                for row in configs[chosen]:
                    sampled.append({**row, 'subject': (row['subject'], index), 'configuration': (chosen, index)})
        estimates.append(aggregate(sampled, configuration_weighted=configuration_weighted)['family_balanced_mean'])
    estimates.sort()
    return {'lower': estimates[int(.025 * (resamples - 1))],
            'upper': estimates[int(.975 * (resamples - 1))],
            'resamples': resamples, 'seed': seed,
            'interpretation': 'content-cluster uncertainty conditional on fixed validation sets and observed seed schedule'}

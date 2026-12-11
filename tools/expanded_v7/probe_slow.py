"""Bounded original Levenshtein cases 2/3, never a final experiment."""
from pathlib import Path

from .bounded_quix import probe
from .common import create_json, read
from .prepare import OUT, V5


def main():
    subject = next(x for x in read(V5 / 'exact_proposed_cohort_manifest_200.json')['subjects']
                   if x['subject_identifier'] == 'levenshtein')
    path = Path(subject['original_test_suite_path'])
    import json
    lines = path.read_text().splitlines()
    records = []
    for index in (2, 3):
        value, expected = json.loads(lines[index])
        runs = [probe(path.parents[1], 'levenshtein', tuple(value), timeout=2) for _ in range(2)]
        records.append({'original_index': index, 'input': value, 'original_expected': expected,
                        'timeout_seconds_per_program': 2, 'runs': runs})
    create_json(OUT / 'levenshtein_slow_original_cases.json', {'scope': 'DISPOSABLE_NONFINAL', 'cases': records})
    print([(r['original_index'], [v['status'] for v in r['runs']]) for r in records])


if __name__ == '__main__':
    main()

"""V7 non-final preparation CLI. It never invokes NC/RND/SISON/FULL."""
import argparse
from collections import Counter
from pathlib import Path

from .common import create_json, read, sha
from .packaging import prepare_subject, source_input, verify_mirror, verify_split

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'assessments/expanded-experiment-preparation-v7-20261104'
V4 = ROOT / 'assessments/grammar2fix-final-cohort-readiness-v4-20261103'
V5 = ROOT / 'assessments/grammar2fix-methodological-closure-v5-20261104'


def suite_hash(subject):
    import hashlib
    path = Path(subject['original_test_suite_path'])
    if subject['benchmark_family'] == 'QuixBugs':
        return sha(path)
    if subject['benchmark_family'] == 'Codeflaws':
        pairs = [(p, p.with_name(p.name.replace('input', 'output')))
                 for p in path.iterdir() if p.is_file() and 'input-' in p.name]
    else:
        pairs = [(p, p.with_name(p.name.replace('in', 'out')))
                 for p in path.iterdir() if p.is_file() and p.name.endswith('in') and '_' not in p.name]
    h = hashlib.sha256()
    for pair in sorted(pairs):
        for p in pair:
            h.update(str(p).encode())
            h.update(b'\0')
            h.update(bytes.fromhex(sha(p)) if p.is_file() else b'MISSING')
    return h.hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['verify', 'mirrors', 'noise', 'quix', 'clean'])
    args = parser.parse_args()
    manifest = read(V5 / 'exact_proposed_cohort_manifest_200.json')
    subjects = manifest['subjects']
    splits = read(V4 / 'validated_training_heldout_split_plan_200.json')['subjects']
    by_key = {(s['benchmark_family'], s['subject_identifier']): s for s in splits}
    if args.action == 'verify':
        from string_isonoise.grammar2fix.evidence_loader import load_evidence
        report = {'status': 'PASS', 'subjects': [], 'sources': []}
        for x in subjects:
            split = by_key[x['benchmark_family'], x['subject_identifier']]
            checked = verify_split(x, split)
            if suite_hash(x) != x['original_suite_sha256']:
                raise ValueError('Original suite hash mismatch: ' + x['subject_identifier'])
            e = load_evidence(Path(x['clean_evidence_path']))
            if sha(Path(x['clean_evidence_path']) / 'evidence.jsonl') != x['clean_evidence_sha256']:
                raise ValueError('V4 evidence file changed')
            if set(e.T) & set(checked['validation']):
                raise ValueError('V4 clean mutation evidence overlap')
            if len(e.T) != x['clean_training_count']:
                raise ValueError('Training count mismatch')
            report['subjects'].append({'subject': x['subject_identifier'], 'family': x['benchmark_family'],
                                       'clean_count': len(e.T), 'validation_count': len(checked['validation']),
                                       'source_suite_hashes_match': True, 'zero_overlap': True})
        for version in range(1, 6):
            dirs = [p for p in (ROOT / 'assessments').iterdir() if f'-v{version}-' in p.name]
            report['sources'].append({'version': version, 'paths': [str(p) for p in dirs]})
        ledger = read(V4 / 'collision_identity_ledger_50.json')
        report['collision_subjects'] = len(ledger)
        report['removed_original_validation'] = sum(len(x['removed_original_heldout_cases']) for x in ledger)
        report['families'] = dict(Counter(x['benchmark_family'] for x in subjects))
        create_json(OUT / 'source_recheck_200.json', report)
        print('PASS', len(report['subjects']), report['families'], report['removed_original_validation'])
    elif args.action == 'mirrors':
        receipts = []
        for i, subject in enumerate(subjects):
            receipt = prepare_subject(subject, by_key[subject['benchmark_family'], subject['subject_identifier']],
                                      OUT / 'disposable_train_only_mirrors' / f'{i:03d}')
            verify_mirror(receipt)
            receipts.append(receipt)
        create_json(OUT / 'provisional_package_manifests_200.json', {'scope': 'DISPOSABLE_NONFINAL', 'subjects': receipts})
        print('PASS', len(receipts), 'train-only mirrors verified; no production generation')
    elif args.action == 'noise':
        from string_isonoise.grammar2fix.evidence_loader import load_evidence
        from .noise import audit_evidence
        result = []
        for subject in subjects:
            audit = audit_evidence(load_evidence(Path(subject['clean_evidence_path'])),
                                   subject=subject['subject_identifier'], seeds=[101 * n for n in range(1, 31)])
            result.append({'subject': subject['subject_identifier'], 'family': subject['benchmark_family'], **audit})
        create_json(OUT / 'disposable_30_seed_noise_verification.json', {
            'scope': 'V4_DISPOSABLE_EVIDENCE_ONLY', 'status': 'PASS', 'subjects': result,
            'units_checked': sum(x['units_checked'] for x in result),
            'alias_subjects': sum(x['alias_repetitions'] > 0 for x in result)})
        print('PASS', sum(x['units_checked'] for x in result), 'noise plans only; no experimental conditions')
    elif args.action == 'quix':
        from .bounded_quix import probe
        results = []
        for subject in subjects:
            if subject['benchmark_family'] != 'QuixBugs':
                continue
            split = by_key['QuixBugs', subject['subject_identifier']]
            root = Path(subject['original_test_suite_path']).parents[1]
            for row in [split['protected_failing_input']] + split['validation']:
                x = source_input(row)
                reps = [probe(root, subject['subject_identifier'], x, timeout=2) for _ in range(2)]
                expected = None
                if subject['subject_identifier'] == 'is_valid_parenthesization':
                    depth, expected = 0, True
                    for c in x[0]:
                        depth += 1 if c == '(' else -1
                        if depth < 0: expected = False
                    expected = expected and depth == 0
                elif subject['subject_identifier'] == 'levenshtein':
                    a, b = x
                    previous = list(range(len(b) + 1))
                    for i, left in enumerate(a, 1):
                        current = [i]
                        for j, right in enumerate(b, 1):
                            current.append(min(current[-1] + 1, previous[j] + 1, previous[j-1] + (left != right)))
                        previous = current
                    expected = previous[-1]
                stable = all(r['label'] == row['label'] for r in reps)
                if expected is not None:
                    stable = stable and all(r['executions']['golden'].get('value') == expected for r in reps)
                results.append({'subject': subject['subject_identifier'], 'input': list(x),
                                'expected_label': row['label'], 'independent_expected_value': expected,
                                'matches_and_stable': stable, 'repetitions': reps})
        create_json(OUT / 'quixbugs_actual_validation_recheck.json', {
            'status': 'PASS' if all(r['matches_and_stable'] for r in results) else 'FAIL', 'cases': results})
        print('actual bounded QuixBugs checks', len(results), 'matching', sum(x['matches_and_stable'] for x in results))
    else:
        from .packaging import generate_disposable
        packages = read(OUT / 'provisional_package_manifests_200.json')['subjects']
        # One Python and one C subject, chosen by identity before this check, no model selection.
        selected = [next(p for p in packages if p['subject_identifier'] == 'is_valid_parenthesization'), packages[0]]
        reports = []
        for i, receipt in enumerate(selected):
            try:
                result = generate_disposable(receipt, OUT / 'new_disposable_clean' / str(i),
                    seed=17, whole_timeout=60, oracle_timeout=2)
            except Exception as exc:
                result = {'status': 'FAILED', 'error_type': type(exc).__name__, 'reason': str(exc)}
            reports.append({'subject': receipt['subject_identifier'], 'scope': 'DISPOSABLE_NONFINAL', **result})
        create_json(OUT / 'disposable_clean_generation_checks.json', reports)
        print(reports)


if __name__ == '__main__':
    main()

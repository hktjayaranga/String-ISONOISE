"""Read-only re-audit of saved disposable integration evidence; no learner runs."""
from tools.expanded_v7.common import create_json, read, sha
from .audit_run import ROOT, OUT
from .full_learning import audit


def verify():
    report = read(OUT/'full_grammar2fix_integration_test_report.json')
    receipt = next(x for x in read(ROOT/'assessments/expanded-experiment-preparation-v7-20261104/provisional_package_manifests_200.json')['subjects'] if x['subject_identifier']=='lcs_length')
    for path, fingerprint in report['raw_run_fingerprints'].items():
        assert sha(path) == fingerprint, path
    for row in report['executions']:
        row['audit'] = audit(row['output'], receipt)
    for row in report['executions'][:4]:
        a = row['audit']
        assert a['actual_learning_label_queries'] == a['unique_nonseed_learning_inputs'] + a['protected_seed_learning_rechecks']
        assert a['logical_learning_calls'] == a['actual_learning_label_queries'] + a['logical_cache_hits']
        assert a['actual_learning_program_executions'] == 2*a['actual_learning_label_queries'] + a['auxiliary_buggy_only_program_probes']
    return report


def main():
    path = OUT/'full_grammar2fix_integration_test_report.json'
    previous = read(path)
    create_json(OUT/'full_grammar_query_count_report_revision1.json', previous)
    report = verify()
    report['query_count_correction'] = ('Label-request count uses paired golden executions; buggy-only extension probes are separate. '
        'The preceding V8 report revision is preserved; all original run fingerprints were rechecked unchanged.')
    import json
    path.write_text(json.dumps(report, indent=2, sort_keys=True)+'\n')
    print([(r['name'], r['audit'].get('actual_learning_label_queries'), r['audit'].get('auxiliary_buggy_only_program_probes')) for r in report['executions']])


if __name__ == '__main__':
    main()

"""Independent static reconstruction only; does not execute the frozen tests."""
import ast
import json
from pathlib import Path
from tools.full_rq1_campaign_v3.common import ROOT, load, bound, sha, require
from tools.full_rq1_campaign_v3.ledger import replay
from .qualification import original_scope

B = ROOT / 'assessments/full-rq1-nine-subject-qualification-v2-20261119'


def verify():
    old, scope = original_scope()
    report = load(B / 'ALL_ROUTE_STATIC_EVIDENCE.json')
    intent = load(B / 'QUALIFICATION_BATCH_INTENT_PENDING.json')
    require(report['qualified_subjects'] == 0 and report['source_calls'] == 0 and
            intent['executable'] is False and intent['qualification_results'] == {'PASS': 0, 'BLOCKED': 2, 'UNRESOLVED': 7},
            'Static review cannot promote a source')
    require({r['canonical_identity'] for r in report['rows']} == set(scope), 'Roster substituted')
    from tools.full_rq1_campaign_v3.manifest import job_id
    for r in report['rows']:
        s = scope[r['canonical_identity']]
        for role in ('buggy', 'golden'):
            require(sha(s[role + '_program_path']) == s[role + '_sha256'] == r['source_sha256'][role],
                    'Source hash changed')
        truth = load(bound(r['training_truth']))
        failing = [t['input'] for t in truth['truth'] if t['outcome'] == 'DEFINED_FAIL']
        require(failing == r['all_original_failure_inputs'] and
                set(truth['protected_by_seed']) == {str(101 * k) for k in range(1, 31)} and
                all(v in failing for v in truth['protected_by_seed'].values()), 'Seed truth/selection changed')
        training = load(bound(s['training']))['cases']; a = len(failing[0])
        upper = max(max(sum(map(len, t[0])) + a - 1 for t in training),
                    2 * (max(sum(map(len, v)) for v in failing) + 19 * 5 * a) + a - 1,
                    max(sum(map(len, v)) for v in failing) + 19 * 5 * a + a - 1 + 10)
        require(upper == r['conservative_serialized_query_bound'], 'Length arithmetic differs')
        data = load(bound(s['validation']))['validation']
        inside = [t['input_sha256'] for t in data if sum(map(len, t['input'])) + a - 1 <= upper and
                  all(set(v) <= set(r['generated_alphabet']) for v in t['input'])]
        require(len(inside) == r['validation_inside_conservative_envelope'] == 64 and
                r['inside_envelope_input_ids'] == inside and r['separation_proven'] is False,
                'Coarse-envelope overlap was misrepresented as separation or contamination')
        for locs in r['routes'].values():
            for loc in locs:
                require(sha(loc['path']) == loc['sha256'] == old['dependencies'][loc['path']], 'Route source changed')
    rows = replay(Path(old['output_root']) / 'outcomes.jsonl')
    starts = {r['job_id'] for r in rows if r['event'] == 'START'}
    learning = intent['conditional_seven_grid']['learning']
    original = {j['job_id']: j for j in old['plan']['learning']}
    require(len(learning) == 840 and all(original[j['job_id']] == j for j in learning), 'Original scientific grid changed')
    require(sum(j['job_id'] in starts for j in learning) == 4 and
            len(intent['untouched_seven_job_ids']) == 836 and
            {j['job_id'] for j in learning if j['job_id'] not in starts} == set(intent['untouched_seven_job_ids']),
            'Consumed or untouched identity accounting changed')
    inventory = load(B / 'IMPLEMENTATION_SHA256.json')
    for path, expected in inventory.items():
        require(sha(path) == expected, 'Additive source/test binding changed')
        ast.parse(Path(path).read_text())
    old_body = (ROOT / 'tools/full_rq1_oracle_replay_v2/worker.py').read_text()
    new_body = (ROOT / 'tools/full_rq1_nine_subject_v2/replay_worker.py').read_text()
    start = "    subject = settings['source']"
    require(old_body[old_body.index(start):old_body.index('        from .model import finish_export')] ==
            new_body[new_body.index(start):new_body.index('        from tools.full_rq1_oracle_replay_v2.model import finish_export')],
            'Native learning body changed')
    from .regression import inspect
    m, _ = inspect()
    names = [n.name for n in ast.parse(Path(m['test_file']).read_text()).body
             if isinstance(n, ast.FunctionDef) and n.name.startswith('test_')]
    require(names == m['test_ids'] and len(names) == 20, 'Frozen regression identity mismatch')
    return {'status': 'SHARED_QUALIFICATION_STATIC_RECONCILED', 'source_calls': 0,
            'learning_runs': 0, 'tests_executed': 0, 'tests_prepared': 20,
            'native_learning_body_byte_equal': True, 'seven_qualified': 0,
            'seven_consumed': 4, 'seven_untouched': 836,
            'source_safety_proof_reviews_pending': True, 'old_validation_separation_not_certified': True,
            'regression_manifest_sha256': sha(B / 'REGRESSION_MANIFEST_PENDING.json')}


if __name__ == '__main__': print(json.dumps(verify(), indent=2, sort_keys=True))

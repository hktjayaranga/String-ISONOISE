"""Source-pinned conservative route analysis; no candidate code is imported.

Bounds are overapproximations, not reachability or completion claims. Every
remaining subject is assessed in the same pass, using ALL original failing seeds.
"""
import string
import ast
from pathlib import Path
from tools.full_rq1_campaign_v3.common import ROOT, load, sha, bound, require
from tools.full_rq1_campaign_v3.manifest import job_id
from tools.full_rq1_campaign_v3_native_qualification_v1.support import ROUTES, REQUIRED_NATIVE_FILES
from .qualification import original_scope

KNOWN_BLOCKED = {('IntroClass Syllables', 1), ('IntroClass Checksum', 4)}
NATIVE = Path('/home/thilina-jayaranga/Documents/grammar2fix')


def source_location(path, start, end, dependencies):
    require(str(path) in dependencies and sha(path) == dependencies[str(path)], 'Pinned route implementation changed')
    require(1 <= start <= end <= len(path.read_text().splitlines()), 'Route source location out of bounds')
    return {'path': str(path), 'sha256': sha(path), 'line_start': start, 'line_end': end}


def inspect_all():
    old, roster = original_scope(); rows = []
    native = {str(NATIVE / name): sha(NATIVE / name) for name in REQUIRED_NATIVE_FILES}
    require(all(old['dependencies'].get(p) == h for p, h in native.items()), 'Learner/driver fingerprint changed')
    calls = []
    names = {'ask_human', 'run_test', 'get_test_cases', 'find_minimize_input', 'prefix_fuzz',
             'suffix_fuzz', 'get_character_class', 'custom_mutations', 'get_mutated_testcase', 'evaluate_tcase'}
    for filename, fingerprint in native.items():
        for node in ast.walk(ast.parse(Path(filename).read_text())):
            if isinstance(node, ast.Call):
                name = node.func.attr if isinstance(node.func, ast.Attribute) else node.func.id if isinstance(node.func, ast.Name) else None
                if name in names:
                    calls.append({'path': filename, 'sha256': fingerprint, 'line': node.lineno,
                                  'line_end': node.end_lineno, 'call': name})
    for s in roster.values():
        sid = s['canonical_identity']; family = s['benchmark_family']
        truth_path = Path(old['output_root']) / 'runs' / job_id(sid, 0, 'PREFLIGHT') / 'preflight_truth.json'
        truth = load(truth_path); train = load(bound(s['training'])); data = load(bound(s['validation']))
        failing = [r['input'] for r in truth['truth'] if r['outcome'] == 'DEFINED_FAIL']
        require(failing and [r['input'] for r in truth['truth']] == [r[0] for r in train['cases']],
                'Training truth/order mismatch')
        arity = len(failing[0]); require(arity in (1, 2), 'Unreviewed native arity')
        require(all(len(v) == arity and all('_' not in part for part in v) for v in failing),
                'Original failing-seed delimiter conflict')
        S = max(sum(map(len, v)) for v in failing)
        A = [max(len(v[i]) for v in failing) for i in range(arity)]
        # Each successful component mutation adds <=19 chars, at most five
        # cumulative secondary-seed rounds. Retries restart from the given seed.
        M = S + 95 * arity
        maximum = max(max(sum(map(len, r[0])) + arity - 1 for r in train['cases']), 2 * M + arity - 1, M + arity - 1 + 10)
        generated_alphabet = set(string.ascii_letters + string.digits + string.punctuation.replace('_', ''))
        generated_alphabet.update(''.join(part for v in failing for part in v))
        GE = {'Codeflaws': 'Codeflaws_GE.py', 'QuixBugs': 'QuixBugs_GE.py'}.get(family, 'Introclass_GE.py')
        route_map = {
            'original_loader': [(GE, 150, 186)], 'prescan': [(GE, 150, 186)],
            'initial_minimization': [('Utils/DeltaMinimize.py', 45, 166)],
            'secondary_minimization': [('Utils/DeltaMinimize.py', 45, 166)],
            'hsc_prefix': [('Utils/HSCFuzzer.py', 19, 51)],
            'hsc_suffix': [('Utils/HSCFuzzer.py', 56, 85)],
            'hsc_concatenation': [('Utils/HSCFuzzer.py', 56, 85)],
            'character_fuzz': [('Utils/CharacterFuzz.py', 16, 148)],
            'mutation': [(GE, 36, 100), (GE, 245, 290)],
            'direct_source_oracle': [('Drivers/' + {'Codeflaws': 'CodeflawsDriver.py', 'QuixBugs': 'QuixbugsDriver.py'}.get(family, 'IntroClassDriver.py'), 1, 45)],
            'human_label_oracle': [(GE, 150, 186), ('Utils/DeltaMinimize.py', 62, 114)]}
        require(set(route_map) == set(ROUTES), 'Missing query route')
        routes = {k: [source_location(NATIVE / path, start, end, old['dependencies'])
                      for path, start, end in locs] for k, locs in route_map.items()}
        inside = [r['input_sha256'] for r in data['validation'] if
                  sum(map(len, r['input'])) + arity - 1 <= maximum and
                  all(set(part) <= generated_alphabet for part in r['input'])]
        known = (family, s['rank_in_family']) in KNOWN_BLOCKED
        issues = ['Accepted historical dataset has no reviewed full-route separation certificate.']
        if maximum > min(c['max_length'] for c in s['domain']['components']):
            issues.append('Available serialized bound alone does not certify each approved component length; a tighter component/path proof is needed, not an inferred reachable overflow.')
        if s['source_guards'].get('scanf_s_requires_token'):
            issues.append('Need a source-bound proof excluding whitespace-only/empty/oversized tokens from every required route.')
        if family != 'QuixBugs':
            issues.append('Need C definedness and GNU echo option-only exclusion proof; broad character boxes alone are insufficient.')
        if arity == 2:
            issues.append('Two-argument fallback preserves source-call arity, but missing delimiter can trigger native del-counter KeyError; this is a learner failure, not an invented label.')
        rows.append({'canonical_identity': sid, 'family': family, 'rank': s['rank_in_family'],
                     'status': 'BLOCKED' if known else 'UNRESOLVED',
                     'known_recorded_counterexample': known, 'routes': routes,
                     'source_sha256': {r: s[r + '_sha256'] for r in ('buggy', 'golden')},
                     'training_truth': {'path': str(truth_path), 'sha256': sha(truth_path)},
                     'all_original_failure_inputs': failing, 'arity': arity, 'largest_failure_data_length': S,
                     'largest_failure_component_lengths': A, 'mutation_component_increment': 95,
                     'secondary_seed_data_bound': M, 'conservative_serialized_query_bound': maximum,
                     'conservative_bound_is_not_reachability': True,
                     'generated_alphabet': ''.join(sorted(generated_alphabet)),
                     'no_generated_underscore': '_' not in generated_alphabet,
                     'native_two_input_fallback': arity == 2,
                     'two_input_at_least_one_component_bound': max(A) + 105 if arity == 2 else None,
                     'validation_inside_conservative_envelope': len(inside),
                     'inside_envelope_input_ids': inside, 'historical_validation_count': len(data['validation']),
                     'separation_proven': False, 'support_certified': False, 'issues': issues,
                     'potential_prospective_separator_not_approved':
                         'Reserved underscore marker plus exact original-suite exclusions; generated queries contain no underscore, but original pre-scan may.' if arity == 1 else
                         'Both components longer than the correlated short-component bound, or a whitespace marker when absent from all generated support; requires explicit population review.'})
    return {'status': 'STATIC_ALL_ROUTE_ANALYSIS_NOT_ELIGIBILITY', 'rows': rows,
            'native_oracle_and_generation_callsite_inventory': calls,
            'source_calls': 0, 'native_files': native, 'qualified_subjects': 0,
            'finite_source_calls_cannot_prove_adaptive_support_or_separation': True}

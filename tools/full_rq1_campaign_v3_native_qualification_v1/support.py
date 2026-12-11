"""Mechanically checked support languages with independently reviewed proof obligations.

This module cannot prove arbitrary C/Python definedness or analyze all GE branches.
A signed review is mandatory, not a substitute for the separately bound proof text.
No finite observation or alphabet scan is accepted as an all-query certificate.
"""
from .core import (ARMS, SEEDS, checked_ref, digest, exact_keys, read_ref,
                   require, require_personal_review, sha)
from .contracts import verify_contract

ROUTES = ('original_loader', 'prescan', 'initial_minimization', 'hsc_prefix',
          'hsc_suffix', 'hsc_concatenation', 'character_fuzz', 'mutation',
          'secondary_minimization', 'direct_source_oracle', 'human_label_oracle')
OBLIGATIONS = ('all_oracle_callsites', 'all_adaptive_label_branches', 'all_possible_protected_seeds',
               'all_secondary_seeds', 'length_arithmetic_bounds', 'serialization_and_transport',
               'both_sources_defined_on_support', 'cache_and_direct_calls',
               'heldout_labels_and_membership_not_used')
REQUIRED_NATIVE_FILES = ('Utils/DeltaMinimize.py', 'Utils/CharacterFuzz.py', 'Utils/HSCFuzzer.py',
                         'Codeflaws_GE.py', 'Introclass_GE.py', 'QuixBugs_GE.py',
                         'Drivers/CodeflawsDriver.py', 'Drivers/IntroClassDriver.py',
                         'Drivers/QuixbugsDriver.py')


def language(value):
    """Finite union of tuple boxes. No regex evaluation or candidate generation."""
    require(type(value) is list and 0 < len(value) <= 64, 'Bounded support boxes required')
    arity = None
    for box in value:
        require(type(box) is list and 0 < len(box) <= 8, 'Tuple box arity invalid')
        arity = len(box) if arity is None else arity
        require(len(box) == arity, 'Mixed support arity')
        for c in box:
            exact_keys(c, ('alphabet', 'min_length', 'max_length'), 'Malformed support box')
            require(type(c['alphabet']) is str and bool(c['alphabet']) and
                    all(ord(x) < 128 for x in c['alphabet']) and
                    type(c['min_length']) is int and type(c['max_length']) is int and
                    0 <= c['min_length'] <= c['max_length'] <= 1000000, 'Invalid support bounds')
    return value


def contains(value, boxes):
    language(boxes)
    require(type(value) in (tuple, list) and all(type(x) is str for x in value), 'String tuple required')
    return any(len(value) == len(box) and all(c['min_length'] <= len(s) <= c['max_length'] and
               set(s) <= set(c['alphabet']) for s, c in zip(value, box)) for box in boxes)


def box_subset(inner, outer):
    return len(inner) == len(outer) and all(b['min_length'] <= a['min_length'] and
        a['max_length'] <= b['max_length'] and set(a['alphabet']) <= set(b['alphabet'])
        for a, b in zip(inner, outer))


def verify_certificate(certificate, contract, review):
    verify_contract(contract)
    exact_keys(certificate, ('schema', 'contract_sha256', 'upstream_files', 'route_map',
                            'routes', 'language', 'scope', 'proof', 'obligations'),
               'Certificate fields changed')
    require(certificate['schema'] == 'native-query-support-certificate-v1' and
            certificate['contract_sha256'] == digest(contract), 'Stale contract certificate')
    # Route map and proof are externally authored/reviewed, never auto-issued by lexical scan.
    route_map = read_ref(certificate['route_map'])
    exact_keys(route_map, ('routes', 'upstream_sha256'), 'Route map schema changed')
    require(set(route_map['routes']) == set(ROUTES), 'Native oracle route coverage incomplete')
    files = certificate['upstream_files']
    require(type(files) is list and bool(files), 'Pinned learner files absent')
    current = {str(checked_ref(ref)): ref['sha256'] for ref in files}
    require(len(current) == len(files) and current == route_map['upstream_sha256'],
            'Route map learner fingerprints changed')
    execution = read_ref(contract['execution_binding'])
    require(execution.get('upstream_sha256') == current and
            all(any(p.endswith('/' + name) for p in current) for name in REQUIRED_NATIVE_FILES),
            'Incomplete pinned native learner/driver inventory')
    dependencies = read_ref(execution['dependency_inventory'])
    require(type(dependencies) is dict and bool(dependencies), 'Complete dependency inventory absent')
    for path, expected in dependencies.items():
        checked_ref({'path': path, 'sha256': expected})
    require(set(certificate['routes']) == set(ROUTES), 'Certificate route missing')
    boxes = language(certificate['language'])
    require(all(len(b) == len(contract['domain']['components']) for b in boxes), 'Support arity mismatch')
    for route in ROUTES:
        entries = route_map['routes'][route]
        require(type(entries) is list and bool(entries), 'Unmapped oracle route')
        for loc in entries:
            exact_keys(loc, ('path', 'line_start', 'line_end'), 'Malformed route source location')
            require(loc['path'] in current and type(loc['line_start']) is int and
                    type(loc['line_end']) is int and 1 <= loc['line_start'] <= loc['line_end'],
                    'Unbound route location')
            from pathlib import Path
            require(loc['line_end'] <= len(Path(loc['path']).read_text().splitlines()), 'Route line past EOF')
        rb = language(certificate['routes'][route])
        require(all(any(box_subset(b, outer) for outer in boxes) for b in rb),
                'Route language escapes declared total support')
    exact_keys(certificate['scope'], ('base_seeds', 'arms', 'seed_basis'), 'Incomplete adaptive scope')
    require(certificate['scope'] == {'base_seeds': SEEDS, 'arms': ARMS,
                                    'seed_basis': 'ALL_ORIGINAL_PERMITTED_FAILING_SEEDS'},
            'Certificate does not cover all planned arms/seeds/possible original seeds')
    exact_keys(certificate['obligations'], OBLIGATIONS, 'Proof obligation omitted')
    require(all(type(v) is str and bool(v.strip()) for v in certificate['obligations'].values()),
            'Empty proof obligation, not evidence')
    proof = checked_ref(certificate['proof'])
    require(proof.stat().st_size > 0, 'Empty proof artifact')
    require_personal_review(review, 'APPROVED_NATIVE_SUPPORT_CERTIFICATE_ONLY', digest(certificate))
    require(review.get('proof_sha256') == sha(proof) and
            review.get('coverage_is_independently_reviewed') is True,
            'Independent support proof review absent')
    return {'status': 'REVIEWED_SUPPORT_BOUND', 'certificate_sha256': digest(certificate),
            'language': boxes, 'universal_execution_success_proven': False,
            'completion_or_scientific_eligibility_authorized': False}

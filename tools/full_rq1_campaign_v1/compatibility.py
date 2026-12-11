"""Non-executing canonical-frame source and learner-support audit."""
from __future__ import annotations
import ast
import re
import string
import hashlib
from pathlib import Path
from .common import *
from tools.full_rq1_validation_v4.contract import domain_for


def suite_sha256(row):
    """Replay the original canonical inventory's family-specific suite fingerprint."""
    target = Path(row['original_test_suite_path'])
    if row['benchmark_family'] == 'QuixBugs':
        return sha(target)
    inputs = sorted(p for p in target.iterdir() if p.is_file() and
                    (('input-' in p.name) if row['benchmark_family'] == 'Codeflaws' else
                     (p.name.endswith('in') and '_' not in p.name)))
    require(inputs, 'Original suite has no inputs')
    h = hashlib.sha256()
    for inp in inputs:
        out = inp.with_name(inp.name.replace('input','output') if row['benchmark_family'] == 'Codeflaws' else inp.name.replace('in','out'))
        for p in (inp,out):
            require(p.is_file() and not p.is_symlink(), 'Missing original input/output')
            h.update(str(p).encode()); h.update(b'\0'); h.update(bytes.fromhex(sha(p)))
    return h.hexdigest()

HSC_ALPHABET = string.ascii_uppercase + string.digits + string.ascii_lowercase
CHAR_ALPHABET = HSC_ALPHABET + string.punctuation.replace('_', '')
MUTATION_ALPHABET = HSC_ALPHABET + '()'


def query_support(domain):
    if not domain:
        return {'status': 'PENDING_DOMAIN', 'reasons': ['NO_APPROVED_LEARNING_DOMAIN']}
    missing = sorted(set(CHAR_ALPHABET + MUTATION_ALPHABET) - set.intersection(
        *(set(c['alphabet']) for c in domain['components'])))
    first_missing = sorted(set(CHAR_ALPHABET + MUTATION_ALPHABET) - set.intersection(
        *(set(c['first_alphabet']) for c in domain['components'])))
    return {'status': 'KNOWN_ALPHABET_CONFLICT' if missing or first_missing else 'ALPHABET_COVERS_PINNED_FUZZERS',
            'missing_characters': ''.join(missing),
            'missing_first_characters': ''.join(first_missing),
            'reasons': (['PINNED_HSC_OR_CHARACTER_FUZZ_QUERY_OUTSIDE_DOMAIN'] if missing else []) +
                       ['ADAPTIVE_LENGTH_CLOSURE_NOT_PROVEN_RUNTIME_GUARDS_REQUIRED'],
            'covers_all_adaptive_queries': False}


def scan_source(path):
    source = Path(path).read_text(encoding='utf-8', errors='strict')
    findings = []
    patterns = {'UNBOUNDED_GETS': r'\bgets\s*\(', 'SCANF_S_CONVERSION': r'%\d*s',
                'ARRAY_ACCESS_REVIEW': r'\w+\s*\[[^\]]+\]',
                'C_STRING_LIBRARY': r'\b(strlen|strcpy|strcat)\s*\(',
                'RECURSIVE_OR_RETURN_CONTRACT_REVIEW': r'\breturn\b'}
    for key, expression in patterns.items():
        hits = [{'line': i, 'text': line.strip()} for i, line in enumerate(source.splitlines(), 1)
                if re.search(expression, line)]
        if hits:
            findings.append({'finding': key, 'locations': hits})
    if str(path).endswith('.py'):
        ast.parse(source)
    return {'sha256': sha(path), 'lines': len(source.splitlines()), 'static_review_only': True,
            'findings': findings, 'defined_execution_proven': False}


def build_matrix():
    require(sha(RANKED) == RANKED_SHA and sha(UNIVERSE) == UNIVERSE_SHA, 'Canonical frame/rank changed')
    ranked = load(RANKED)
    reviews = load(ROOT / 'assessments/full-rq1-validation-preparation-review-v1-20261107/FULL_RQ1_STATIC_SOURCE_REVIEW_20_v1.json')
    reviewed = {r['canonical_identity']: r for r in reviews['candidate_reviews']}
    rows = []
    for family in FAMILIES:
        for item in ranked['ranked_candidates'][family]:
            row = dict(item, benchmark_family=family)
            for role in ('buggy', 'golden'):
                require(sha(item[role + '_program_path']) == item[role + '_sha256'], 'Canonical source mismatch')
            require(suite_sha256(row) == row['original_test_suite_sha256'], 'Canonical suite mismatch')
            source_review = {role: scan_source(item[role + '_program_path']) for role in ('buggy', 'golden')}
            prior = reviewed.get(item['canonical_identity'])
            domain = domain_for(family, item['rank_in_family']) if prior else None
            issues = []
            if prior and prior['static_review_category'] != 'DOMAIN_PLAUSIBLE_UNVERIFIED':
                issues.append(prior['static_review_category'])
            if family != 'QuixBugs':
                issues += ['C_SOURCE_DOMAIN_AND_CONVERSION_PROOF_REQUIRED',
                           'ASAN_SHADOW_ADDRESS_SPACE_VS_1536_MIB_REQUIRES_DECISION',
                           'GNU_ECHO_PUNCTUATION_EQUIVALENCE_REVIEW_REQUIRED']
            if family == 'QuixBugs' and item['subject_identifier'] == 'longest_common_subsequence':
                issues.append('OUTPUT_EQUIVALENCE_RESEARCHER_DECISION_REQUIRED')
            issues += ['COMPLETE_LEARNER_INTERFACE_EVIDENCE_REQUIRED']
            validation = None
            if item['canonical_identity'] == 'QuixBugs/is_valid_parenthesization':
                from tools.full_rq1_ivp_pilot_v3 import dataset as ivp
                validation, _ = ivp.verify_dataset(); ivp.require_acceptance()
                validation = {'path': str(ivp.DATASET), 'sha256': ivp.DATASET_SHA,
                              'count': 64, 'label_counts': validation['label_counts'],
                              'researcher_accepted': True, 'learning_compatible': False}
                issues += ['ATTEMPT_003_CONFIRMED_NATIVE_ALPHABET_DOMAIN_CONFLICT']
            else:
                issues += ['NO_ACCEPTED_FULL_RQ1_VALIDATION_BINDING_IN_APPROVED_TRANCHE']
            row.update({'input_types': ['str'] if family != 'QuixBugs' or item['subject_identifier'] == 'is_valid_parenthesization' else ['str', 'str'],
                        'output_contract': 'PYTHON_BOOL' if item['subject_identifier'] == 'is_valid_parenthesization' else
                                           'PYTHON_TYPED_EXACT_PENDING' if family == 'QuixBugs' else 'C_NORMALIZED_FULL_STDOUT',
                        'reference_policy': 'exact defined typed/full-stdout equality; invalid execution remains unlabelled',
                        'source_review': source_review, 'prior_detailed_review': prior,
                        'proposed_domain_not_approved': domain, 'query_support': query_support(domain),
                        'validation': validation, 'eligibility': 'PENDING_EVIDENCE_OR_RESEARCHER_DECISION',
                        'formal_exclusion': False, 'blockers': issues,
                        'in_current_detailed_frontier': bool(prior) or (family == 'Codeflaws' and item['rank_in_family'] <= 3),
                        'runtime_claim': 'No source execution performed; crashes/timeouts not inferred from ordinary exit'})
            if family=='Codeflaws' and item['rank_in_family']<=3:
                details={1:'Both use scanf %s into char s[100] without checking conversion: require a nonempty consumed token <=99 bytes. Empty/whitespace input is unsafe. No input-length closure of the adaptive learner is proven.',
                         2:'Both use gets(st) with char st[1000]; require a defined bounded line <=999 bytes and a compiler supporting pinned gets linkage. char counters require implementation/domain review, not an assumption of arbitrary string safety.',
                         3:'Both use gets(nm) into char nm[100001]; empty input reaches nm[len-i-1] at index -1. Require nonempty length <=100000; later adaptive queries may violate it.'}
                row['new_frontier_source_review']=details[item['rank_in_family']]
            rows.append(row)
    require(len(rows) == len({r['canonical_identity'] for r in rows}) == 348, 'Candidate accounting mismatch')
    return {'schema': 'full-rq1-campaign-compatibility-v1', 'candidate_frame_sha256': UNIVERSE_SHA,
            'ranked_metadata_sha256': RANKED_SHA, 'all_candidates_accounted': 348,
            'frozen_final_cohort': False, 'verified_final_eligible_subjects': 0,
            'hsc_alphabet': HSC_ALPHABET, 'character_fuzz_alphabet': CHAR_ALPHABET,
            'mutation_alphabet': MUTATION_ALPHABET, 'rows': rows}

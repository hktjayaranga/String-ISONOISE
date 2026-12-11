"""Read-only candidate/contract review; no default batch or executable eligibility."""
from pathlib import Path
import re
from .core import FAMILIES, checked_ref, digest, load, require, require_personal_review, sha, unlinked
from .contracts import verify_contract
from .support import verify_certificate
from tools.full_rq1_campaign_v3.compatibility import suite_sha256


def candidate_key(row):
    family = row['canonical_identity'].split('/')[0]
    require(family in FAMILIES and type(row['rank_in_family']) is int and row['rank_in_family'] > 0,
            'Unknown family or rank')
    return FAMILIES.index(family), row['rank_in_family']


def ranked_rows(rows):
    require(type(rows) is list and bool(rows), 'Candidate roster missing')
    require(len({r['canonical_identity'] for r in rows}) == len(rows), 'Duplicate identity')
    keys = [candidate_key(r) for r in rows]
    require(len(set(keys)) == len(keys), 'Duplicate family rank')
    return sorted(rows, key=candidate_key)


def scan_text(path, maximum_bytes=16777216):
    """Lexical findings only; never import Python, preprocess C or infer undefinedness."""
    p = unlinked(path)
    import stat
    st = p.stat()
    require(stat.S_ISREG(st.st_mode) and st.st_size <= maximum_bytes, 'Nonregular/oversized source')
    text = p.read_text(encoding='utf-8')
    findings = []
    for i, line in enumerate(text.splitlines(), 1):
        if re.search(r'\b(scanf|fgets|gets|getchar|strlen|strcpy|strcat)\s*\(', line):
            findings.append({'line': i, 'text': line.strip()})
    return {'sha256': sha(p), 'reader_or_string_lines': findings, 'definedness_proven': False,
            'status': 'STATIC_REVIEW_ONLY'}


def review_candidate(row, contract=None, contract_review=None, certificate=None, proof_review=None):
    family = row['canonical_identity'].split('/')[0]
    candidate_key(row)
    sources = {}
    for role in ('buggy', 'golden'):
        p = checked_ref({'path': row[role + '_program_path'], 'sha256': row[role + '_sha256']})
        sources[role] = scan_text(p)
    unlinked(row['original_test_suite_path'])
    require(suite_sha256(dict(row, benchmark_family=family)) == row['original_test_suite_sha256'],
            'Original suite fingerprint changed')
    result = {'canonical_identity': row['canonical_identity'], 'rank_in_family': row['rank_in_family'],
              'sources': sources, 'original_suite_verified': True, 'status': 'PENDING_EVIDENCE',
              'execution_eligible': False, 'required': ['SOURCE_CONTRACT', 'SUPPORT_PROOF',
              'DEFINED_TRAINING_AND_SEED_EXECUTION', 'VALIDATION_ACCEPTANCE', 'PHASE_AUTHORIZATION']}
    if contract is not None:
        require(contract['canonical_identity'] == row['canonical_identity'] and
                contract['rank'] == row['rank_in_family'] and contract['family'] == family and
                contract['sources'] == {r: {'path': row[r+'_program_path'], 'sha256': row[r+'_sha256']}
                                        for r in ('buggy', 'golden')}, 'Contract/canonical binding mismatch')
        binding = load(checked_ref(contract['execution_binding']))
        require(binding.get('original_suite_path') == row['original_test_suite_path'] and
                binding.get('original_suite_sha256') == row['original_test_suite_sha256'],
                'Contract original-suite binding missing')
        result['contract'] = verify_contract(contract, contract_review)
        if contract_review is not None:
            result['required'].remove('SOURCE_CONTRACT')
        if certificate is not None:
            require(contract_review is not None, 'Source-contract approval required first')
            result['support'] = verify_certificate(certificate, contract, proof_review)
            result['required'].remove('SUPPORT_PROOF')
    return result


def frontier(rows, decisions):
    """Report frontier only. No lower-rank promotion through absent/unresolved evidence."""
    result, blocked = [], set()
    for row in ranked_rows(rows):
        family = row['canonical_identity'].split('/')[0]
        d = decisions.get(row['canonical_identity'], {'status': 'PENDING_EVIDENCE'})
        require(d['status'] in {'PENDING_EVIDENCE', 'REVIEWED_INELIGIBLE', 'QUALIFICATION_SUPPORTED'},
                'Unknown predecessor disposition')
        if d['status'] != 'PENDING_EVIDENCE':
            require(type(d.get('evidence')) is dict, 'Disposition needs immutable reviewed evidence')
            decision = load(checked_ref(d['evidence']))
            require(decision.get('canonical_identity') == row['canonical_identity'] and
                    decision.get('status') == d['status'] and decision.get('reason') and
                    decision.get('canonical_row_sha256') == digest(row), 'Disposition/candidate mismatch')
            body = {key: value for key, value in decision.items() if key != 'researcher_review'}
            require_personal_review(decision.get('researcher_review'),
                                    'APPROVED_RANKED_DISPOSITION_ONLY', digest(body))
        stop = family in blocked
        if d['status'] == 'PENDING_EVIDENCE':
            blocked.add(family)
        result.append({'canonical_identity': row['canonical_identity'], 'status': d['status'],
                       'lower_rank_blocked': stop, 'may_propose_for_separate_review':
                       d['status'] == 'QUALIFICATION_SUPPORTED' and not stop,
                       'cohort_selected': False})
    return result


def historical_equivalence(old, new):
    fields = ('canonical_identity', 'configuration_sha256', 'protected_input_sha256',
              'source_reference_execution_sha256', 'training_sha256', 'validation_sha256',
              'learner_and_imports_sha256', 'noise_and_rng_sha256', 'arm', 'seed',
              'resource_policy_sha256', 'metrics_and_evaluator_sha256')
    require(all(k in old and k in new for k in fields), 'Historical equivalence fields absent')
    changed = [k for k in fields if old[k] != new[k]]
    return {'status': 'PROVENANCE_FIELDS_MATCH' if not changed else 'NOT_EQUIVALENT',
            'differences': changed, 'historical_reuse_authorized': False,
            'cross_manifest_mapping_and_independent_raw_verification_required': True}

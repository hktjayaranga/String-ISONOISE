"""Shared source-contract and separation admission, not a finite-sample proof.

Reuses the independently reviewed native-support certificate schema. Historical
alphabet approvals and successful samples cannot substitute for that certificate.
"""
import re
from pathlib import Path
from tools.full_rq1_campaign_v3.common import ROOT, load, bound, sha, digest, require
from tools.full_rq1_campaign_v3.domain import valid_input
from tools.full_rq1_campaign_v3.verification import verify_validation
from tools.full_rq1_campaign_v3_native_qualification_v1.support import verify_certificate, contains, language
from tools.full_rq1_nine_subject_v1.audit import ORIGINAL, ORIGINAL_SHA

PACKAGE = Path(__file__).resolve().parent
EXCLUDED = 'QuixBugs/is_valid_parenthesization'


def extension():
    return {str(p): sha(p) for p in sorted(PACKAGE.glob('*.py'))}


def original_scope():
    bound({'path': str(ORIGINAL), 'sha256': ORIGINAL_SHA})
    old = load(ORIGINAL)
    return old, {s['canonical_identity']: s for s in old['subjects'] if s['canonical_identity'] != EXCLUDED}


def box_contract(box, domain, guards):
    """Sufficient, conservative proof that EVERY boxed input satisfies guards.

    Failure rejects this box/certificate, not every possible subject or tighter
    proof. In particular, a broad alphabet scan is not a transport certificate.
    """
    language([box]); rules = domain['components']
    require(len(box) == len(rules), 'Support arity outside contract')
    for b, d in zip(box, rules, strict=True):
        alphabet = set(b['alphabet'])
        require(d['min_length'] <= b['min_length'] <= b['max_length'] <= d['max_length'] and
                alphabet <= set(d['alphabet']) and alphabet <= set(d['first_alphabet']),
                'Support box exceeds source domain/first-character contract')
        if len(box) > 1: require('_' not in alphabet, 'Tuple delimiter can escape arity')
        if domain['transport'].startswith('GNU_ECHO'):
            require(not alphabet.intersection('\n\r\0'), 'C control-byte transport')
            require(domain['transport'] != 'GNU_ECHO_ONE_ARGUMENT' or '-' not in alphabet,
                    'Old conservative echo contract rejects hyphen')
            option_possible = ('-' in alphabet and bool(alphabet.intersection('eEn')) and
                               max(2, b['min_length']) <= b['max_length'])
            require(not option_possible, 'Box includes an option-only GNU echo operand')
    if guards.get('scanf_s_requires_token'):
        b = box[0]
        require(b['min_length'] >= 1 and not any(c.isspace() for c in b['alphabet']) and
                b['max_length'] + 1 <= guards['scanf_s_buffer_bytes'],
                'Box does not prove nonempty bounded token reads')
    return True


def verify_subject(subject, binding):
    """Positive admission requires pinned evidence AND exact personal proof review.

    This controller-side procedure reads held-out labels. It must never be called
    by the learner worker. Worker admission uses only its approved hash contract.
    """
    old, roster = original_scope(); sid = subject['canonical_identity']
    require(sid in roster and subject == roster[sid], 'Frozen original identity/contract changed')
    require((subject['benchmark_family'], subject['rank_in_family']) not in
            {('IntroClass Syllables', 1), ('IntroClass Checksum', 4)},
            'Recorded native-query counterexample remains binding; no approved overturn exists')
    require(set(binding) == {'contract', 'certificate', 'review'}, 'Incomplete proof binding')
    c, certificate, review = (load(bound(binding[k])) for k in ('contract', 'certificate', 'review'))
    output = 'C_FULL_STDOUT_UTF8' if subject['benchmark_family'] != 'QuixBugs' else {
        'int': 'PYTHON_INT', 'str': 'PYTHON_STRING'}[subject['python_return_type']]
    require(c['canonical_identity'] == sid and c['family'] == subject['benchmark_family'] and
            c['rank'] == subject['rank_in_family'] and c['domain'] == subject['domain'] and
            c['source_guards'] == subject['source_guards'] and c['output_contract'] == output and
            c['sources'] == {r: {'path': subject[r + '_program_path'], 'sha256': subject[r + '_sha256']}
                             for r in ('buggy', 'golden')} and c['suite'] == subject['training'],
            'Certificate changed an original source/typed-output/training contract')
    execution = load(bound(c['execution_binding']))
    require(execution.get('canonical_subject') == sid and execution.get('training_snapshot') == subject['training'] and
            execution.get('execution') == subject.get('python_execution', subject.get('c_execution')) and
            execution.get('resource_policy') == old['resource_policy'],
            'Proof must bind actual interpreter/compiler ABI, training and resource policy')
    result = verify_certificate(certificate, c, review)
    for box in result['language']: box_contract(box, c['domain'], c['source_guards'])
    data = load(bound(subject['validation'])); verify_validation(subject, data)
    require(not any(contains(row['input'], result['language']) for row in data['validation']),
            'Historical validation is inside certified native-query support')
    # The historical validator independently checks class coverage, acceptance,
    # raw results and original/training exclusions. A new population is not
    # admitted through this original-contract-only bridge.
    from tools.full_rq1_campaign_v3.manifest import subject_preflight
    subject_preflight(subject, subject)
    return {'status': 'PASS', 'subject': sid, 'support_sha256': digest(certificate),
            'dataset_sha256': subject['validation']['sha256'], 'proof_bindings': binding,
            'historical_dataset_reuse_authorized': False, 'learning_authorized': False}


def compile_subset(bindings):
    """An empty or blocked subset never becomes an executable campaign."""
    _, roster = original_scope()
    require(set(bindings) <= set(roster), 'Substitution/unknown identity')
    results = {sid: verify_subject(roster[sid], b) for sid, b in bindings.items()}
    require(results, 'No independently qualified subjects')
    return results

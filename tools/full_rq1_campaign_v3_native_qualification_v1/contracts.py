"""Source/transport contracts and typed raw-output reconciliation; never run sources."""
from .core import FAMILIES, checked_ref, digest, exact_keys, require, require_personal_review
from tools.full_rq1_campaign_v3.domain import valid_input

OUTPUTS = {'PYTHON_BOOL': bool, 'PYTHON_INT': int, 'PYTHON_STRING': str,
           'C_FULL_STDOUT_UTF8': str}
UNLABELLED = {'INVALID_INPUT', 'UNDEFINED_EXECUTION', 'CRASH', 'TIMEOUT',
              'INCONCLUSIVE', 'INFRASTRUCTURE_ERROR'}


def verify_contract(contract, review=None):
    exact_keys(contract, ('canonical_identity', 'family', 'rank', 'sources', 'suite',
                         'domain', 'source_guards', 'output_contract', 'execution_binding'),
               'Incomplete source contract')
    require(type(contract['canonical_identity']) is str and
            contract['family'] in FAMILIES and
            contract['canonical_identity'].startswith(contract['family'] + '/'), 'Identity/family conflict')
    require(type(contract['rank']) is int and contract['rank'] > 0, 'Invalid candidate rank')
    exact_keys(contract['sources'], ('buggy', 'golden'), 'Both source roles required')
    for ref in contract['sources'].values():
        checked_ref(ref)
    checked_ref(contract['suite'])  # frozen suite inventory file, NOT an invented directory hash
    checked_ref(contract['execution_binding'])  # pinned ABI/transport/interpreter declaration
    require(contract['output_contract'] in OUTPUTS, 'Unknown exact output contract')
    require((contract['family'] == 'QuixBugs') == contract['output_contract'].startswith('PYTHON_'),
            'Benchmark family/output contract mismatch')
    if contract['canonical_identity'] == 'QuixBugs/is_valid_parenthesization':
        require(contract['output_contract'] == 'PYTHON_BOOL', 'IVP requires strict Boolean')
    require(type(contract['source_guards']) is dict, 'Source guards missing')
    guards = contract['source_guards']
    require(set(guards) <= {'scanf_s_requires_token', 'scanf_s_buffer_bytes'}, 'Unknown source guard')
    if guards:
        require(set(guards) == {'scanf_s_requires_token', 'scanf_s_buffer_bytes'} and
                guards['scanf_s_requires_token'] is True and
                type(guards['scanf_s_buffer_bytes']) is int and guards['scanf_s_buffer_bytes'] > 1,
                'Malformed token guard')
    d = contract['domain']
    exact_keys(d, ('transport', 'components'), 'Domain fields changed')
    require(type(d['components']) is list and bool(d['components']), 'String components required')
    require(d['transport'] in {'PYTHON_TYPED_JSON', 'GNU_ECHO_ONE_ARGUMENT',
                               'GNU_ECHO_LITERAL_EQUIVALENT'}, 'Transport not approved')
    if contract['output_contract'].startswith('PYTHON_'):
        require(d['transport'] == 'PYTHON_TYPED_JSON', 'Python transport mismatch')
    else:
        require(d['transport'].startswith('GNU_ECHO') and len(d['components']) == 1,
                'C transport/arity mismatch')
    for r in d['components']:
        exact_keys(r, ('min_length', 'max_length', 'alphabet', 'first_alphabet'), 'Malformed domain component')
        require(type(r['min_length']) is int and type(r['max_length']) is int and
                0 <= r['min_length'] <= r['max_length'] and type(r['alphabet']) is str and
                bool(r['alphabet']) and type(r['first_alphabet']) is str and
                set(r['first_alphabet']) <= set(r['alphabet']) and
                all(ord(c) < 128 for c in r['alphabet']), 'Malformed domain bounds')
    if review is not None:
        require_personal_review(review, 'APPROVED_EXACT_SOURCE_CONTRACT_ONLY', digest(contract))
    return {'binding_sha256': digest(contract), 'source_definedness_proven': False,
            'status': 'CONTRACT_REVIEWED' if review is not None else 'PENDING_EVIDENCE'}


def label_pair(pair, contract):
    """Reconstruct semantic agreement only from two defined, strictly typed results.

    This verifies supplied evidence consistency, not whether source execution happened.
    Physical evidence requires a bound execution record and independent host verification.
    """
    exact_keys(pair, ('buggy', 'golden'), 'Pair roles changed')
    expected = OUTPUTS.get(contract['output_contract'])
    require(expected is not None, 'Unknown output type')
    for record in pair.values():
        require(type(record) is dict and record.get('outcome') in UNLABELLED | {'DEFINED'},
                'Unknown raw outcome')
        if record['outcome'] != 'DEFINED':
            require('label' not in record, 'Invalid execution cannot contain semantic label')
    if any(r['outcome'] != 'DEFINED' for r in pair.values()):
        return None
    for r in pair.values():
        require(type(r.get('value')) is expected, 'Raw result violates exact typed contract')
        require('label' not in r, 'Prelabelled raw output forbidden')
    return 'PASS' if pair['buggy']['value'] == pair['golden']['value'] else 'FAIL'


def source_value_allowed(value, contract):
    # Same historical domain guards; no token repair, echo substitution or new labels.
    return valid_input(value, contract['domain'], contract['source_guards'])

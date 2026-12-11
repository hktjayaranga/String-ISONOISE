"""Prospective executable compatibility gate; never an intrinsic subject exclusion.

Coverage is only an alphabet screen, not proof of adaptive length/arity closure.
Known conflicts need a source-supported contract resolution or a separately reviewed
methodology change. A generic willingness to encounter invalid queries is not one.
"""
import re
from .common import *
from .compatibility import query_support

POLICY = 'NATIVE_ALPHABET_SCREEN_AND_PERSONAL_DOMAIN_REVIEW_V3'
CONFIRMATION = ('I approve the exact bound native-query executable compatibility decisions, '
                'with unchanged upstream learning, unlabelled invalid execution and fail-closed residual domain guards.')
NATIVE_FILES = ('Utils/CharacterFuzz.py', 'Utils/HSCFuzzer.py', 'Utils/DeltaMinimize.py',
                'QuixBugs_GE.py', 'Codeflaws_GE.py', 'Introclass_GE.py')


def compatibility_binding(subject):
    from .dependencies import UPSTREAM
    return {'canonical_identity': subject['canonical_identity'],
            'source_sha256': {r: subject[r+'_sha256'] for r in ('buggy', 'golden')},
            'training_sha256': subject['training']['sha256'],
            'domain': subject['domain'], 'source_guards': subject.get('source_guards', {}),
            'output_contract': subject['output_contract'],
            'execution': subject.get('python_execution', subject.get('c_execution')),
            'query_support': query_support(subject['domain']),
            'upstream_sha256': {p: sha(UPSTREAM/p) for p in NATIVE_FILES}}


def executable_eligibility(subject):
    support = query_support(subject.get('domain'))
    require(support['status'] == 'ALPHABET_COVERS_PINNED_FUZZERS',
            'Native-query executable eligibility BLOCKED: ' + support['status'] +
            '; unresolved source-domain conflict requires a separate researcher decision, not a label or query repair')
    require(isinstance(subject.get('executable_compatibility_approval'), dict),
            'Exact executable compatibility decision pending')
    decision = load(bound(subject['executable_compatibility_approval']))
    require(decision.get('status') == 'APPROVED_EXECUTABLE_COMPATIBILITY' and
            decision.get('policy') == POLICY and decision.get('researcher_name') and
            re.fullmatch(r'\d{4}-\d{2}-\d{2}', decision.get('review_date', '')) and
            decision.get('confirmation') == CONFIRMATION,
            'Exact executable compatibility decision pending')
    row = decision.get('subjects', {}).get(subject['canonical_identity'], {})
    require(row.get('decision') == 'ELIGIBLE_FOR_GUARDED_EXECUTION' and
            row.get('binding') == compatibility_binding(subject) and
            row.get('source_domain_justification') and
            row.get('residual_length_arity_and_transport_guards_acknowledged') is True and
            row.get('alphabet_coverage_is_not_complete_query_closure') is True,
            'Executable compatibility binding or residual-domain decision missing')
    return support

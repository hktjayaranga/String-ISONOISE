"""Seeded, label-blind first256 plan. Real proposal generation is collection-only."""
import hashlib
import re
from tools.full_rq1_campaign_v3.common import load, bound, digest, require
from tools.full_rq1_stage_c3_v1.contract import input_identity
from tools.full_rq1_campaign_v3.domain import valid_input
from tools.full_rq1_campaign_v3_native_qualification_v1.support import contains
from .gate import DOMAIN, SUBJECT, SOURCE_GUARDS, accepted_certificate


def generate(seed_hex, index, *, identity=SUBJECT):
    """Synthetic tests must supply SYNTHETIC_ONLY identity, never the real seed."""
    require(type(seed_hex) is str and re.fullmatch('[0-9a-f]{64}', seed_hex) is not None,
            'Exact committed 256-bit lowercase hexadecimal seed required')
    require(type(index) is int and 0 <= index < 500 and type(identity) is str and identity,
            'Frozen proposal index and identity required')
    block, buffer = 0, bytearray()
    def draw():
        nonlocal block
        if not buffer:
            preimage = f'full-rq1-ivp-validation-256-v1\n{seed_hex}\n{identity}\n{index}\n{block}'
            buffer.extend(hashlib.sha256(preimage.encode('utf-8')).digest()); block += 1
        return buffer.pop(0)
    length = 195 + draw() % 61
    chars = []
    for position in range(length):
        alphabet = '(' if position == 0 else '()'
        chars.append(alphabet[draw() % len(alphabet)])  # Consume forced-leading byte too.
    value = [''.join(chars)]
    require(valid_input(value, DOMAIN, SOURCE_GUARDS), 'Generator/domain mismatch')
    return value


def select(proposals, exclusions, language):
    require(len(proposals) == 500, 'Exactly500 ordered proposals required')
    forbidden = set().union(*(set(v) for v in exclusions.values()))
    selected, decisions, seen = [], [], set()
    for i, value in enumerate(proposals):
        require(valid_input(value, DOMAIN, SOURCE_GUARDS), 'Out-of-population proposal')
        require(not contains(value, language), 'Native training-support collision')
        key = input_identity(value)
        reason = ('EXCLUDED_IDENTITY' if key in forbidden else 'DUPLICATE' if key in seen else
                  'PLANNED' if len(selected) < 256 else 'CAP_REACHED')
        seen.add(key)
        row = {'proposal_index': i, 'input': list(value), 'input_sha256': key}
        decisions.append(dict(row, decision=reason))
        if reason == 'PLANNED': selected.append(row)
    require(len(selected) == 256, 'Insufficient distinct admissible proposals; no source calls permitted')
    return {'planned': selected, 'decisions': decisions, 'proposals_sha256': digest(proposals),
            'maximum_proposals': 500, 'maximum_planned': 256, 'labels_used': False}


def make_plan(m):
    cert, _, _, _ = accepted_certificate(m)
    proposals = [generate(m['seed_hex'], i) for i in range(500)]
    return dict(select(proposals, load(bound(m['exclusions'])), cert['language']),
                seed_hex=m['seed_hex'], generator='full-rq1-ivp-validation-256-v1')


def outcome(planned, labels, undefined=False):
    require(len(planned) == 256 and len(labels) <= 256 and
            all(type(v) is str and v in ('PASS', 'FAIL') for v in labels), 'Malformed fixed256 observations')
    counts = {v: labels.count(v) for v in ('PASS', 'FAIL')}
    incomplete = undefined or len(labels) != 256
    adequate = len(labels) >= 20 and min(counts.values()) >= 5
    return {'status': 'INCOMPLETE' if incomplete or not adequate else 'VALIDATION_VERIFIED_ACCEPTANCE_PENDING',
            'reason': 'UNDEFINED_OR_MISSING_REQUIRED_EXECUTION' if incomplete else
                      'VALIDATION_ADEQUACY' if not adequate else None,
            'defined': len(labels), 'label_counts': counts, 'planned': 256,
            'evaluation_metrics': None, 'researcher_acceptance': 'PENDING'}

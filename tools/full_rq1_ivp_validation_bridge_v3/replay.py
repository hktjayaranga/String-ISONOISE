"""Independent SHA stream and first256 replay; no collector planner/generator imports."""
import hashlib
import json
import re
from tools.full_rq1_campaign_v3.common import load, bound, require
from .gate import accepted_certificate


def proposal(seed, index, identity):
    require(type(seed) is str and re.fullmatch('[0-9a-f]{64}', seed) is not None and
            type(index) is int and 0 <= index < 500 and type(identity) is str and bool(identity),
            'Invalid independent generator binding')
    # 256 consumed bytes maximum (length byte plus up to255 characters).
    # Hash only the blocks actually needed, with a separate cursor implementation.
    first = hashlib.sha256(('full-rq1-ivp-validation-256-v1\n' + seed + '\n' + identity + '\n' +
                            str(index) + '\n0').encode('utf-8')).digest()
    n = 195 + first[0] % 61
    stream = first + b''.join(hashlib.sha256(('full-rq1-ivp-validation-256-v1\n' + seed + '\n' +
             identity + '\n' + str(index) + '\n' + str(block)).encode('utf-8')).digest()
             for block in range(1, (n + 32) // 32))
    require(len(stream) >= n + 1, 'Independent SHA byte stream truncated')
    # Byte1 is consumed for the forced leading character; suffix starts at byte2.
    return ['(' + ''.join('(' if b % 2 == 0 else ')' for b in stream[2:n + 1])]


def key(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=True, separators=(',', ':')).encode()).hexdigest()


def replay_plan(m):
    cert, _, _, _ = accepted_certificate(m)
    require(all(len(box) == 1 and box[0]['max_length'] == 194 for box in cert['language']),
            'Independent training-support proof bound changed')
    proposals = [proposal(m['seed_hex'], i, m['subject']['canonical_identity']) for i in range(500)]
    forbidden = set().union(*[set(v) for v in load(bound(m['exclusions'])).values()])
    seen, chosen, decisions = set(), [], []
    for i, value in enumerate(proposals):
        require(len(value) == 1 and 195 <= len(value[0]) <= 255 and value[0][0] == '(' and
                set(value[0]) <= {'(', ')'}, 'Independent population/support mismatch')
        identity = key(value)
        decision = ('EXCLUDED_IDENTITY' if identity in forbidden else 'DUPLICATE' if identity in seen else
                    'PLANNED' if len(chosen) < 256 else 'CAP_REACHED')
        row = {'proposal_index': i, 'input': value, 'input_sha256': identity}
        decisions.append(dict(row, decision=decision))
        seen.add(identity)
        if decision == 'PLANNED': chosen.append(row)
    require(len(chosen) == 256, 'Independent fixed256 plan incomplete')
    serialized = json.dumps(proposals, ensure_ascii=True, sort_keys=True, allow_nan=False,
                            separators=(',', ':')).encode()
    return {'planned': chosen, 'decisions': decisions, 'proposals_sha256': hashlib.sha256(serialized).hexdigest(),
            'maximum_proposals': 500, 'maximum_planned': 256, 'labels_used': False,
            'seed_hex': m['seed_hex'], 'generator': 'full-rq1-ivp-validation-256-v1'}

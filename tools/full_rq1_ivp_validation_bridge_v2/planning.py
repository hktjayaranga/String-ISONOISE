"""Label-blind long-domain plan. Invoked only after collection authorization."""
from tools.full_rq1_campaign_v3.common import load, bound, digest, require
from tools.full_rq1_stage_c3_v1.contract import input_identity
from tools.full_rq1_campaign_v3.domain import valid_input
from tools.full_rq1_campaign_v3_native_qualification_v1.support import contains
from .gate import DOMAIN, SUBJECT, SOURCE_GUARDS, accepted_certificate


def select(proposals, exclusions, language):
    require(len(proposals) == 500, 'Exactly500 frozen ordered proposals required')
    forbidden = set().union(*(set(v) for v in exclusions.values()))
    selected, decisions, seen = [], [], set()
    for i, value in enumerate(proposals):
        require(valid_input(value, DOMAIN, SOURCE_GUARDS), 'Out-of-population proposal')
        key = input_identity(value)
        require(key not in forbidden and not contains(value, language), 'Training/native support collision')
        reason = 'DUPLICATE' if key in seen else 'PLANNED' if len(selected) < 64 else 'CAP_REACHED'
        seen.add(key)
        row = {'proposal_index': i, 'input': list(value), 'input_sha256': key}
        decisions.append(dict(row, decision=reason))
        if reason == 'PLANNED': selected.append(row)
    return {'planned': selected, 'decisions': decisions, 'proposals_sha256': digest(proposals),
            'maximum_proposals': 500, 'maximum_planned': 64, 'labels_used': False}


def make_plan(m, *, independent=False):
    cert, contract, review, _ = accepted_certificate(m)
    from tools.full_rq1_campaign_v3_native_qualification_v2.validation import plan_first64
    from tools.full_rq1_validation_v4.contract import generate
    from tools.full_rq1_validation_v4.verifier import _replay
    generator = _replay if independent else generate
    proposals = [list(generator(SUBJECT, i, DOMAIN)) for i in range(500)]
    exclusions = load(bound(m['exclusions']))
    plan = select(proposals, exclusions, cert['language'])
    native = plan_first64([{'proposal_index': i, 'input': v} for i, v in enumerate(proposals)],
                          contract, cert, review, exclusions)
    require(plan['planned'] == native['planned'], 'Independent native-support planner disagrees')
    return dict(plan, native_plan_sha256=digest(native))


def outcome(planned, labels, undefined=False):
    require(len(labels) <= len(planned) and all(v in ('PASS', 'FAIL') for v in labels), 'Malformed observations')
    counts = {v: labels.count(v) for v in ('PASS', 'FAIL')}
    incomplete = undefined or len(labels) != len(planned)
    adequate = len(labels) >= 20 and min(counts.values()) >= 5
    return {'status': 'INCOMPLETE' if incomplete or not adequate else 'VALIDATION_VERIFIED_ACCEPTANCE_PENDING',
            'reason': 'UNDEFINED_OR_MISSING_REQUIRED_EXECUTION' if incomplete else
                      'VALIDATION_ADEQUACY' if not adequate else None,
            'defined': len(labels), 'label_counts': counts, 'planned': len(planned),
            'evaluation_metrics': None, 'researcher_acceptance': 'PENDING'}

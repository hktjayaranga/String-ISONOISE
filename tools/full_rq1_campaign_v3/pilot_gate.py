"""Technical pilot GO is separate from outcome review and FULL execution approval.

No accuracy/noise-effect threshold. Default is 16 independently VERIFIED runs.
Only explicit timeout attrition can be excepted; integrity and integration failures
cannot be waived. Even an exception requires demonstrated learning across all arms
and a successful CLEAN/NOISY pair in every family.
"""
import re
from .common import *

POLICY = 'ALL_16_VERIFIED_OR_EXPLICIT_BOUNDED_TIMEOUT_EXCEPTION_V3'
GO_CONFIRMATION = ('I record GO for the exact independently reconciled representative pilot outcomes '
                   'under the bound V3 pilot policy; this decision alone does not authorize FULL execution.')
EXCEPTION_CONFIRMATION = ('I approve only the exact listed pilot timeout exceptions for the bound FULL scope, '
                         'retain their missing metrics and paired attrition, and authorize no retries or integrity exceptions.')


def binding(m, manifest_sha, terminals):
    ids = m['plan']['pilot_job_ids']
    return {'manifest_sha256': manifest_sha, 'implementation_list_sha256': digest(m['implementation_sha256']),
            'resource_policy_sha256': m['resource_policy']['sha256'], 'pilot_job_ids': ids,
            'pilot_outcomes_sha256': digest([terminals[j] for j in ids])}


def personally_approved(record, status, confirmation):
    require(record.get('status') == status and record.get('researcher_name') and
            re.fullmatch(r'\d{4}-\d{2}-\d{2}', record.get('review_date', '')) and
            record.get('confirmation') == confirmation, 'Pilot researcher decision pending')


def require_pilot_go(m, a, terminals, manifest_sha):
    ids = m['plan']['pilot_job_ids']
    jobs = {j['job_id']: j for j in m['plan']['learning'] if j['job_id'] in ids}
    require(len(ids) == len(set(ids)) == len(jobs) == 16 and
            all(j in terminals for j in ids), 'Representative pilot incomplete')
    expected = binding(m, manifest_sha, terminals)
    require(a.get('reviewed_pilot_outcomes_sha256') == expected['pilot_outcomes_sha256'],
            'Full campaign lacks exact pilot outcome review binding')
    require(isinstance(a.get('pilot_go_no_go'), dict), 'Pilot GO decision pending')
    record = load(bound(a['pilot_go_no_go']))
    personally_approved(record, 'APPROVED_PILOT_GO_NO_GO', GO_CONFIRMATION)
    require(record.get('decision') == 'GO' and record.get('policy') == POLICY and
            record.get('binding') == expected, 'Pilot NO_GO / stale or different GO decision')
    failed = [j for j in ids if terminals[j]['status'] != 'VERIFIED']
    if not failed:
        require(record.get('timeout_exception') is None, 'Unnecessary pilot exception binding')
        return {'decision': 'GO', 'verified': 16, 'timeout_exceptions': 0}
    # Not a generic exception switch. No failed verifier, compilation, domain or infrastructure
    # result can be promoted. Zero successful learners can never authorize a full campaign.
    require(all(terminals[j]['status'] == 'FAILED_TIMEOUT' and terminals[j].get('metrics') is None for j in failed),
            'Pilot NO_GO: non-timeout learning/integration/integrity failure cannot be waived')
    success = [jobs[j] for j in ids if terminals[j]['status'] == 'VERIFIED']
    require(all(any(j['family'] == f and j['arm'] == 'CLEAN' for j in success) and
                any(j['family'] == f and j['arm'] != 'CLEAN' for j in success) for f in FAMILIES) and
            {j['arm'] for j in success} == {arm for arm, _ in ARMS},
            'Pilot NO_GO: successful CLEAN/NOISY evidence required in every family and every arm overall')
    require(isinstance(record.get('timeout_exception'), dict), 'Separate pilot timeout exception pending')
    exception = load(bound(record['timeout_exception']))
    personally_approved(exception, 'APPROVED_PILOT_TIMEOUT_EXCEPTION', EXCEPTION_CONFIRMATION)
    require(exception.get('binding') == expected and exception.get('failed_job_ids') == failed and
            exception.get('permitted_full_job_ids') == [j['job_id'] for j in m['plan']['learning']] and
            exception.get('scientific_attrition_justification') and
            exception.get('missing_metrics_and_complete_pair_denominators_acknowledged') is True and
            exception.get('no_retry') is True,
            'Exact separately approved pilot timeout exception absent')
    return {'decision': 'GO_WITH_EXPLICIT_TIMEOUT_ATTRITION', 'verified': len(success), 'timeout_exceptions': len(failed)}

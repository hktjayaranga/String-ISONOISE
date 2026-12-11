"""Evidence recording wrapper; the correction algorithm remains unchanged."""
from .common import InvalidEvidence, components


class RecordingOracle:
    def __init__(self, oracle):
        self.oracle, self.calls = oracle, []

    def __call__(self, value):
        value = components(value)
        row = {'input': list(value), 'status': 'STARTED'}
        self.calls.append(row)
        try:
            result = self.oracle(value)
            from string_isonoise.models import Label
            if not isinstance(result, Label):
                raise InvalidEvidence('Trusted oracle did not return an explicit label')
            row.update(status='LABELLED', label=result.value)
            return result
        except BaseException as exc:
            row.update(status='UNLABELLED_EXECUTION', reason=type(exc).__name__)
            raise


def audit_actual_queries(sison, rnd, *, reported_sison, reported_rnd, eligible):
    from .metrics import matched_queries
    if any(x.get('status') != 'LABELLED' or x.get('label') not in ('Pass', 'Fail') for x in sison + rnd):
        raise InvalidEvidence('Incomplete or unlabelled trusted query')
    if type(reported_sison) is not int or type(reported_rnd) is not int:
        raise InvalidEvidence('Invalid reported query counts')
    result = matched_queries([x['input'] for x in sison], [x['input'] for x in rnd], eligible=eligible)
    if reported_sison != len(sison) or reported_rnd != len(rnd):
        raise InvalidEvidence('Counters disagree with observed trusted-oracle calls')
    return result

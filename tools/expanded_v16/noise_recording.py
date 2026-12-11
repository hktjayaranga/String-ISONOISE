"""Audit-only progress around unchanged frozen noise planning and strict replay."""
from contextlib import contextmanager
from .common import *
from tools.expanded_v13.noise_contract import SEEDS,RATES


@contextmanager
def record_noise(destination):
    from tools.expanded_v13 import noise_contract as old
    original=old.verify_noise;destination=Path(destination)
    def recorded(evidence,*,subject,saved=None):
        if saved is not None:return original(evidence,subject=subject,saved=saved)
        from tools.expanded_v7.noise import audit_evidence
        completed=[]
        try:
            for index,seed in enumerate(SEEDS,1):
                for rate in RATES:
                    value=audit_evidence(evidence,subject=subject,seeds=[seed],rates=(rate,))['units'][0]
                    value['repetition']=index;value.pop('dose_alias_in_repetition',None)
                    completed.append(value)
                    append(destination/'noise_replay_progress.jsonl',dict(status='VERIFIED',**value))
            result=original(evidence,subject=subject)
            for actual,expected in zip(completed,result['units']):
                if any(actual[k]!=expected[k] for k in actual):raise ValueError('Progress/strict replay disagree')
            create(destination/'noise_replay_status.json',dict(status='PASS',planned=90,verified=90,
                remaining=0,alias_repetitions=result['alias_repetitions'],distinct_assignments=result['distinct_assignments'],
                label=None,final_units_executed=0))
            return result
        except BaseException as exc:
            create(destination/'noise_replay_status.json',dict(status='INCOMPLETE_OR_INFEASIBLE',planned=90,
                verified=len(completed),remaining=90-len(completed),failed_seed=seed,failed_requested_rate=rate,
                reason=str(exc),error_type=type(exc).__name__,actual_flips_for_failed_assignment=None,
                realized_fraction_for_failed_assignment=None,alias_repetitions=None,label=None,automatic_retry=False))
            raise
    old.verify_noise=recorded
    try:yield
    finally:old.verify_noise=original

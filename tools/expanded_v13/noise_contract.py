"""Strict replay/report validation around the unchanged frozen noise algorithm."""
from .common import *

SEEDS=tuple(101*i for i in range(1,31))
RATES=(.05,.10,.20)


def verify_noise(evidence,*,subject,saved=None):
    binding=read(CANONICAL)['bindings']['parameters']
    if sha(binding['path'])!=binding['sha256']:raise ValueError('Frozen noise parameters changed')
    parameters=read(binding['path'])
    if parameters['seeds']!=list(SEEDS) or parameters['noise_rates']!=list(RATES):
        raise ValueError('Exactly the 30 predetermined seeds and three approved rates are required')
    from tools.expanded_v7.noise import audit_evidence
    expected=audit_evidence(evidence,subject=subject,seeds=list(SEEDS),rates=RATES)
    coordinates={(r['base_seed'],r['requested_rate']) for r in expected['units']}
    if expected['units_checked']!=90 or len(expected['units'])!=90 or coordinates!={(s,r) for s in SEEDS for r in RATES}:
        raise ValueError('Incomplete noise replay; no successful readiness report')
    if saved is not None and saved!=expected:raise ValueError('Saved noise replay is incomplete or contradicts deterministic reconstruction')
    return expected

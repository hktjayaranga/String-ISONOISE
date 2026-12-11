"""Replay existing noise semantics on any supplied evidence; never run conditions."""
from .common import InvalidEvidence


def audit_evidence(evidence, *, subject, seeds, rates=(0.05, 0.10, 0.20)):
    from string_isonoise.core.trusted_set import general_inputs
    from string_isonoise.experiment.noise_injection import plan_noise, apply_manifest
    from string_isonoise.randomness import derive_seed
    from string_isonoise.io import evidence_digest
    if len(set(seeds)) != len(seeds) or any(type(s) is not int or not 0 <= s < 2**32 for s in seeds):
        raise InvalidEvidence('Distinct uint32 repetition seeds required')
    eligible = general_inputs(evidence.T, evidence.context)
    units, assignments = [], {}
    for index, seed in enumerate(seeds, 1):
        counts = []
        for rate in rates:
            noise_seed = derive_seed(seed, 'noise', evidence_digest(evidence.T), rate)
            m = plan_noise(evidence.T, evidence.context, subject=subject,
                           run_id=evidence.metadata['run_id'], rate=rate, seed=noise_seed)
            noisy = apply_manifest(evidence.T, evidence.context, m)
            actual = {x for x in noisy if noisy[x] != evidence.T[x]}
            if actual != {c.input for c in m.selected} or not actual <= set(eligible):
                raise InvalidEvidence('Actual flipped identities differ or protected input was corrupted')
            if set(noisy) != set(evidence.T) or len(actual) != max(1, round(rate * len(eligible))):
                raise InvalidEvidence('Noise count or fixed-T invariant failure')
            signature = tuple(sorted(actual))
            assignments.setdefault((rate, signature), []).append(index)
            units.append({'repetition': index, 'base_seed': seed, 'noise_seed': noise_seed,
                          'requested_rate': rate, 'actual_flips': len(actual),
                          'mutable_count': len(eligible), 'realized_mutable_fraction': len(actual) / len(eligible),
                          'realized_all_training_fraction': len(actual) / len(evidence.T)})
            counts.append(len(actual))
        units[-len(rates)]['dose_alias_in_repetition'] = len(set(counts)) < len(rates)
    return {'status': 'PASS', 'scope': 'NONFINAL_NOISE_REPLAY', 'units_checked': len(units),
            'alias_repetitions': sum(u.get('dose_alias_in_repetition', False) for u in units),
            'distinct_assignments': len(assignments), 'units': units}

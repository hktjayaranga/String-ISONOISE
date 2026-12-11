"""Label-blind prospective planning and independent raw-record reconciliation.

Never generates proposals, executes programs, accepts a dataset or drops collisions.
"""
from tools.full_rq1_campaign_v3_native_qualification_v1.core import digest, exact_keys, input_identity, read_ref, require
from tools.full_rq1_campaign_v3_native_qualification_v1.contracts import label_pair, source_value_allowed
from tools.full_rq1_campaign_v3_native_qualification_v1.support import contains, verify_certificate


def plan_first64(proposals, contract, certificate, proof_review, exclusions):
    support = verify_certificate(certificate, contract, proof_review)
    require(type(proposals) is list and len(proposals) <= 500, 'At most 500 supplied proposals')
    require(type(exclusions) is dict and set(exclusions) ==
            {'original', 'training', 'prescan', 'protected'}, 'All exclusion classes required')
    from tools.full_rq1_campaign_v3_native_qualification_v1.core import check_hash
    forbidden = set()
    for values in exclusions.values():
        require(type(values) is list and bool(values) and len(values) == len(set(values)),
                'Nonempty distinct frozen identity lists required')
        forbidden.update(check_hash(x) for x in values)
    require(set(exclusions['protected']) <= set(exclusions['training']) <= set(exclusions['original']) and
            set(exclusions['prescan']) == set(exclusions['training']), 'Training-only isolation route changed')
    execution = read_ref(contract['execution_binding'])
    require(execution.get('exclusions_sha256') == digest(exclusions), 'Unfrozen exclusion identities')
    planned, seen, decisions = [], set(), []
    for index, row in enumerate(proposals):
        exact_keys(row, ('proposal_index', 'input'), 'Proposal must not contain labels/outcomes')
        require(type(row['proposal_index']) is int and row['proposal_index'] == index,
                'Proposal order must be contiguous and immutable')
        key = input_identity(row['input'])
        reason = ('DUPLICATE' if key in seen else 'FORBIDDEN_IDENTITY' if key in forbidden else
                  'INVALID_DOMAIN' if not source_value_allowed(row['input'], contract) else
                  'NATIVE_QUERY_SUPPORT' if contains(row['input'], support['language']) else
                  'PLAN_CAP' if len(planned) >= 64 else 'PLANNED')
        seen.add(key)
        decisions.append({'proposal_index': index, 'input_sha256': key, 'decision': reason})
        if reason == 'PLANNED':
            planned.append({'proposal_index': index, 'input': list(row['input']), 'input_sha256': key})
    return {'schema': 'native-validation-plan-v1', 'contract_sha256': digest(contract),
            'certificate_sha256': digest(certificate), 'proposals_sha256': digest(proposals),
            'exclusions_sha256': digest(exclusions), 'planned': planned, 'decisions': decisions,
            'labels_used_for_selection': False, 'scientific_acceptance': False}


def guard_query(value, validation_ids):
    key = input_identity(value)
    require(key not in validation_ids, 'UNFORESEEN_VALIDATION_COLLISION: stop, no query repair')
    return key


def reconcile_records(plan, records, contract):
    """Reconcile an immutable ordered prefix; undefined or missing calls are INCOMPLETE."""
    require(plan['contract_sha256'] == digest(contract), 'Plan contract changed')
    planned = plan['planned']
    require(type(planned) is list and len(planned) <= 64 and
            type(records) is list and len(records) <= len(planned),
            'Extra planned observation; no outcome-based refill')
    require(len({r['input_sha256'] for r in planned}) == len(planned),
            'Planned inputs must be distinct')
    require(all(type(r['proposal_index']) is int and r['proposal_index'] >= 0 for r in planned) and
            all(a['proposal_index'] < b['proposal_index'] for a, b in zip(planned, planned[1:])),
            'Planned proposal order changed')
    rows, invalid, after_terminal = [], [], []
    terminal = False
    for intended, observed in zip(planned, records):
        exact_keys(observed, ('proposal_index', 'input_sha256', 'raw'), 'Record fields changed')
        require(observed['proposal_index'] == intended['proposal_index'] and
                observed['input_sha256'] == intended['input_sha256'] == input_identity(intended['input']),
                'Observation does not bind exact planned input')
        raw = read_ref(observed['raw'])
        exact_keys(raw, ('input_sha256', 'contract_sha256', 'source_sha256', 'results'), 'Raw record schema changed')
        require(raw['input_sha256'] == intended['input_sha256'] and
                raw['contract_sha256'] == digest(contract) and
                raw['source_sha256'] == {k: v['sha256'] for k, v in contract['sources'].items()},
                'Raw source/input/contract changed')
        if terminal:
            after_terminal.append(observed)
        result = label_pair(raw['results'], contract)
        if result is None:
            terminal = True
            invalid.append({'input_sha256': intended['input_sha256'], 'raw': observed['raw'],
                            'outcomes': {k: v['outcome'] for k, v in raw['results'].items()}})
        else:
            rows.append(dict(intended, label=result, raw=observed['raw']))
    counts = {k: sum(r['label'] == k for r in rows) for k in ('PASS', 'FAIL')}
    incomplete = bool(invalid) or len(records) != len(planned)
    adequate = len(rows) >= 20 and min(counts.values()) >= 5
    return {'schema': 'native-validation-reconciliation-v2',
            'status': 'INCOMPLETE' if incomplete else
                'VALIDATION_ADEQUACY_SUPPORTED_ACCEPTANCE_PENDING' if adequate else
                'FAILED_VALIDATION_ADEQUACY',
            'distinct_defined_inputs': len(rows), 'label_counts': counts,
            'counts_are_descriptive_only': incomplete,
            'rows': rows, 'unlabelled': invalid,
            'unattempted': planned[len(records):], 'observations_after_terminal': after_terminal,
            'terminal_stop_policy_violated': bool(after_terminal),
            'planned_count': len(planned), 'observed_count': len(records),
            'evaluation_metrics': None, 'plan_sha256': digest(plan),
            'scientific_acceptance': False,
            'physical_execution_and_host_verification_required_separately': True}


def verify_freeze(plan, records, contract, freeze, proposals, certificate, review, exclusions):
    regenerated = plan_first64(proposals, contract, certificate, review, exclusions)
    require(regenerated == plan, 'Label-blind plan reconstruction mismatch')
    reconstructed = reconcile_records(regenerated, records, contract)
    require(reconstructed == freeze, 'Raw-record/denominator reconstruction mismatch')
    return {'status': 'PLAN_AND_RAW_CONSISTENCY_RECONCILED', 'scientific_acceptance': False,
            'physical_execution_verified': False, 'freeze_sha256': digest(freeze)}


def paired_validation_binding(freezes):
    """Check all 120 planned subject arm/seed bindings; return opaque identities only."""
    from tools.full_rq1_campaign_v3_native_qualification_v1.core import ARMS, SEEDS
    expected = {(arm, seed) for arm in ARMS for seed in SEEDS}
    require(type(freezes) is dict and set(freezes) == expected, 'Paired arm/seed binding missing')
    first = freezes[(ARMS[0], SEEDS[0])]
    require(first.get('schema') == 'native-validation-reconciliation-v2' and
            not first['unlabelled'] and not first['unattempted'] and
            not first['terminal_stop_policy_violated'] and
            first['status'] == 'VALIDATION_ADEQUACY_SUPPORTED_ACCEPTANCE_PENDING' and
            all(digest(v) == digest(first) for v in freezes.values()), 'Paired validation changed')
    return {'validation_input_sha256': [r['input_sha256'] for r in first['rows']],
            'dataset_acceptance_or_execution_authorized': False}


def qualification_query_status(records):
    """Undefined required query evidence blocks qualification, not just dataset adequacy."""
    from tools.full_rq1_campaign_v3_native_qualification_v1.evidence import query_accounting
    counts = query_accounting(records)
    return {'status': 'INCOMPLETE' if counts['unlabelled'] or not records else 'DEFINED_QUERY_LOG_RECONCILED',
            'query_counts': counts, 'scientific_eligibility': False}

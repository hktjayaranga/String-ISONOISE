"""Read-only P3 records and fail-closed revised execution authorization.

Local approval records bind evidence; they are not cryptographic signatures.
Historical manifests and the injector are never written or invoked here.
"""
from fractions import Fraction
from pathlib import Path

from ..exceptions import ConfigurationError
from ..io import read_json
from ..stage4.common import digest, fingerprint

ROOT = Path(__file__).resolve().parents[3]
POLICY = ROOT / 'config/stage5_noise_rate_policy.json'
DOCUMENT = ROOT / 'docs/STAGE5_PROBLEM3_NOISE_RATE_POLICY.md'
APPROVAL = ROOT / 'docs/protocol-records/stage5-revised-protocol-approval.json'
P3_APPROVAL = ROOT / 'docs/protocol-records/stage5-problem3-policy-approval.json'
REVISED_NAMESPACE = ROOT / 'results/stage5/g2f600/revised-benchmark-timeout-pilot'
COMBINED_APPROVAL_STATEMENT = (
    'I approve the frozen revised Stage 5 development campaign identified by '
    'preparation-freeze SHA-256 {freeze_sha256} for a separately requested future launch.'
)
EXPECTED_POLICY = dict(
    version='stage5-noise-rate-analysis-v1', status='APPROVED_RESEARCHER',
    primary_denominator='eligible_labels', secondary_denominator='total_training_labels',
    primary_analysis='THREE_DISTINCT_REALIZED_LEVELS', secondary_analysis='collapsed_realized_levels',
    selection_population='all_frozen_development_subjects',
    selection_groups='all_frozen_subject_requested_rate_groups', minimum_eligible_labels=None,
    maximum_error_percentage_points=None, preserve_frozen_noise_assignments=True,
    supplementary_checksum_nd_ranking_sensitivity='diagnostic_only')


def require(condition, message):
    if not condition:
        raise ConfigurationError('Problem 3 preflight: ' + message)


def load_policy():
    policy = read_json(POLICY)
    require(policy == EXPECTED_POLICY, 'unrecognized policy or substituted scientific rule')
    return policy


def classify(pairs):
    """Pure diagnostic arithmetic. Unknown denominators are never zero rates."""
    if not pairs or any(type(n) is not int or type(d) is not int or d <= 0 or n < 0 or n > d
                        for n, d in pairs):
        return 'UNVERIFIABLE'
    levels = len({Fraction(n, d) for n, d in pairs})
    return {1: 'ONE_REALIZED_LEVEL', 2: 'TWO_DISTINCT_REALIZED_LEVELS',
            3: 'THREE_DISTINCT_REALIZED_LEVELS'}.get(levels, 'UNVERIFIABLE')


def records_from_baseline(baseline, paths=None):
    """Diagnostic transformation of verified evidence; does not authorize launch."""
    load_policy()
    subjects = {(s['subject'], s['evidence_sha256']): s for s in baseline['subjects']}
    groups = {}
    for key, subject in subjects.items():
        pairs = [(r['planned_flips'], r['eligible_count']) for r in baseline['calculations']
                 if (r['subject'], r['evidence_sha256']) == key]
        groups[key] = classify(pairs)
    rows = []
    for item in baseline['seed_instances']:
        key = (item['subject'], item['requested_rate'], item['experiment_seed'])
        run_key = (item['subject'], item['evidence_sha256'])
        subject = subjects[run_key]
        n, total = subject['eligible_count'], subject['training_size']
        count = item['observed_applied_flips']
        known = item['manifest_verified'] and count is not None and n > 0 and total > 0
        category = groups[run_key] if known else 'UNVERIFIABLE'
        rows.append(dict(
            subject_key=key[0], subject=key[0].split(':', 1)[1],
            benchmark_family=subject['benchmark_family'], evidence_run_id=subject['evidence_run_id'],
            evidence_digest=subject['evidence_sha256'], evidence_path=subject['evidence_path'],
            seed=key[2], noise_seed=item['derived_noise_seed'], requested_rate=key[1],
            eligible_labels=n, total_training_labels=total, expected_flips=item['planned_flips'],
            actual_flips=count if known else None,
            eligible_fraction=[count, n] if known else None,
            full_training_fraction=[count, total] if known else None,
            realized_eligible_rate=count/n if known else None,
            realized_full_training_rate=count/total if known else None,
            eligible_error_percentage_points=float(abs(Fraction(count, n)-Fraction(str(key[1])))*100) if known else None,
            full_training_error_percentage_points=float(abs(Fraction(count, total)-Fraction(str(key[1])))*100) if known else None,
            manifest_path=str(paths[key]) if paths is not None else item['manifest_path'],
            manifest_sha256=item['expected_manifest_sha256'], selected_input_ids=item['selected_input_ids'],
            noise_level_classification=category,
            primary_analysis_eligible=category == 'THREE_DISTINCT_REALIZED_LEVELS',
            secondary_analysis=('collapsed_realized_levels' if category in
                                {'ONE_REALIZED_LEVEL', 'TWO_DISTINCT_REALIZED_LEVELS'} else None),
            verification_outcome='OBSERVED_PREPARATION_MANIFEST' if known else 'UNVERIFIABLE',
            policy_version=EXPECTED_POLICY['version'], policy_sha256=digest(POLICY)))
    return sorted(rows, key=lambda r: (r['subject_key'], r['evidence_digest'], r['requested_rate'], r['seed']))


def proposal_report():
    """Historical read-only regression; explicitly cannot authorize revised units."""
    from tools.stage5.preflight_noise_rates import build_report
    baseline = build_report(include_inventory=False)
    return dict(schema_version=1, mode='historical_proposal_only',
                policy_status=load_policy()['status'], records=records_from_baseline(baseline))


def _verified_inputs():
    from tools.stage5 import revised_timeout_900 as revised
    from tools.stage5.preflight_noise_rates import build_report, PLAN
    from ..experiment.runner import source_identity
    load_policy()
    base = revised.REVISED_OUTPUT
    plan_path, index_path = base/'experiment-plan.json', base/'noise-preflight.json'
    plan, index = read_json(plan_path), read_json(index_path)
    baseline = build_report(include_inventory=False)
    historical = read_json(PLAN)
    source = source_identity()
    timeout_policy = revised.load_policy()
    revised.load_subject_overrides()
    timeout_hash = digest(revised.POLICY_PATH)
    overrides_hash = digest(revised.REVISED_SUBJECT_OVERRIDES)
    policy_hash = digest(POLICY)
    old_units = {(u['subject_key'], u['rate'], u['seed'], u['N'], u['D']): u
                 for u in historical['units']}
    require({k: plan.get(k) for k in ('planned', 'configurations', 'per_configuration')} ==
            {k: historical[k] for k in ('planned', 'configurations', 'per_configuration')},
            'incomplete revised plan')
    seen = set()
    for unit in plan['units']:
        key = (unit['subject_key'], unit['rate'], unit['seed'], unit['N'], unit['D'])
        require(key in old_units and key not in seen, 'unexpected or duplicate planned unit')
        seen.add(key)
        expected = dict(old_units[key])
        expected.pop('unit_output')
        expected.update(source_sha256=source,
                        whole_unit_timeout_seconds=900, execution_identity=revised.IDENTITY,
                        protocol_version=timeout_policy['protocol_version'],
                        oracle_execution_timeout_seconds=timeout_policy['oracle_execution_timeout_seconds'][unit['benchmark_type']],
                        timeout_policy_sha256=timeout_hash,
                        subject_timeout_overrides_sha256=overrides_hash,
                        noise_rate_policy_sha256=policy_hash,
                        noise_manifests=str(base/'noise-manifests'))
        expected['unit_output'] = str(base/'raw'/fingerprint(expected))
        require(unit == expected, 'unit differs from frozen scientific design or P3 identity')
    require(seen == set(old_units), 'missing planned units')
    expected_noise = {(r['subject'], r['requested_rate'], r['experiment_seed']): r
                      for r in baseline['seed_instances']}
    require(index.get('verdict') == 'PASS' and index.get('instances') == len(expected_noise),
            'missing verified noise index')
    paths = {}
    for row in index['rows']:
        key = (row['subject'], row['rate'], row['seed'])
        require(key in expected_noise and key not in paths, 'duplicate or unexpected noise instance')
        original = expected_noise[key]
        target = base/'noise-manifests'/Path(original['manifest_path']).name
        require(Path(row['path']).resolve() == target.resolve() and target.is_file(),
                'missing or misplaced saved manifest')
        require(original['manifest_verified'] and
                row['sha256'] == original['expected_manifest_sha256'] == digest(target),
                'manifest differs from verified frozen assignment')
        paths[key] = target
    require(set(paths) == set(expected_noise), 'missing saved noise instances')
    return baseline, plan, paths, {'plan': plan_path, 'noise_index': index_path}


def build_revised_preflight():
    """Read-only, no approval required to prepare a reviewable derived sidecar."""
    baseline, plan, paths, inputs = _verified_inputs()
    return dict(schema_version=1, mode='revised_preflight', policy_version=load_policy()['version'],
                policy_sha256=digest(POLICY), plan_sha256=digest(inputs['plan']),
                records=records_from_baseline(baseline, paths))


def audit_records(report, baseline, paths):
    """Independent arithmetic/record reconstruction from verified source evidence.

    Shares the existing artifact verifier, not records_from_baseline or classify.
    Reads the actual saved manifests again, never injects labels or trains models.
    """
    subjects = {s['subject']: s for s in baseline['subjects']}
    source = {(r['subject'], r['requested_rate'], r['experiment_seed']): r
              for r in baseline['seed_instances']}
    rows = report['records']
    require(len(rows) == len(source), 'record count')
    seen = set()
    for row in rows:
        key = (row['subject_key'], row['requested_rate'], row['seed'])
        require(key in source and key not in seen, 'duplicate or unexpected derived record')
        seen.add(key)
        original, subject = source[key], subjects[key[0]]
        n, total = subject['eligible_count'], subject['training_size']
        manifest = read_json(paths[key])
        count = len(manifest['selected'])
        require(original['manifest_verified'] and count == max(1, round(key[1]*n)) == original['observed_applied_flips'],
                'unverified assignment or wrong count')
        require(digest(paths[key]) == original['expected_manifest_sha256'], 'changed manifest')
        levels = {Fraction(max(1, round(r*n)), n) for r in baseline['planned_grid']['rates']}
        category = {1:'ONE_REALIZED_LEVEL', 2:'TWO_DISTINCT_REALIZED_LEVELS',
                    3:'THREE_DISTINCT_REALIZED_LEVELS'}[len(levels)]
        expected = dict(subject_key=key[0], subject=key[0].split(':', 1)[1],
                        benchmark_family=subject['benchmark_family'], evidence_run_id=subject['evidence_run_id'],
                        evidence_digest=subject['evidence_sha256'], evidence_path=subject['evidence_path'],
                        seed=key[2], noise_seed=original['derived_noise_seed'], requested_rate=key[1],
                        eligible_labels=n, total_training_labels=total,
                        expected_flips=count, actual_flips=count, eligible_fraction=[count,n],
                        full_training_fraction=[count,total], realized_eligible_rate=float(Fraction(count,n)),
                        realized_full_training_rate=float(Fraction(count,total)),
                        eligible_error_percentage_points=float(abs(Fraction(count,n)-Fraction(str(key[1])))*100),
                        full_training_error_percentage_points=float(abs(Fraction(count,total)-Fraction(str(key[1])))*100),
                        manifest_path=str(paths[key]), manifest_sha256=digest(paths[key]),
                        selected_input_ids=original['selected_input_ids'], noise_level_classification=category,
                        primary_analysis_eligible=len(levels)==3,
                        secondary_analysis='collapsed_realized_levels' if len(levels)<3 else None,
                        verification_outcome='OBSERVED_PREPARATION_MANIFEST',
                        policy_version=load_policy()['version'], policy_sha256=digest(POLICY))
        require(row == expected, 'derived record disagrees with independent reconstruction')
    require(rows == sorted(rows, key=lambda r: (r['subject_key'],r['requested_rate'],r['seed'])),
            'noncanonical record order')


def approval_bindings(inputs):
    from ..experiment.runner import source_identity
    from tools.stage5 import revised_timeout_900 as revised
    files = {**inputs, 'policy': POLICY, 'policy_document': DOCUMENT,
             'p3_approval': P3_APPROVAL,
             'p1_approval': ROOT/'docs/protocol-records/stage5-problem1-selection-approval.json',
             'p2_approval': ROOT/'docs/protocol-records/stage5-problem2-timeout-approval.json',
             'selection_policy': ROOT/'config/stage5_revised_selection_policy.yaml',
             'timeout_policy': revised.POLICY_PATH,
             'subject_overrides': revised.REVISED_SUBJECT_OVERRIDES,
             'preflight_code': ROOT/'tools/stage5/preflight_noise_rates.py',
             'revised_planner_code': ROOT/'tools/stage5/revised_timeout_900.py',
             'selection_code': ROOT/'tools/stage5/revised_selection.py',
             'selection_auditor_code': ROOT/'tools/stage5/audit_revised_selection.py',
             'scientific_auditor_code': ROOT/'tools/stage5/audit_g2f600_pilot.py',
             'scientific_adapter_code': ROOT/'tools/stage5/audit_revised_timeout_900.py'}
    return {**{name:digest(path) for name,path in files.items()}, 'source_identity':source_identity()}


def p3_approval_bindings():
    """Bind the scoped researcher decision to the reviewed P3 terms and evidence."""
    files = {
        'policy': POLICY, 'policy_document': DOCUMENT,
        'development_subjects': ROOT/'config/subjects_stage5_g2f600_pilot.yaml',
        'historical_plan': ROOT/'results/stage5/g2f600/uncapped-pilot-preparation/experiment-plan.json',
        'historical_noise_preflight': ROOT/'results/stage5/g2f600/uncapped-pilot-preparation/noise-preflight.json',
    }
    return {name:digest(path) for name,path in files.items()}


def validate_p3_approval(approval):
    """Verify a P3-only local approval; it does not authorize experiment launch."""
    require(isinstance(approval, dict) and set(approval) == {
        'status', 'approved_by', 'source', 'statement', 'scopes', 'bindings'},
        'invalid scoped P3 approval record')
    require(approval['status'] == 'APPROVED_NOISE_RATE_POLICY' and
            approval['approved_by'] == 'researcher' and
            approval['source'] == 'direct user message in this chat' and
            isinstance(approval['statement'], str) and bool(approval['statement'].strip()),
            'PENDING_RESEARCHER_APPROVAL: explicit P3 decision required')
    require(approval['scopes'] == ['P3.1', 'P3.2', 'P3.3', 'P3.4', 'P3.5', 'P3.6', 'P3.7',
                                   'checksum_nd_ranking_sensitivity_diagnostic_only'],
            'P3 approval scope differs from researcher decision')
    require(approval['bindings'] == p3_approval_bindings(),
            'stale or incompatible P3 approval identity')


def validate_approval(approval, bindings, expected_freeze_sha256):
    """Accept only the canonical affirmative decision for the verified freeze.

    Exact text is intentional: a nonempty or merely approval-like statement
    cannot contradict the approved status or refer ambiguously to a package.
    """
    require(isinstance(approval, dict) and set(approval) == {
        'status', 'approved_by', 'source', 'statement', 'scopes', 'bindings',
        'preparation_freeze_sha256'}, 'invalid combined approval record structure')
    require(isinstance(expected_freeze_sha256, str) and len(expected_freeze_sha256) == 64 and
            all(c in '0123456789abcdef' for c in expected_freeze_sha256),
            'missing verified preparation-freeze identity')
    require(approval['status'] == 'APPROVED_REVISED_STAGE5_PROTOCOL' and
            approval['approved_by'] == 'researcher' and
            approval['source'] == 'direct user message in this chat',
            'PENDING_RESEARCHER_APPROVAL: explicit researcher approval required')
    require(approval['preparation_freeze_sha256'] == expected_freeze_sha256,
            'stale or unrelated preparation-freeze identity')
    require(approval['statement'] == COMBINED_APPROVAL_STATEMENT.format(
                freeze_sha256=expected_freeze_sha256),
            'combined approval decision is not the canonical affirmative statement for this freeze')
    require(approval['scopes'] == ['noise_rate_policy_v1', 'revised_selection_policy', 'benchmark_timeout_900'],
            'approval must cover all pending revised scientific policies')
    require(approval['bindings'] == bindings, 'stale or incompatible approval identity')


def require_approved_preflight(settings=None):
    """Official path: fixed package locations, fresh verification, no caller rows."""
    from tools.stage5 import revised_timeout_900 as revised
    try:
        from tools.stage5.revised_selection import require_p1_approval
        from tools.stage5.revised_timeout_900 import require_p2_approval
        require_p1_approval()
        require_p2_approval()
        require(P3_APPROVAL.is_file(), 'PENDING_RESEARCHER_APPROVAL: no scoped P3 record')
        validate_p3_approval(read_json(P3_APPROVAL))
        require(APPROVAL.is_file(), 'PENDING_RESEARCHER_APPROVAL: no revised protocol approval record')
        baseline, plan, paths, inputs = _verified_inputs()
        sidecar = revised.REVISED_OUTPUT/'noise-rate-preflight.json'
        report = read_json(sidecar)
        require({k:v for k,v in report.items() if k!='records'} ==
                dict(schema_version=1, mode='revised_preflight', policy_version=load_policy()['version'],
                     policy_sha256=digest(POLICY), plan_sha256=digest(inputs['plan'])), 'preflight identity')
        audit_records(report, baseline, paths)
        bindings = approval_bindings({**inputs, 'preflight':sidecar})
        validate_approval(read_json(APPROVAL), bindings,
                          digest(revised.REVISED_OUTPUT/'preparation-freeze.json'))
        if settings is not None:
            require(settings in plan['units'], 'unit is not in the approved frozen plan')
        return {'noise_rate_preflight_sha256':digest(sidecar), 'noise_rate_policy_sha256':digest(POLICY),
                'revised_protocol_approval_sha256':digest(APPROVAL)}
    except (OSError, KeyError, TypeError, ValueError) as exc:
        raise ConfigurationError('Problem 3 preflight: missing or invalid frozen package') from exc


def check_if_revised(settings):
    from ..experiment.runner import REVISED_TIMEOUT_EXECUTION_IDENTITY, REVISED_TIMEOUT_PROTOCOL_VERSION
    output = settings.get('unit_output')
    in_revised_namespace = bool(output and Path(output).resolve().is_relative_to(REVISED_NAMESPACE.resolve()))
    if (settings.get('execution_identity') == REVISED_TIMEOUT_EXECUTION_IDENTITY or
            settings.get('protocol_version') == REVISED_TIMEOUT_PROTOCOL_VERSION or
            'noise_rate_policy_sha256' in settings or in_revised_namespace):
        return require_approved_preflight(settings)

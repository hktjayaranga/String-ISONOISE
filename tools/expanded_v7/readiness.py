"""Independent scientific-input checks. No execution launcher and no automatic approval."""
from pathlib import Path

from .common import InvalidEvidence, read, sha
from .packaging import verify_split, verify_mirror, validate_generated_evidence


def inspect(cohort, splits, approvals, *, fixture=False, packages=None, protocol=None, runtime=None):
    checks, errors, pending = {}, [], []
    subjects = cohort['subjects']
    keys = [(x['benchmark_family'], x['subject_identifier']) for x in subjects]
    try:
        if not subjects or len(keys) != len(set(keys)):
            raise InvalidEvidence('Cohort empty or duplicated identities')
        if not fixture and len(subjects) != 200:
            raise InvalidEvidence('Unapproved population change')
        if not fixture and cohort.get('provenance') != 'ARCHIVE_DERIVED':
            raise InvalidEvidence('Unsupported historical paper membership claim')
        if not fixture:
            from collections import Counter
            expected = {'Codeflaws': 81, 'IntroClass Checksum': 35, 'IntroClass Syllables': 80, 'QuixBugs': 4}
            if dict(Counter(k[0] for k in keys)) != expected:
                raise InvalidEvidence('Family counts differ from the proposed cohort')
        split_map = {(x['benchmark_family'], x['subject_identifier']): x for x in splits['subjects']}
        if set(keys) != set(split_map) or len(split_map) != len(splits['subjects']):
            raise InvalidEvidence('Exact split/cohort membership mismatch')
        for subject in subjects:
            verify_split(subject, split_map[(subject['benchmark_family'], subject['subject_identifier'])])
            if not fixture:
                from .prepare import suite_hash
                if suite_hash(subject) != subject['original_suite_sha256']:
                    raise InvalidEvidence('Original suite hash mismatch')
        checks['distinct_content_configurations'] = len({
            (x['buggy_sha256'], x['golden_sha256'], x.get('original_suite_sha256')) for x in subjects})
        checks['cohort_sources_split_labels'] = 'PASS'
    except Exception as exc:
        errors.append(str(exc))
        checks['cohort_sources_split_labels'] = 'FAIL'
    decisions = approvals.get('decisions', [])
    if fixture:
        if approvals.get('scope') != 'DISPOSABLE_FIXTURE':
            errors.append('Fixture approval scope missing')
        checks['governance'] = 'NOT_TESTED'
    else:
        if {d.get('id') for d in decisions} != {f'D{i}' for i in range(1, 8)} or len(decisions) != 7:
            errors.append('Missing or duplicate D1-D7 decision records')
        for decision in decisions:
            if decision.get('researcher_approval_status') != 'APPROVED':
                pending.append(decision.get('id'))
            else:
                evidence = decision.get('human_authorization_evidence', {})
                path = Path(evidence.get('path', '/nonexistent'))
                if not path.is_file() or sha(path) != evidence.get('sha256') or not decision.get('chosen_option'):
                    errors.append('Approval lacks verifiable human authorization evidence: ' + decision['id'])
        for name in ('cohort', 'split', 'protocol'):
            binding = approvals.get('bindings', {}).get(name, {})
            path = Path(binding.get('path', '/nonexistent'))
            if not path.is_file() or sha(path) != binding.get('sha256'):
                pending.append('APPROVED_' + name.upper() + '_FINGERPRINT')
            elif name in ('cohort', 'split') and read(path) != (cohort if name == 'cohort' else splits):
                errors.append('Approval fingerprint is for different ' + name + ' content')
            elif name == 'protocol' and protocol is not None and path.read_text() != protocol:
                errors.append('Approval fingerprint is for a different protocol')
        checks['governance'] = 'BLOCKED_PENDING_APPROVAL' if pending else ('FAIL' if errors else 'PASS')
    if packages:
        try:
            if len(packages) != len(subjects):
                raise InvalidEvidence('Incomplete package coverage')
            package_keys = [(p['benchmark_family'], p['subject_identifier']) for p in packages]
            if len(set(package_keys)) != len(package_keys) or set(package_keys) != set(keys):
                raise InvalidEvidence('Production package subject identities differ')
            if not fixture:
                binding = approvals.get('bindings', {}).get('production_dataset') or {}
                path = Path(binding.get('path') or '/nonexistent')
                if not path.is_file() or sha(path) != binding.get('sha256'):
                    pending.append('APPROVED_PRODUCTION_DATASET_FINGERPRINT')
                elif read(path) != packages:
                    raise InvalidEvidence('Approval is for different production package content')
            for package in packages:
                verify_mirror(package)
                if not fixture:
                    from string_isonoise.grammar2fix.evidence_loader import load_evidence
                    evidence_path = Path(package['production_evidence_path']).resolve()
                    metadata = load_evidence(evidence_path).metadata
                    if not metadata.get('run_id', '').startswith('v7-production-candidate-') or 'disposable' in str(evidence_path):
                        raise InvalidEvidence('Disposable or unauthorized evidence cannot become production data')
                    validate_generated_evidence(package['production_evidence_path'], package)
            checks['packages'] = 'PASS' if fixture else ('BLOCKED_PENDING_APPROVAL' if pending else 'PASS')
        except Exception as exc:
            errors.append(str(exc))
            checks['packages'] = 'FAIL'
    else:
        checks['packages'] = 'NOT_TESTED'
        if not fixture:
            pending.append('PRODUCTION_EVIDENCE_MISSING')
    if runtime is not None:
        try:
            from .runtime_checks import validate_runtime
            checks['runtime_inputs'] = validate_runtime(runtime, subject_keys=set(keys), fixture=fixture)
            if not fixture:
                binding = approvals.get('bindings', {}).get('implementation') or {}
                path = Path(binding.get('path') or '/nonexistent')
                if not path.is_file() or sha(path) != binding.get('sha256') or read(path) != runtime['implementation_files']:
                    pending.append('APPROVED_EXECUTION_REPORTING_CODE_FINGERPRINT')
        except Exception as exc:
            errors.append(str(exc))
            checks['runtime_inputs'] = 'FAIL'
    elif not fixture:
        for name in ('noise_30_seeds', 'actual_query_matching', 'corrected_predictions_reporting', 'bounded_adapters'):
            checks[name] = 'NOT_TESTED'
            pending.append('PRODUCTION_' + name.upper() + '_EVIDENCE')
    status = 'FAIL' if errors else ('BLOCKED_PENDING_APPROVAL' if pending else 'PASS')
    return {'status': status, 'scope': 'DISPOSABLE_FIXTURE' if fixture else 'EXPANDED_PROPOSAL',
            'checks': checks, 'errors': errors, 'blockers': sorted(set(pending)),
            'production_ready': not fixture and status == 'PASS', 'final_execution_authorized': False}

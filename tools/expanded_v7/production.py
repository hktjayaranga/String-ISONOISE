"""Approval-gated candidate construction; never freezes a package or runs conditions."""
from pathlib import Path

from .approval import require_approval
from .common import create_json, disposable_destination, read, sha
from .packaging import prepare_subject, verify_mirror


def prepare_candidates(*, cohort_path, split_path, protocol_path, approval_path, output):
    # Check governance before creating any directory or generating scientific evidence.
    approvals = read(approval_path)
    require_approval(approvals, cohort_path=cohort_path, split_path=split_path, protocol_path=protocol_path)
    cohort, split = read(cohort_path), read(split_path)
    rows = {(x['benchmark_family'], x['subject_identifier']): x for x in split['subjects']}
    output = disposable_destination(output)
    output.mkdir(parents=True, exist_ok=False)
    receipts = []
    for index, subject in enumerate(cohort['subjects']):
        receipt = prepare_subject(subject, rows[subject['benchmark_family'], subject['subject_identifier']],
                                  output / 'train_only_sources' / str(index))
        verify_mirror(receipt)
        receipts.append(receipt)
    # Source mirrors are reusable; their disposable construction receipts are retained.
    # Fresh scientific clean evidence must still be generated and separately audited.
    result = {'status': 'PROVISIONAL_PRODUCTION_SOURCE_PACKAGE_NOT_FROZEN',
              'approved_inputs': {name: sha(path) for name, path in [('cohort', cohort_path), ('split', split_path),
                                                                   ('protocol', protocol_path), ('approval', approval_path)]},
              'subjects': receipts, 'production_clean_evidence': None, 'final_execution_authorized': False}
    create_json(output / 'candidate_sources.json', result)
    return result


def generate_candidates(*, candidate_path, cohort_path, split_path, protocol_path, approval_path,
                        parameters_path, output):
    """Fresh candidate generation only after exact policies are explicitly approved."""
    approvals = read(approval_path)
    require_approval(approvals, cohort_path=cohort_path, split_path=split_path, protocol_path=protocol_path)
    params_binding = approvals.get('bindings', {}).get('parameters', {})
    if params_binding.get('sha256') != sha(parameters_path) or params_binding.get('path') != str(Path(parameters_path).resolve()):
        raise ValueError('Clean-generation seed and limits lack an approved parameter fingerprint')
    candidate = read(candidate_path)
    if candidate['approved_inputs']['approval'] != sha(approval_path):
        raise ValueError('Candidate source package belongs to another approval record')
    params = read(parameters_path)
    from .common import finite_positive
    whole = finite_positive(params['clean_generation_timeout_seconds'])
    oracle = finite_positive(params['clean_direct_oracle_timeout_seconds'])
    seed = params['clean_generation_seed']
    if type(seed) is not int or not 0 <= seed < 2**32:
        raise ValueError('Explicit uint32 clean-generation seed required')
    output = disposable_destination(output)
    output.mkdir(parents=True, exist_ok=False)
    reports = []
    from .packaging import validate_generated_evidence
    for index, receipt in enumerate(candidate['subjects']):
        verify_mirror(receipt)
        dest = output / str(index)
        if receipt['benchmark_family'] == 'QuixBugs':
            from .clean_export import export_python
            result = export_python(receipt, dest, seed=seed, whole_timeout=whole,
                oracle_timeout=oracle, production=dict(approval_path=approval_path, cohort_path=cohort_path,
                                                       split_path=split_path, protocol_path=protocol_path))
            if result['status'] != 'PASS':
                reports.append({'subject': receipt['subject_identifier'], **result})
                continue
        else:
            from string_isonoise.oracle.c_trusted_oracle import resolve_c_subject, build_c_subject
            from string_isonoise.grammar2fix.baseline import export_evidence
            family = 'Codeflaws' if receipt['benchmark_family'] == 'Codeflaws' else 'IntroClass'
            build = output / 'build' / str(index)
            spec = resolve_c_subject(family, receipt['mirror_root'], receipt['subject_identifier'],
                                     build_root=build, require_binaries=False)
            build_c_subject(spec, timeout_seconds=30)
            export_evidence(subject=receipt['subject_identifier'], benchmark=Path(receipt['mirror_root']),
                benchmark_type=family, output=dest, seed=seed,
                run_id='v7-production-candidate-' + str(index), timeout=whole,
                f=tuple(receipt['protected_seed']), oracle_timeout=oracle, c_build_root=build)
        checked = validate_generated_evidence(dest, receipt)
        reports.append({'subject': receipt['subject_identifier'], 'evidence_path': str(dest), **checked})
    result = {'status': 'PROVISIONAL_PRODUCTION_EVIDENCE_NOT_FROZEN', 'subjects': reports,
              'approval_sha256': sha(approval_path), 'parameters_sha256': sha(parameters_path),
              'final_execution_authorized': False}
    create_json(output / 'candidate_evidence.json', result)
    return result

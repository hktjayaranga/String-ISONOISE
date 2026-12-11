"""Verify explicit external human decision evidence and exact prospective bindings."""
from pathlib import Path

from .common import InvalidEvidence, sha


class PendingApproval(InvalidEvidence):
    pass


def require_approval(record, *, cohort_path, split_path, protocol_path):
    decisions = record.get('decisions', [])
    if len(decisions) != 7 or {d.get('id') for d in decisions} != {f'D{i}' for i in range(1, 8)}:
        raise PendingApproval('Exact D1-D7 approval record is required')
    for decision in decisions:
        if decision.get('researcher_approval_status') != 'APPROVED':
            raise PendingApproval(decision['id'] + ' is pending researcher approval')
        evidence = decision.get('human_authorization_evidence') or {}
        source = Path(evidence.get('path') or '/nonexistent')
        if not decision.get('chosen_option') or not source.is_file() or sha(source) != evidence.get('sha256'):
            raise PendingApproval(decision['id'] + ' lacks exact human authorization evidence')
    for name, path in [('cohort', cohort_path), ('split', split_path), ('protocol', protocol_path)]:
        binding = record.get('bindings', {}).get(name) or {}
        if Path(binding.get('path') or '/nonexistent').resolve() != Path(path).resolve() or binding.get('sha256') != sha(path):
            raise PendingApproval('Exact approved ' + name + ' fingerprint is required')
    return {'status': 'APPROVAL_EVIDENCE_BOUND', 'execution_authorized': False}

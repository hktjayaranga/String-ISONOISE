"""Create-only, saved-evidence reconciliation and prospective remainder files."""
import argparse
from pathlib import Path

from tools.final_grid_v2.common import read, sha, require, utc
from tools.final_grid_v2.evidence_store import create


def reconcile(campaign_path, attempted_id, output):
    c = read(campaign_path); output = Path(output).resolve()
    require(not output.exists(), 'Reconciliation output already exists')
    source_history = read(c['history_inventory'])
    grid = read(c['unit_manifest'])['units']
    require([r['unit_id'] for r in source_history['units']] == [r['unit_id'] for r in grid], 'Historical grid differs')
    unit = next((r for r in grid if r['unit_id'] == attempted_id), None)
    require(unit is not None, 'Attempted ID outside original grid')
    evidence = Path(c['output'])/attempted_id
    admin = Path(c['epoch_root'])/'units'/attempted_id
    require((evidence/'completion.json').is_file() and (admin/'audit_process.json').is_file(), 'Attempt evidence missing')
    result = read(evidence/'result.json'); completion = read(evidence/'completion.json')
    require(result['status'] == completion['status'] == 'COMPLETED', 'Attempt was not a completed scientific observation')
    rows = []
    for old in source_history['units']:
        row = dict(old)
        if row['unit_id'] == attempted_id:
            require(row['status'] == 'UNATTEMPTED', 'Attempted unit already historical')
            row.update(status='COMPLETED_UNVERIFIED', output=str(evidence),
                       administrative_evidence=str(admin),
                       reason='V2 verifier representation exception; no recovery disposition recorded')
        rows.append(row)
    remaining = [r['unit_id'] for r in rows if r['status'] == 'UNATTEMPTED']
    require(len(remaining) == 8485 and attempted_id not in remaining, 'Wrong remainder')
    selected = set(remaining)
    remrows = [u for u in grid if u['unit_id'] in selected]
    require([u['unit_id'] for u in remrows] == remaining, 'Original ordering differs')
    stage_source = read(c['stage_manifest'])
    stages = []
    for source in stage_source['stages']:
        ids = [u for u in source['unit_ids'] if u in selected]
        if not ids:
            continue
        stage = dict(source, unit_ids=ids, unit_count=len(ids),
                     first_remaining_ordinal=remaining.index(ids[0])+1,
                     last_remaining_ordinal=remaining.index(ids[-1])+1)
        stages.append(stage)
    require([u for stage in stages for u in stage['unit_ids']] == remaining, 'Stage filtering differs')
    counts = {status: sum(r['status'] == status for r in rows) for status in sorted({r['status'] for r in rows})}
    output.mkdir(parents=True)
    create(output/'CURRENT_8550_RECONCILIATION.json', dict(status='PASS_SAVED_EVIDENCE_RECONCILIATION_NOT_RECOVERY_AUTHORITY',
        generated_utc=utc(), original_grid_count=len(rows), counts=counts, units=rows,
        attempted_unit=dict(unit_id=attempted_id, output=str(evidence), admin=str(admin),
                            completion_sha256=sha(evidence/'completion.json'), result_sha256=sha(evidence/'result.json'),
                            previous_audit_process_sha256=sha(admin/'audit_process.json'), state='COMPLETED_UNVERIFIED'),
        recovery_requires_explicit_researcher_authorization=True, final_units_executed=0, learner_fits=0))
    create(output/'PROPOSED_REMAINING_8485.json', dict(status='PENDING_EXPLICIT_RESEARCHER_AUTHORIZATION', unit_count=len(remaining),
        unit_ids=remaining, units=remrows, excluded_attempted_unit=attempted_id,
        origin_grid_sha256=sha(c['unit_manifest']), origin_remaining_8486_sha256=sha(c['remaining_manifest'])))
    create(output/'PROPOSED_STAGES_8485.json', dict(status='PENDING_EXPLICIT_RESEARCHER_AUTHORIZATION', stages=stages,
                                                     unit_count=len(remaining), attempted_unit_excluded=attempted_id))
    return output


def main():
    p = argparse.ArgumentParser(); p.add_argument('--campaign', required=True); p.add_argument('--attempted-unit', required=True); p.add_argument('--output', required=True)
    a = p.parse_args(); print(reconcile(a.campaign, a.attempted_unit, a.output))


if __name__ == '__main__':
    main()

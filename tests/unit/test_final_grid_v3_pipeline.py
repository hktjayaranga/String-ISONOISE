"""Disposable controller/reconciliation path using a real verifier subprocess."""
from pathlib import Path
import json

from tools.final_grid_v2.controller import drive
from tools.final_grid_v2.evidence_store import Store, create
from tools.final_grid_v2.common import sha
from tools.final_grid_v2.reconcile import audit_epoch
from tools.final_grid_v3.integration import invoke
from tools.final_grid_v3.scratch import materialize


def test_real_subprocess_drive_disposition_and_reconciliation(tmp_path):
    source = next(Path('results/expanded-fixed-v9/v11/final-selection-95-v1-20261106').glob('*/result.json')).parent
    uid = json.loads((source/'result.json').read_text())['unit_id']
    work = tmp_path/'work'
    unit = materialize(source, work/uid)
    audit = work/'audit.json'
    process = invoke(unit, audit)
    assert process.returncode == 0
    proof = json.loads(audit.read_text())
    events = []
    status = drive([{'unit_id': proof['unit_id']}], gate=lambda *a, **k: None,
                   execute=lambda u: {'status': 'COMPLETED'},
                   audit=lambda u, r: dict(status=proof['status'], receipt_sha256=sha(audit)),
                   event=lambda kind, **payload: events.append((kind, payload)))
    assert status == 'FINITE_CAMPAIGN_ACCOUNTED'
    assert [kind for kind, _ in events] == ['OBSERVED_TERMINAL', 'INDEPENDENT_AUDIT']
    # The exact controller disposition schema is durable/create-only evidence.
    root = tmp_path/'epoch'; store = Store(root, 'fixture-campaign')
    store.put('units/'+proof['unit_id']+'/audit.json', proof)
    store.put('units/'+proof['unit_id']+'/audit_process.json', dict(status='COMPLETED', returncode=0, cleanup_confirmed=True))
    store.put('units/'+proof['unit_id']+'/disposition.json', dict(unit_id=proof['unit_id'], status='VERIFIED_SUCCESS',
        completion_sha256=proof['completion_sha256'], audit_sha256=sha(root/'units'/proof['unit_id']/'audit.json')))
    store.event('OBSERVED_TERMINAL', unit_id=proof['unit_id'], status='COMPLETED')
    store.event('INDEPENDENT_AUDIT', unit_id=proof['unit_id'], status='PASS')
    store.terminal(dict(status='FINITE_CAMPAIGN_ACCOUNTED'))
    assert (root/'units'/proof['unit_id']/'disposition.json').is_file()
    remaining = tmp_path/'remaining.json'; history = tmp_path/'history.json'
    create(remaining, dict(unit_ids=[proof['unit_id']]))
    create(history, dict(units=[dict(unit_id=proof['unit_id'], status='UNATTEMPTED')], counts={}))
    report = audit_epoch(dict(epoch_root=str(root), remaining_manifest=str(remaining), output=str(work),
                              consumed_root=str(tmp_path/'consumed'), history_inventory=str(history)), require_terminal=True)
    assert report['counts'] == {'VERIFIED_SUCCESS': 1}

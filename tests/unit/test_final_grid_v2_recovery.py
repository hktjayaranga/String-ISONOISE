"""Synthetic mixed-outcome reconciliation and namespace/fingerprint guards."""
from pathlib import Path
import pytest
from tools.final_grid_v2.common import read,sha,IntegrityError
from tools.final_grid_v2.evidence_store import Store,create
from tools.final_grid_v2.reconcile import audit_epoch

def fixture_campaign(tmp_path):
    manifest=tmp_path/'manifest.json';history=tmp_path/'history.json'
    create(manifest,dict(unit_ids=['fixture-success','fixture-timeout','fixture-partial','fixture-unattempted']))
    create(history,dict(counts={'VERIFIED':1,'TERMINAL_TIMEOUT':1},units=[dict(unit_id='fixture-old-success',status='VERIFIED'),dict(unit_id='fixture-old-failed',status='TERMINAL_TIMEOUT')]+[dict(unit_id=u,status='UNATTEMPTED') for u in ['fixture-success','fixture-timeout','fixture-partial','fixture-unattempted']]))
    return dict(epoch_root=str(tmp_path/'epoch'),output=str(tmp_path/'scientific-fixtures'),consumed_root=str(tmp_path/'consumed'),remaining_manifest=str(manifest),history_inventory=str(history))

def test_mixed_reconciliation_preserves_outcomes(tmp_path):
    c=fixture_campaign(tmp_path);s=Store(c['epoch_root'],'SYNTHETIC');s.event('START')
    for uid,success in [('fixture-success',True),('fixture-timeout',False)]:
        folder=Path(c['output'])/uid;admin=Path(c['epoch_root'])/'units'/uid
        create(folder/'completion.json',dict(unit_id=uid,status='COMPLETED' if success else 'TIMEOUT',artifacts=[]))
        create(admin/'audit.json',dict(status='PASS' if success else 'PASS_CONTINUE',unit_id=uid,completion_sha256=sha(folder/'completion.json')))
        create(admin/'audit_process.json',dict(status='COMPLETED',returncode=0,cleanup_confirmed=True))
        create(admin/'disposition.json',dict(unit_id=uid,status='VERIFIED_SUCCESS' if success else 'VERIFIED_ELIGIBLE_FAILURE',completion_sha256=sha(folder/'completion.json'),audit_sha256=sha(admin/'audit.json')))
    create(Path(c['consumed_root'])/'fixture-partial.json',dict(unit_id='fixture-partial'))
    s.terminal(dict(status='SYNTHETIC_STOP'))
    result=audit_epoch(c);assert result['counts']=={'VERIFIED_SUCCESS':1,'VERIFIED_ELIGIBLE_FAILURE':1,'CLAIMED_NOT_DISPATCHED':1,'UNATTEMPTED':1}
    assert result['original_grid_count']==6 and len(result['original_grid_units'])==6
    assert result['original_grid_counts']['VERIFIED']==1 and result['original_grid_counts']['TERMINAL_TIMEOUT']==1
    before=Path(c['consumed_root'],'fixture-partial.json').read_bytes();assert audit_epoch(c)==result and Path(c['consumed_root'],'fixture-partial.json').read_bytes()==before

def test_missing_terminal_not_success(tmp_path):
    c=fixture_campaign(tmp_path);s=Store(c['epoch_root'],'SYNTHETIC');s.event('START')
    with pytest.raises(IntegrityError,match='Missing terminal'):audit_epoch(c)
    assert audit_epoch(c,require_terminal=False)['terminal'] is None

def test_false_success_disposition_rejected(tmp_path):
    c=fixture_campaign(tmp_path);s=Store(c['epoch_root'],'SYNTHETIC');s.event('START');uid='fixture-timeout';d=Path(c['output'])/uid;a=Path(c['epoch_root'])/'units'/uid
    create(d/'completion.json',dict(unit_id=uid,status='TIMEOUT',artifacts=[]));create(a/'audit.json',dict(status='STOP',unit_id=uid,completion_sha256=sha(d/'completion.json')));create(a/'audit_process.json',dict(status='COMPLETED',returncode=0,cleanup_confirmed=True));create(a/'disposition.json',dict(unit_id=uid,status='VERIFIED_SUCCESS',completion_sha256=sha(d/'completion.json'),audit_sha256=sha(a/'audit.json')))
    with pytest.raises(IntegrityError,match='Unverified'):audit_epoch(c,require_terminal=False)


def test_forensic_missing_terminal_preserves_claim(tmp_path):
    from tools.final_grid_v2.reconcile import forensic_epoch
    c=fixture_campaign(tmp_path);s=Store(c['epoch_root'],'SYNTHETIC');s.event('START')
    claim=Path(c['consumed_root'])/'fixture-partial.json';create(claim,dict(unit_id='fixture-partial'));before=claim.read_bytes()
    result=forensic_epoch(c)
    assert result['status']=='FORENSIC_INCOMPLETE' and result['counts']['CLAIMED_NOT_DISPATCHED']==1
    assert result['original_grid_count']==6 and claim.read_bytes()==before


def test_forensic_torn_journal_preserves_bytes(tmp_path):
    from tools.final_grid_v2.reconcile import forensic_epoch
    c=fixture_campaign(tmp_path);s=Store(c['epoch_root'],'SYNTHETIC');s.event('START')
    with (s.root/'journal.jsonl').open('ab') as f:f.write(b'{')
    before=(s.root/'journal.jsonl').read_bytes();result=forensic_epoch(c)
    assert result['status']=='FORENSIC_INCOMPLETE' and result['metrics'] is None
    assert (s.root/'journal.jsonl').read_bytes()==before

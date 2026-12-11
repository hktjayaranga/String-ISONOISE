"""Reconstruct saved evidence only; no subject/learner/controller execution."""
from collections import Counter
from pathlib import Path
from tools.final_grid_v2.common import ROOT, read, sha, require, check_artifacts, artifact_list
from tools.final_grid_v2.evidence_store import create
from tools.final_grid_v3_routes_v1.reconcile import audit_epoch

OUT = ROOT/'assessments/rq2-rq4-resource-wait-continuation-v1-20261126'
PARENT = ROOT/'assessments/rq2-rq4-v3-launcher-validation-amendment-v1-20261126/release-final/runtime-bindings/dbac4aa752294228a90fab50b4523865/RUNTIME_CAMPAIGN.json'

def main():
    c=read(PARENT); OUT.mkdir(parents=True,exist_ok=True)
    recon=audit_epoch(c); require(recon['counts']=={'UNATTEMPTED':8425,'VERIFIED_SUCCESS':60},'Unexpected stopped epoch inventory')
    create(OUT/'FRESH_EPOCH_RECONCILIATION.json',recon)
    recovery=read(c['recovery_record']); check_artifacts(recovery['preserved_files'])
    require(recovery['audit']['status']=='PASS','Recovery not verified')
    recovered=recovery['audit']['unit_id']
    grid=read(c['unit_manifest'])['units']; prior=read(c['history_inventory'])['units']
    require(len(grid)==8550 and [u['unit_id'] for u in grid]==[u['unit_id'] for u in prior],'Original grid differs')
    current={u['unit_id']:u['status'] for u in recon['units']}; rows=[]; audits=[]
    from tools.expanded_v10.verification import audit_completed
    from tools.final_grid_v3_routes_v1.verification import _check_raw_truth
    for old in prior:
        uid=old['unit_id']; row=dict(old); status=current.get(uid,old['status'])
        if uid==recovered: status='VERIFIED'
        if status=='VERIFIED_SUCCESS': status='VERIFIED'
        row.update(status=status,previous_status=old['status'])
        folder=Path(c['output'])/uid
        if status=='UNATTEMPTED':
            require(not folder.exists() and not (Path(c['consumed_root'])/(uid+'.json')).exists(),'Attempted identity in remaining scope')
        elif status=='VERIFIED':
            comp=read(folder/'completion.json'); check_artifacts(comp['artifacts'],root=folder)
            require(comp['status']=='COMPLETED','Verified unit incomplete')
            gate=audit_completed(folder)
            req=read(folder/'request.json'); result=read(folder/'result.json')
            if req.get('evidence'):
                _check_raw_truth(read(result['raw_evidence']['path']),req)
            require(gate['status']=='PASS','Saved arithmetic failed')
            audits.append(dict(unit_id=uid,completion_sha256=sha(folder/'completion.json'),audit=gate))
        rows.append(row)
    counts=dict(Counter(r['status'] for r in rows)); require(counts=={'VERIFIED':123,'INTERRUPTED_UNRESOLVED':1,'TERMINAL_TIMEOUT':1,'UNATTEMPTED':8425},'Unexpected original grid inventory')
    history=dict(status='PASS',counts=counts,units=rows,total=8550,recovery_record=dict(path=c['recovery_record'],sha256=sha(c['recovery_record'])))
    create(OUT/'CURRENT_8550_INVENTORY.json',history)
    ids=[r['unit_id'] for r in rows if r['status']=='UNATTEMPTED']; selected=set(ids)
    create(OUT/'REMAINING_8425.json',dict(unit_count=len(ids),unit_ids=ids,units=[u for u in grid if u['unit_id'] in selected]))
    stages=[]; ordinal=1
    for s in read(c['stage_manifest'])['stages']:
        keep=[uid for uid in s['unit_ids'] if uid in selected]
        if not keep:continue
        value=dict(s,unit_ids=keep,unit_count=len(keep),first_remaining_ordinal=ordinal,last_remaining_ordinal=ordinal+len(keep)-1)
        stages.append(value);ordinal+=len(keep)
    create(OUT/'STAGES_8425.json',dict(stages=stages,source=dict(path=c['stage_manifest'],sha256=sha(c['stage_manifest'])),policy='Original stages filtered only by independently established unattempted status'))
    create(OUT/'SAVED_EVIDENCE_AUDITS_123.json',dict(status='PASS',audits=audits,learner_fits=0,scientific_units_executed=0))
    # Preserve all prior bound evidence, the stopped epoch, current output and registry.
    files={r['path']:r for r in read(c['historical_fingerprints'])['files']}
    roots=[Path(c['epoch_root']),Path(c['output']),Path(c['consumed_root']),Path(c['consent_campaign']).parent,
           ROOT/'results/expanded-fixed-v9/v11/standalone-full-grid-launches/launch-mIkjju',Path(c['recovery_record']).parent]
    for root in roots:
        for r in artifact_list(root):files[r['path']]=r
    create(OUT/'PRESERVATION_BASELINE.json',dict(files=list(files.values())))
    create(OUT/'INVENTORY_RECEIPT.json',dict(status='PASS',counts=counts,remaining_sha256=sha(OUT/'REMAINING_8425.json'),
        parent_campaign_sha256=sha(PARENT),recovery_sha256=sha(c['recovery_record']),audits=123,original_ids=8550,
        final_scientific_units_executed=0,learner_fits=0))
    print(counts)

if __name__=='__main__':main()

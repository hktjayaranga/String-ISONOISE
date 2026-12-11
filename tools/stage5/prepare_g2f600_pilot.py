#!/usr/bin/env python3
"""Freeze the researcher-authorized uncapped N/D pilot before performance runs."""
from pathlib import Path
from collections import Counter
import subprocess,yaml
from string_isonoise.configuration import load_config,validate_pilot
from string_isonoise.experiment.runner import _units,source_identity,fingerprint,load_training
from string_isonoise.experiment.noise_injection import plan_noise,apply_manifest,save_manifest
from string_isonoise.randomness import derive_seed
from string_isonoise.io import read_json,evidence_digest
from string_isonoise.stage5.handoff import mixed_subjects,subject_key,audit_handoff
from string_isonoise.stage5.allocation import load_allocation
from string_isonoise.stage4.common import atomic,digest,now,hashes
from string_isonoise.runtime_environment import current_environment
ROOT=Path(__file__).resolve().parents[2];BASE=ROOT/'results/stage5/g2f600';PREP=BASE/'uncapped-pilot-preparation'
HANDOFF=ROOT/'results/stage4/final-audit-g2f600/corpus/stage5-handoff.json'
GRID=[[n,d] for n,ds in [(10,[0,2,5,7,9]),(15,[0,3,7,11,14]),(20,[0,5,10,15,19]),(25,[0,6,12,18,24]),(30,[0,7,15,22,29])] for d in ds]

def main():
    assert not (PREP/'protocol-receipt.json').exists(),'Frozen protocol must not be overwritten'
    cfg=load_config(ROOT/'config/pilot.yaml');validate_pilot(cfg)
    assert cfg['ND_candidates']==GRID and cfg['seeds']==[101,202,303] and cfg['timeout_seconds']==600
    assert cfg['selection']==dict(metric='f1',aggregation='mean',effective_tie_tolerance=.01)
    assert cfg['predicted_set']=='union_suspicious' and cfg['oracle_execution_timeout_seconds']==2
    assert not Path(cfg['output']).exists(),'New main output must be empty'
    accepted_path=BASE/'corpus-report/clean-accepted-subjects.json';accepted=read_json(accepted_path)
    assert digest(HANDOFF)=='54d91045858d66c6016b6651d3e89dffe931f6b630969e1eb2a778ec558d159f'
    assert digest(accepted_path)=='0bdcc1c3f9e8ae3e1bad6caac19015f40ee677b39d8f7c9b020e9a074cc84f3d'
    handoff=audit_handoff(HANDOFF,ROOT/'results/stage4/campaigns/full-gi-seed17-g2f600')
    assert handoff['counts']=={'HANDOFF_VALID':245};atomic(PREP/'handoff-audit.json',handoff)
    development=[subject_key(e) for e in accepted['subjects'] if e['allocation']=='development']
    final=[subject_key(e) for e in accepted['subjects'] if e['allocation']=='reserved_final']
    assert len(development)==12 and len(final)==44
    allocation=load_allocation(BASE/'allocation/subject-allocation.json',HANDOFF)
    rows={r['subject_key']:r for r in allocation['proposal']['subjects']}
    assert len({rows[k]['group_id'] for k in development})==7
    assert not {rows[k]['group_id'] for k in development}&{rows[k]['group_id'] for k in final}
    subjects=mixed_subjects(HANDOFF,development,final)
    sp=ROOT/'config/subjects_stage5_g2f600_pilot.yaml';sp.write_text(yaml.safe_dump(subjects,sort_keys=False))
    units=list(_units(subjects,cfg,'pilot',[tuple(pair) for pair in GRID]))
    assert len(units)==len({fingerprint(u) for u in units})==2700
    assert set(Counter((u['N'],u['D']) for u in units).values())=={108}
    assert {u['subject_key'] for u in units}==set(development) and all('B' not in u for u in units)
    assert all(u['protocol_version']=='uncapped-query-matched-v1' and u['oracle_execution_timeout_seconds']==2 for u in units)
    assert all(u['c_kill_grace_seconds']==2 for u in units if u['benchmark_type']!='QuixBugs')
    atomic(PREP/'experiment-plan.json',dict(planned=2700,configurations=25,per_configuration=108,units=units))
    snap=read_json(BASE/'uncapped-revision/preserved-inputs.json')
    assert hashes(ROOT/'results/stage4')==snap['stage4']
    for d,h in snap['stage5'].items():assert hashes(BASE/d)==h
    atomic(PREP/'input-snapshot.json',snap)
    proposal=dict(status='APPROVED',protocol_version='uncapped-query-matched-v1',ND_candidates=GRID,seeds=cfg['seeds'],noise_rates=cfg['noise_rates'],predicted_set=cfg['predicted_set'],selection=cfg['selection'],timeout_seconds=600,oracle_execution_timeout_seconds=2,c_kill_grace_seconds=2,development_subjects=development,configurations=25,planned_units=2700,units_per_configuration=108,random_policy='Exactly observed SISON QR distinct eligible inputs sampled without replacement; zero matches zero',stopping='No fixed query cap; repeat after correction, stop when no correction found',failure_policy='Any unsuccessful required unit excludes the entire N/D candidate',authorization='Current user authorizes removal of B and the 25-pair grid; subsequent direct clarification: Use the specified grid: 2,700 units',recorded_at=now())
    atomic(BASE/'pilot-proposal.json',proposal)
    receipt=dict(status='APPROVED_FROZEN_BEFORE_EXECUTION',recorded_at=now(),authorization=proposal['authorization'],config=cfg,development_subjects=development,excluded_final_subjects=final,source_sha256=source_identity(),environment=current_environment(),git_head=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),handoff_sha256=digest(HANDOFF),accepted_manifest_sha256=digest(accepted_path),allocation_sha256=digest(BASE/'allocation/subject-allocation.json'),proposal_sha256=digest(BASE/'pilot-proposal.json'),config_sha256=digest(ROOT/'config/pilot.yaml'),subjects_sha256=digest(sp),plan_sha256=digest(PREP/'experiment-plan.json'),scope='Uncapped development pilot only; no Stage 6 or RQ1')
    atomic(PREP/'protocol-receipt.json',receipt)
    atomic(BASE/'approval-gate.json',dict(status='APPROVED',protocol='uncapped-query-matched-v1',receipt=str(PREP/'protocol-receipt.json'),receipt_sha256=digest(PREP/'protocol-receipt.json')))
    seen=set();noise=[];training={}
    for u in units:
        key=(u['subject_key'],u['seed'],u['rate'])
        if key in seen:continue
        seen.add(key)
        if u['subject_key'] not in training:training[u['subject_key']]=load_training(u)
        e,c=training[u['subject_key']];seed=derive_seed(u['seed'],'noise',evidence_digest(e.T),u['rate'])
        m=plan_noise(e.T,c,subject=u['subject_key'],run_id=e.metadata['run_id'],rate=u['rate'],seed=seed);apply_manifest(e.T,c,m)
        p=Path(u['noise_manifests'])/(fingerprint([u['subject_key'],e.metadata['run_id'],evidence_digest(e.T),u['rate'],seed])+'.json')
        assert not p.exists();save_manifest(p,m)
        noise.append(dict(subject=u['subject_key'],seed=u['seed'],rate=u['rate'],path=str(p),sha256=digest(p),flips=m.number_applied,eligible=len(m.eligible),realized=m.number_applied/len(m.eligible)))
    assert len(noise)==108
    atomic(PREP/'noise-preflight.json',dict(verdict='PASS',instances=108,rows=noise))
    print('Frozen uncapped pilot:2700 unique units;25 N/D pairs;108 paired noise instances;12 development subjects')

if __name__=='__main__':main()

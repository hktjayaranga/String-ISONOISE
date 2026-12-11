#!/usr/bin/env python3
"""Read saved evidence only; write derived files exclusively below this analysis."""
import collections, csv, hashlib, json, shutil, sys
from fractions import Fraction
from pathlib import Path

OUT = Path(__file__).resolve().parents[1]
ROOT = OUT.parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'src')]
from tools.final_grid_resumable_v1.ledger import replay
from tools.expanded_v10.verification import audit_completed
from tools.expanded_v9.common import configuration

def read(p):
    return json.loads(Path(p).read_text())

def sha(p):
    with Path(p).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def write(name, rows):
    rows = list(rows)
    assert rows, name
    fields = list(dict.fromkeys(k for row in rows for k in row))
    with (OUT / 'data' / name).open('w', newline='') as f:
        w = csv.DictWriter(f, fields)
        w.writeheader(); w.writerows(rows)

def dump(name, value):
    (OUT / name).write_text(json.dumps(value, indent=2, sort_keys=True) + '\n')

def main():
    for name in ['data', 'tables', 'figures', 'figure_data', 'validation', 'provenance']:
        (OUT / name).mkdir(parents=True, exist_ok=True)
    tracked = {}; historical_environment_drift=[]
    def track(p, expected=None):
        p = Path(p).resolve()
        if str(p) not in tracked: tracked[str(p)] = sha(p)
        if expected is not None: assert tracked[str(p)] == expected, str(p)
    campaign_path = ROOT / 'assessments/rq2-rq4-travel-pause-v1-20261202/release/CONSENT_CAMPAIGN.json'
    c = read(campaign_path); track(campaign_path)
    state = replay(c['ledger_root'])
    assert len(state['statuses']) == 8550
    assert collections.Counter(state['statuses'].values()) == dict(VERIFIED=8347, FAILED=199, INTERRUPTED_UNRESOLVED=2, ATTEMPTED_UNVERIFIED=1, TERMINAL_TIMEOUT=1)
    for p in Path(c['ledger_root']).rglob('*.json'): track(p)
    for k in ['analysis_contract','cohort','production_dataset','unit_manifest','parameters','consent_terms','researcher_consent','stage_manifest']:
        track(c[k])
    contract = read(c['analysis_contract']); track(contract['original_metric_contract']['path'], contract['original_metric_contract']['sha256'])
    terms=read(c['consent_terms']); consent=read(c['researcher_consent'])
    track(c['consent_terms'],consent['consent_terms_sha256']);track(consent['evidence_path'],consent['evidence_sha256'])
    track(c['analysis_contract'],terms['bindings']['analysis_contract']['sha256'])
    original_path=ROOT/'assessments/rq2-rq4-full-grid-implementation-v1-20261123/ORIGINAL_GRID_INVENTORY.json'
    track(original_path); original={u['unit_id']:u['status'] for u in read(original_path)['units']}
    initial_path=ROOT/'assessments/rq2-rq4-resumption-audit-v1-20261123/FRESH_RAW_RECONCILIATION.json'
    track(initial_path); initial=read(initial_path); historical13={u['unit_id'] for u in initial['completed_units']}; matched36={u['unit_id'] for u in initial['matched_units']}
    cohort={s['subject_identifier']:s for s in read(c['cohort'])['subjects']}
    members=collections.defaultdict(list)
    for sid,sub in cohort.items():members[configuration(sub)].append(sid)
    representatives={min(v) for v in members.values()}
    for sub in read(c['production_dataset'])['subjects']:
        for a in sub['artifacts']:track(a['path'],a['sha256'])
    events=collections.defaultdict(list)
    for e in state['events']:
        if e.get('unit_id'):events[e['unit_id']].append(e)
    units=[]; conditions=[]; detection=[]; pairs=[]; calls=[]; phase=[]; lineage=[]; noise=[]
    metrics=['precision','recall','f1']; proof_counts=collections.Counter()
    for number,b in enumerate(state['bootstrap']['units'],1):
        uid=b['unit_id']; folder=Path(b['output']); status=state['statuses'][uid]; subject=cohort[b['subject_id']]
        cfg=configuration(subject); complete=status=='VERIFIED'
        row=dict(unit_id=uid,subject_id=b['subject_id'],configuration=cfg,family=b['family'],rate=b['rate'],seed=b['seed'],N=b['N'],D=b['D'],ledger_status=status,verified=complete,
                 prospective=original[uid]=='UNATTEMPTED',original_status=original[uid],historical13=uid in historical13,matched36=uid in matched36,
                 configuration_representative=b['subject_id'] in representatives,output_path=str(folder),environment_sha256=None,
                 worker_seconds=None,result_seconds=None,failure_class=None,failure_audit_status=None,partial_SISON_started=0,partial_SISON_returned=0,partial_RND_started=0,partial_RND_returned=0)
        co=read(folder/'completion.json') if (folder/'completion.json').exists() else {}
        if co:
            track(folder/'completion.json')
            for a in co['artifacts']:track(a['path'],a['sha256'])
            row['worker_seconds']=co['execution']['runtime_seconds']
            row['execution_status']=co['execution']['status']
            row['worker_timeout_seconds']=co['execution'].get('timeout_seconds')
        if (folder/'request.json').exists():
            req=read(folder/'request.json');row['environment_sha256']=req.get('environment_sha256')
        final=next((e for e in reversed(events[uid]) if e.get('to')==status),None)
        if final:
            p=Path(c['session_root'])/final['session_id']/'units'/uid/'audit.json'
            if p.exists():
                a=read(p);track(p);assert a['completion_sha256']==sha(folder/'completion.json')
                assert a==final['evidence']
                row['failure_class']=a.get('policy_class');row['failure_audit_status']=a['status'] if not complete else None
                lineage.append(dict(unit_id=uid,lineage='ledger_independent_audit',audit_path=str(p),audit_sha256=sha(p),status=a['status']))
                proof_counts['ledger_independent_audit']+=1
        if complete:
            audit_completed(folder)
            r=read(folder/'result.json');raw=read(r['raw_evidence']['path'])
            assert r['configuration']==cfg and r['algorithm_sha256']==c['algorithm_sha256']
            if not final:
                if uid.startswith('a330b6c6'):
                    p=Path(c['recovery_record']);a=read(p)['audit'];assert a['completion_sha256']==sha(folder/'completion.json');kind='authorized_saved_output_recovery'
                elif b.get('verification_sources'):
                    p=Path(b['verification_sources'][0]);a=read(p);kind='historical_verification'
                    if 'completed_units' in a:
                        z=next(x for x in a['completed_units'] if x['unit_id']==uid)
                        assert z['completion_sha256']==sha(folder/'completion.json')
                        assert z['result_sha256']==sha(folder/'result.json')
                    else:assert a['status']=='PASS'
                else:
                    ps=list((ROOT/'results/expanded-fixed-v9/v11').glob('full-grid*/units/'+uid+'/audit.json'))
                    p=next(p for p in ps if read(p).get('status')=='PASS' and read(p).get('completion_sha256')==sha(folder/'completion.json'));kind='pre_bootstrap_independent_audit'
                track(p);lineage.append(dict(unit_id=uid,lineage=kind,audit_path=str(p),audit_sha256=sha(p),status='PASS'));proof_counts[kind]+=1
            row.update(environment_sha256=r['environment_sha256'],result_seconds=r['runtime_seconds'],mutable_count=r['mutable_count'],flipped_count=r['flipped_count'],realized_rate=r['realized_fraction'],noise_seed=r['noise_seed'],validation_count=r['conditions']['NC']['validation_count'],query_budget=r['query_budget']['SISON'])
            row['verification_lineage']=lineage[-1]['lineage']
            row['result_path']=str(folder/'result.json');row['raw_path']=r['raw_evidence']['path']
            profile=read(folder/'profile_summary.json')
            for k,v in profile.get('phase_seconds',{}).items():phase.append(dict(unit_id=uid,phase=k,seconds=v))
            for direction,m in [('OVERALL',r['conditions']['SISON']['detection']),*r['direction_detection'].items()]:
                detection.append(dict(unit_id=uid,direction=direction,**m))
            for name,cm in r['conditions'].items():
                z=dict(unit_id=uid,condition=name,actual_queries=cm['actual_trusted_queries'],corrected_noisy=cm['corrected_noisy'],confirmed_noisy=cm['confirmed_noisy'],condition_seconds=cm['runtime_seconds'],reference_cost_policy=cm['reference_cost_policy'],validation_count=cm['validation_count'])
                q=cm['actual_trusted_queries']
                z['corrected_per_query']=cm['corrected_noisy']/q if q else None
                z['corrected_per_query_reason']='ZERO_ACTUAL_TRUSTED_QUERIES' if q==0 else 'OFFLINE_REFERENCE' if name=='FULL' else None
                for cls,m in cm['recovery'].items():
                    for k,v in m.items():z[cls.lower()+'_'+k]=v
                z['accuracy']=(cm['recovery']['PASS']['tp']+cm['recovery']['FAIL']['tp'])/cm['validation_count']
                conditions.append(z)
            for left,right in [('SISON','NC'),('SISON','RND'),('FULL','NC')]:
                a=r['conditions'][left];bb=r['conditions'][right];z=dict(unit_id=uid,contrast=left+'-'+right)
                for name in ['accuracy','fail_precision','fail_recall','fail_f1','pass_precision','pass_recall','pass_f1','corrected_noisy','corrected_per_query']:
                    def val(cm):
                        if name=='accuracy':return Fraction(cm['recovery']['PASS']['tp']+cm['recovery']['FAIL']['tp'],cm['validation_count'])
                        if name=='corrected_noisy':return Fraction(cm['corrected_noisy'])
                        if name=='corrected_per_query':return Fraction(cm['corrected_noisy'],cm['actual_trusted_queries']) if cm['actual_trusted_queries'] else None
                        cls,metric=name.split('_',1);m=cm['recovery'][cls.upper()]
                        if m[metric] is None:return None
                        return Fraction(m['tp'],m['predicted_count']) if metric=='precision' else Fraction(m['tp'],m['support']) if metric=='recall' else Fraction(2*m['tp'],2*m['tp']+m['fp']+m['fn'])
                    av,bv=val(a),val(bb);d=av-bv if av is not None and bv is not None else None
                    z[name]=float(d) if d is not None else None;z[name+'_outcome']='undefined' if d is None else 'gain' if d>0 else 'regression' if d<0 else 'tie'
                pairs.append(z)
            for flip in raw['corruption_manifest']['selected']:
                noise.append(dict(unit_id=uid,input_json=json.dumps(flip['input'],ensure_ascii=False,separators=(',',':')),old=flip['old'],new=flip['new']))
        else:
            if not row['failure_class']:row['failure_class']='HISTORICAL_TERMINAL_TIMEOUT' if status=='TERMINAL_TIMEOUT' else status
            assert not co or co['metrics_available'] is False
            for method in ['SISON','RND']:
                p=folder/(method+'_trusted_calls.jsonl')
                if p.exists():
                    for line in p.read_text().splitlines():
                        call=json.loads(line);event=call['event']
                        if event in ['STARTED','RETURNED']:row['partial_'+method+'_'+event.lower()]+=1
                        calls.append(dict(unit_id=uid,condition=method,event=event,record_json=json.dumps(call,sort_keys=True)))
        units.append(row)
        if number%1000==0:print('Exported and checked',number,'units',flush=True)
    write('units.csv',units);write('conditions.csv',conditions);write('detection.csv',detection);write('paired_differences.csv',pairs);write('partial_query_events.csv',calls);write('phase_runtime.csv',phase);write('verification_lineage.csv',lineage);write('noise_flips.csv',noise)
    write('subjects.csv',[dict(subject_id=sid,configuration=configuration(s),family=s['benchmark_family'],representative=sid in representatives,configuration_multiplicity=len(members[configuration(s)])) for sid,s in cohort.items()])
    # Reporting-only crosswalk: retain the existing full-grid flags and identities.
    panel_path=ROOT/'assessments/rq2-rq4-finite-continuation-preparation-v1-20261123/BALANCED_PANEL_810.json'
    track(panel_path); panel=read(panel_path)['units']; by_id={r['unit_id']:r for r in units}
    track(c['accepted_manifest'],terms['bindings']['accepted_manifest']['sha256'])
    accepted={r['subject_identifier']:r for r in read(c['accepted_manifest'])['subjects']}
    aliases=collections.defaultdict(set);inverse_aliases=collections.defaultdict(set)
    for sid,sub in cohort.items():
        for key,selected_key in [('buggy_sha256','buggy_sha256'),('golden_sha256','golden_sha256'),('original_suite_sha256','original_test_suite_sha256')]:assert sub[key]==accepted[sid]['frozen_selected_subject'][selected_key]
        a=accepted[sid]['configuration_identity'];b=configuration(sub);aliases[a].add(b);inverse_aliases[b].add(a)
    assert len(aliases)==len(inverse_aliases)==90 and all(len(x)==1 for x in [*aliases.values(),*inverse_aliases.values()])
    initial_phase={r['unit_id']:r['phase'] for r in initial['completed_units']}
    assert len(panel)==len({r['unit_id'] for r in panel})==810
    assert {r['unit_id'] for r in panel}=={r['unit_id'] for r in units if r['configuration_representative'] and r['seed'] in [101,202,303]}
    membership=[]
    for cell in panel:
        uid=cell['unit_id'];r=by_id[uid]
        assert cell['historical_consumed']==(uid in historical13)
        assert all(cell[k]==r[k] for k in ['subject_id','family','rate','seed','N','D'])
        assert cell['configuration_identity']==accepted[r['subject_id']]['configuration_identity']
        earlier='HISTORICAL_FIRST' if initial_phase.get(uid)=='FIRST' else 'HISTORICAL12' if uid in historical13 else 'EARLIER_PROSPECTIVE'
        full='REUSED_VERIFIED' if original[uid]=='VERIFIED' else 'FULL_GRID_PROSPECTIVE' if original[uid]=='UNATTEMPTED' else 'PRIOR_'+original[uid]
        membership.append(dict(unit_id=uid,subject_id=r['subject_id'],configuration=r['configuration'],approved_panel_configuration=cell['configuration_identity'],family=r['family'],rate=r['rate'],seed=r['seed'],N=r['N'],D=r['D'],earlier_authorization_classification=earlier,full_grid_authorization_classification=full,reuse_origin='INITIAL13' if uid in historical13 else 'LATER49' if original[uid]=='VERIFIED' else 'NOT_REUSED',matched_stratum=cell['stratum'],environment_sha256=r['environment_sha256'],ledger_status=r['ledger_status'],verified=r['verified']))
    write('secondary_panel_membership.csv',membership)
    # Reuse sealed RQ1 products without pooling the two distinct studies.
    rq1=[]
    for tag,dirname,runfile in [('seven','rq1-seven-subject-final-v1-20261122','runs.csv'),('ivp','rq1-ivp256-final-v1-20261119','run_level_120.csv')]:
        base=ROOT/'results'/dirname
        for manifest_name in ['ARTIFACT_SHA256.json','EVIDENCE_INPUT_SHA256.json']:
            track(base/manifest_name)
            for p,h in read(base/manifest_name).items():
                source=Path(p) if Path(p).is_absolute() else base/p
                # OS executables describe the historical execution environment;
                # no such executable is used for scientific execution here.
                if source.is_absolute() and str(source).startswith(('/usr/','/lib/','/bin/')):
                    track(source)
                    if sha(source)!=h:historical_environment_drift.append(dict(study=tag,path=str(source),historical_sha256=h,current_sha256=sha(source)))
                else:track(source,h)
        track(base/'FINAL_AUDIT_RECEIPT.json')
        for p in (base/'tables').glob('*.csv'):
            track(p);shutil.copyfile(p,OUT/'data'/('rq1_'+tag+'_'+p.name))
        with (base/'tables'/runfile).open() as f:rows=list(csv.DictReader(f))
        lookup={(x.get('subject','IVP256'),x['seed'],x['arm']):x for x in rows}
        for key,noisy in lookup.items():
            sid,seed,arm=key
            if arm=='CLEAN':continue
            clean=lookup[(sid,seed,'CLEAN')];ok=clean['status']==noisy['status']=='VERIFIED'
            if ok and tag=='seven':assert clean['dataset_sha256']==noisy['dataset_sha256']
            rq1.append(dict(study=tag,subject=sid,alias=noisy.get('alias','IVP256'),family=noisy.get('family','QuixBugs'),seed=seed,rate=float(noisy['assigned_noise']),complete=ok,clean_status=clean['status'],noisy_status=noisy['status'],delta=float(noisy['accuracy'])-float(clean['accuracy']) if ok else None,clean_accuracy=clean['accuracy'] if ok else None,noisy_accuracy=noisy['accuracy'] if ok else None))
    write('rq1_pairs.csv',rq1)
    assert sum(x['complete'] for x in rq1 if x['study']=='seven')==221
    assert sum(x['complete'] for x in rq1 if x['study']=='ivp')==88
    original_repo=ROOT.parent/'ISONOISE'
    for p in [original_repo/'README.md',original_repo/'Results/detect_accuracy_oracle_improve.R',*(original_repo/'Results/CSV').glob('*.csv')]:track(p)
    dump('provenance/source_sha256.json',tracked)
    dump('provenance/historical_environment_drift.json',historical_environment_drift)
    dump('provenance/export_receipt.json',dict(ledger_head=state['chain_sha256'],ledger_events=state['sequence'],counts=dict(collections.Counter(state['statuses'].values())),verification_lineage=dict(proof_counts),scientific_executions=0,learner_fits=0,source_files=len(tracked),export_rows={p.name:sum(1 for _ in csv.DictReader(p.open())) for p in (OUT/'data').glob('*.csv')}))
    print('Export complete',flush=True)

if __name__=='__main__':main()

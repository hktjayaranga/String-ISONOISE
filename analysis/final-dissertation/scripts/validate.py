#!/usr/bin/env python3
"""Independent stdlib arithmetic, CSV, aggregation and rendered-file checks.

Does not import the exporter, repository metric functions, or R calculations.
"""
import collections,csv,hashlib,json,math,statistics,struct,subprocess,sys
from fractions import Fraction
from pathlib import Path
OUT=Path(__file__).resolve().parents[1]; ROOT=OUT.parents[1]
def rows(p):return list(csv.DictReader(Path(p).open()))
def read(p):return json.loads(Path(p).read_text())
def sha(p):
    with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def num(v):return None if v in ('',None) else float(v)
def flag(v):return v in ('True','TRUE')
checked=collections.Counter()
def equal(a,b,context):
    checked['numeric_and_identity_assertions']+=1
    if isinstance(a,(int,float,Fraction)) and not isinstance(a,bool):
        assert b is not None and math.isfinite(float(b)) and math.isclose(float(a),float(b),rel_tol=2e-12,abs_tol=2e-13),(context,a,b)
    else:assert a==b,(context,a,b)
def counts(tp,fp,fn,total):
    support=tp+fn;predicted=tp+fp
    return dict(tp=tp,fp=fp,fn=fn,total=total,support=support,predicted_count=predicted,
                precision=Fraction(tp,predicted) if predicted else None,recall=Fraction(tp,support) if support else None,
                f1=Fraction(2*tp,2*tp+fp+fn) if support else None)

def validate_secondary(unit, values, origins, cfgs):
    """Rebuild approved secondary views independently of the export/R code."""
    base=ROOT/'assessments/rq2-rq4-finite-continuation-preparation-v1-20261123'
    panel=read(base/'BALANCED_PANEL_810.json')['units']
    historical=read(ROOT/'assessments/rq2-rq4-resumption-audit-v1-20261123/FRESH_RAW_RECONCILIATION.json')['completed_units']
    phases={x['unit_id']:x['phase'] for x in historical}
    equal(len(panel),810,'secondary planned');equal(len({x['unit_id'] for x in panel}),810,'secondary unique IDs')
    exported=rows(OUT/'data/secondary_panel_membership.csv');equal(len(exported),810,'secondary membership rows')
    byid={x['unit_id']:x for x in exported};equal(set(byid),{x['unit_id'] for x in panel},'exact approved panel IDs')
    accepted=read(ROOT/'assessments/final-production-review-20261106/PROPOSED_ACCEPTED_DATASET_MANIFEST.json')['subjects']
    aliases={r['subject_identifier']:r['configuration_identity'] for r in accepted}
    fwd=collections.defaultdict(set);rev=collections.defaultdict(set)
    for sid,cfg in cfgs.items():fwd[aliases[sid]].add(cfg);rev[cfg].add(aliases[sid])
    equal(len(fwd),90,'approved configuration groups');equal(len(rev),90,'execution configuration groups')
    assert all(len(x)==1 for x in [*fwd.values(),*rev.values()]),'configuration aliases must be bijective'
    memberships={};coverage=collections.Counter();outcomes=collections.Counter()
    for x in panel:
        uid=x['unit_id'];r=unit[uid];saved=byid[uid]
        equal(x['configuration_identity'],aliases[x['subject_id']],('approved panel config',uid))
        equal(x['historical_consumed'],uid in phases,('earlier cutoff',uid))
        earlier='HISTORICAL_FIRST' if phases.get(uid)=='FIRST' else 'HISTORICAL12' if uid in phases else 'EARLIER_PROSPECTIVE'
        origin=origins[uid];full='REUSED_VERIFIED' if origin=='VERIFIED' else 'FULL_GRID_PROSPECTIVE' if origin=='UNATTEMPTED' else 'PRIOR_'+origin
        reuse='INITIAL13' if uid in phases else 'LATER49' if origin=='VERIFIED' else 'NOT_REUSED'
        expected=dict(unit_id=uid,subject_id=x['subject_id'],configuration=cfgs[x['subject_id']],approved_panel_configuration=x['configuration_identity'],family=x['family'],rate=x['rate'],seed=x['seed'],N=x['N'],D=x['D'],earlier_authorization_classification=earlier,full_grid_authorization_classification=full,reuse_origin=reuse,matched_stratum=x['stratum'],environment_sha256=r['environment_sha256'],ledger_status=r['ledger_status'],verified=flag(r['verified']))
        for k,v in expected.items():equal(v,flag(saved[k]) if isinstance(v,bool) else num(saved[k]) if isinstance(v,(int,float)) else saved[k],('secondary membership',uid,k))
        views=['inherited_810','original_matched36' if x['stratum']=='ORIGINAL_MATCHED_36' else 'census_complement']
        views.append({'HISTORICAL_FIRST':'historical_first','HISTORICAL12':'historical12','EARLIER_PROSPECTIVE':'earlier_prospective'}[earlier])
        views.append({'REUSED_VERIFIED':'full_grid_reused','FULL_GRID_PROSPECTIVE':'full_grid_prospective','PRIOR_INTERRUPTED_UNRESOLVED':'prior_interrupted','PRIOR_TERMINAL_TIMEOUT':'prior_timeout'}[full])
        if reuse=='LATER49':views.append('later_reused49')
        for v in views:
            memberships.setdefault(v,[]).append(uid)
            coverage[v,r['family'],float(r['rate']),r['ledger_status'],earlier,full,reuse,x['stratum'],r['environment_sha256'] or 'UNAVAILABLE']+=1
    expected_counts={'inherited_810':(810,790),'historical_first':(1,1),'historical12':(12,12),'earlier_prospective':(797,777),'full_grid_reused':(62,62),'later_reused49':(49,49),'full_grid_prospective':(746,728),'prior_interrupted':(1,0),'prior_timeout':(1,0),'original_matched36':(36,36),'census_complement':(774,754)}
    for name,(planned,complete) in expected_counts.items():equal((len(memberships[name]),sum(flag(unit[k]['verified']) for k in memberships[name])),(planned,complete),('secondary population',name))
    directions=['OVERALL','FAIL_TO_PASS','PASS_TO_FAIL'];detnames=['precision','recall','f1','tp','fp','fn','support','predicted_count']
    condnames=['accuracy','fail_precision','fail_recall','fail_f1','pass_precision','pass_recall','pass_f1','corrected_noisy','actual_queries','corrected_per_query','condition_seconds','confirmed_noisy','validation_count']+[c+'_'+m for c in ['pass','fail'] for m in ['tp','fp','fn','support','predicted_count']]
    pairnames=['accuracy','fail_precision','fail_recall','fail_f1','pass_precision','pass_recall','pass_f1','corrected_noisy','corrected_per_query']
    metrics={f'rq2.{d}.{m}' for d in directions for m in detnames}|{f'condition.{c}.{m}' for c in ['NC','RND','SISON','FULL'] for m in condnames}|{f'delta.{c}.{m}' for c in ['SISON-NC','SISON-RND','FULL-NC'] for m in pairnames}|{'runtime.worker_seconds'}
    metrics|={m for v in values.values() for m in v if m.startswith('runtime.phase.')}
    def describe(xs):
        xs=[x for x in xs if x is not None]
        return dict(n=len(xs),mean=statistics.mean(xs) if xs else None,sample_sd=statistics.stdev(xs) if len(xs)>1 else None,median=statistics.median(xs) if xs else None,min=min(xs) if xs else None,max=max(xs) if xs else None)
    configs={};families=collections.defaultdict(list);overall=collections.defaultdict(list)
    for pop,ids in memberships.items():
        groups=collections.defaultdict(list)
        for uid in ids:
            r=unit[uid];groups[r['configuration'],r['family'],float(r['rate'])].append(uid)
            if uid in values:
                for contrast in ['SISON-NC','SISON-RND','FULL-NC']:
                    for metric in pairnames:
                        d=values[uid][f'delta.{contrast}.{metric}'];outcome='undefined' if d is None else 'gain' if d>0 else 'regression' if d<0 else 'tie'
                        outcomes[pop,contrast,r['family'],float(r['rate']),outcome,metric]+=1
        for (cfg,family,rate),uids in groups.items():
            complete=sum(uid in values for uid in uids)
            for metric in metrics:
                ds=describe([values[uid].get(metric) for uid in uids if uid in values]);n=ds.pop('n');ds['value']=ds.pop('mean')
                ds.update(planned_seeds=len(uids),attempted_seeds=len(uids),complete_pairs=complete,defined_seeds=n,undefined_complete=complete-n,excluded_seeds=len(uids)-complete)
                key=(pop,cfg,family,rate,metric);configs[key]=ds;families[pop,family,rate,metric].append(ds);overall[pop,rate,metric].append(ds)
    def verify_rows(filename,expected,keys):
        seen=set()
        for row in rows(OUT/'tables'/filename):
            key=tuple(float(row[k]) if k=='rate' else row[k] for k in keys)
            assert key not in seen,(filename,'duplicate',key)
            seen.add(key);assert key in expected,(filename,'extra',key)
            for k,v in expected[key].items():equal(v,flag(row[k]) if isinstance(v,bool) else num(row[k]),(filename,key,k))
        equal(seen,set(expected),(filename,'all expected rows'))
    verify_rows('secondary_configuration_summary.csv',configs,['population','configuration','family','rate','metric'])
    denoms=['planned_seeds','attempted_seeds','complete_pairs','defined_seeds','undefined_complete','excluded_seeds']
    fs={}
    for key,ds in families.items():
        v=describe([d['value'] for d in ds]);v['defined_configurations']=v.pop('n');v['planned_configurations']=len(ds);v['full_roster_defined']=v['defined_configurations']==len(ds)
        v.update({k:sum(d[k] for d in ds) for k in denoms});fs[key]=v
    verify_rows('secondary_family_summary.csv',fs,['population','family','rate','metric'])
    os={}
    for (pop,rate,metric),ds in overall.items():
        f=[v for (p,f,r,m),v in fs.items() if (p,r,m)==(pop,rate,metric)]
        for aggregation,xs in [('equal_configuration',[d['value'] for d in ds]),('equal_family',[d['mean'] for d in f])]:
            v=describe(xs);v.update(planned_configurations=len(ds),planned_families=len(f),**{k:sum(d[k] for d in ds) for k in denoms});os[pop,rate,metric,aggregation]=v
    verify_rows('secondary_overall_summary.csv',os,['population','rate','metric','aggregation'])
    for filename,expected,keys in [('secondary_coverage.csv',coverage,['population','family','rate','ledger_status','earlier_authorization_classification','full_grid_authorization_classification','reuse_origin','matched_stratum','environment_sha256']),('secondary_paired_outcomes.csv',outcomes,['population','contrast','family','rate','outcome','metric'])]:
        actual={}
        for row in rows(OUT/'tables'/filename):
            key=tuple(float(row[k]) if k=='rate' else row[k] for k in keys);assert key not in actual;actual[key]=int(row['units'])
        equal(actual,dict(expected),filename)
    return dict(status='PASS',metric_count=len(metrics),population_counts={k:dict(planned=v[0],verified=v[1]) for k,v in expected_counts.items()},configuration_rows=len(configs),family_rows=len(fs),overall_rows=len(os),both_prospective_sensitivities=True,undefined_values_preserved=True)

def validate_preservation_and_boxes():
    baseline=read(OUT/'validation/PRE_CORRECTION_BASELINE.json')['existing_delivery_sha256'];preserved=[]
    for name,digest in baseline.items():
        if name.startswith(('data/','figure_data/')) or name.startswith('tables/') and name!='tables/figure_manifest.csv' or name.startswith('figures/') and name.endswith('.png') and '16_computational_runtime' not in name:
            equal(sha(OUT/name),digest,('pre-correction byte preservation',name));preserved.append(name)
    plotted=rows(OUT/'figure_data/16_computational_runtime.csv');groups=collections.defaultdict(list)
    for r in plotted:
        if num(r['value']) is not None:groups[r['family'],r['condition']].append(math.log10(float(r['value'])))
    def quantile(x,p):
        x=sorted(x);t=(len(x)-1)*p;j=int(t);return x[j]+(t-j)*(x[min(j+1,len(x)-1)]-x[j])
    for r in rows(OUT/'validation/figure16_box_statistics.csv'):
        xs=groups.pop((r['family'],r['condition']));a,b,c=(quantile(xs,p) for p in [.25,.5,.75]);iq=c-a;non=[x for x in xs if a-1.5*iq<=x<=c+1.5*iq]
        for k,v in dict(ymin=min(a,min(non)),lower=a,middle=b,upper=c,ymax=max(c,max(non))).items():equal(v,num(r[k]),('figure16 log box',r['family'],r['condition'],k))
        expected=sorted(x for x in xs if x<a-1.5*iq or x>c+1.5*iq);actual=sorted(float(x) for x in r['outliers'].split(';') if x)
        equal(len(expected),len(actual),'figure16 outlier count')
        for a,b in zip(expected,actual):equal(a,b,'figure16 outlier value')
    equal(len(groups),0,'all figure16 box groups')
    return dict(status='PASS',preserved_file_count=len(preserved),existing_data_primary_tables_and_all_figure_inputs_unchanged=True,unchanged_other_17_PNGs=True,figure16_log_space_statistics_verified=True)

def validate_reporting():
    core=read(OUT/'validation/INDEPENDENT_VALIDATION.json');equal(core['status'],'PASS','raw validation precedes reporting validation')
    report=(OUT/'FINAL_REPORT.md').read_text();readme=(OUT/'README.md').read_text();captions=(OUT/'FIGURE_CAPTIONS.md').read_text()
    for text in [report,readme]:
        for phrase in ['810 planned cells','790 verified results','62 reused results','49 subsequent completions']:assert phrase in text,('missing cutoff explanation',phrase)
    equal(core['secondary_analysis']['population_counts']['earlier_prospective']['verified'],777,'earlier 777 statement')
    equal(core['secondary_analysis']['population_counts']['full_grid_prospective']['verified'],728,'full-grid 728 statement')
    summaries=rows(OUT/'tables/secondary_overall_summary.csv')
    lookup={(r['population'],float(r['rate']),r['metric']):r for r in summaries if r['aggregation']=='equal_configuration'}
    labels={'inherited_810':'Inherited 810-cell panel','historical_first':'Initial FIRST','historical12':'Initial historical12','earlier_prospective':'Earlier-authorization prospective','full_grid_reused':'Full-grid reused verified','later_reused49':'Later 49 reused completions','full_grid_prospective':'Full-grid prospective within panel'}
    for pop,label in labels.items():
        for rate in [.05,.1,.2]:
            key=(pop,rate,'rq2.OVERALL.f1')
            if key not in lookup:continue
            f1=lookup[key];yield_mean=num(lookup[pop,rate,'delta.SISON-RND.corrected_per_query']['mean']);accuracy=num(lookup[pop,rate,'delta.SISON-NC.accuracy']['mean'])
            line=f"| {label} | {rate*100:g}% | {f1['n']} | {float(f1['mean'])*100:.3f}% | {yield_mean*100:.3f} pp | {accuracy*100:.3f} pp |"
            assert line in report,('secondary printed numbers/rounding',line)
    manifest=rows(OUT/'tables/figure_manifest.csv');caption=next(r['caption'] for r in manifest if r['figure']=='16_computational_runtime')
    normalize=lambda s:' '.join(s.split())
    assert normalize(caption) in normalize(captions),'Figure 16 caption document mismatch'
    pdftext=subprocess.run(['pdftotext','-layout',str(OUT/'figures/16_computational_runtime.pdf'),'-'],capture_output=True,text=True,check=True).stdout
    assert normalize(caption) in normalize(pdftext),'Figure 16 rendered caption mismatch'
    for phrase in ['arithmetic mean','265 configuration-rate','Codeflaws 220','Checksum 12','Syllables 21','QuixBugs 12','log10-transformed','1.5×IQR']:assert phrase in normalize(caption),('Figure 16 required caption wording',phrase)
    original_rq1=ROOT/'results/rq1-ivp256-final-v1-20261119/tables/run_level_120.csv'
    equal(sha(original_rq1),sha(OUT/'data/rq1_ivp_run_level_120.csv'),'sealed RQ1 copy unchanged')
    phases=collections.Counter();missing=[]
    for r in rows(original_rq1):
        folder=Path(r['evidence_root'])/'runs'/r['job_id']
        for phase in ['worker','evaluation','verification']:
            p=folder/(phase+'_process_receipt.json');phases[phase,'defined']+=r[phase+'_wall_seconds']!=''
            if p.exists():
                phases[phase,'receipts']+=1
                if r[phase+'_wall_seconds']=='':missing.append((r['job_id'],phase,read(p)['elapsed_seconds']))
    equal(dict(phases),{('worker','defined'):120,('worker','receipts'):120,('evaluation','defined'):118,('evaluation','receipts'):120,('verification','defined'):118,('verification','receipts'):119},'RQ1 phase receipt/CSV denominators')
    equal(len(missing),3,'three inherited blank phase fields')
    for uid,phase,seconds in missing:
        assert uid in report and uid in readme
        relative=f'data/full-rq1-campaign-ivp256-case-study-v1-001/runs/{uid}/{phase}_process_receipt.json'
        assert '../../'+relative in report,'missing RQ1 receipt link';assert (ROOT/relative).is_file()
    reproduction=dict(status='NOT_REQUESTED_WITHOUT_REFERENCE')
    reference=OUT/'validation/REPRODUCTION_BASELINE.json'
    if reference.exists():
        hashes=read(reference)['hashes']
        for name,digest in hashes.items():equal(sha(OUT/name),digest,('end-to-end repeat',name))
        reproduction=dict(status='PASS',command='bash analysis/final-dissertation/run.sh',identical_regenerated_files=len(hashes),files=sorted(hashes),scope='All data/table/figure-input CSVs, all PNGs, generated report/captions and Figure 16 box statistics; PDF metadata timestamps excluded.')
    receipt=dict(status='PASS',checks=dict(checked),authorization_cutoffs_verified=True,secondary_report_numbers_verified=True,RQ1_sealed_table_and_copy_preserved=True,RQ1_receipt_links_and_phase_denominators_verified=True,figure16_caption_consistent_with_manifest_document_and_PDF=True,reproducibility=reproduction,scientific_executions=0)
    (OUT/'validation/REPORTING_VALIDATION.json').write_text(json.dumps(receipt,indent=2)+'\n');print('Reporting validation PASS',dict(checked),flush=True)

def main():
    u=rows(OUT/'data/units.csv'); unit={r['unit_id']:r for r in u}
    equal(len(u),8550,'planned');equal(sum(flag(r['verified']) for r in u),8347,'verified')
    cond={(r['unit_id'],r['condition']):r for r in rows(OUT/'data/conditions.csv')}
    det={(r['unit_id'],r['direction']):r for r in rows(OUT/'data/detection.csv')}
    pair={(r['unit_id'],r['contrast']):r for r in rows(OUT/'data/paired_differences.csv')}
    flip_rows=collections.defaultdict(list)
    for x in rows(OUT/'data/noise_flips.csv'):flip_rows[x['unit_id']].append((tuple(json.loads(x['input_json'])),x['old'],x['new']))
    phase_rows=collections.defaultdict(dict)
    for x in rows(OUT/'data/phase_runtime.csv'):phase_rows[x['unit_id']][x['phase']]=float(x['seconds'])
    equal(len(cond),33388,'conditions');equal(len(det),25041,'detection rows');equal(len(pair),25041,'pair rows')
    campaign=read(ROOT/'assessments/rq2-rq4-travel-pause-v1-20261202/release/CONSENT_CAMPAIGN.json')
    original=read(ROOT/'assessments/rq2-rq4-full-grid-implementation-v1-20261123/ORIGINAL_GRID_INVENTORY.json')
    origins={x['unit_id']:x['status'] for x in original['units']}
    cohort=read(campaign['cohort'])['subjects'];cfgs={}
    for s in cohort:
        payload=json.dumps([s['buggy_sha256'],s['golden_sha256'],s['original_suite_sha256']],sort_keys=True,separators=(',',':'))
        cfgs[s['subject_identifier']]=hashlib.sha256(payload.encode()).hexdigest()
    members=collections.defaultdict(list)
    for sid,cfg in cfgs.items():members[cfg].append(sid)
    reps={min(v) for v in members.values()}
    values={};secondary_values={};zero=0
    for i,r in enumerate(u):
        uid=r['unit_id'];equal(r['configuration'],cfgs[r['subject_id']],uid+' configuration')
        equal(flag(r['configuration_representative']),r['subject_id'] in reps,uid+' representative')
        equal(flag(r['prospective']),origins[uid]=='UNATTEMPTED',uid+' prospective')
        if not flag(r['verified']):continue
        raw=read(r['raw_path']);truth={tuple(x['input']):x['label'] for x in raw['clean_training']};eligible={tuple(x) for x in raw['eligible']};flips={tuple(x['input']) for x in raw['corruption_manifest']['selected']};suspicious={tuple(x) for x in raw['predicted_noisy']}
        assert flips<=eligible and suspicious<=eligible
        held={tuple(x['input']):x['label'] for x in raw['validation']};assert not truth.keys() & held.keys()
        equal(set(flip_rows[uid]),{(tuple(x['input']),x['old'],x['new']) for x in raw['corruption_manifest']['selected']},uid+' exported flips')
        profile=read(Path(r['output_path'])/'profile_summary.json');equal(phase_rows[uid],profile.get('phase_seconds',{}),uid+' phases')
        equal(len(eligible),num(r['mutable_count']),uid+' mutable');equal(len(flips),num(r['flipped_count']),uid+' flip count');equal(len(flips)/len(eligible),num(r['realized_rate']),uid+' realized rate')
        M={};SM={};result=read(r['result_path'])
        for phase,seconds in profile.get('phase_seconds',{}).items():SM['runtime.phase.'+phase]=seconds
        for direction,universe in [('OVERALL',eligible),('FAIL_TO_PASS',{x for x in eligible if truth[x]=='Fail'}),('PASS_TO_FAIL',{x for x in eligible if truth[x]=='Pass'})]:
            pos=flips&universe;pred=suspicious&universe;measured=counts(len(pos&pred),len(pred-pos),len(pos-pred),len(universe));saved=det[uid,direction]
            for k,v in measured.items():equal(v,num(saved[k]),(uid,direction,k));M['rq2.'+direction+'.'+k]=float(v) if v is not None else None
            for metric in ['precision','recall','f1']:
                reason='ZERO_PREDICTED_POSITIVES' if metric=='precision' and not measured['predicted_count'] else 'NO_POSITIVE_TRUTH_SUPPORT' if metric!='precision' and not measured['support'] else ''
                equal(saved[metric+'_reason'],reason,(uid,direction,metric,'reason'))
        computed={}
        budgets=[]
        for name in ['NC','RND','SISON','FULL']:
            saved=cond[uid,name];training={tuple(x['input']):x['label'] for x in raw['conditions'][name]};preds={tuple(x['input']):x['label'] for x in raw['validation_predictions'][name]}
            assert training.keys()==truth.keys() and preds.keys()==held.keys()
            cm={}
            for cls in ['Pass','Fail']:
                actual={x for x in held if held[x]==cls};positive={x for x in preds if preds[x]==cls};m=counts(len(actual&positive),len(positive-actual),len(actual-positive),len(held))
                for k,v in m.items():equal(v,num(saved[cls.lower()+'_'+k]),(uid,name,cls,k))
                for k in ['precision','recall','f1']:cm[cls.lower()+'_'+k]=m[k]
                for k in ['tp','fp','fn','support','predicted_count']:SM['condition.'+name+'.'+cls.lower()+'_'+k]=m[k]
            cm['accuracy']=Fraction(sum(preds[x]==held[x] for x in held),len(held));equal(cm['accuracy'],num(saved['accuracy']),(uid,name,'accuracy'))
            corrected=sum(training[x]==truth[x] for x in flips) if name!='NC' else 0;cm['corrected_noisy']=corrected;equal(corrected,num(saved['corrected_noisy']),(uid,name,'corrected'))
            q=0 if name=='NC' else None
            if name in ['SISON','RND']:
                call_path=Path(r['output_path'])/(name+'_trusted_calls.jsonl')
                logs=[json.loads(l) for l in call_path.read_text().splitlines()] if call_path.exists() else []
                if not call_path.exists():assert not raw['queries'][name] and num(saved['actual_queries'])==0
                started=[x['input'] for x in logs if x['event']=='STARTED'];returned=[x['input'] for x in logs if x['event']=='RETURNED'];equal(started,returned,(uid,name,'returned'))
                equal(returned,raw['queries'][name],(uid,name,'query identities'));q=len(returned);assert len({tuple(x) for x in returned})==q;budgets.append(q)
            equal(q,num(saved['actual_queries']),(uid,name,'actual_queries'))
            cm['actual_queries']=q;cm['corrected_per_query']=Fraction(corrected,q) if q else None;equal(cm['corrected_per_query'],num(saved['corrected_per_query']),(uid,name,'yield'))
            cm['condition_seconds']=result['conditions'][name]['runtime_seconds'];equal(cm['condition_seconds'],num(saved['condition_seconds']),(uid,name,'original condition time'));assert math.isfinite(cm['condition_seconds']) and cm['condition_seconds']>=0
            confirmed=sum(tuple(x) in flips for x in raw['queries'][name]) if name in ['SISON','RND'] else None
            equal(confirmed,num(saved['confirmed_noisy']),(uid,name,'confirmed noisy'))
            SM['condition.'+name+'.confirmed_noisy']=confirmed;SM['condition.'+name+'.validation_count']=len(held)
            for k,v in cm.items():M['condition.'+name+'.'+k]=float(v) if v is not None else None
            computed[name]=cm
        equal(budgets[0],budgets[1],uid+' matched budget');zero+=budgets[0]==0
        for a,b in [('SISON','NC'),('SISON','RND'),('FULL','NC')]:
            contrast=a+'-'+b;saved=pair[uid,contrast]
            for k in ['accuracy','fail_precision','fail_recall','fail_f1','pass_precision','pass_recall','pass_f1','corrected_noisy','corrected_per_query']:
                av,bv=computed[a][k],computed[b][k];delta=av-bv if av is not None and bv is not None else None
                equal(delta,num(saved[k]),(uid,contrast,k));expected='undefined' if delta is None else 'gain' if delta>0 else 'regression' if delta<0 else 'tie'
                equal(saved[k+'_outcome'],expected,(uid,contrast,k,'exact outcome'));M['delta.'+contrast+'.'+k]=float(delta) if delta is not None else None
        M['runtime.worker_seconds']=num(r['worker_seconds']);values[uid]=M;secondary_values[uid]={**M,**SM}
        if (i+1)%2000==0:print('Independent raw validation',i+1,flush=True)
    equal(zero,82,'zero-query pairs')
    # Recompute hierarchical means without R or exporter metric functions.
    expected_config={};expected_subject={}
    for population in ['combined_all_subjects','prospective_all_subjects','combined_representative','prospective_representative']:
        eligible=[r for r in u if ('prospective' not in population or flag(r['prospective'])) and ('representative' not in population or flag(r['configuration_representative']))]
        buckets=collections.defaultdict(list)
        for r in eligible:
            for metric,v in values.get(r['unit_id'],{}).items():
                if v is not None:buckets[r['subject_id'],float(r['rate']),metric].append(v)
        subject_means={k:statistics.mean(v) for k,v in buckets.items()}
        for k,v in buckets.items():expected_subject[population,*k]=(len(v),statistics.mean(v))
        cfgbucket=collections.defaultdict(list)
        for (sid,rate,metric),v in subject_means.items():cfgbucket[cfgs[sid],rate,metric].append(v)
        for k,v in cfgbucket.items():expected_config[population,*k]=statistics.mean(v)
    for r in rows(OUT/'tables/subject_rate_metric_summary.csv'):
        k=(r['population'],r['subject_id'],float(r['rate']),r['metric']);n,m=expected_subject.get(k,(0,None))
        equal(n,num(r['n']),('subject n',k));equal(m,num(r['mean']),('subject mean',k))
    configrows=rows(OUT/'tables/configuration_rate_metric_summary.csv')
    for r in configrows:
        k=(r['population'],r['configuration'],float(r['rate']),r['metric']);equal(expected_config.get(k),num(r['value']),('configuration mean',k))
    fb=collections.defaultdict(list)
    for r in configrows:
        if r['value']!='':fb[r['population'],r['family'],float(r['rate']),r['metric']].append(float(r['value']))
    for r in rows(OUT/'tables/family_metric_summary.csv'):
        k=(r['population'],r['family'],float(r['rate']),r['metric']);xs=fb[k]
        equal(len(xs),num(r['defined_configurations']),('family n',k));equal(statistics.mean(xs) if xs else None,num(r['mean']),('family mean',k))
        equal(statistics.stdev(xs) if len(xs)>1 else None,num(r['sample_sd']),('family SD',k))
    ob=collections.defaultdict(list)
    for r in configrows:
        if r['value']!='':ob[r['population'],float(r['rate']),r['metric'],'equal_configuration'].append(float(r['value']))
    for (pop,family,rate,metric),xs in fb.items():
        if xs:ob[pop,rate,metric,'equal_family'].append(statistics.mean(xs))
    for r in rows(OUT/'tables/overall_metric_summary.csv'):
        key=(r['population'],float(r['rate']),r['metric'],r['aggregation']);xs=ob[key]
        equal(len(xs),num(r['n']),('overall n',key));equal(statistics.mean(xs) if xs else None,num(r['mean']),('overall mean',key));equal(statistics.stdev(xs) if len(xs)>1 else None,num(r['sample_sd']),('overall SD',key))
    secondary_validation=validate_secondary(unit,secondary_values,origins,cfgs)
    # Reused RQ1 paired summaries must retain the independently sealed findings.
    rq1=rows(OUT/'data/rq1_pairs.csv');equal(sum(flag(r['complete']) for r in rq1 if r['study']=='seven'),221,'RQ1 seven pairs');equal(sum(flag(r['complete']) for r in rq1 if r['study']=='ivp'),88,'RQ1 IVP pairs')
    sealed=rows(OUT/'data/rq1_seven_paired_comparisons.csv')
    for r in sealed:
        z=[x for x in rq1 if x['study']=='seven' and x['subject']==r['subject'] and math.isclose(float(x['rate']),int(r['arm'][-2:])/100)]
        xs=[float(x['delta']) for x in z if flag(x['complete'])]
        equal(len(xs),num(r['verified_quality_pairs']),'RQ1 sealed n');equal(statistics.mean(xs) if xs else None,num(r['accuracy_delta_mean']),'RQ1 sealed mean')
    for r in rows(OUT/'data/rq1_ivp_paired_summary.csv'):
        xs=[float(x['delta']) for x in rq1 if x['study']=='ivp' and flag(x['complete']) and float(x['rate'])==int(r['arm'][-2:])/100]
        equal(len(xs),num(r['n']),'IVP sealed n');equal(statistics.mean(xs),num(r['mean']),'IVP sealed mean')
    for tag,dirname in [('seven','rq1-seven-subject-final-v1-20261122'),('ivp','rq1-ivp256-final-v1-20261119')]:
        for pth in (ROOT/'results'/dirname/'tables').glob('*.csv'):
            equal(sha(pth),sha(OUT/'data'/('rq1_'+tag+'_'+pth.name)),'RQ1 unchanged table copy')
    # All evidence snapshots must still match after export/analysis.
    for i,(p,h) in enumerate(read(OUT/'provenance/source_sha256.json').items()):
        equal(sha(p),h,('source unchanged',p))
        if i and i%50000==0:print('Source preservation checks',i,flush=True)
    figures=[]
    for r in rows(OUT/'tables/figure_manifest.csv'):
        name=r['figure'];png=OUT/'figures'/(name+'.png');pdf=OUT/'figures'/(name+'.pdf');data=OUT/r['input_csv']
        plotted=rows(data);equal(len(plotted),int(r['input_rows']),name+' graph-input rows')
        # Independently bind every configuration-mean plot point to its source
        # raw-reconstructed metric, including plots with presentation labels.
        for point in plotted:
            if 'configuration' in point and 'value' in point and 'metric' in point:
                metric=point['metric']
                if name.startswith(('04_','05_')):metric='rq2.OVERALL.'+metric
                if name.startswith('07_'):metric={'True suspicious flips':'rq2.OVERALL.tp','False suspicious identities':'rq2.OVERALL.fp','Missed flips':'rq2.OVERALL.fn','Actually corrected flips':'condition.SISON.corrected_noisy'}[metric]
                if name.startswith('09_'):metric='delta.SISON-RND.'+metric
                key=(point['population'],point['configuration'],float(point['rate']),metric)
                equal(expected_config.get(key),num(point['value']),(name,'plotted value',key))
            if name.startswith('18_'):
                xs=ob[point['population'],float(point['rate']),point['metric'],'equal_configuration']
                equal(statistics.mean(xs),num(point['mean']),(name,'sensitivity value'))
        with png.open('rb') as f:header=f.read(24)
        assert header[:8]==b'\x89PNG\r\n\x1a\n';w,h=struct.unpack('>II',header[16:24])
        equal(w,round(float(r['width_inches'])*400),name+' pixels width');equal(h,round(float(r['height_inches'])*400),name+' pixels height')
        info=subprocess.run(['pdfinfo',str(pdf)],capture_output=True,text=True,check=True).stdout;assert 'Pages:           1' in info
        fonts=subprocess.run(['pdffonts',str(pdf)],capture_output=True,text=True,check=True).stdout
        font_lines=fonts.splitlines();emb_column=font_lines[0].index('emb')
        assert len(font_lines)>2 and all(line[emb_column:emb_column+3]=='yes' for line in font_lines[2:]),name+' fonts'
        figures.append(dict(figure=name,png_pixels=[w,h],pdf_pages=1,fonts_embedded=True,input_sha256=sha(data),pdf_sha256=sha(pdf),png_sha256=sha(png)))
    assert len(figures)==18
    preservation=validate_preservation_and_boxes()
    receipt=dict(status='PASS',independent_raw_reconstruction=True,shared_metric_functions_imported=False,checks=dict(checked),verified_units=len(values),zero_query_pairs=zero,complete_RQ1_pairs=dict(seven=221,ivp=88),configuration_weighting='seed mean within subject/rate, then equal subject mean within exact configuration; equal configuration across families',secondary_analysis=secondary_validation,approved_correction_preservation=preservation,figures=figures,scientific_executions=0,learner_fits=0)
    (OUT/'validation/INDEPENDENT_VALIDATION.json').write_text(json.dumps(receipt,indent=2)+'\n');print('Independent validation PASS',dict(checked),flush=True)

if __name__=='__main__':
    if sys.argv[1:]==['--reporting-only']:validate_reporting()
    else:
        assert not sys.argv[1:]
        main()

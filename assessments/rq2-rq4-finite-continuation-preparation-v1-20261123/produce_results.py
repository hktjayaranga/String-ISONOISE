"""Post-execution saved-record table production. No fits, source calls or new statistics."""
import csv,json,sys,statistics
from pathlib import Path
from collections import defaultdict
from tools.expanded_v9.common import read,create,sha

def produce(manifest_path,destination):
    m=read(manifest_path);h=Path(manifest_path).parent;dest=Path(destination);dest.mkdir(parents=True,exist_ok=False)
    panel=read(h/'BALANCED_PANEL_810.json')['units'];rows=[];conditions=[];directions=[];denominators=[]
    admin=Path(m['administrative_output'])
    for u in panel:
        folder=Path(u['output']);done=folder/'completion.json'
        status=read(done)['status'] if done.exists() else 'UNSTARTED'
        verified=u['historical_consumed'] or (admin/(u['unit_id']+'.verification.json')).exists() and read(admin/(u['unit_id']+'.verification.json'))['status']=='PASS'
        denominators.append(dict(unit_id=u['unit_id'],historical=u['historical_consumed'],stratum=u['stratum'],family=u['family'],configuration=u['configuration_identity'],rate=u['rate'],seed=u['seed'],claimed=folder.exists(),terminal_status=status,verified=bool(status=='COMPLETED' and verified)))
        if status!='COMPLETED' or not verified:continue
        if not u['historical_consumed']:assert read(admin/(u['unit_id']+'.verification.json'))['completion_sha256']==sha(done)
        else:assert sha(done)==read(h/'HISTORICAL_INPUT_FINGERPRINTS.json')[str(done)]
        r=read(folder/'result.json');a=r['conditions'];q=a['SISON']['actual_trusted_queries'];assert q==a['RND']['actual_trusted_queries']
        row=dict(unit_id=u['unit_id'],family=u['family'],subject_id=u['subject_id'],configuration=u['configuration_identity'],rate=u['rate'],seed=u['seed'],historical=u['historical_consumed'],stratum=u['stratum'],tp=a['SISON']['detection']['tp'],fp=a['SISON']['detection']['fp'],fn=a['SISON']['detection']['fn'],precision=a['SISON']['detection']['precision'],recall=a['SISON']['detection']['recall'],f1=a['SISON']['detection']['f1'],SISON_corrected=a['SISON']['corrected_noisy'],RND_corrected=a['RND']['corrected_noisy'],actual_queries_each=q,SISON_yield=a['SISON']['corrected_noisy']/q if q else None,RND_yield=a['RND']['corrected_noisy']/q if q else None,worker_wall=read(done)['execution']['runtime_seconds'],realized_fraction=r['realized_fraction'],mutable_count=r['mutable_count'],flipped_count=r['flipped_count'])
        row['corrected_difference']=row['SISON_corrected']-row['RND_corrected']; row['yield_difference']=row['SISON_yield']-row['RND_yield'] if q else None
        accuracy={}
        for name in ['NC','RND','SISON','FULL']:
            c=a[name];accuracy[name]=sum(c['recovery'][label]['tp'] for label in ['PASS','FAIL'])/c['validation_count']
            v=dict(unit_id=u['unit_id'],configuration=u['configuration_identity'],condition=name,accuracy=accuracy[name],runtime_seconds=c['runtime_seconds'],validation_n=c['validation_count'])
            for label in ['PASS','FAIL']:
                for k in ['tp','fp','fn','support','predicted_count','precision','recall','f1']:v[label+'_'+k]=c['recovery'][label][k]
            conditions.append(v); row[name+'_accuracy']=accuracy[name];row[name+'_FAIL_f1']=c['recovery']['FAIL']['f1']
        for baseline in ['NC','RND','FULL']:
            row['SISON_minus_'+baseline+'_accuracy']=accuracy['SISON']-accuracy[baseline]
            raw=read(folder/'raw_evidence_bundle.json');truth={tuple(v['input']):v['label'] for v in raw['validation']}
            preds={c:{tuple(v['input']):v['label'] for v in raw['validation_predictions'][c]} for c in ['SISON',baseline]}
            net=sum(preds['SISON'][k]==truth[k] for k in truth)-sum(preds[baseline][k]==truth[k] for k in truth)
            row['accuracy_comparison_'+baseline]='IMPROVEMENT' if net>0 else 'REGRESSION' if net<0 else 'TIE'
            for metric in ['precision','recall','f1']:
                sv=a['SISON']['recovery']['FAIL'][metric];bv=a[baseline]['recovery']['FAIL'][metric]
                row['SISON_minus_'+baseline+'_FAIL_'+metric]=sv-bv if sv is not None and bv is not None else None
        for direction,v in r['direction_detection'].items():directions.append(dict(unit_id=u['unit_id'],direction=direction,**v))
        rows.append(row)
    def output(name,items):
        if not items:return
        keys=list(dict.fromkeys(k for item in items for k in item))
        with (dest/name).open('x',newline='') as f:
            w=csv.DictWriter(f,fieldnames=keys);w.writeheader();w.writerows(items)
    output('attempt_denominators.csv',denominators);output('unit_detection_correction.csv',rows);output('condition_recovery.csv',conditions);output('direction_detection.csv',directions)
    summaries=[]
    metrics=['precision','recall','f1','SISON_yield','RND_yield','yield_difference','corrected_difference','SISON_minus_NC_accuracy','SISON_minus_RND_accuracy','SISON_FAIL_f1','worker_wall']
    for label,subset in [('PROSPECTIVE_ONLY',[r for r in rows if not r['historical']]),('AUGMENTED_PANEL',rows)]:
        grouped=defaultdict(list)
        for r in subset:grouped[r['configuration'],r['rate']].append(r)
        for (config,rate),rs in grouped.items():
            for metric in metrics:
                vals=[r[metric] for r in rs if r[metric] is not None]
                summaries.append(dict(analysis=label,configuration=config,family=rs[0]['family'],rate=rate,metric=metric,defined_n=len(vals),paired_complete_n=len(rs),mean=statistics.mean(vals) if vals else None,sample_sd=statistics.stdev(vals) if len(vals)>1 else None,minimum=min(vals) if vals else None,maximum=max(vals) if vals else None))
    output('configuration_rate_summaries.csv',summaries)
    family=[]
    groups=defaultdict(list)
    for s in summaries:
        if s['mean'] is not None:groups[s['analysis'],s['family'],s['rate'],s['metric']].append(s['mean'])
    for (a,f,r,k),vals in groups.items():family.append(dict(analysis=a,family=f,rate=r,metric=k,defined_configurations=len(vals),equal_configuration_mean=statistics.mean(vals)))
    output('family_configuration_means.csv',family)
    create(dest/'production_receipt.json',dict(status='SAVED_EVIDENCE_TABLES_PRODUCED',new_verified=sum(d['verified'] and not d['historical'] for d in denominators),historical_cells=sum(d['historical'] for d in denominators),experimental_execution=False,all_unsuccessful_and_missing_in_denominator_table=True,graphs_and_scientific_interpretation_require_measured_table_review=True))
if __name__=='__main__':produce(sys.argv[1],sys.argv[2])

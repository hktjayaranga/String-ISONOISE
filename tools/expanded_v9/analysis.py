"""Saved-evidence-only tables/figures. Synthetic input cannot become scientific output."""
import argparse
from collections import Counter,defaultdict
import csv
import json
from pathlib import Path
from statistics import mean
import sys

from .common import *

FAMILIES=['Codeflaws','IntroClass Syllables','IntroClass Checksum','QuixBugs']
SHORT={'Codeflaws':'Codeflaws','IntroClass Syllables':'Syllables','IntroClass Checksum':'Checksum','QuixBugs':'QuixBugs'}
RATES=[.05,.1,.2]


def ingest(index_path,synthetic):
    from .schema import validate
    index=read(index_path)
    if synthetic:
        if index.get('scope')!='SYNTHETIC_TEST_DATA' or index.get('warning')!=SYNTHETIC:raise ValueError('Synthetic marker missing')
    else:
        if index.get('scope')!='APPROVED_FINAL':raise ValueError('Nonfinal/synthetic evidence cannot be scientific results')
        from .governance import check
        if sha(index['campaign_path'])!=index['campaign_manifest_sha256'] or read(index['campaign_path'])!=index['campaign']:
            raise ValueError('Campaign/index provenance mismatch')
        check(index['campaign_path'])
        if index.get('complete_campaign') is not True or index.get('unexecuted_units'):
            raise ValueError('Campaign incomplete: no unqualified scientific figures; use completion audit first')
    rows=[];seen=set()
    expected={(x['family'],x['subject_id']) for x in index['expected_subjects']}
    for item in index['results']:
        if sha(item['path'])!=item['sha256']:raise ValueError('Result fingerprint mismatch')
        row=validate(read(item['path']))
        if (row['scope']=='SYNTHETIC_TEST_DATA')!=synthetic:raise ValueError('Mixed synthetic/genuine inputs')
        if row['unit_id'] in seen:raise ValueError('Duplicate result unit')
        seen.add(row['unit_id'])
        if (row['family'],row['subject_id']) not in expected:raise ValueError('Unexpected subject')
        rows.append(row)
    if not any(r['status']=='COMPLETED' for r in rows):raise ValueError('No complete raw-evidence-backed results')
    return index,rows


def flatten(rows):
    metrics=[]
    for r in rows:
        if r['status']!='COMPLETED':continue
        base={k:r[k] for k in ['unit_id','subject_id','family','configuration','seed','requested_rate','realized_fraction']}
        def add(condition,metric,value,reason=None):metrics.append(dict(base,condition=condition,metric=metric,value=value,reason=reason))
        for c,v in r['conditions'].items():
            if c=='SISON':
                for m in ['precision','recall','f1']:add(c,'detection_'+m,v['detection'][m],v['detection'].get(m+'_reason'))
            for label in ['PASS','FAIL']:
                for m in ['precision','recall','f1']:add(c,'recovery_'+label+'_'+m,v['recovery'][label][m],v['recovery'][label].get(m+'_reason'))
            if c in ('SISON','RND'):
                add(c,'actual_queries',v['actual_trusted_queries']);add(c,'selection_precision',v['selection_yield']['yield'],v['selection_yield']['reason'])
        for d,v in r['direction_detection'].items():
            for m in ['precision','recall','f1']:add('SISON',d+'_'+m,v[m],v.get(m+'_reason'))
    return metrics


def summaries(metrics,dose=False):
    # Each subject/seed/dose first collapses aliased requested settings, then seeds, then doses.
    cells=defaultdict(list)
    for r in metrics:
        if r['value'] is not None:
            key=(r['family'],r['configuration'],r['subject_id'],r['condition'],r['metric'],r['seed'],r['realized_fraction'] if dose else r['requested_rate'])
            cells[key].append(r['value'])
    groups=defaultdict(list)
    for key,values in cells.items():groups[key[:5]+(key[6],)].append(mean(values))
    return [dict(family=k[0],configuration=k[1],subject_id=k[2],condition=k[3],metric=k[4],dose=k[5],value=mean(v),defined_seed_count=len(v)) for k,v in sorted(groups.items())]


def overall(summary,metric,condition,dose=None,config=False):
    cells=defaultdict(list)
    for r in summary:
        if r['metric']==metric and r['condition']==condition and (dose is None or r['dose']==dose):
            cells[(r['family'],r['configuration'] if config else r['subject_id'])].append(r['value'])
    family=defaultdict(list)
    for (f,_),values in cells.items():family[f].append(mean(values))
    return mean([mean(v) for v in family.values()]) if family else None


def table(path,rows):
    keys=list(dict.fromkeys(k for row in rows for k in row)) or ['status']
    with path.open('x',newline='') as f:
        w=csv.DictWriter(f,fieldnames=keys);w.writeheader();w.writerows(rows)


def produce(index_path,output,*,synthetic=False):
    index,rows=ingest(index_path,synthetic) # Validate all raw evidence before creating any chart.
    output=Path(output)
    if synthetic and 'synthetic' not in str(output).lower():raise ValueError('Synthetic outputs require synthetic namespace')
    output.mkdir(parents=True,exist_ok=False)
    os.environ.setdefault('MPLCONFIGDIR','/tmp/string-isonoise-v9-matplotlib')
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    matplotlib.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'svg.hashsalt':'string-isonoise-v9',
        'pdf.fonttype':42,'ps.fonttype':42,'axes.spines.top':False,'axes.spines.right':False,'savefig.dpi':200})
    metrics=flatten(rows);nominal=summaries(metrics);realized=summaries(metrics,True)
    prefix='SYNTHETIC_NOT_RESULTS_' if synthetic else ''
    statuses=Counter((r['family'],r['status']) for r in rows)
    pop=[dict(family=f,subjects=len({r['subject_id'] for r in rows if r['family']==f}),
        configurations=len({r['configuration'] for r in rows if r['family']==f}),units=sum(n for (ff,_),n in statuses.items() if ff==f),
        completed=statuses[f,'COMPLETED'],failed=sum(n for (ff,s),n in statuses.items() if ff==f and s!='COMPLETED')) for f in FAMILIES]
    table(output/(prefix+'population_completeness.csv'),pop)
    table(output/(prefix+'detection_results.csv'),[r for r in nominal if r['metric'].startswith(('detection','FAIL_TO','PASS_TO'))])
    table(output/(prefix+'query_efficiency.csv'),[r for r in nominal if r['metric'] in ('actual_queries','selection_precision')])
    table(output/(prefix+'recovery_performance.csv'),[r for r in nominal if r['metric'].startswith('recovery')])
    table(output/(prefix+'requested_rate_subject_summaries.csv'),nominal)
    table(output/(prefix+'realized_dose_subject_summaries.csv'),realized)
    missing=[dict(unit_id=r['unit_id'],subject_id=r['subject_id'],status=r['status'],reason=r.get('failure_reason')) for r in rows if r['status']!='COMPLETED']
    missing +=[{k:r[k] for k in ['unit_id','subject_id','condition','metric','reason']} for r in metrics if r['value'] is None]
    table(output/(prefix+'missing_failed_undefined.csv'),missing)
    paired=[]
    for r in rows:
        if r['status']=='COMPLETED':
            a,b=r['conditions']['SISON'],r['conditions']['RND']
            if a['actual_trusted_queries']!=b['actual_trusted_queries']:raise ValueError('Unmatched queries')
            for metric in ['selection_precision','recovery_FAIL_f1']:
                va=a['selection_yield']['yield'] if metric=='selection_precision' else a['recovery']['FAIL']['f1']
                vb=b['selection_yield']['yield'] if metric=='selection_precision' else b['recovery']['FAIL']['f1']
                paired.append(dict(unit_id=r['unit_id'],subject_id=r['subject_id'],family=r['family'],configuration=r['configuration'],
                    seed=r['seed'],requested_rate=r['requested_rate'],realized_fraction=r['realized_fraction'],metric=metric,actual_queries=a['actual_trusted_queries'],
                    difference=va-vb if va is not None and vb is not None else None,reason=None if va is not None and vb is not None else 'UNDEFINED_PAIR'))
    table(output/(prefix+'paired_comparison.csv'),paired)
    table(output/(prefix+'execution_runtime.csv'),[{k:r[k] for k in ['unit_id','subject_id','family','status','runtime_seconds']} for r in rows])
    subjects=defaultdict(list)
    for r in rows:subjects[r['family'],r['subject_id']].append(r)
    table(output/(prefix+'subject_completion_runtime.csv'),[dict(family=f,subject_id=s,observed_units=len(v),
        completed_units=sum(r['status']=='COMPLETED' for r in v),failed_units=sum(r['status']!='COMPLETED' for r in v),
        mean_runtime_seconds=mean(r['runtime_seconds'] for r in v)) for (f,s),v in sorted(subjects.items())])
    counts=[]
    for r in rows:
        if r['status']=='COMPLETED':
            for c,v in r['conditions'].items():
                for label,m in v['recovery'].items():counts.append(dict(unit_id=r['unit_id'],condition=c,endpoint='recovery_'+label,**m))
                if c=='SISON':counts.append(dict(unit_id=r['unit_id'],condition=c,endpoint='detection',**v['detection']))
    table(output/(prefix+'unit_confusion_counts.csv'),counts)
    sensitivity=[dict(metric=m,identity_weighted=overall(realized,m,'SISON'),configuration_weighted=overall(realized,m,'SISON',config=True)) for m in ['detection_f1','selection_precision']]
    table(output/(prefix+'configuration_sensitivity.csv'),sensitivity)
    # Pointwise content-cluster uncertainty is enabled only by exact approved analysis settings.
    intervals=[]
    if not synthetic:
        params=read(index['campaign']['parameters'])
        if params.get('analysis_bootstrap_seed')!=20261104 or params.get('analysis_resamples')!=10000:
            raise ValueError('Unapproved/mismatched inference settings')
        from tools.expanded_v7.analysis import cluster_interval
        for metric in ['detection_f1','selection_precision','recovery_FAIL_f1']:
            groups=defaultdict(list)
            for r in realized:
                if r['metric']==metric and r['condition']=='SISON':groups[r['family'],r['configuration'],r['subject_id']].append(r['value'])
            data=[dict(family=f,configuration=c,subject=s,value=mean(v)) for (f,c,s),v in groups.items()]
            if data:
                ci=cluster_interval(data,seed=20261104,resamples=10000)
                intervals.append(dict(metric=metric,condition='SISON',**ci))
        paired_summary=summaries([dict(r,condition='PAIR',value=r['difference']) for r in paired if r['metric']=='selection_precision'],True)
        by_subject=defaultdict(list)
        for r in paired_summary:by_subject[r['family'],r['configuration'],r['subject_id']].append(r['value'])
        data=[dict(family=f,configuration=c,subject=s,value=mean(v)) for (f,c,s),v in by_subject.items()]
        if data:intervals.append(dict(metric='PAIRED_SISON_MINUS_RND_SELECTION_PRECISION',**cluster_interval(data,seed=20261104,resamples=10000)))
    table(output/(prefix+'configuration_cluster_intervals.csv'),intervals)
    def save(fig,number,title):
        fig.suptitle(title,y=.995,fontweight='bold')
        if synthetic:fig.text(.5,.025,SYNTHETIC,ha='center',va='bottom',fontsize=10,color='#a00000',weight='bold',bbox=dict(facecolor='white',edgecolor='#a00000',pad=4))
        fig.tight_layout(rect=(0,.10 if synthetic else .02,1,.94))
        for ext in ['pdf','svg','png']:
            metadata={'CreationDate':None,'ModDate':None} if ext=='pdf' else {'Date':None} if ext=='svg' else {}
            fig.savefig(output/(prefix+f'figure{number}.'+ext),metadata=metadata)
        plt.close(fig)
    colors=['#0072B2','#D55E00','#009E73','#CC79A7']
    def curve(ax,metric,condition,summary=nominal,label=None,color=None,family=None):
        data=[r for r in summary if r['metric']==metric and r['condition']==condition and (family is None or r['family']==family)]
        xs=sorted({r['dose'] for r in data})
        ys=[mean(r['value'] for r in data if r['dose']==x) if family else overall(data,metric,condition,x) for x in xs]
        if xs:ax.plot([100*x for x in xs],ys,marker='o',label=label or condition,color=color)
        ax.set_xlabel('Requested label noise (%)');ax.set_xticks([5,10,20]);ax.grid(alpha=.2)
    fig,ax=plt.subplots(1,2,figsize=(11,4.5))
    for m,c in zip(['precision','recall','f1'],colors):
        curve(ax[0],'detection_'+m,'SISON',label=m,color=c)
        data=[r for r in realized if r['metric']=='detection_'+m and r['condition']=='SISON']
        ax[1].scatter([100*r['dose'] for r in data],[r['value'] for r in data],label=m,alpha=.55,s=22,color=c)
    for a in ax:a.set_ylim(-.03,1.05);a.set_ylabel('Detection score (0–1)');a.legend()
    ax[1].set_xlabel('Realized flips / mutable labels (%)');save(fig,1,'Noisy-label detection: requested and realized dose')
    fig,ax=plt.subplots(1,2,figsize=(11,4.5))
    for a,d in zip(ax,['FAIL_TO_PASS','PASS_TO_FAIL']):
        for m,c in zip(['precision','recall','f1'],colors):curve(a,d+'_'+m,'SISON',label=m,color=c)
        a.set_title(d.replace('_',' '));a.set_ylabel('Detection score (0–1)');a.set_ylim(-.03,1.05);a.legend()
    save(fig,2,'Detection stratified by true corruption direction')
    fig,ax=plt.subplots(1,3,figsize=(14,4.5))
    for c,col in zip(['SISON','RND'],colors):
        curve(ax[0],'actual_queries',c,color=col);curve(ax[1],'selection_precision',c,color=col)
    for a in ax[:2]:a.legend()
    ax[0].set_ylabel('Subject-mean actual trusted calls');ax[0].set_ylim(bottom=0);ax[1].set_ylabel('Noisy selections / actual calls');ax[1].set_ylim(-.03,1.05)
    groups=defaultdict(list)
    for r in paired:
        if r['metric']=='selection_precision' and r['difference'] is not None:groups[r['subject_id'],r['requested_rate']].append(r['difference'])
    for (s,rate),v in groups.items():ax[2].scatter(100*rate,mean(v),color=colors[0],alpha=.5)
    ax[2].axhline(0,color='gray',lw=1);ax[2].set_xlabel('Requested noise (%)');ax[2].set_ylabel('Paired SISON − RND selection precision')
    save(fig,3,'Trusted query effort and noisy-label selection precision')
    fig,ax=plt.subplots(figsize=(7,4.5))
    for c,col in zip(['NC','RND','SISON','FULL'],colors):curve(ax,'recovery_FAIL_f1',c,color=col)
    ax.set_ylabel('Detection-oracle recovery Fail-F1');ax.set_ylim(-.03,1.05);ax.legend();save(fig,4,'Fixed-evidence detection-oracle recovery')
    fig,axes=plt.subplots(2,2,figsize=(10,8))
    for a,f in zip(axes.flat,FAMILIES):
        for c,col in zip(['NC','RND','SISON','FULL'],colors):curve(a,'recovery_FAIL_f1',c,color=col,family=f)
        a.set_title(SHORT[f]);a.set_ylabel('Recovery Fail-F1');a.set_ylim(-.03,1.05);a.legend(fontsize=8)
    save(fig,5,'Recovery by benchmark family')
    fig,ax=plt.subplots(1,3,figsize=(14,4.5))
    bottom=[0]*4
    for status in sorted({r['status'] for r in rows}):
        values=[statuses[f,status] for f in FAMILIES];ax[0].bar([SHORT[f] for f in FAMILIES],values,bottom=bottom,label=status)
        bottom=[a+b for a,b in zip(bottom,values)]
    ax[0].set_ylabel('Experimental unit count');ax[0].legend(fontsize=7);ax[0].tick_params(axis='x',rotation=30)
    # Runtime is descriptive; repeated unit points are not program replicates.
    for i,f in enumerate(FAMILIES):
        values=[r['runtime_seconds'] for r in rows if r['family']==f]
        if values:ax[1].boxplot(values,positions=[i],widths=.5)
    ax[1].set_xticks(range(4),[SHORT[f] for f in FAMILIES],rotation=30);ax[1].set_ylabel('Unit wall runtime (seconds)')
    row=sensitivity[0];ax[2].bar(['Identity','Configuration'],[row['identity_weighted'],row['configuration_weighted']],color=colors[:2]);ax[2].set_ylabel('Mean realized-dose detection F1');ax[2].set_ylim(0,1.05)
    save(fig,6,'Completion, runtime and configuration sensitivity')
    create(output/'analysis_manifest.json',dict(scope=index['scope'],warning=SYNTHETIC if synthetic else None,
        input_index_sha256=sha(index_path),units=len(rows),subjects=len({(r['family'],r['subject_id']) for r in rows}),
        configuration_count=len({r['configuration'] for r in rows}),matplotlib=matplotlib.__version__,python=sys.version,
        undefined_metric_rows=sum(r['value'] is None for r in metrics),failed_units=sum(r['status']!='COMPLETED' for r in rows),
        inference='DESCRIPTIVE_SYNTHETIC_ONLY' if synthetic else 'POINTWISE_CONFIGURATION_CLUSTER_BOOTSTRAP_WITH_APPROVED_SETTINGS',
        files=[dict(name=p.name,sha256=sha(p)) for p in sorted(output.iterdir()) if p.is_file()]))
    return output


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--index',required=True);p.add_argument('--output',required=True);p.add_argument('--synthetic',action='store_true')
    a=p.parse_args();print(produce(a.index,a.output,synthetic=a.synthetic))

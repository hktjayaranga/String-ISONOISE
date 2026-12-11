"""Completion estimands and conditional oracle quality; no pooled input populations."""
from pathlib import Path
from collections import Counter
from tools.full_rq1_campaign_v3.common import load,bound,sha,require,inventory
from tools.full_rq1_campaign_v3.ledger import audit_ledger
from tools.full_rq1_nine_subject_v1.analysis import analyse
from .admission import verify_replay_manifest


def completion(jobs,terminals):
    subjects={j['subject'] for j in jobs};out={}
    for sid in sorted(subjects):
        units=[j for j in jobs if j['subject']==sid];arms={}
        for arm in ('CLEAN','NOISY_05','NOISY_10','NOISY_20'):
            js=[j for j in units if j['arm']==arm];rs=[terminals[j['job_id']] for j in js if j['job_id'] in terminals]
            verified=sum(r['status']=='VERIFIED' for r in rs)
            arms[arm]={'planned':len(js),'attempted':len(rs),'verified':verified,'missing':len(js)-len(rs),
                       'completion_fraction':verified/len(js),'terminal_counts':dict(Counter(r['status'] for r in rs)),
                       'attempt_observations':[{'status':r['status'],'noise':r.get('noise'),'queries':r.get('queries'),'runtime':r.get('runtime')} for r in rs]}
        paired={};by={(j['seed'],j['arm']):j for j in units}
        for arm in ('NOISY_05','NOISY_10','NOISY_20'):
            cells=[]
            for seed in sorted({j['seed'] for j in units}):
                c,n=by[seed,'CLEAN'],by[seed,arm];cr,nr=terminals.get(c['job_id']),terminals.get(n['job_id'])
                if cr and nr:cells.append((int(cr['status']=='VERIFIED'),int(nr['status']=='VERIFIED')))
            paired[arm]={'planned_pairs':len(units)//4,'observed_terminal_pairs':len(cells),
                         'completion_delta_noisy_minus_clean':sum(n-c for c,n in cells)/len(cells) if cells else None,
                         'completion_contingency':{f'{c}{n}':cells.count((c,n)) for c,n in ((0,0),(0,1),(1,0),(1,1))},
                         'conditional_accuracy_is_survivor_selected':True}
        out[sid]={'arms':arms,'paired_completion':paired}
    return out


def reconcile(manifest_path):
    from .verification import verify_job,verify_local_failure,verify_panel
    m=load(manifest_path);verify_replay_manifest(m);root=Path(m['output_root']);ledger=audit_ledger(m,root)
    if m['kind']=='QUALIFICATION':
        rows={};calls=builds=0
        for j in m['plan']['preparation']:
            if j['job_id'] not in ledger['terminal']:continue
            folder=root/'runs'/j['job_id'];s=next(s for s in m['subjects'] if s['canonical_identity']==j['subject'])
            if (folder/'admission.json').exists():rows[j['subject']]=verify_panel(s,folder,m)
            else:rows[j['subject']]={'status':load(folder/'terminal.json')['status'],'accepted':False}
            calls+=sum(load(p)['physical_execution_count'] for p in (folder/'source/calls').glob('*/pair_result.json'))
            if (folder/'source/build_receipt.json').exists():builds+=len(load(folder/'source/build_receipt.json')['compilations'])
            if (folder/'host_receipt.json').exists():
                from tools.full_rq1_campaign_v3 import host
                h=load(folder/'host_receipt.json');p=load(bound(m['resource_policy']))
                require(h['cleanup_verified'],'Cleanup failure');host.verify_snapshot(h['before'],m['host_binding'],p);host.verify_snapshot(h['after'],m['host_binding'],p)
        require(calls<=2048 and builds<=28,'Qualification finite source/build cap exceeded')
        return {'status':'NINE_QUALIFICATION_EVIDENCE_RECONCILED','subjects':rows,'source_role_executions':calls,'builds':builds,
                'checkpoint_sha256':ledger['checkpoint_sha256'],'dataset_acceptance':'PENDING','cohort_promotion_authorized':False}
    terminals={};counts={};bindings={};stranded=[]
    for s in m['subjects']:
        data=load(bound(s['validation']))['validation'];sid=s['canonical_identity'];counts[sid]={k:sum(r['label']==k for r in data) for k in ('PASS','FAIL')};bindings[sid]=s['validation']['sha256']
    for j in m['plan']['learning']:
        if j['job_id'] not in ledger['started']:continue
        if j['job_id'] not in ledger['terminal']:
            stranded.append(j['job_id']);terminals[j['job_id']]={'job':j,'status':'INTERRUPTED_UNVERIFIED','metrics':None,'analysis_only':True};continue
        if ledger['terminal'][j['job_id']]['status']=='INTERRUPTED_UNVERIFIED':
            terminals[j['job_id']]={'job':j,'status':'INTERRUPTED_UNVERIFIED','metrics':None,'analysis_only':True};continue
        folder=root/'runs'/j['job_id'];term=load(folder/'terminal.json');s=next(s for s in m['subjects'] if s['canonical_identity']==j['subject'])
        if term['status']=='VERIFIED':
            v=verify_job(manifest_path,j['job_id']);require(v['metrics']==term['metrics'] and v['noise']==term['noise'] and v['queries']==term['queries'],'Scientific raw reconstruction mismatch')
        elif term['status'] not in {'CAMPAIGN_FATAL','INTERRUPTED_INCOMPLETE'}:verify_local_failure(folder,j,s,m)
        terminals[j['job_id']]=term
    result=analyse(m['plan']['learning'],terminals,counts,bindings)
    comp=completion(m['plan']['learning'],terminals);families={j['subject']:j['family'] for j in m['plan']['learning']}
    from statistics import mean
    macro={}
    for arm in ('CLEAN','NOISY_05','NOISY_10','NOISY_20'):
        fm={family:mean(comp[sid]['arms'][arm]['completion_fraction'] for sid in comp if families[sid]==family) for family in set(families.values())}
        macro[arm]={'family_means':fm,'equal_family_mean':mean(fm.values()),'equal_subject_mean':mean(v['arms'][arm]['completion_fraction'] for v in comp.values())}
    result.update(status='NINE_FAILURE_AWARE_EVIDENCE_RECONCILED',completion=comp,completion_macro=macro,
                  checkpoint_sha256=ledger['checkpoint_sha256'],stranded_job_ids=stranded,
                  structural_missing_old_cells=12,historical_reuse=False,ivp_pooled=False,
                  limitations=['conditional quality is survivor-selected','marker/length evaluation distributions','pilot-informed protocol amendment'])
    return result

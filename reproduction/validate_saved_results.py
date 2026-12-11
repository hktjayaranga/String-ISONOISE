#!/usr/bin/env python3
"""Independent saved-CSV checks. Never opens historical path-valued CSV fields."""
import argparse, collections, csv, hashlib, json, math, statistics, sys, io
from saved_artifacts import read_input
from pdf_fingerprint import fingerprint
from fractions import Fraction
from pathlib import Path
BASE = Path('analysis/final-dissertation')
REL_TOL, ABS_TOL = 2e-12, 2e-13  # Original validate.py equal(), preserved.
class ValidationError(ValueError): pass
def require(ok, context):
    if not ok: raise ValidationError(str(context))
def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda: f.read(1048576), b''): h.update(b)
    return h.hexdigest()
def number(x): return None if x == '' or x is None else float(x)
def flag(x):
    require(x in ('True','TRUE','False','FALSE'), ('boolean', x))
    return x in ('True','TRUE')
def close(a, b, context):
    if a is None: require(b is None, context)
    else: require(b is not None and math.isfinite(float(b)) and math.isclose(float(a),float(b),rel_tol=REL_TOL,abs_tol=ABS_TOL), context)
def unique(rows, keys, context):
    result = {}
    for r in rows:
        k = tuple(r[x] for x in keys); require(k not in result, (context,'duplicate',k)); result[k] = r
    return result
def metrics(r, prefix=''):
    tp,fp,fn,total = [int(r[prefix+k]) for k in ('tp','fp','fn','total')]
    require(min(tp,fp,fn,total)>=0 and tp+fp+fn<=total, 'confusion domain')
    s,p=tp+fn,tp+fp
    require(int(r[prefix+'support'])==s and int(r[prefix+'predicted_count'])==p,'confusion marginals')
    values={'precision':Fraction(tp,p) if p else None,'recall':Fraction(tp,s) if s else None,'f1':Fraction(2*tp,2*tp+fp+fn) if s else None}
    for k,v in values.items():
        close(v,number(r[prefix+k]),('confusion metric',prefix,k))
        reason='ZERO_PREDICTED_POSITIVES' if k=='precision' and not p else 'NO_POSITIVE_TRUTH_SUPPORT' if k!='precision' and not s else ''
        require(r[prefix+k+'_reason']==reason,('undefined reason',prefix,k))
    return values

def validate(repo):
    manifest=json.loads((repo/'reproduction/inputs.json').read_text()); data={}; checks=0
    for entry in manifest['files']:
        p=repo/entry['path']
        try:blob=read_input(repo,entry)
        except (OSError,ValueError) as exc:raise ValidationError(str(exc)) from exc
        if entry.get('schema'):
            with io.StringIO(blob.decode('utf-8'),newline='') as f:
                reader=csv.DictReader(f);require(reader.fieldnames==entry['schema'],('schema',p.name)); rr=list(reader)
            require(len(rr)==entry['rows'],('rows',p.name));require(all(None not in r and None not in r.values() for r in rr),('malformed row',p.name));data[p.name]=rr
    u=data['units.csv']; units={r['unit_id']:r for r in u}; unique(u,['unit_id'],'units')
    require(len(u)==8550,'planned units');require(len({r['subject_id'] for r in u})==95,'subjects');require(len({r['configuration'] for r in u})==90,'configs')
    require(collections.Counter(r['ledger_status'] for r in u)=={'VERIFIED':8347,'FAILED':199,'INTERRUPTED_UNRESOLVED':2,'ATTEMPTED_UNVERIFIED':1,'TERMINAL_TIMEOUT':1},'dispositions')
    require({r['N'] for r in u}=={'30'} and {r['D'] for r in u}=={'22'},'parameters')
    unique(u,['subject_id','rate','seed'],'grid')
    for sid in {r['subject_id'] for r in u}:
        require({(r['rate'],int(r['seed'])) for r in u if r['subject_id']==sid}=={(rate,101*i) for rate in ('0.05','0.1','0.2') for i in range(1,31)},('complete planned grid',sid))
    subjects=unique(data['subjects.csv'],['subject_id'],'subject manifest');require(len(subjects)==95,'subject manifest size')
    cfgs=collections.defaultdict(list)
    for (sid,),r in subjects.items():cfgs[r['configuration']].append(sid)
    for r in u:
        s=subjects[r['subject_id'],];require((r['configuration'],r['family'])==(s['configuration'],s['family']),'subject FK')
        require(flag(r['verified'])==(r['ledger_status']=='VERIFIED'),'verified state')
        require(flag(r['configuration_representative'])==(r['subject_id']==min(cfgs[r['configuration']])),'lexical representative')
        require(flag(r['prospective'])==(r['original_status']=='UNATTEMPTED'),'prospective cutoff')
    verified={k for k,r in units.items() if flag(r['verified'])}
    conditions=unique(data['conditions.csv'],['unit_id','condition'],'conditions');detection=unique(data['detection.csv'],['unit_id','direction'],'detection');pairs=unique(data['paired_differences.csv'],['unit_id','contrast'],'pairs')
    require(set(conditions)=={(uid,c) for uid in verified for c in ('NC','RND','SISON','FULL')},'exact four conditions only for verified units')
    require(set(detection)=={(uid,d) for uid in verified for d in ('OVERALL','FAIL_TO_PASS','PASS_TO_FAIL')},'exact detection identities')
    require(set(pairs)=={(uid,c) for uid in verified for c in ('SISON-NC','SISON-RND','FULL-NC')},'exact paired identities')
    computed={};zero=0
    for (uid,c),r in conditions.items():
        fail=metrics(r,'fail_');passed=metrics(r,'pass_');n=int(r['validation_count'])
        require(n==int(units[uid]['validation_count']) and int(r['fail_total'])==n==int(r['pass_total']),'held-out counts')
        require(int(r['fail_fp'])==int(r['pass_fn']) and int(r['fail_fn'])==int(r['pass_fp']) and int(r['fail_support'])+int(r['pass_support'])==n,'binary cross-class counts')
        acc=Fraction(int(r['fail_tp'])+int(r['pass_tp']),n);close(acc,number(r['accuracy']),'accuracy')
        corrected=int(r['corrected_noisy']);require(0<=corrected<=int(units[uid]['flipped_count']),'correction range')
        q=number(r['actual_queries']);yield_value=Fraction(corrected,int(q)) if q else None
        reason='OFFLINE_REFERENCE' if c=='FULL' else 'ZERO_ACTUAL_TRUSTED_QUERIES' if not q else ''
        require(r['corrected_per_query_reason']==reason,'yield undefined reason');close(yield_value,number(r['corrected_per_query']),'query yield')
        if c=='FULL':require(q is None and r['reference_cost_policy']=='OFFLINE_CLEAN_REFERENCE_NOT_COST_FREE_HUMAN_INTERVENTION','FULL cost policy')
        else:
            require(q is not None and q>=0 and q==int(q),'integer query count')
            if c=='NC':require(q==0 and corrected==0,'NC budget')
            else:require(corrected==int(r['confirmed_noisy'])<=int(q),'confirmed/corrected accounting')
        require(float(r['condition_seconds'])>=0,'nonnegative runtime')
        computed[uid,c]={**{'fail_'+k:v for k,v in fail.items()},**{'pass_'+k:v for k,v in passed.items()},'accuracy':acc,'corrected_noisy':Fraction(corrected),'corrected_per_query':yield_value}
        checks+=1
    for uid in verified:
        rnd=conditions[uid,'RND'];sis=conditions[uid,'SISON'];require(rnd['actual_queries']==sis['actual_queries'],'actual matched queries');require(int(sis['actual_queries'])==int(units[uid]['query_budget']),'unit budget')
        zero+=int(sis['actual_queries'])==0
    require(zero==82,'zero-query pairs')
    for (uid,d),r in detection.items():metrics(r);checks+=1
    for uid in verified:
        a=detection[uid,'OVERALL'];b=detection[uid,'FAIL_TO_PASS'];c=detection[uid,'PASS_TO_FAIL']
        for k in ('tp','fp','fn','total','support','predicted_count'):require(int(a[k])==int(b[k])+int(c[k]),('direction accounting',k))
        require(int(a['total'])==int(units[uid]['mutable_count']) and int(a['support'])==int(units[uid]['flipped_count']),'noise universe')
    for (uid,contrast),r in pairs.items():
        a,b=contrast.split('-')
        for m,av in computed[uid,a].items():
            bv=computed[uid,b][m];delta=av-bv if av is not None and bv is not None else None
            close(delta,number(r[m]),('paired difference',contrast,m));outcome='undefined' if delta is None else 'gain' if delta>0 else 'regression' if delta<0 else 'tie'
            require(r[m+'_outcome']==outcome,('exact-rational paired outcome',contrast,m));checks+=1
    phases=unique(data['phase_runtime.csv'],['unit_id','phase'],'phases');require(set(phases)=={(uid,p) for uid in verified for p in ('EVALUATION_OD_BUILD','RND','SISON')},'phase identities')
    require(all(float(r['seconds'])>=0 for r in phases.values()),'phase times')
    flips=unique(data['noise_flips.csv'],['unit_id','input_json'],'noise flip identity');flipcounts=collections.Counter()
    for (uid,_),r in flips.items():require(uid in verified and {r['old'],r['new']}=={'Pass','Fail'},'flip FK/labels');flipcounts[uid]+=1
    for uid in verified:require(flipcounts[uid]==int(units[uid]['flipped_count']),'flip counts')
    for r in data['partial_query_events.csv']:require(r['unit_id'] in units and r['unit_id'] not in verified and r['condition'] in ('RND','SISON'),'partial event FK')
    membership=unique(data['secondary_panel_membership.csv'],['unit_id'],'secondary membership');require(len(membership)==810,'secondary size')
    for (uid,),r in membership.items():
        require(uid in units,'secondary FK')
        for k in ('subject_id','configuration','family','rate','seed','N','D','environment_sha256','ledger_status','verified'):require(r[k]==units[uid][k],('secondary projection',k))
        require(int(r['seed']) in (101,202,303),'secondary seeds')
    require(sum(flag(r['verified']) for r in membership.values())==790,'secondary verified')
    rq=data['rq1_pairs.csv'];unique(rq,['study','subject','seed','rate'],'RQ1 pairs')
    require(collections.Counter(r['study'] for r in rq)=={'seven':624,'ivp':90},'RQ1 separate populations')
    require(collections.Counter(r['study'] for r in rq if flag(r['complete']))=={'seven':221,'ivp':88},'RQ1 complete')
    seven=data['rq1_seven_runs.csv'];ivp=data['rq1_ivp_run_level_120.csv'];unique(seven,['job_id'],'seven jobs');unique(ivp,['job_id'],'ivp jobs')
    sevenidx=unique(seven,['subject','seed','arm'],'seven attempts');ivpidx=unique(ivp,['seed','arm'],'ivp attempts')
    require(len(seven)==832 and sum(r['status']=='VERIFIED' for r in seven)==360,'seven attempts');require(len(ivp)==120 and sum(r['status']=='VERIFIED' for r in ivp)==118,'ivp attempts')
    undefined7=0
    for r in seven:
        if r['status']=='VERIFIED':
            require(bool(r['fail_f1'])==flag(r['fail_f1_defined']),'frozen seven F1 definition');undefined7+=not flag(r['fail_f1_defined'])
    require(undefined7==8,'eight frozen undefined F1 values; do not normalize to zero')
    for r in rq:
        arm={'0.05':'NOISY_05','0.1':'NOISY_10','0.2':'NOISY_20'}[r['rate']]
        a,b=(sevenidx[r['subject'],r['seed'],'CLEAN'],sevenidx[r['subject'],r['seed'],arm]) if r['study']=='seven' else (ivpidx[r['seed'],'CLEAN'],ivpidx[r['seed'],arm])
        require(r['clean_status']==a['status'] and r['noisy_status']==b['status'],'RQ1 attempt states')
        complete=a['status']==b['status']=='VERIFIED';require(flag(r['complete'])==complete,'RQ1 completion')
        if complete:
            close(float(a['accuracy']),number(r['clean_accuracy']),'RQ1 clean');close(float(b['accuracy']),number(r['noisy_accuracy']),'RQ1 noisy');close(float(b['accuracy'])-float(a['accuracy']),number(r['delta']),'RQ1 delta')
        else:require(r['delta']=='','missing RQ1 delta not zero')
    for r in data['rq1_seven_completion.csv']:
        z=[x for x in seven if x['subject']==r['subject'] and x['arm']==r['arm']];require(len(z)==int(r['planned'])==int(r['attempted']),'RQ1 attempt denominators');require(sum(x['status']=='VERIFIED' for x in z)==int(r['verified']),'RQ1 verified denominators');close(int(r['verified'])/int(r['planned']),number(r['completion_fraction']),'RQ1 fraction')
    epochs=collections.Counter(r['environment_sha256'] for r in u if flag(r['verified']))
    require(sorted(epochs.values())==[13,8334],'recorded two verified environment epochs')
    require(len({r['configuration'] for r in u if flag(r['verified'])})==89 and len({r['subject_id'] for r in u if flag(r['verified'])})==94,'available-case coverage')
    prediction_rows=data['rq1_ivp_prediction_level_30208.csv'];unique(prediction_rows,['job_id','input_sha256'],'IVP predictions')
    predictions=collections.defaultdict(list);ivpjobs={r['job_id']:r for r in ivp}
    for r in prediction_rows:
        require(r['job_id'] in ivpjobs and ivpjobs[r['job_id']]['status']=='VERIFIED','IVP prediction FK');require(r['true_label'] in ('PASS','FAIL') and r['predicted_label'] in ('PASS','FAIL'),'IVP labels');predictions[r['job_id']].append(r)
    require(set(predictions)=={r['job_id'] for r in ivp if r['status']=='VERIFIED'},'IVP prediction coverage')
    for job,rr in predictions.items():close(Fraction(sum(x['true_label']==x['predicted_label'] for x in rr),len(rr)),number(ivpjobs[job]['accuracy']),'IVP prediction accuracy')
    return {'status':'PASS','scope':'Fresh saved-CSV integrity and arithmetic/accounting only; not raw-evidence verification or full reporting reproduction.','files_verified':len(manifest['files']),'csv_files':len(data),'planned_units':len(u),'verified_units':len(verified),'conditions':len(conditions),'zero_query_pairs':zero,'rq1_complete':{'seven':221,'ivp':88},'frozen_seven_undefined_f1':undefined7,'checks':{'numeric_and_identity_assertions':checks},'numerical_tolerance':{'relative':REL_TOL,'absolute':ABS_TOL,'source':'Original scripts/validate.py equal(); exact-rational signs for paired outcomes.'},'not_verified':['Raw prediction/trusted-call/clean-training evidence','Historical approval membership derivation','Raw training/validation separation','Dissertation alignment','Phase 3 regenerated numerical outputs and visual comparison']}

def validate_outputs(repo, output):
    """Compare generated outputs to compact immutable Phase 3 fingerprints."""
    inventory=json.loads((repo/'reproduction/comparison_inventory.json').read_text());results=[]
    for entry in inventory['artifacts']:
        p=output/entry['path'];require(p.resolve().is_relative_to(output.resolve()) and p.is_file(),('missing/unsafe generated output',entry['path']))
        method=entry['method'];actual=sha(p);r={'path':entry['path'],'method':method,'generated_sha256':actual,'reference_sha256':entry['sha256'],'binary_equal':actual==entry['sha256']}
        if method in ('exact_csv_bytes','exact_bytes','exact_png_bytes'):
            require(r['binary_equal'],('Exact reference bytes differ; restore external reference for investigation',entry['path']))
            if method=='exact_csv_bytes':
                with p.open(newline='') as f:n=sum(1 for _ in csv.DictReader(f))
                require(n==entry['records'],('reference row count',entry['path']));r['records']=n
        elif method=='cairo_pdf_logical_fingerprint':
            r['logical_sha256']=fingerprint(p.read_bytes());require(r['logical_sha256']==entry['logical_sha256'],('PDF logical objects differ; restored reference and visual review required',entry['path']))
        elif method=='scientific_report_section':
            text=p.read_text();part=text.split('## Evidence and populations',1)[1].split('## Saved-result validation and reproduction',1)[0].strip()
            r['scientific_section_sha256']=hashlib.sha256(part.encode()).hexdigest();require(r['scientific_section_sha256']==entry['scientific_section_sha256'],'Scientific report content differs')
        else:raise ValidationError('Unsupported reference comparison method: '+method)
        r['status']='PASS';results.append(r)
    return {'status':'PASS','scope':'Fresh exact CSV/PNG/caption, strict PDF logical-object and scientific-report-section comparisons against verified Phase 3 fingerprints. No raw evidence or private reference file was accessed.','artifact_count':len(results),'artifacts':results,'visual_review':'NOT_PERFORMED in this command; restored-reference visual comparison is a separate preparation/release check.','raw_evidence_validation':'NOT_PERFORMED','strictness':'Byte-exact CSV and PNG checks fail on any difference. No numerical tolerance is used to accept changed derived outputs.'}
def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--repo-root',type=Path,default=Path(__file__).resolve().parents[1]);args=ap.parse_args()
    try: print(json.dumps(validate(args.repo_root.resolve()),indent=2))
    except (ValidationError,OSError,KeyError,ValueError) as e: print('Saved-result validation failed: '+str(e),file=sys.stderr);return 1
    return 0
if __name__=='__main__':sys.exit(main())

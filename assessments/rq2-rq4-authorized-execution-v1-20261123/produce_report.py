"""Render audited measured-data tables/graphs. Never fits, queries sources or learns."""
import csv,json,hashlib,statistics
from collections import Counter,defaultdict
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
R=Path(__file__).resolve().parents[2];H=Path(__file__).resolve().parent
P=R/'assessments/rq2-rq4-finite-continuation-preparation-v1-20261123'
def read(p):return json.loads(Path(p).read_text())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
x=read(H/'TERMINAL_EVIDENCE_AUDIT.json');m=read(P/'ORDERED_CAMPAIGN_MANIFEST.json');valid=[u for u in x['units'] if u['independently_verified']]
figdir=H/'figures';figdir.mkdir(exist_ok=False)
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False,'savefig.dpi':180})
family_order=['Codeflaws','IntroClass Syllables','IntroClass Checksum','QuixBugs'];colors=dict(zip(family_order,['#2369bd','#209775','#d18b22','#9558a3']))
def save(fig,name):
 fig.tight_layout()
 for suffix in ['pdf','svg','png']:fig.savefig(figdir/(name+'.'+suffix),bbox_inches='tight')
 plt.close(fig)
fig,ax=plt.subplots(figsize=(7.6,4.4))
for fam in family_order:
 us=[u for u in valid if u['family']==fam];ax.scatter([100*u['rate'] for u in us],[u['metrics']['SISON']['detection']['f1'] for u in us],label=f'{fam} (n={len(us)})',alpha=.75,color=colors[fam],s=35)
ax.set(xlabel='Requested noise (%)',ylabel='Detection F1',ylim=(-.04,1.08),title='Prospective verified units: detection on known flips');ax.set_xticks([5,10,20]);ax.legend(fontsize=8,loc='best');save(fig,'01_detection_f1')
fig,ax=plt.subplots(figsize=(7.0,4.4))
for fam in family_order:
 us=[u for u in valid if u['family']==fam and u['queries']['SISON']>0]
 ax.scatter([u['corrected']['RND']/u['queries']['RND'] for u in us],[u['corrected']['SISON']/u['queries']['SISON'] for u in us],color=colors[fam],label=fam,alpha=.8)
ax.plot([0,1],[0,1],linestyle='--',color='#888888',linewidth=1);ax.set(xlabel='RND corrected labels per actual query',ylabel='SISON corrected labels per actual query',xlim=(-.04,1.04),ylim=(-.04,1.04),title='Equal actual query budgets, prospective verified units');ax.legend(fontsize=8);save(fig,'02_equal_query_yield')
fig,axes=plt.subplots(1,2,figsize=(10,4.0))
for baseline,ax in zip(['NC','RND'],axes):
 for fam in family_order:
  us=[u for u in valid if u['family']==fam]
  def acc(u,name):
   z=u['metrics'][name];return (z['recovery']['PASS']['tp']+z['recovery']['FAIL']['tp'])/z['validation_count']
  ax.scatter([u['metrics']['SISON']['validation_count'] for u in us],[acc(u,'SISON')-acc(u,baseline) for u in us],label=fam,color=colors[fam],alpha=.8)
 ax.axhline(0,color='#888888',linestyle='--',linewidth=1);ax.set(xlabel='Historical held-out input count',ylabel='SISON accuracy − '+baseline,title='Fixed OD versus '+baseline)
 if valid:ax.set_xscale('log')
axes[1].legend(fontsize=7);save(fig,'03_fixed_od_recovery')
fig,ax=plt.subplots(figsize=(7.6,4.4))
for fam in family_order:
 us=[u for u in valid if u['family']==fam]
 ax.scatter([u['worker_wall'] for u in us],[u['queries']['SISON'] for u in us],label=fam,color=colors[fam],alpha=.8)
ax.set(xlabel='Whole-worker wall time (seconds)',ylabel='Actual queries per method',title='Observed query cost and computational runtime')
if valid:ax.set_xscale('log')
ax.legend(fontsize=8);save(fig,'04_computation_query_cost')
stages=[s['name'] for s in m['stages']];planned=[s['unit_count'] for s in m['stages']];verified=[sum(u['stage']==s and u['independently_verified'] for u in x['units']) for s in stages];failed=[sum(u['stage']==s and u['status']!='COMPLETED' for u in x['units']) for s in stages]
fig,ax=plt.subplots(figsize=(8,4.4));positions=range(3)
ax.bar(positions,verified,label='Independently verified',color='#20896b');ax.bar(positions,failed,bottom=verified,label='Failed/incomplete',color='#bc4749');ax.bar(positions,[p-v-f for p,v,f in zip(planned,verified,failed)],bottom=[v+f for v,f in zip(verified,failed)],label='Unstarted',color='#dddddd')
ax.set_xticks(list(positions),['Matched 36','Configuration breadth 101','Repeated noise 202/303'],rotation=10);ax.set(ylabel='Planned experimental units',title='Exact authorized denominator and terminal attrition');ax.legend(fontsize=8);save(fig,'05_campaign_accounting')
# Configuration-first means and paired contrasts (no inference or imputation).
unitrows=[];profiles=[];overlap=[];byconfig=defaultdict(list)
for u in valid:
 folder=Path(next(v['output'] for v in m['units'] if v['unit_id']==u['unit_id']));result=read(folder/'result.json');raw=read(folder/'raw_evidence_bundle.json');profile=read(folder/'profile_summary.json')
 q=u['queries']['SISON'];d=u['metrics']['SISON']['detection'];row=dict(unit_id=u['unit_id'],configuration=result['configuration'],family=u['family'],subject_id=u['subject_id'],rate=u['rate'],seed=u['seed'],tp=u['tp'],fp=u['fp'],fn=u['fn'],precision=d['precision'],recall=d['recall'],f1=d['f1'],queries_each=q,SISON_corrected=u['corrected']['SISON'],RND_corrected=u['corrected']['RND'],SISON_yield=u['corrected']['SISON']/q if q else None,RND_yield=u['corrected']['RND']/q if q else None)
 for name in ['NC','RND','SISON','FULL']:
  z=u['metrics'][name];row[name+'_accuracy']=(z['recovery']['PASS']['tp']+z['recovery']['FAIL']['tp'])/z['validation_count'];row[name+'_FAIL_f1']=z['recovery']['FAIL']['f1']
 row['yield_difference']=row['SISON_yield']-row['RND_yield'] if q else None
 for name in ['NC','RND']:row['SISON_minus_'+name+'_accuracy']=row['SISON_accuracy']-row[name+'_accuracy']
 unitrows.append(row);profiles.append(dict(unit_id=u['unit_id'],worker_wall=u['worker_wall'],SISON_phase=profile['phase_seconds'].get('SISON'),RND_phase=profile['phase_seconds'].get('RND'),OD_build=profile['phase_seconds'].get('EVALUATION_OD_BUILD')))
 byconfig[row['configuration']].append(dict(unit_id=u['unit_id'],rate=u['rate'],seed=u['seed'],flips={tuple(v['input']) for v in raw['corruption_manifest']['selected']}))
for config,us in byconfig.items():
 for i,a in enumerate(us):
  for b in us[i+1:]:overlap.append(dict(configuration=config,unit_a=a['unit_id'],unit_b=b['unit_id'],same_base_seed=a['seed']==b['seed'],rate_a=a['rate'],rate_b=b['rate'],selected_overlap=len(a['flips']&b['flips']),same_flip_count=len(a['flips'])==len(b['flips']),identical_flip_set=a['flips']==b['flips'],one_set_nested=a['flips']<=b['flips'] or b['flips']<=a['flips']))
def csvout(name,rows):
 if not rows:return
 with (H/name).open('x',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
csvout('PROSPECTIVE_PAIRED_MEASUREMENTS.csv',unitrows);csvout('PHASE_RUNTIME.csv',profiles);csvout('NOISE_OVERLAP_AND_ALIASES.csv',overlap)
winloss={}
for baseline in ['NC','RND']:
 counts=Counter('IMPROVEMENT' if r['SISON_accuracy']>r[baseline+'_accuracy'] else 'REGRESSION' if r['SISON_accuracy']<r[baseline+'_accuracy'] else 'TIE' for r in unitrows);winloss[baseline]=dict(counts)
familyrows=[]
for fam in family_order:
 us=[r for r in unitrows if r['family']==fam];familyrows.append(dict(family=fam,complete_units=len(us),distinct_configurations=len({r['configuration'] for r in us}),distinct_subjects=len({r['subject_id'] for r in us})))
csvout('ACTUAL_FAMILY_COVERAGE.csv',familyrows)
agg=x['aggregate_new_verified_descriptive'];q=agg['queries_each'];sy=agg['SISON_corrected']/q if q else None;ry=agg['RND_corrected']/q if q else None
head=f'''# Authorized RQ2–RQ4 continuation: actual terminal results

**Campaign terminal: {x['campaign_terminal']['status']}.** Of 797 authorized new units, {x['attempted_units']} were attempted, {x['independently_verified_complete_units']} completed and passed independent verification, and {x['unstarted_units']} were unstarted. Terminal counts: `{json.dumps(x['terminal_counts'],sort_keys=True)}`. Stage0 passed its five synthetic checks. No retry or substitution was made. RQ1, independent-validation collection/evaluation and OG recovery were not executed.

The prior 13 verified fixed-evidence units are preserved separately. Current campaign totals are {x['total_fixed_units_executed']} executed and {x['total_fixed_units_verified']} verified. All numbers here are traceable to [TERMINAL_EVIDENCE_AUDIT.json](TERMINAL_EVIDENCE_AUDIT.json), raw completion/artifact hashes and the exact bound manifest. The audit checks every new completion artifact and saved verifier receipt and independently tallies corruption/detection, correction and trusted-call events; it does not rerun learning or source programs.

## Detection and actual-query correction

Across the **new verified observations only**, descriptive totals are TP={agg['tp']}, FP={agg['fp']}, FN={agg['fn']}. Actual trusted queries total {q} for each method. SISON corrected {agg['SISON_corrected']} originally flipped labels, RND {agg['RND_corrected']}; summed descriptive correction yields are {sy!r} and {ry!r}. These sums are not a population estimator. Detected flips and corrected flips remain different stages. Unit-level and direction-specific metrics/support are in the measured tables; undefined values remain null.

![Detection](figures/01_detection_f1.png)

![Equal-query yields](figures/02_equal_query_yield.png)

## Fixed-OD recovery and computational costs

Prospective accuracy comparisons, SISON versus NC: `{json.dumps(winloss['NC'],sort_keys=True)}`; versus RND: `{json.dumps(winloss['RND'],sort_keys=True)}`. Ties concern accuracy, not necessarily identical predictions. All-condition FAIL/PASS precision/recall/F1 and validation support remain in the condition table. FULL is an offline clean-label reference and is not assumed to dominate. Historical 3–4-input held-outs support only their fixed-split comparisons; additional seeds do not create independent validation inputs. These measurements do not establish complete grammar/DFA OG recovery.

![Fixed OD](figures/03_fixed_od_recovery.png)

Runtime and query-efficiency are distinct costs. Whole-worker wall time and SISON/RND phase timings are retained separately; condition times include evaluation work. The graphs below show observed data only, without inference, projections or missing outcomes encoded as zero.

![Costs](figures/04_computation_query_cost.png)

![Accounting](figures/05_campaign_accounting.png)

## Scientific completion and limitations

This report accounts for the actual authorized finite execution, including negative, failed or missing outcomes. It does not infer that all 797 cells completed merely because authorization covered them. Configuration/rate summaries and the original matched stratum remain distinguishable; the prior FIRST and historical12 cells are not pooled into these prospective totals. Repeated seeds are repeated observations of a program, not independent programs. The supplemental 810-cell analytical panel is historical-plus-prospective and must be labelled accordingly.

Any first-failure stop limits configuration/family/rate coverage. Therefore an incompletely attempted census cannot establish a complete-corpus effectiveness conclusion. Preserve archive selection, repeated configurations/seeds, synthetic finite-rounded noise and direction imbalance, actual-query-matched random comparison, computation overhead, shared-deadline attrition, known pilot selection and environment epochs, and weak historical validation support. No new p-value, confidence interval, power claim, imputation or favorable-result threshold is introduced. Broad unseen-input OD recovery still needs the separately prepared independent-validation study; OG restoration remains excluded.

Operational RQ2 supplies descriptive noisy-label detection; operational RQ3 supplies actual-query efficiency; operational RQ4 supplies fixed-OD recovery. Original proposal numbering concerned methods review, adaptation, and query prioritization respectively; the dissertation must retain that crosswalk and its methods/adaptation narrative. RQ1 remains the separate completed native experiment.
'''
(H/'RQ2_RQ4_ACTUAL_TERMINAL_REPORT.md').write_text(head)
(H/'MEASURED_ANALYSIS_SUMMARY.json').write_text(json.dumps(dict(aggregate=agg,correction_yields=dict(SISON=sy,RND=ry),accuracy_gain_tie_regression=winloss,actual_family_coverage=familyrows,figures_generated=5,confidence_intervals_or_tests=False,scientific_scope='New verified fixed-evidence observations only; no population/OG recovery claim'),indent=2,sort_keys=True)+'\n')
print('Measured terminal report, tables and five PDF/SVG/PNG figures produced.')

#!/usr/bin/env python3
"""Separate original primary analysis and post-hoc retry sensitivity; no policy changes."""
from pathlib import Path
from collections import Counter,defaultdict
import csv,json,statistics,sys
from string_isonoise.stage4.common import atomic,digest,now
from string_isonoise.io import read_json
ROOT=Path(__file__).resolve().parents[2];BASE=ROOT/'results/stage5/g2f600';OUT=BASE/'uncapped-recovery';ORIGINAL=BASE/'uncapped-pilot-experiment'
def read(p):return read_json(Path(p))
def key(r):return (r['subject'],r['seed'],r['rate'])
def mean(values):return statistics.mean(values) if values else None

def summarize(rows):
    valid=[r for r in rows if r['outcome']=='completed'];n=len(valid)
    result=dict(required=len(rows),completed=n,failures=len(rows)-n,outcomes=dict(Counter(r['outcome'] for r in rows)),metric_denominator=n,mean_definition='Arithmetic mean of per-unit metrics among successful units only; descriptive if incomplete',eligible=len(rows)==108 and n==108)
    if not valid:return result
    avg=lambda fn:mean([fn(r) for r in valid])
    result.update(precision=avg(lambda r:r['detection']['precision']),recall=avg(lambda r:r['detection']['recall']),f1=avg(lambda r:r['detection']['f1']),runtime_seconds=avg(lambda r:r['runtime_seconds']),sison_queries=avg(lambda r:r['query']['SISON']['trusted_relabelling_queries']),random_queries=avg(lambda r:r['query']['RND']['trusted_relabelling_queries']),sison_corrections=avg(lambda r:r['query']['SISON']['confirmed_noisy_labels']),random_corrections=avg(lambda r:r['query']['RND']['confirmed_noisy_labels']),sison_corrections_per_query=avg(lambda r:r['query']['SISON']['noisy_labels_per_query']),random_corrections_per_query=avg(lambda r:r['query']['RND']['noisy_labels_per_query']),recovery={m:avg(lambda r:r['recovery'][m]['accuracy']) for m in ['NC','RND','SISON','FULL']},recovery_class_f1={m:{label:avg(lambda r:r['recovery'][m][label]['f1']) for label in ['Pass','Fail']} for m in ['NC','RND','SISON','FULL']})
    result['sison_minus_random_accuracy']=result['recovery']['SISON']-result['recovery']['RND']
    result['query_effort_total']={m:sum(r['query'][m]['trusted_relabelling_queries'] for r in valid) for m in ['SISON','RND']}
    result['corrections_total']={m:sum(r['query'][m]['confirmed_noisy_labels'] for r in valid) for m in ['SISON','RND']}
    result['aggregate_corrections_per_query']={m:result['corrections_total'][m]/result['query_effort_total'][m] if result['query_effort_total'][m] else 0 for m in ['SISON','RND']}
    result['sison_minus_random_corrections']=result['sison_corrections']-result['random_corrections']
    groups=defaultdict(lambda:defaultdict(list))
    for r in valid:groups[r['group']][r['subject']].append(r['detection']['f1'])
    result['descriptive_equal_group_f1']=mean([mean([mean(v) for v in subjects.values()]) for subjects in groups.values()])
    result['groups_observed']=len(groups)
    # Pooled counts reported separately, never used as the mean-F1 selector.
    tp=sum(r['detection']['tp'] for r in valid);fp=sum(r['detection']['fp'] for r in valid);fn=sum(r['detection']['fn'] for r in valid)
    result['pooled_confusion']=dict(tp=tp,fp=fp,fn=fn,f1=2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else 0)
    return result

def select(candidates):
    eligible=[r for r in candidates if r['eligible']]
    if not eligible:return dict(status='NO_FEASIBLE_PARAMETER_CANDIDATE',eligible=[],near_ties=[],selected=[])
    best=max(r['f1'] for r in eligible);near=[r for r in eligible if best-r['f1']<=.01];q=min(r['sison_queries'] for r in near);winners=[r for r in near if r['sison_queries']==q]
    pair=lambda r:dict(N=r['N'],D=r['D'])
    return dict(status='unique_winner' if len(winners)==1 else 'unresolved_tie',best_mean_f1=best,eligible=[pair(r) for r in eligible],near_ties=[pair(r) for r in near],selected=[pair(r) for r in winners],minimum_near_tie_queries=q)

def analyse(rows):
    grouped=defaultdict(list)
    for r in rows:grouped[(r['N'],r['D'])].append(r)
    assert len(rows)==2700 and len(grouped)==25 and all(len(v)==108 and len({key(r) for r in v})==108 for v in grouped.values())
    common=set.intersection(*[{key(r) for r in v if r['outcome']=='completed'} for v in grouped.values()])
    candidates=[];matched=[];subgroups=[];paired_baseline=[]
    reference={key(r):r for r in grouped[(10,0)] if r['outcome']=='completed'}
    for (N,D),v in sorted(grouped.items()):
        candidates.append(dict(N=N,D=D,**summarize(v)))
        matched.append(dict(N=N,D=D,**summarize([r for r in v if key(r) in common])))
        for field in ['subject','group','rate','benchmark']:
            partitions=defaultdict(list)
            for r in v:partitions[r[field]].append(r)
            for name,part in partitions.items():subgroups.append(dict(N=N,D=D,dimension=field,value=name,**summarize(part)))
        pairs=[(r,reference[key(r)]) for r in v if r['outcome']=='completed' and key(r) in reference]
        paired_baseline.append(dict(N=N,D=D,matched_units=len(pairs),mean_f1_difference=mean([a['detection']['f1']-b['detection']['f1'] for a,b in pairs]),mean_query_difference=mean([a['query']['SISON']['trusted_relabelling_queries']-b['query']['SISON']['trusted_relabelling_queries'] for a,b in pairs])))
    return dict(candidates=candidates,selection=select(candidates),common_successful_keys=[list(k) for k in sorted(common)],common_units_per_configuration=len(common),common_matched=matched,subgroups=subgroups,paired_against_N10_D0=paired_baseline,missing_data_policy='No imputation. Available-case means descriptive; common-key and pairwise comparisons preserve subject/rate/seed. Strict eligibility requires complete 108-unit grid.')

def enrich(rows):
    accepted=read(BASE/'corpus-report/clean-accepted-subjects.json')['subjects'];mapping={r['benchmark']+':'+r['subject_id']:r for r in accepted if r['allocation']=='development'}
    assert len(mapping)==12 and len({r['group_id'] for r in mapping.values()})==7
    result=[]
    for row in rows:
        assert row['subject'] in mapping
        result.append({**row,'group':mapping[row['subject']]['group_id'],'benchmark':mapping[row['subject']]['benchmark'],'original_id':Path(row['unit']).name})
    return result

def combined_rows(original,retries):
    mapping={r['original_id']:r for r in retries};failed={r['original_id'] for r in original if r['outcome']!='completed'}
    assert len(mapping)==len(retries)==len(failed)==129 and set(mapping)==failed
    result=[]
    for row in original:
        retry=mapping.get(row['original_id'])
        if retry and retry['outcome']=='completed':
            result.append({**row,**retry,'original_id':row['original_id'],'original_outcome':row['outcome'],'observation_attempt':1,'recovered_by_retry':True})
        else:result.append({**row,'original_outcome':row['outcome'],'retry_outcome':retry['outcome'] if retry else None,'observation_attempt':0,'recovered_by_retry':False})
    return result

def table(data):
    lines=['| N | D | Complete | Eligible | Precision | Recall | F1 | QR | SISON−RND accuracy |','|---|---|---|---|---|---|---|---|---|']
    for r in data['candidates']:
        f=lambda k:f'{r[k]:.5f}' if r.get(k) is not None else '—'
        lines.append(f'|{r["N"]}|{r["D"]}|{r["completed"]}/108|{r["eligible"]}|{f("precision")}|{f("recall")}|{f("f1")}|{f("sison_queries")}|{f("sison_minus_random_accuracy")}|')
    return '\n'.join(lines)

def main():
    audit=read(OUT/'original-independent-audit.json');assert audit['verdict']=='PASS' and audit['planned']==audit['checked']==2700
    original=enrich(audit['rows']);a=analyse(original)
    automatic=read(ORIGINAL/'summaries/parameters.json')['selection'];assert a['selection']['status']==automatic['status']
    assert {(r['N'],r['D']) for r in a['selection']['selected']}=={(r['N'],r['D']) for r in automatic['tied']}
    atomic(OUT/'analysis-A-original.json',dict(recorded=now(),audit_sha256=digest(OUT/'original-independent-audit.json'),analysis='A: original first-attempt primary analysis',**a))
    b=None;retryaudit=None;combined=None
    if (OUT/'retry-independent-audit.json').exists():
        retryaudit=read(OUT/'retry-independent-audit.json');assert retryaudit['verdict']=='PASS' and retryaudit['checked']==129
        combined=combined_rows(original,retryaudit['rows']);b=analyse(combined)
        atomic(OUT/'retry-inclusive-observations.json',combined)
        atomic(OUT/'analysis-B-retry-sensitivity.json',dict(recorded=now(),audit_sha256=digest(OUT/'retry-independent-audit.json'),analysis='B: post-hoc one-retry sensitivity; not primary selection authority',**b))
    failures=Counter((r['N'],r['D'],r['outcome']) for r in original if r['outcome']!='completed')
    comparison=[]
    for i,r in enumerate(a['candidates']):
        q=b['candidates'][i] if b else None
        comparison.append(dict(N=r['N'],D=r['D'],original_completed=r['completed'],original_oracle_timeouts=failures[(r['N'],r['D'],'OracleExecutionTimeout')],original_whole_timeouts=failures[(r['N'],r['D'],'timeout')],successful_retries=q['completed']-r['completed'] if q else None,remaining_failures=q['failures'] if q else None,original=r,retry_inclusive=q))
    atomic(OUT/'configuration-comparison.json',comparison)
    flat=[]
    for row in comparison:
        f={k:v for k,v in row.items() if k not in ['original','retry_inclusive']}
        for label in ['original','retry_inclusive']:
            if row[label]:
                for k,v in row[label].items():
                    if isinstance(v,(int,float,bool,str)) or v is None:f[label+'_'+k]=v
                for method,v in row[label].get('recovery',{}).items():f[label+'_recovery_'+method]=v
        flat.append(f)
    fields=list(dict.fromkeys(k for r in flat for k in r))
    with (OUT/'configuration-comparison.csv').open('w') as stream:
        writer=csv.DictWriter(stream,fieldnames=fields);writer.writeheader();writer.writerows(flat)
    agree=bool(b and a['selection']['selected']==b['selection']['selected'])
    decision=dict(recorded=now(),original_primary=a['selection'],retry_sensitivity=b['selection'] if b else None,agree=agree if b else None,original_freeze_permitted=a['selection']['status']=='unique_winner',retry_primary_adoption_requires_explicit_researcher_decision=True,parameter_freeze='NOT_CREATED_DURING_DIAGNOSTIC_RETRIES',recommendation='Retain original policy result as the primary protocol-compliant result; treat retry-inclusive and incomplete positive-D comparisons as sensitivity/exploratory evidence. Do not adopt a different primary basis without approval.',limitations='Eligibility selects completion reliability as well as detection quality; sole eligibility is not evidence of global F1 optimality.')
    if b and (BASE/'uncapped-pilot-retry-once/completion.json').exists() and a['selection']['status']=='unique_winner':
        from string_isonoise.experiment.runner import fingerprint,source_identity,check_frozen
        import yaml
        candidate=read(ORIGINAL/'candidate_parameters.json');winner=a['selection']['selected'][0]
        assert candidate['status']=='provisional_unique_pilot_winner' and all(candidate['parameters'][k]==winner[k] for k in ['N','D'])
        assert candidate['source_sha256']==source_identity()
        summary=read(ORIGINAL/'summaries/parameters.json');manifest=read(ORIGINAL/'manifest.json')
        assert candidate['summary_sha256']==fingerprint(summary) and candidate['manifest_sha256']==fingerprint(manifest)
        frozen={**candidate,'status':'frozen_unique_pilot_winner'};folder=OUT/'original-primary-freeze'
        for dest,value in [(folder/'frozen_parameters.json',frozen),(folder/'manifest.json',manifest),(folder/'summaries/parameters.json',summary)]:
            if dest.exists():assert read(dest)==value
            else:atomic(dest,value)
        subjects=yaml.safe_load((ROOT/'config/subjects_stage5_g2f600_pilot.yaml').read_text())
        check_frozen(subjects,dict(**frozen['parameters'],frozen_parameters=str(folder/'frozen_parameters.json')))
        freeze_receipt=dict(scope='ORIGINAL_FIRST_ATTEMPT_PRIMARY_SELECTION_ONLY',parameters=winner,frozen_sha256=digest(folder/'frozen_parameters.json'),source_sha256=source_identity(),original_audit_sha256=digest(OUT/'original-independent-audit.json'),retry_audit_sha256=digest(OUT/'retry-independent-audit.json'),original_protocol_sha256=digest(BASE/'uncapped-pilot-preparation/protocol-receipt.json'),retry_primary_adopted=False,final_seeds=None,final_repetitions=None,stage6_executed=False)
        if (folder/'acceptance-receipt.json').exists():assert read(folder/'acceptance-receipt.json')==freeze_receipt
        else:atomic(folder/'acceptance-receipt.json',freeze_receipt)
        decision['parameter_freeze']='ORIGINAL_PRIMARY_ONLY_VERIFIED';decision['frozen_artifact']=str(folder/'frozen_parameters.json');decision['frozen_sha256']=freeze_receipt['frozen_sha256']
    atomic(OUT/'selection-decision.json',decision)
    diagnosis=read(OUT/'timeout-diagnosis.json') if (OUT/'timeout-diagnosis.json').exists() else None
    status='ORIGINAL_AUDIT_COMPLETE_RETRIES_PENDING' if not b else 'ANALYSES_AUDITED_FINAL_REGRESSION_PENDING' if not (BASE/'uncapped-pilot-retry-once/completion.json').exists() else 'ANALYTICALLY_COMPLETE_PRIMARY_SELECTION_READY'
    lines=['# Stage 5 uncapped pilot: original audit and one-retry sensitivity','',f'**{status}**. Generated {now()}.','',
    '## Evidence and audit repair','',
    'All original 2,700 settings/receipt identities and artifact hashes were verified before any modification. The original tree, plan, noise manifests, logs and progress remain preserved. preservation.json records their SHA-256 inventory. The auditor reused `expected` for both an integer count and NoiseManifest; final JSON serialization failed. Distinct `expected_units` and `expected_manifest` names fix this without changing scientific execution. A regression test exercises the complete 2,700-row final serialization path with a non-serializable mock manifest. Original and corrected auditor identities are recorded; all new analysis is under uncapped-recovery.','',
    f'Original independent audit: **PASS**, 2,700 terminal outcomes, `{json.dumps(audit["outcomes"],sort_keys=True)}`. This is artifact/trace reconstruction and fresh fixed-tree recovery evaluation, not a claim to rerun every benchmark executable. Source `{audit["source_sha256"]}`; original protocol `{read(OUT/"original-inventory.json")["protocol_sha256"]}`.','',
    '## Analysis A — unchanged original primary results','',table(a),'',
    f'Original selection: `{json.dumps(a["selection"],sort_keys=True)}`. Available-case means for incomplete configurations are descriptive and do not qualify for selection. Across all 25 configurations, {a["common_units_per_configuration"]}/108 subject/rate/seed keys succeeded everywhere; analysis-A-original.json includes their matched results and pairwise matched differences against N10/D0.','',
    'The frozen rule requires 108/108 successes, mean per-unit F1, an absolute 0.01 near-tie band, then fewer mean actual SISON queries. D=0 is valid under score>D and is neither removed nor penalized. Original numeric ISONOISE N20/D15 is a reference point, not a prescribed optimum for strings.','']
    if diagnosis:
        lines+=['## Timeout diagnosis','',f'Distribution: `{json.dumps(diagnosis["distribution"],sort_keys=True)}`.','',
        'All 48 whole-unit records show the original 600-second watchdog and SIGKILL termination. Empty logs cannot identify the exact active operation. Saved validation/method-artifact boundaries narrow the phase where possible; attributing failures to disagreement, correction count or system load remains a hypothesis without phase telemetry. Python oracle watchdogs include spawned-child startup, so tiny finite-input timeouts do not establish infinite execution. Recursive LCS has expensive branching behavior; the diagnostic report retains every input, role, membership, elapsed time and bounded one-call probe. Probe outcomes are not substituted into experimental results.','',f'Direct diagnostic probe outcomes: `{dict(Counter(r["outcome"] for r in diagnosis["single_input_probes"]))}`.']
    lines+=['','## Analysis B — post-hoc one-retry sensitivity','',
    'The current researcher instruction authorizes one separately identified retry of every originally unsuccessful unit. Original successes are never retried. Only unit_output changes; scientific settings, source, noise streams, validation data and 600/2/2 safeguards remain identical. Verified retry successes may replace failed observations only in this explicitly post-hoc sensitivity analysis. Failed retries remain failures.']
    if b:
        lines+=['',f'Retry audit **PASS**: `{json.dumps(retryaudit["outcomes"],sort_keys=True)}` across exactly 129 attempts.','',table(b),'',f'Sensitivity selection: `{json.dumps(b["selection"],sort_keys=True)}`. Agreement with original: {agree}. Common successful keys: {b["common_units_per_configuration"]}/108.']
    else:lines+=['','Retries are pending or active; no recovery counts or sensitivity winner are inferred.']
    lines+=['','## Metrics, fairness and interpretation','',
    'configuration-comparison.json/CSV contains all 25 configurations, explicit success denominators, original timeout counts, recovered units, remaining failures, precision/recall/F1, SISON/RND QR, corrections and corrections per query, NC/RND/SISON/FULL recovery accuracy and SISON-minus-RND recovery. Per-class recovery F1 is included in the JSON. Means are per-unit, not pooled confusion F1; separately labelled pooled confusion is never the selector. Query-matched Random uses exactly observed SISON QR, so mean query counts must agree. Better correction prioritization need not improve held-out oracle accuracy. FULL is the ideal clean reference, not zero human effort.','',
    'Subject/rate/benchmark/group tables and equal-weight group sensitivity are in each analysis JSON. Common-key comparisons avoid differing success subsets, but remain conditioned on success and exclude difficult cases; they do not replace the balanced primary design. Pairwise comparisons retain exact subject/rate/seed pairing. No p-values or inferential independence claims are made for the 12 subjects in seven related groups. Five four-input eligible pools realize one flip (25%) at every requested rate.','',
    '## Selection and scope','',
    'The protocol-compliant original winner, if unique, can be justified as the result of the declared completion/F1/query rule. It is not proof of a globally optimal threshold. Adopting retry-inclusive results as the primary selection, relaxing eligibility or changing tie rules requires a separate explicit researcher decision. selection-decision.json records both results without silently changing policy. A final freeze is permitted only after all retries, audits and regression are complete, and binds the original first-attempt primary rule only. The current freeze status is recorded in selection-decision.json.','',
    'Stage 4, clean screening, the 12-development/44-reserved-final allocation, original repositories and core algorithms remain unchanged. No reserved-final noisy experiment, Stage 6 or RQ1 is run. Final seeds/repetitions and Stage 6 execution authorization remain later decisions.','',
    '## Reproduction','', '```bash','.venv/bin/python tools/stage5/recover_uncapped_pilot.py run','```','',
    'Run only when no retry supervisor is active. Locks prevent duplicate supervision. Verified terminal retry receipts are reused; unreceipted partial attempts stop for explicit recovery and are not silently repeated. The original workflow is not a retry command and must not be used here.']
    for label,data in [('Original',a),('Retry-inclusive',b)]:
        if not data:continue
        best=max(data['candidates'],key=lambda r:r.get('f1',-1));matched=max(data['common_matched'],key=lambda r:r.get('f1',-1));least=min(data['candidates'],key=lambda r:r.get('sison_queries',float('inf')));lit=next(r for r in data['candidates'] if (r['N'],r['D'])==(20,15))
        lines+=['',f'## {label}: measured interpretation','',f'Finding: highest available-case mean F1 is N={best["N"]}, D={best["D"]}, F1={best["f1"]:.6f}, based on {best["completed"]}/108 successful units. This is not automatically eligible. On the common {data["common_units_per_configuration"]}-key subset, the highest F1 is N={matched["N"]}, D={matched["D"]}, F1={matched["f1"]:.6f}.', '',f'Finding: fewest available-case mean queries is N={least["N"]}, D={least["D"]}: {least["sison_queries"]:.6f}, on {least["completed"]} successful units. Query reduction alone is not the selection objective.', '',f'Literature reference N20/D15: {lit["completed"]}/108, precision {lit["precision"]:.6f}, recall {lit["recall"]:.6f}, F1 {lit["f1"]:.6f}, mean QR {lit["sison_queries"]:.6f}; recovery NC/RND/SISON/FULL={lit["recovery"]}. Eligibility={lit["eligible"]}.', '', 'Interpretation: threshold comparisons should use matched rows because available-case populations differ. Changing D also changes correction trajectories and subsequent suspicion; monotonic improvement is not guaranteed. Higher N increases disagreement work but the data do not establish a universal N effect. Future investigation of timing variability or a revised eligibility rule requires a separate declared protocol.']
        for winner in data['selection']['selected']:
            r=next(r for r in data['candidates'] if (r['N'],r['D'])==(winner['N'],winner['D']))
            lines+=['',f'Protocol-rule candidate {winner}: precision {r["precision"]:.6f}, recall {r["recall"]:.6f}, F1 {r["f1"]:.6f}; SISON and RND mean queries {r["sison_queries"]:.6f}/{r["random_queries"]:.6f}; mean corrections {r["sison_corrections"]:.6f}/{r["random_corrections"]:.6f}; mean per-unit corrections/query {r["sison_corrections_per_query"]:.6f}/{r["random_corrections_per_query"]:.6f}; recovery {r["recovery"]}; paired SISON−RND accuracy {r["sison_minus_random_accuracy"]:.6f}. These are descriptive development results, not final-subject performance or a significance test.']
    report='\n'.join(lines)+'\n';(ROOT/'docs/STAGE5_UNCAPPED_RECOVERY_AUDIT.md').write_text(report)
    (ROOT/'docs/STAGE5_G2F600_PILOT_FINAL_AUDIT.md').write_text(report)
    atomic(OUT/'status.json',dict(status=status,recorded=now(),original_outcomes=audit['outcomes'],retry_outcomes=retryaudit['outcomes'] if retryaudit else None,primary_selection=a['selection'],sensitivity_selection=b['selection'] if b else None,stage6_executed=False,rq1_executed=False))
    for name,title,artifact in [('ORIGINAL_AUDIT','Original 2,700-unit audit','original-independent-audit.json'),('TIMEOUT_DIAGNOSIS','Timeout diagnosis','timeout-diagnosis.json'),('RETRY_AUDIT','One-retry audit','retry-independent-audit.json'),('ND_COMPARISON','Original and retry-inclusive N/D comparison','configuration-comparison.json'),('SELECTION_DECISION','Primary and sensitivity selection decision','selection-decision.json')]:
        path=OUT/artifact
        text=f'# {title}\n\nGenerated {now()}. Status: {status}.\n\nSee [the complete generated interpretation](STAGE5_UNCAPPED_RECOVERY_AUDIT.md).\n\n'
        text+=f'Machine evidence: [{artifact}](../results/stage5/g2f600/uncapped-recovery/{artifact}); SHA256 `{digest(path)}`.\n' if path.exists() else 'Evidence pending; no outcome or successful audit is asserted.\n'
        (ROOT/f'docs/STAGE5_UNCAPPED_{name}.md').write_text(text)
    print(status,a['selection'],b['selection'] if b else 'retry pending',flush=True)
if __name__=='__main__':main()

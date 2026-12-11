#!/usr/bin/env python3
"""Write an evidence-linked dissertation report from executed R outputs."""
import csv,json,collections
from pathlib import Path
import argparse
_ap=argparse.ArgumentParser(description='Mode A report from freshly generated tables; saved CSV validation only.')
_ap.add_argument('output',type=Path)
OUT=_ap.parse_args().output.resolve()
assert (OUT/'provenance/MODE_A_RUN.json').is_file(), 'Output must be a fresh Mode A run directory'
assert json.loads((OUT/'provenance/MODE_A_RUN.json').read_text())['kind']=='MODE_A_SAVED_RESULTS'
def rows(p):return list(csv.DictReader((OUT/p).open()))
def flag(x):return x in ['True','TRUE']
def fmt(x,percent=False):return 'undefined' if x in ['',None] else f'{float(x)*100:.3f}%' if percent else f'{float(x):.4f}'
def pp(x):return 'undefined' if x in ['',None] else f'{float(x)*100:.3f} pp'
def metric_fmt(metric,x):
    percent=not any(t in metric for t in ['corrected_noisy','actual_queries'])
    return pp(x) if metric.startswith('delta.') and percent else fmt(x,percent)
def table(headers,data):return '\n'.join(['| '+' | '.join(headers)+' |','| '+' | '.join(['---']*len(headers))+' |',*['| '+' | '.join(map(str,r))+' |' for r in data]])
def main():
    u=rows('data/units.csv');O=rows('tables/overall_metric_summary.csv');F=rows('tables/family_metric_summary.csv');r1=rows('tables/rq1_paired_summary.csv');figs=rows('tables/figure_manifest.csv');validation=json.loads((OUT/'validation/SAVED_INPUT_VALIDATION.json').read_text());drift=json.loads((OUT/'provenance/historical_environment_drift.json').read_text())
    assert validation['status']=='PASS'
    primary=[r for r in O if r['population']=='prospective_representative' and r['aggregation']=='equal_configuration']
    lookup={(r['metric'],float(r['rate'])):r for r in primary}
    selected=['rq2.OVERALL.precision','rq2.OVERALL.recall','rq2.OVERALL.f1','condition.SISON.corrected_noisy','condition.RND.corrected_noisy','condition.SISON.actual_queries','condition.RND.actual_queries','condition.SISON.corrected_per_query','condition.RND.corrected_per_query','delta.SISON-RND.corrected_noisy','delta.SISON-RND.corrected_per_query','condition.NC.accuracy','condition.RND.accuracy','condition.SISON.accuracy','condition.FULL.accuracy','delta.SISON-NC.accuracy','delta.SISON-RND.accuracy','delta.FULL-NC.accuracy','delta.SISON-NC.fail_f1','delta.SISON-RND.fail_f1']
    numerical=table(['Metric','5%','10%','20%'],[[m,*[metric_fmt(m,lookup[m,rate]['mean']) for rate in [.05,.1,.2]]] for m in selected])
    # Compact publication table; complete denominator-rich forms remain in tables/.
    with (OUT/'tables/publication_primary_summary.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,list(primary[0]));w.writeheader();w.writerows(r for r in primary if r['metric'] in selected)
    pop=[]
    for name in ['combined_all_subjects','prospective_all_subjects','combined_representative','prospective_representative']:
        z=[r for r in u if ('prospective' not in name or flag(r['prospective'])) and ('representative' not in name or flag(r['configuration_representative']))]
        pop.append([name,len(z),sum(flag(r['verified']) for r in z),len({r['configuration'] for r in z}),len({r['configuration'] for r in z if flag(r['verified'])})])
    r1text=table(['Study / subject','Noise','Complete / planned','Mean accuracy change','Missing-pair mean bounds'],[[r['study']+' / '+r['alias'],f"{100*float(r['rate']):g}%",r['n']+'/'+r['planned_pairs'],pp(r['mean']),pp(r['missing_bound_low'])+' to '+pp(r['missing_bound_high'])] for r in r1])
    familytext=table(['Family','Noise','Detection F1','SISON − RND corrections/query','SISON − NC accuracy'],[[family,f'{rate*100:g}%',*[metric_fmt(m,next(r['mean'] for r in F if r['population']=='prospective_representative' and r['family']==family and float(r['rate'])==rate and r['metric']==m)) for m in ['rq2.OVERALL.f1','delta.SISON-RND.corrected_per_query','delta.SISON-NC.accuracy']]] for family in sorted({r['family'] for r in u}) for rate in [.05,.1,.2]])
    captions='\n\n'.join(f"**Figure {i+1}: {r['figure']}**\n\n{r['caption']}\n\n[PDF](figures/{r['figure']}.pdf) · [PNG](figures/{r['figure']}.png) · [plotted data]({r['input_csv']})" for i,r in enumerate(figs))
    (OUT/'FIGURE_CAPTIONS.md').write_text('# Figure captions\n\nPaired differences are absolute ratio differences: 0.01 equals one percentage point (pp), not a 1% relative improvement. Percentage-formatted axes in difference plots use this interpretation.\n\n'+captions+'\n')
    def values(metric,percent=False):return ', '.join(f"{rate*100:g}% noise: {pp(lookup[metric,rate]['mean']) if metric.startswith('delta.') and percent else fmt(lookup[metric,rate]['mean'],percent)}" for rate in [.05,.1,.2])
    outcomes=rows('tables/paired_gains_ties_regressions.csv');outcome_summary=[]
    for metric in ['corrected_noisy','corrected_per_query','accuracy','fail_f1']:
        cc=collections.Counter()
        for r in outcomes:
            if r['population']=='prospective_representative' and r['contrast']=='SISON-RND' and r['metric']==metric:cc[r['outcome']]+=int(r['units'])
        outcome_summary.append([metric,*[cc[k] for k in ['gain','tie','regression','undefined']]])
    counts=collections.Counter(r['ledger_status'] for r in u)
    secondary_coverage=rows('tables/secondary_coverage.csv');secondary_overall=rows('tables/secondary_overall_summary.csv')
    secondary_names={'inherited_810':'Inherited 810-cell panel','historical_first':'Initial FIRST','historical12':'Initial historical12','earlier_prospective':'Earlier-authorization prospective','full_grid_reused':'Full-grid reused verified','later_reused49':'Later 49 reused completions','full_grid_prospective':'Full-grid prospective within panel','prior_interrupted':'Prior unresolved interruption','prior_timeout':'Prior terminal timeout','original_matched36':'Original matched36','census_complement':'Configuration census complement'}
    secondary_denominators=[]
    for name,label in secondary_names.items():
        z=[r for r in secondary_coverage if r['population']==name]
        planned=sum(int(r['units']) for r in z);verified=sum(int(r['units']) for r in z if r['ledger_status']=='VERIFIED')
        secondary_denominators.append([label,planned,verified,planned-verified])
    secondary_lookup={(r['population'],float(r['rate']),r['metric']):r for r in secondary_overall if r['aggregation']=='equal_configuration'}
    secondary_results=[]
    for name in ['inherited_810','historical_first','historical12','earlier_prospective','full_grid_reused','later_reused49','full_grid_prospective']:
        for rate in [.05,.1,.2]:
            key=(name,rate,'rq2.OVERALL.f1')
            if key not in secondary_lookup:continue
            q=secondary_lookup[key]
            secondary_results.append([secondary_names[name],f'{rate*100:g}%',q['n'],fmt(q['mean'],True),pp(secondary_lookup[name,rate,'delta.SISON-RND.corrected_per_query']['mean']),pp(secondary_lookup[name,rate,'delta.SISON-NC.accuracy']['mean'])])
    report=f'''# Final R-based dissertation analysis

Mode A descriptive analysis has been executed from saved CSVs. All 18 figures were generated in R as vector PDF and 400-dpi PNG. Fresh saved-CSV checks passed. No raw experimental evidence was opened. Historical validation statements below describe the preserved reporting evidence, not a newly executed raw-evidence audit. Numerical table comparison and visual-review status are recorded separately in this output directory.

## Evidence and populations

The final ledger accounts for 8,550 planned units: {dict(counts)}. There are 8,347 independently verified four-condition units (33,388 condition observations) and 203 excluded units. Verification lineage, exact configurations, requested/realized noise, seeds, environment epochs, historical/prospective flags, failure classes and undefined reasons are preserved in the CSV exports.

{table(['Population','Planned units','Verified units','Planned configurations','Configurations with results'],pop)}

Primary plots and numerical statements below use prospective lexical configuration representatives. Means are conditional on available defined observations. A seed is a repeated stochastic observation within a configuration, not an independent benchmark. Each subject/rate mean uses defined seeds; configuration means are weighted equally. All-subject sensitivity views first average within subject and then within configuration, so repeated configurations do not acquire extra weight. Equal-family summaries are separately labelled in the R tables.

One planned configuration has no quality results and must remain missing. The combined data have 94/95 subjects and 89/90 configurations represented. The inherited three-seed panel contains 810 planned cells and 790 verified results. Relative to the earlier 797-unit authorization, these comprise 13 initial historical and 777 subsequently collected verified results. Relative to the full-grid authorization inventory, they comprise 62 reused verified and 728 prospective results. The 62 reused results consist of the initial 13 plus 49 subsequent completions. Both cutoffs are retained explicitly; neither changes the primary full-grid prospective flags or calculations. Matched36 is complete. The earlier environment contains 13 verified units, while 8,334 use the later digest. Environment epochs do not substitute for authorization-cutoff classifications.

## RQ1 — effect of online noise on native Grammar2Fix

This analysis reuses the completed seven-configuration campaign and IVP256 source-agreement case study. They remain separate from one another and from RQ2–RQ4. The seven-configuration prospective roster contains 832 learning attempts, 360 verified oracles and 221/624 complete quality pairs. Its separate original historical cells retain their prior status. The IVP case study has 118/120 verified runs and 88/90 complete pairs. Missing CLEAN results preclude a quality contrast even if a noisy arm completes.

{r1text}

Interpretation: the seven-configuration results show subject-specific completion and conditional-quality responses, including substantial losses for matched LCS oracles. IntroClass noisy-arm completions cannot establish improvement where no verified CLEAN comparator exists. The separate IVP means decrease by approximately 1.224, 10.587 and 11.086 percentage points at 5%, 10% and 20% noise; medians remain zero and no verified run exceeded the 90.625% majority-PASS accuracy baseline. Noise sensitivity in selected seeds is supported; a universal or statistically established harmful effect is not. Missing-pair bounds are descriptive worst-case bounds, not confidence intervals. See figures 01–03 and the unchanged RQ1 source tables in `data/`.

RQ1 runtime provenance: the IVP run-level CSV is an unchanged byte-for-byte copy of its sealed source table. Its three blank evaluation/verification runtime cells are inherited from the failure paths: the executor writes separate process receipts but constructs the consolidated terminal `runtime` object only after successful independent verification, and the original analyzer reads that object. The sealed [recomputation method](../../results/rq1-ivp256-final-v1-20261119/RECOMPUTATION_METHOD.md) reports the two failed runs through worker diagnostics. The original receipts remain available: [NOISY_10 evaluation](../../data/full-rq1-campaign-ivp256-case-study-v1-001/runs/rq1-3f4181cbcc0b558b32810ea5/evaluation_process_receipt.json), [NOISY_20 evaluation](../../data/full-rq1-campaign-ivp256-case-study-v1-001/runs/rq1-069ee370ce099a2755fd6e29/evaluation_process_receipt.json), and [NOISY_20 verification](../../data/full-rq1-campaign-ivp256-case-study-v1-001/runs/rq1-069ee370ce099a2755fd6e29/verification_process_receipt.json). Evaluation has 120 receipts but 118 defined CSV values; verification has 119 receipts but 118 defined CSV values, because verification was never attempted for the failed-evaluation job. All 120 worker times are reported. These blanks are not zero costs, and the worker-time summaries exclude evaluation, verification and controller overhead. No RQ1 numerical value or sealed product has been changed and no process-cost supplement is introduced.

## RQ2 — noisy-label detection

Primary equal-configuration mean precision is {values('rq2.OVERALL.precision',True)}. Mean recall is {values('rq2.OVERALL.recall',True)}. Mean F1 is {values('rq2.OVERALL.f1',True)}.

These measurements compare suspicious eligible identities against known manifest flips. They are not counts of actual corrections. Figure 07 shows TP/FP/FN separately from corrected flips. In these summaries, precision and F1 increase across requested noise levels while recall decreases slightly; this is a descriptive dose pattern, not a causal mechanism established by this analysis. Direction-specific precision, recall and F1 use clean-truth universes and report undefined observations when no corruption occurred in a direction. Overall detection is heterogeneous across benchmarks and doses; the direction and family plots support those scoped descriptive comparisons, not a claim that every corruption type or unseen program is handled equally.

## RQ3 — actual-query correction efficiency

All 8,347 complete SISON/RND pairs have equal actual completed distinct trusted-query budgets. The combined population retains 82 zero-query pairs; their correction counts and zero budgets are valid, while yield is undefined. In the primary population, the paired mean SISON-minus-RND correction count is {values('delta.SISON-RND.corrected_noisy')}; the paired yield difference is {values('delta.SISON-RND.corrected_per_query',True)}. Yield differences are percentage points in corrected flips per returned call. One deterministic independent random draw is available per unit; the analysis does not integrate over alternative random draws.

{table(['SISON − RND metric','Gains','Ties','Regressions','Undefined'],outcome_summary)}

These are unit-level paired outcome counts within the prospective representative population, not independent-subject sample sizes. Exact rational counts determine ties. Figures 08–10 show budget equality, correction yield, paired differences and mixed outcomes. Positive average differences support an observed efficiency advantage where present; ties and regressions remain visible. FULL is an offline reference, not a free or query-matched human intervention.

## RQ4 — frozen detection-oracle predictive recovery

The primary mean SISON-minus-NC accuracy change is {values('delta.SISON-NC.accuracy',True)}. SISON-minus-RND accuracy change is {values('delta.SISON-RND.accuracy',True)}. FAIL F1 differences against RND are {values('delta.SISON-RND.fail_f1',True)}.

Paired improvements are computed before configuration aggregation on the same frozen held-out identities. Detection/correction success does not mechanically imply predictive improvement. Benchmark and class-specific effects, including regressions and ties, are preserved in figures 11–14. FULL is not an upper bound: its FAIL F1 is lower than NC in 1,915 combined complete units. No normalized recovery ratio is calculated. These results concern feature-based OD predictive behavior; they do not establish recovery of complete Grammar2Fix grammars, DFA structure or OG behavior.

## Primary numerical summary

`pp` denotes percentage points; percent-formatted values are ratios. Counts are configuration means. See the denominator-rich family and configuration tables for each entry's available observations and missing planned configurations.

{numerical}

## Benchmark-specific interpretation

{familytext}

Each row is an available-configuration descriptive mean. Compare these rows with the family tables' defined/planned configuration counts. Broad overall averages can hide family heterogeneity: Checksum has negative SISON-minus-NC mean accuracy changes at 5% and 20%, despite positive overall means, and a positive change at 10%. Its correction-yield advantage is also smaller than the other families'. These observations show that better targeted relabelling need not produce uniform predictive gains. The three noise levels are finite corruption doses with rounding; identical base seeds do not establish nested cross-rate flips.

## Inherited secondary panel and historical strata

This secondary analysis uses exactly the IDs in the approved `BALANCED_PANEL_810.json`: 90 predetermined lexical configuration representatives, seeds 101/202/303, rates 5%/10%/20%, and unchanged N=30, D=22 and NC/RND/SISON/FULL conditions. Membership is exported separately in `data/secondary_panel_membership.csv`. The existing full-grid primary inputs and their four population summaries remain unchanged.

{table(['Secondary view','Planned cells','Verified cells','Excluded cells'],secondary_denominators)}

The views overlap and must not be added together. FIRST and historical12 use the earlier reconciliation's exact phase identities. Earlier prospective means the 797 cells outside that initial 13. Full-grid prospective means the 746 panel IDs unattempted at the later inventory cutoff; 728 are verified. The original matched36 and census complement are separately identifiable. At 5%, 10% and 20%, the inherited panel has 265/270, 264/270 and 261/270 verified cells and 89, 88 and 87 contributing configurations respectively. Its 20 exclusions comprise 18 failed units, one unresolved interruption and one historical timeout.

{table(['Secondary view','Noise','Defined configurations for F1','Detection F1','SISON − RND yield','SISON − NC accuracy'],secondary_results)}

These are secondary available-configuration descriptive means, not replacements for the primary full-grid estimates. The earlier-prospective and full-grid-prospective rows provide sensitivity to both authorization cutoffs. FIRST is a single selected observation at 5% noise; the historical12 comprises four observations per noise level. Their sparse, selected case mixes cannot establish comparative epoch effects. Missing rates for FIRST are unplanned, not zero results. Differences between secondary and primary means reflect different seeds, available configurations and history, and do not establish a temporal or environmental causal effect.

`secondary_configuration_summary.csv` contains each planned configuration/rate/metric cell, including all-missing cells, with planned/attempted seeds, complete pairs, metric-defined seeds, undefined-complete and excluded counts. Defined seeds are averaged within configuration/rate; `secondary_family_summary.csv` weights configurations equally, and `secondary_overall_summary.csv` separately labels equal-configuration and equal-family summaries. All use the approved metrics, including direction-specific detection support, actual/confirmed/corrected query counts, class confusion/support, paired differences and computational timings. `secondary_coverage.csv` preserves the intersecting authorization, reuse, matched/cohort and environment classifications. `secondary_paired_outcomes.csv` preserves exact-rational gains/ties/regressions and undefined comparisons. Zero-query yields and unsupported direction metrics remain undefined, and failed units contribute no quality score. Sample SD requires at least two defined observations. No new statistical test, endpoint or figure is introduced.

## Missingness, effort and computational cost

The 203 excluded units contain 198 independently accepted unit wall timeouts, one preserved UNKNOWN_WORKER_FAILURE/STOP outcome under the existing specific sampler recovery, one separately classified historical timeout, two unresolved interruptions and one attempted-unverified interrupted execution. They are excluded from complete quality contrasts without assigning zero scores. The older terminal timeout uses an earlier receipt schema; absence of modern cleanup fields is not evidence of a live process today.

Incomplete logs preserve 2,185 returned SISON calls. They are reported separately in `tables/incomplete_query_effort.csv` and `data/partial_query_events.csv`; they do not create an equal-budget completed comparison. Figure 15 reports coverage; figure 16 reports computational condition timing; figure 17 separates observed worker completion times from censored timeouts at the 900-second limit. Primary equal-configuration mean SISON condition times in seconds are {values('condition.SISON.condition_seconds')}, compared with RND times of {values('condition.RND.condition_seconds')}. The additional computational cost is distinct from relabelling query effort. Verified realized corruption fractions range from {min(float(r['realized_rate']) for r in u if flag(r['verified']))*100:.3f}% to {max(float(r['realized_rate']) for r in u if flag(r['verified']))*100:.3f}% over mutable identities; this does not describe missing quality outcomes.

For the combined verified population: overall detection precision has 8,274 defined units; recall/F1 have 8,347. Direction-specific recall/F1 have 4,085 defined FAIL-to-PASS and 7,459 PASS-to-FAIL units. Query yields have 8,265 defined pairs. Held-out class recall/F1 and accuracy have 8,347 complete comparisons. Precision contrasts have smaller intersection denominators: SISON−NC FAIL/PASS 7,728/7,593; SISON−RND 7,695/7,588; FULL−NC 7,362/7,577. Primary-population denominators are recomputed in the exported tables and must not be replaced with these combined counts.

## Limitations and permitted conclusions

- The accepted 95-subject/90-configuration population follows prior selection and production attrition; it is not a random sample of all programs or deployment inputs.
- One configuration and several subject/rate cells have no complete quality measurements. Failures cluster in Codeflaws, making an unqualified missing-at-random interpretation unsupported.
- Held-out suites are frozen and sometimes small (3–337 cases); predictions within a suite and repeated seeds are dependent. No pooled-prediction independent sample claim is made.
- Historical selection, resource, environment and execution epochs are retained. Prospective-only and representative sensitivities are provided, not used to select a favorable result.
- Zero predicted positives, absent direction support and zero-query budgets retain undefined values. Available-case means are explicitly conditional; no imputation is performed.
- RQ1 online noise and RQ2–RQ4 fixed-evidence corruption answer different operational questions. Their data and claims remain separate.
- No p-values, significance tests, confidence intervals, bootstrap, power claims or new success thresholds are introduced.
- Historical IVP provenance records {len(drift)} changed host toolchain binaries (assembler/linker). Scientific saved evidence and sealed reporting artifacts matched their hashes. This is reporting reproducibility from saved evidence, not an assertion that the current host reproduces the historical experimental environment.

## Saved-result validation and reproduction

Fresh input receipt: `validation/SAVED_INPUT_VALIDATION.json`; {validation['checks']['numeric_and_identity_assertions']:,} counted CSV arithmetic/comparison checks, plus schema, identity, integrity and population assertions. These checks do not establish original raw evidence provenance, trusted-call identities or training/validation isolation. Original raw validation and visual-review receipts remain historical evidence in the publication candidate; they have not been reused as a fresh PASS.

The unchanged R analysis preserves descriptive methods and populations. Fresh generated-table comparisons are recorded separately in `validation/SAVED_OUTPUT_COMPARISON.json` after this report is written. External baselines, semantic figure review and full Phase 3 acceptance remain separate checks. Historical IVP toolchain drift is copied as provenance only; no historical binary is accessed.

Run `bash reproduction/run_saved_results.sh` in the publication repository, optionally with `--output` pointing to a new output directory. See `reproduction/README.md`. Generated outputs never overwrite the original analysis. Historical raw-evidence links in the narrative identify external evidence and may not resolve in a saved-result-only checkout.
'''
    (OUT/'FINAL_REPORT.md').write_text(report)
    print('Final report written',OUT/'FINAL_REPORT.md')

if __name__=='__main__':main()

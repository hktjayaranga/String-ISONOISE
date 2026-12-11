"""Create final descriptive report only after independent reconciliation passes."""
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path
from statistics import mean

O=Path(__file__).resolve().parent
ROOT=O.parents[1]
load=lambda p:json.loads(Path(p).read_text())
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
D=load(O/'recomputed_analysis.json')
RUN_AUDIT=load(O/'INDEPENDENT_RUN_LEVEL_AUDIT.json')
assert RUN_AUDIT['status']=='ALL_832_RAW_RUN_GATES_INDEPENDENTLY_RECONSTRUCTED'
A=load(ROOT/'assessments/full-rq1-final-114-cli-launch-recovery-v1-20261122/session-seven-full-classifier-v3-001-verification.json')
P=load(O/'ADDITIONAL_PROVENANCE_AUDIT.json')
assert A['status']=='SEVEN_CLASSIFIER_CONTINUATION_EVIDENCE_RECONCILED'
assert A['checkpoint_sha256']=='4366f9e7c43b988edcfcab02e92dfcd7a553f6111807935d91ef1b42f0cba4f4'
assert A['subjects']==D['frozen_analysis']['subjects'] and A['completion']==D['completion']
assert A['terminal_counts']=={'VERIFIED':360,'FAILED_LEARNING':469,'FAILED_TIMEOUT':1,'FAILED_VERIFICATION':1,'CAMPAIGN_FATAL':1}
assert A['attempted']==832 and A['unattempted']==0


def number(v,scale=1,digits=3):
    return '—' if v is None else f'{v*scale:.{digits}f}'


def table(headers,rows):
    return '\n'.join(['| '+' | '.join(headers)+' |','| '+' | '.join(['---']*len(headers))+' |']+
                     ['| '+' | '.join(str(x) for x in row)+' |' for row in rows])


def write(name,text):
    with (O/name).open('x') as f:f.write(text.rstrip()+'\n')


completion=[]
for r in D['completion_rows']:
    completion.append([r['alias'],r['arm'],r['separate_historical'],r['planned'],r['attempted'],r['verified'],
                       r['FAILED_LEARNING'],r['FAILED_TIMEOUT'],r['FAILED_VERIFICATION'],r['CAMPAIGN_FATAL'],number(r['completion_fraction'],100,1)])
ct=table(['Subject','Arm','Old cells','Planned','Attempted','Verified','FL','FT','FV','Fatal','Completion %'],completion)
quality=[]
for r in D['quality_rows']:
    quality.append([r['alias'],r['arm'],r['verified'],number(r['accuracy_mean'],100,2),number(r['accuracy_sd'],100,2),
                    number(r['fail_recall_mean'],100,2),number(r['fail_precision_mean'],100,2),r['fail_precision_n'],
                    number(r['fail_f1_mean'],100,2),r['fail_f1_n']])
qt=table(['Subject','Arm','Verified n','Accuracy %','SD pp','FAIL recall %','FAIL precision %','Precision n','FAIL F1 %','F1 n'],quality)
pairs=[]
for r in D['pair_rows']:
    pairs.append([r['alias'],r['arm'],r['intended_pairs'],r['verified_quality_pairs'],r['missing_quality_pairs'],
                  number(r['accuracy_delta_mean'],100,2),number(r['accuracy_delta_sd'],100,2),
                  '['+number(r['worst_case_bound_low'],100,2)+', '+number(r['worst_case_bound_high'],100,2)+']',
                  number(r['completion_delta'],100,2)])
pt=table(['Subject','Noisy arm','Intended pairs','Quality pairs','Missing quality pairs','Accuracy Δ pp','SD pp','Worst-case bounds pp','Completion Δ pp'],pairs)
contingency=table(['Subject','Noisy arm','Terminal pairs','00 neither','01 noisy only','10 CLEAN only','11 both'],
                  [[r['alias'],r['arm'],r['observed_terminal_pairs'],r['completion_00'],r['completion_01'],
                    r['completion_10'],r['completion_11']] for r in D['pair_rows']])
dt=table(['Subject','PASS','FAIL','Always-PASS accuracy %','Majority class','Majority accuracy %'],
         [[r['alias'],r['PASS'],r['FAIL'],number(r['always_pass_accuracy'],100,3),r['majority_class'],number(r['majority_accuracy'],100,3)] for r in D['dataset_rows']])
cost=table(['Subject','Arm','Attempts','Noise mean %','Noise SD pp','Flips/eligible','Logical queries mean','Physical executions mean','Worker s mean','Attempt elapsed s mean'],
           [[r['alias'],r['arm'],r['attempted'],number(r['realized_noise_mean'],100,2),number(r['realized_noise_sd'],100,2),
             f"{r['injected_flips']}/{r['eligible_unique_inputs']}",number(r['logical_queries_mean'],1,1),number(r['physical_executions_mean'],1,1),
             number(r['worker_seconds_mean'],1,2),number(r['elapsed_seconds_mean'],1,2)] for r in D['cost_rows']])
macro_rows=[]
for arm in ['CLEAN','NOISY_05','NOISY_10','NOISY_20']:
    rows=[r for r in D['completion_rows'] if r['arm']==arm]
    families={f:mean(r['completion_fraction'] for r in rows if r['family']==f) for f in {r['family'] for r in rows}}
    macro_rows.append([arm,sum(r['planned'] for r in rows),sum(r['verified'] for r in rows),
                       number(mean(r['completion_fraction'] for r in rows),100,2),number(mean(families.values()),100,2)])
macro=table(['Arm','Prospective planned','Verified','Equal-subject completion %','Equal-family completion %'],macro_rows)
cmacro=table(['Arm','Available-subject mean paired Δ pp','Available-family mean paired Δ pp','Missing subjects'],
             [[arm,number(v['available_subject_macro_mean'],100,3),number(v['available_family_macro_mean'],100,3),len(v['missing_subjects'])]
              for arm,v in D['frozen_analysis']['cross_subject_descriptive_only'].items()])
failure=table(['Recorded terminal / cause','Count','Analysis handling'],[
    ['FAILED_LEARNING / INVALID_INPUT',430,'First undefined query; no invented label'],
    ['FAILED_LEARNING / TIMEOUT',38,'Source-query execution timeout; distinct from whole learner timeout'],
    ['FAILED_LEARNING / NATIVE_CHARACTERFUZZ_ZERO_ITERATION',1,'Prospective proof-matched classifier only'],
    ['FAILED_TIMEOUT / WORKER_TERMINATION',1,'Learning worker wall limit 900 s'],
    ['FAILED_VERIFICATION',1,'Historical independent verification timeout; no accuracy accepted'],
    ['CAMPAIGN_FATAL',1,'Historical native CharacterFuzz ZeroDivisionError; status unchanged']])
totals={k:sum(r[k] for r in D['cost_rows']) for k in ['physical_executions_sum','logical_queries_sum','worker_seconds_sum','evaluation_seconds_sum','verification_seconds_sum','elapsed_seconds_sum','injected_flips','eligible_unique_inputs','pass_to_fail','fail_to_pass','unfinished_role_requests']}
report=f'''# RQ1 final results: seven-subject failure-aware native Grammar2Fix study

Researcher: Thilina Jayaranga. Audit and report: 2026-11-22, Asia/Colombo.

## Evidence verdict

**RQ1_FINAL_RESULTS_INDEPENDENTLY_VERIFIED.** The fresh read-only run-level audit returned `ALL_832_RAW_RUN_GATES_INDEPENDENTLY_RECONSTRUCTED` and agrees with the frozen continuation reconciliation `{A['status']}`. All 832 prospective learning identities are terminal: 360 VERIFIED (43.269%), 469 FAILED_LEARNING, one FAILED_TIMEOUT, one FAILED_VERIFICATION and one CAMPAIGN_FATAL. Zero unattempted or stranded identities remain. The original 840-cell grid partitions into these 832 attempts and eight permanently separate historical cells (four VERIFIED, four FAILED_LEARNING). Twelve original consumed outcomes remain archived overall; four belong to subjects outside this seven-subject cohort. Historical metrics are not reused.

Final checkpoint: `{A['checkpoint_sha256']}`. Original 718-outcome checkpoint `0a50c9cd7923c050801761dc547033093f4bc8b116a2eb783c6c419c0bdadfb8` remains an exact append-only byte/hash prefix. Its 286 VERIFIED, 430 FAILED_LEARNING, one FAILED_VERIFICATION and one CAMPAIGN_FATAL statuses are unchanged. The prospective 114-job continuation adds 74 VERIFIED, 39 FAILED_LEARNING and one FAILED_TIMEOUT. The successful V3 launch receipt records service exit 0.

## Scope, estimands and statistical protocol

This is the amended fixed-cohort study of two Codeflaws configurations, one IntroClass Syllables configuration, three IntroClass Checksum configurations and one QuixBugs LCS configuration. The completed IVP256 case study remains separate. Thirty original base seeds and CLEAN/5%/10%/20% arms define 840 original cells; consumed seed-101 cells for Codeflaws 393-A and Checksum 659a7300/002 are excluded from the prospective experiment, leaving 29 seeds for those subjects and 30 for the others. There are 624 prospective matched noisy–CLEAN pairs, rather than 630 original-grid pairs.

The primary outcome is independently verified oracle completion, with all precommitted prospective attempts in the denominator. Oracle quality is conditional on VERIFIED completion. An abort has no accepted oracle accuracy. The frozen analyser (`tools/full_rq1_nine_subject_v1/analysis.py`) supplies defined-value n, mean, sample SD (n−1), range, matched accuracy differences and missing-pair bounds. No new confidence intervals, bootstrap, p-values, significance tests or experimental estimands were introduced. An earlier draft plan for a different 18,000-unit study is not applied here.

## Independent verification and the persistent flag

`independent_run_verification_required=true` is the descriptive analyser's unconditional input-contract flag, not a result that independently proves verification and not a pending-work flag after successful reconstruction. This audit uses the unchanged frozen per-run verification functions and all per-job support assertions from `verify_job`, with shared immutable campaign/qualification admission checked once rather than rehashed for every oracle. It freshly audits every run inventory and journal binding, reconstructs each of the 360 completed oracles with `verify_completed`, and invokes local raw-failure verification for the remaining subject-level failures, including the prospective native classifier proof. All shared protected bindings are rehashed at the end; no verifier functions are patched, mocked or weakened. The 360 separate original independent-verifier process receipts also pass exit/resource and metric/noise/query consistency checks. The historical fatal is explicitly skipped by the reconciler's local-failure branch and is separately audited against immutable native source, raw traceback, source observations and the original classifier input bindings; it remains fatal. This distinction is preserved rather than claiming that the ordinary failure verifier accepted it.

The completed-oracle gates reconstruct typed source truth from saved process outputs, seeded query-label injection/cache/protected-seed behaviour, query support and training/validation separation, native grammar/DFA export, transition insertion order, the captured training RNG stream and held-out evaluation RNG continuation. They do not rerun learning, subject programs or source calls. A second arithmetic path tallies all 23,040 saved held-out predictions, reproduces all 360 confusion matrices and metrics, and replays all 832 query/noise journals. All 12 archived original consumed attempts have unchanged terminal hashes and raw inventories. {P['protected_immutable_fingerprints_checked']:,} immutable protected fingerprints match; the growing checkpoint is checked by its exact historical prefix and final digest, not falsely required to retain its earlier whole-file digest.

All 1,664 saved before/after host snapshots independently pass private service identity, memory/swap/PID limits and empty-leaf cleanup checks. No nonzero OOM/PID-limit counter observation was found. This is historical receipt verification, not a live host setup or source execution. Every expected learning or metadata run directory has exactly one journal START and terminal; no unlogged directory remains.

## 1. Completion and failure denominators

FL = FAILED_LEARNING; FT = FAILED_TIMEOUT; FV = FAILED_VERIFICATION. All planned prospective cells were attempted. “Old cells” are outside these prospective metrics and are never double counted.

{ct}

{macro}

Equal-subject means weight the seven configurations equally; equal-family means first average within each of the four families. These are descriptive finite-cohort summaries, not population estimates. They do not pool validation inputs.

![Completion](figures/01_completion.svg)

## 2. Frozen validation populations and baselines

{dt}

Each dataset contains the unchanged first 64 eligible inputs from the approved 500-proposal, label-blind, no-refill procedure and passes all-defined/20–5–5 admission. The independently certified prospective separators are retained. These populations use subject-specific marker/space/separation constructions and do not represent a common random sample of natural program inputs. Labels mean exact source/reference agreement, not generic syntactic validity. For QuixBugs LCS, exact typed deterministic reference-string equality is the contract; a different but optimal LCS string can disagree under this operational label without violating the abstract LCS specification.

The always-PASS baseline is shown for every subject. It is **not** the majority-class baseline for Codeflaws 118-A, whose dataset has 44 FAIL and 20 PASS. Both baselines are therefore reported explicitly. The always-PASS baseline has FAIL recall 0 and undefined FAIL precision/F1 under the frozen convention.

## 3. Conditional oracle quality

Means below use only independently VERIFIED runs. SD is across completed seed runs. Undefined precision/F1 remain null and their defined n is explicit; means of F1 are not F1 of pooled confusion counts. Raw confusion counts, full n/SD/min/max summaries and per-seed results are in the CSV tables.

{qt}

![Conditional accuracy](figures/02_conditional_accuracy.svg)

Figure bars show sample SD, clipped to the metric's [0,1] range for display; exact untruncated SD is in the tables. The dashed line is the subject's always-PASS baseline. Different numbers of completed runs are visible and must not be interpreted as matched comparisons.

## 4. Matched seed comparisons and missing quality

All 624 prospective pairs have two observed terminal outcomes, so paired completion is fully observed. Only 221/624 pairs have two VERIFIED oracles: 71/208 at 5%, 75/208 at 10% and 75/208 at 20%. Thus 403 quality pairs are unavailable. Completion contingency counts 00/01/10/11 and per-pair denominators are retained in `tables/paired_comparisons.csv`.

{pt}

Paired completion contingency uses CLEAN first and noisy second (1 = VERIFIED). Failure/failure pairs remain valid completion observations.

{contingency}

The frozen bounds are [(sum observed differences − missing)/intended, (sum observed differences + missing)/intended], using the [−1,1] accuracy-difference range. These are conservative missing-outcome sensitivity bounds, **not confidence intervals** and not fabricated oracle scores. For aborted runs an oracle may not exist, so they describe a hypothetical full-grid extension, not measured accuracy of failed oracles. No missing-at-random assumption is made. The bounds for LCS include zero at every noise level; complete-pair decreases cannot establish an unconditional full-grid accuracy decrease.

![Matched accuracy differences](figures/03_paired_accuracy.svg)

### QuixBugs LCS

Verified-only mean accuracy is 91.03% CLEAN (n=23), 71.14% at 5% (n=17), 43.83% at 10% (n=20), and 43.09% at 20% (n=19). The fixed always-PASS baseline is 87.50%. Matched complete-pair noisy-minus-CLEAN accuracy is −20.31 pp (n=15), −47.27 pp (n=20), and −48.11 pp (n=19). All observed 10% and 20% pair differences are negative. No significance claim follows. Completed-run SD rises from 0.85 pp CLEAN to 24.67, 29.14 and 19.92 pp in the noisy arms. FAIL recall, precision and F1 in the quality table prevent attributing high agreement accuracy merely to majority-PASS prediction. The outcome is reference-output agreement on this fixed population, not general LCS correctness.

### Contrasting IntroClass completion

All four IntroClass subjects have zero CLEAN completions. Syllables completes 0/30, 1/30, 6/30 and 14/30 across the four arms. Checksum 659a7300/002 completes 0/29, 0/29, 3/29 and 6/29; d5cc7aca/001 completes 0/30, 1/30, 3/30 and 11/30; 659a7300/003 completes 0/30, 0/30, 3/30 and 5/30. Therefore noise-associated increases in observed completion are identifiable descriptive results, while a CLEAN-versus-noisy conditional accuracy contrast is unavailable for each of these subjects. Native adaptive querying follows corrupted answers; altered paths can avoid an undefined query, but these results alone do not isolate the cause of each additional completion or demonstrate improved oracle quality. Most observed IntroClass oracle accuracies are well below their always-PASS baselines. Completion and effectiveness must remain distinct.

### Codeflaws and cross-subject summaries

Codeflaws 393-A completes all 116 prospective cells but has 28.125% CLEAN and 5% accuracy and FAIL recall 1: these are all-FAIL predictions on a 46-PASS/18-FAIL dataset, below the 71.875% always-PASS baseline. Higher noise yields small heterogeneous paired changes. Codeflaws 118-A has 27,29,28,28 completed oracles and observed matched accuracy decreases of 7.58,10.46,10.42 pp. Its worst-case missing-pair bounds include zero. No single accuracy–noise curve describes all seven configurations.

{cmacro}

These available-case cross-subject/family summaries omit the four subjects with no verified CLEAN pair. Only two families contribute to these paired-quality macro means. They are explicitly not a four-family average treatment effect; coverage is part of the result. No validation observations are pooled across subjects, and the completed IVP study is not mixed into these summaries.

## 5. Realized noise, queries and execution costs

{cost}

Diagnostics include failed attempts as far as their immutable traces record them, rather than only completed oracles. Requested probability and realized flips/eligible unique labels are different quantities; adaptive paths and finite denominators vary. Run-wise rates weight runs equally; the additional opportunity-weighted rate in the CSV weights eligible labels. Neither changes the assigned arm. Protected failing seeds remain unflipped, and repeated queries retain cached answers. Undefined zero-opportunity rates remain missing rather than zero.

Across all 832 prospective attempts the saved logs record {totals['logical_queries_sum']:,} logical human queries and {totals['physical_executions_sum']:,} physical source-role executions, with {totals['injected_flips']:,} label flips among {totals['eligible_unique_inputs']:,} eligible first-unique labels. Flip directions are {totals['pass_to_fail']:,} PASS→FAIL and {totals['fail_to_pass']:,} FAIL→PASS. The C attempts have {P['source_builds']:,} build receipts and {P['compiler_invocations']:,} compiler invocations. Existing build receipts are read, never executed.

Summed observed worker-process time is {totals['worker_seconds_sum']:.3f} s; evaluation-process time {totals['evaluation_seconds_sum']:.3f} s; independent-verifier process time {totals['verification_seconds_sum']:.3f} s. Sum of terminal attempt elapsed times is {totals['elapsed_seconds_sum']:.3f} s ({totals['elapsed_seconds_sum']/3600:.3f} h). This is neither CPU time nor complete end-to-end campaign wall time: compilation, shared admission checks, orchestration and cleanup contribute differently; service gaps and failed pre-learning launches are separate. Diagnostic counts cover the recorded prefix of aborted learning. No extrapolation to a completed hypothetical trace is made.

The frozen policy is `f1742b6bf4ee83e0898e80f6d99eba79c74a83a499129aff2fdef5236b3d37d2`: concurrency 1; source calls 2 s wall/3–4 s CPU; learning 900 s wall/900–901 s CPU; evaluation and independent verification 120 s wall/120–121 s CPU each; whole-attempt bound 3600 s; fixture memory 2 GiB, swap 0 and PID limit 32. Normal per-process address space is 1.5 GiB; the approved C sanitizer diagnostic reservation is 32 TiB of virtual address space. These are resource-contract limits, not observed usage or assertions that every process terminates at an exact instant. The calibration's stated memory-evidence limitation is retained: 64 MiB leaf OOM and 2 GiB parent readback were established, not experimental demonstration of 2 GiB parent OOM enforcement. The final 114-job session ceiling was 513000 s with zero metadata imports. Consequently source TIMEOUT is a bounded-execution outcome, not a proof that the abstract source function has no result.

![Realized noise](figures/04_realized_noise.svg)

## 6. Failure taxonomy and post-PILOT amendment

{failure}

INVALID_INPUT can be a pre-execution source-contract rejection, including token/whitespace boundaries; it is not a semantic FAIL label and does not by itself demonstrate a native crash or undefined C behaviour. Exact first inputs, stages and recorded source outcomes are retained per failed identity in `tables/failure_catalogue.csv`.

The 38 source-query timeouts are recorded as FAILED_LEARNING/TIMEOUT because a required source execution did not yield a defined label. They are not 38 successfully learned oracles, and not 38 whole-worker timeouts. The single FAILED_TIMEOUT is LCS seed606 NOISY_05, job `rq1-96f41a02fb3f26dd3f01000a`, worker elapsed 900.070 s against a recorded 900-second limit. The independently recorded outer attempt elapsed 1138.972 s includes additional processing.

The historical Codeflaws 118-A CLEAN seed1515 verification timeout (`rq1-4ee2986fee9d0d13033cd3d4`) remains FAILED_VERIFICATION. The verifier process recorded a 120-second wall limit and 177.972-second elapsed supervision receipt; the report preserves both values and does not imply exact termination at 120. No metrics from that attempt are admitted. The original LCS NOISY_05 seed101 native zero-iteration division-by-zero (`rq1-86fa76a1da649c883a430f83`) remains CAMPAIGN_FATAL. The exact native CharacterFuzz hash is `c9d1b39d4c59ca7d3875e47dcb89ae4fe7d1629161ae3ec3fd86d13b218c079e`; raw traceback points to `get_character_class`, line158, dividing by completed_iterations. The historical delimiter-only minimized pair is `["", ""]`.

After the 718-outcome stop, a separately approved, regression-verified classifier was added prospectively for exactly the 114 untouched LCS identities. One later complete fingerprint matched and was classified FAILED_LEARNING/NATIVE_CHARACTERFUZZ_ZERO_ITERATION; unmatched errors remained globally fatal. This changes a prospective stopping/classification boundary, not native learning, noise or oracle evaluation. The historical fatal was never reclassified or retried. Administrative V2 CLI launch failure consumed a reservation but no learning identity; fresh V3 parser-compatible launch used a new session. Report pre- and post-amendment counts separately. Native replay V2 preserves captured RNG and transition insertion order, introduces no evaluation seed, and reconstructs the original live evaluation sequence. No historical IVP or nine-subject pilot oracle was silently reused.

The prospective matching error is LCS seed404 NOISY_10, `rq1-f0052f1f3c2f960d8a42ab60`. Its new terminal category does not overwrite the original seed101 fatal. The original 718 comprise several subjects, whereas the later 114 are LCS-only with different seed/arm exposure; their completion or accuracy means must not be compared as exchangeable pre/post samples. `tables/classification_boundary.csv` retains all arm-specific counts without attempting an unobserved counterfactual campaign under the earlier stop rule.

## 7. Findings, limitations and dissertation conclusion

**Finding 1:** Native Grammar2Fix oracle completion is strongly configuration- and arm-dependent under the approved failure-aware source-validity policy. Execution-grid completion (832 terminal attempts) is not oracle completion (360 VERIFIED).

**Finding 2:** In observed verified matched LCS pairs, label noise is associated with substantial source-agreement accuracy decreases and greater stochastic variation. Missing pairs prevent an unconditional full-grid quality conclusion; the prespecified worst-case bounds include zero.

**Finding 3:** IntroClass noisy arms sometimes complete where CLEAN never does, but this supplies completion evidence rather than a paired improvement in oracle quality. High FAIL recall can coexist with poor accuracy and precision, and a completed oracle need not exceed a trivial constant baseline.

Limitations: fixed purposively selected configurations; unequal family representation (2/1/3/1); historical and qualification-based selection; the inadequate Syllables rank1 and QuixBugs/lcs_length qualification panels remain excluded and unchanged; source-domain undefined queries censor native learning; input-support certificates do not assert every attempted query is defined; special prospective evaluation populations and class imbalance; finite 29/30-seed schedules; missing conditional-quality pairs; repeated seeds are not independent programs; observed completions form a selected subset whose representativeness is not established; and the post-PILOT prospective classification amendment. These limitations identify potential selection effects, not a demonstrated numerical survivor-bias magnitude. Descriptive SD and sensitivity bounds do not establish statistical significance or external generalizability.

**Concise RQ1 conclusion:** On this frozen seven-configuration cohort, the noise arms show different observed completion and conditional oracle-quality patterns under unchanged native Grammar2Fix. The patterns differ across subjects: verified matched LCS oracles lose substantial source-agreement accuracy under noise, while IntroClass shows more completions in some noisy arms without any verified CLEAN oracle for an effectiveness contrast. The evidence therefore supports subject-specific completion and conditional-quality findings, not a universal beneficial or harmful effect across benchmark families.

The evidence and descriptive results are ready for dissertation review within this amended scope. No unattempted job remains and no new experiment is required to report these outcomes. Researcher interpretation/publication approval remains separate from this audit.

## Reproducibility and files

Read `AUDIT_METHOD.md`, `INDEPENDENT_RUN_LEVEL_AUDIT.json`, `recomputed_analysis.json`, `ADDITIONAL_PROVENANCE_AUDIT.json` and `FINAL_AUDIT_RECEIPT.json`. CSVs retain exact subject identities and unrounded values. Figures are supplied as PDF/SVG and 2× PNG. `PUBLICATION_TABLES.tex` contains table fragments, not a new scientific pipeline. `ARTIFACT_SHA256.json` and `SHA256SUMS.txt` bind this additive report bundle. Scientific code, source programs, datasets, accepted decisions and run evidence were unchanged. No source execution, test suite, service or learning job was launched by reporting; only existing-evidence verification, arithmetic and rendering ran.
'''
write('RQ1_FINAL_REPORT.md',report)
write('PUBLICATION_TABLES.md','# RQ1 publication tables\n\n'+ '\n\n'.join([ct,dt,qt,pt,contingency,cost,macro,cmacro,failure]))
conclusion=report.split('**Concise RQ1 conclusion:** ')[1].split('\n\n')[0]
write('RQ1_CONCLUSION.md','# RQ1 conclusion\n\n'+conclusion)
write('AUDIT_METHOD.md','''# Read-only final audit and frozen descriptive analysis

1. Execute unchanged frozen scientific verification functions in an audit process: shared `verify_replay_manifest` once, `audit_ledger` with complete inventory hashing once, metadata truth import inventories once, and every per-run `verify_completed`/support assertion or `verify_local_failure`/`finalized_proof` gate. All shared immutable bindings are rehashed at the end. This avoids rechecking the entire original qualification corpus for each oracle; no mocks, monkeypatches or disabled scientific assertions are used. The existing full continuation reconciliation and 360 separate saved verifier executions are audited independently. All exports are additive; there is no worker CLI, subject interpreter, compiler, source collection, test, service or learner execution.
An initial read-only invocation that redundantly repeated global qualification checks for each oracle was interrupted (analysis-process exit130) and superseded by this consolidated full-gate audit. No scientific verdict is taken from the interrupted process; it ran no learning or sources. See `AUDIT_EXECUTION_PROVENANCE.json`.

2. Hash-chain/inventory audit of all 832 learning attempts and 7 zero-source metadata imports; independent verification of 360 complete native RNG/order-preserving oracle replays and all applicable scientific failure proofs. Separate immutable audit of the historical global fatal; it is not reclassified as a local scientific failure.
3. Independent arithmetic tally of all 23,040 held-out predictions, confusion matrices and defined/null FAIL metrics; all 832 query event hash chains and seeded label-noise sequences. Compare every summary to the frozen analyser and existing successful continuation receipt. No imputation.
4. Reconcile all 840 original cells into 832 prospective and 8 separately preserved historical cells. Audit all 12 original historical terminal/inventory sets; do not transfer their oracle metrics. Rehash protected sources, datasets, approval/evidence bindings and the separate IVP audit. Verify the old 718-outcome checkpoint as a prefix, final checkpoint as a complete-file digest.
5. Use frozen sample SD, mean, range, same-subject/same-seed pairing, completion contingency counts and [-1,1] missing-pair bounds. No inference, resampling or invented confidence intervals. Family and subject descriptive weighting are explicit; no pooled validation accuracy.
6. Render measured-data figures with installed system Cairo, with deterministic layout and no experimental randomness. Rendering libraries are not added to the pinned scientific environment. Independently inspect rendered PNGs and cross-check table counts.
7. Rehash all indexed evidence and source dependencies at delivery. Seal only new report/analysis artifacts. No consumed outcome, frozen code or historical approval changes.
''')

def tex_escape(x):
    return str(x).replace('—','--').replace('Δ',r'$\Delta$').replace('%',r'\%').replace('_',r'\_').replace('&',r'\&')
tex=['% Table fragments. Requires \\usepackage{graphicx}. Landscape placement is optional.']
for title,headers,rows in [
    ('Completion', ['Subject','Arm','Old','Planned','Attempted','Verified','FL','FT','FV','Fatal','Comp. pct'],completion),
    ('Conditional quality',['Subject','Arm','n','Accuracy pct','SD pp','Recall pct','Precision pct','Prec. n','F1 pct','F1 n'],quality),
    ('Matched comparisons',['Subject','Arm','Pairs','Quality n','Missing','Delta pp','SD pp','Bounds pp','Completion delta pp'],pairs)]:
    tex += ['% '+title,r'\resizebox{\linewidth}{!}{%',r'\begin{tabular}{'+'l'*len(headers)+'}',r'\hline',' & '.join(map(tex_escape,headers))+r' \\',r'\hline']
    tex += [' & '.join(map(tex_escape,row))+r' \\' for row in rows]
    tex += [r'\hline',r'\end{tabular}',r'}','']
write('PUBLICATION_TABLES.tex','\n'.join(tex))
print('Final report and publication tables written after successful independent reconciliation.')

# Grammar2Fix RQ1: final evidence audit and scientific results

**Status: RQ1_FINAL_EVIDENCE_AUDITED**  
Researcher: Thilina Jayaranga. Audit date: 2026-11-19 (Asia/Colombo).

## 1. Executive result

The intended case study is fully attempted: **120 attempted, 118 VERIFIED, two preserved failures, zero unattempted, zero stranded; 88/90 complete noisy-versus-CLEAN comparisons**. All 80 new continuation jobs verified. This is a completed execution record with two failed scientific outcomes, not 120 successful runs.

Within this one-subject, length-separated source-agreement case study, increasing online label noise was associated with lower mean held-out accuracy: paired noisy-minus-CLEAN changes were -1.224, -10.587 and -11.086 percentage points at 5%, 10% and 20% assigned noise, respectively. Median paired changes were zero in every arm, and many learned oracles predicted PASS for every input. Higher noise sometimes increased FAIL recall while producing many false alarms. No verified run exceeded the 90.625% majority-PASS accuracy baseline. These descriptive results demonstrate sensitivity in some seeds, not a statistically established or generalizable noise effect. Two scientific-verification failures are retained, leaving 88 of 90 intended comparisons complete.

## 2. Design, label meaning and validation independence

The approved amended study comprises one source-qualified subject, 30 fixed base seeds (101, 202, ..., 3030) and four arms: CLEAN, NOISY_05, NOISY_10 and NOISY_20. Paired comparisons use the same base seed and accepted held-out dataset. Native Grammar2Fix learning, source contracts, original three-case training suite, protected failing input ((, cached repeated-query labels and seeded online noise are unchanged. Validation labels are not supplied to training; hashed identities enforce the fail-closed collision guard. The accepted length certificate and prospective 256-input sampling amendment remain bound. All 256 validation source observations were defined, with previously observed inputs excluded and no class-selective refill. The 256-input amendment followed the earlier 64-input sample failing class adequacy (61 PASS / 3 FAIL). It prospectively fixed a fresh seed and unchanged byte-mapping distribution and excluded previously observed inputs; the inadequate dataset was not refilled or edited.

The unchanged policy imposes 900 seconds for learning, separate 120-second evaluation and verification limits, a 2-second source-call wall ceiling, a 3600-second run ceiling, 1.5 GiB per-process address space, 2 GiB private fixture memory, zero private swap, 32 processes and concurrency one. The authorized continuation service ceiling is 360000 seconds. Stored readbacks and cleanup receipts reconcile; this is not a claim that these IVP runs exercised parent-level OOM enforcement.

The 256-input population contains 232 PASS and 24 FAIL labels. The all-PASS baseline has accuracy 232/256 = 90.625%, FAIL recall 0%, and undefined FAIL precision/F1 under the archived reporting convention. The earlier inadequate 64-input sample and all previous cohorts, validation evidence and historical pilots are preserved; none are substituted into this analysis. Four accepted corrective seed-101 pilot runs are exact historical members of the final grid. Eight other historical pilot successes are not automatically reused; the current grid contains only the approved IVP256 jobs.

## 3. Oracle effectiveness

| Arm | Verified / attempted | Accuracy %: mean +/- SD | FAIL recall %: mean +/- SD | FAIL precision % (defined n) | FAIL F1 % (defined n) |
| --- | --- | --- | --- | --- | --- |
| CLEAN | 30/30 | 80.83 +/- 16.52 | 20.00 +/- 33.73 | 13.85 +/- 0.00 (n=8) | 23.38 +/- 0.00 (n=8) |
| 5% noise | 30/30 | 79.61 +/- 17.11 | 22.50 +/- 34.96 | 13.85 +/- 0.00 (n=9) | 23.38 +/- 0.00 (n=9) |
| 10% noise | 29/30 | 69.91 +/- 29.96 | 32.04 +/- 42.36 | 11.92 +/- 2.24 (n=11) | 20.68 +/- 3.13 (n=11) |
| 20% noise | 29/30 | 69.41 +/- 31.59 | 28.02 +/- 41.38 | 10.08 +/- 2.56 (n=10) | 17.79 +/- 4.23 (n=10) |

Values are mean +/- sample SD across verified runs. Precision and F1 are conditional means over their **defined** archived values; their denominators differ substantially (8/30, 9/30, 11/29, 10/29). Undefined values are retained, not converted to zero. The archived convention makes F1 undefined when precision is undefined or precision + recall is zero. Accuracy and FAIL recall include every verified run. Conditional precision/F1 means must not be interpreted as performance averaged over all runs.

Median accuracy is 90.625% in all arms. Accuracy ranges are 53.906%-90.625% for CLEAN and 5%, and 9.375%-90.625% for 10% and 20%. There are 22, 21, 18 and 19 all-PASS learned oracles, respectively (80/118 in total). Four 10%-noise and four 20%-noise oracles predict FAIL for every input. No verified model exceeds the majority-PASS accuracy baseline on this population. Higher FAIL recall with noise is accompanied by low FAIL precision and lower accuracy, not uniformly improved error detection.

## 4. Paired CLEAN-versus-NOISY comparisons

| Noise | Complete / intended | Mean delta pp | SD pp | Median pp | Range pp | All-30 mean bounds pp |
| --- | --- | --- | --- | --- | --- | --- |
| 5% noise | 30/30 | -1.224 | 6.704 | 0.000 | [-36.719, 0.000] | [-1.224, -1.224] |
| 10% noise | 29/30 | -10.587 | 27.765 | 0.000 | [-81.250, 36.719] | [-13.568, -6.901] |
| 20% noise | 29/30 | -11.086 | 33.257 | 0.000 | [-81.250, 36.719] | [-14.049, -7.383] |

The same base seed is paired across arms. Counts of negative/zero/positive differences are 1/29/0 at 5%, 6/22/1 at 10%, and 9/16/4 at 20%. All paired medians are zero; mean changes are driven by a minority of seeds and must not be described as uniform degradation. Both missing comparisons involve seed 1010.

Bounds keep all 30 intended pairs per noisy arm in the denominator and allow every missing accuracy difference to be anywhere in [-1,1]. They are conservative incomplete-result bounds, **not confidence intervals or a significance test**. Their upper endpoints remain negative at 10% and 20% under those bounded-outcome assumptions; this is a descriptive property of this fixed study, not population-level statistical significance.

![Figure 1: paired accuracy differences](/home/thilina-jayaranga/Documents/string-isonoise/results/rq1-ivp256-final-v1-20261119/figures/fig01_paired_accuracy.png)

## 5. Realized noise, queries and runtime

| Arm | Realized noise %: mean +/- SD | Flips/eligible | Logical queries: mean +/- SD | Physical executions: mean +/- SD | Worker seconds: mean +/- SD |
| --- | --- | --- | --- | --- | --- |
| CLEAN | 0.00 +/- 0.00 | 0/889 | 31.47 +/- 2.52 | 65.27 +/- 2.49 | 4.92 +/- 0.61 |
| 5% noise | 4.74 +/- 3.80 | 43/910 | 32.57 +/- 6.08 | 66.67 +/- 9.50 | 4.99 +/- 0.72 |
| 10% noise | 10.52 +/- 5.71 | 106/1020 | 36.57 +/- 12.23 | 74.00 +/- 21.97 | 5.47 +/- 1.75 |
| 20% noise | 18.05 +/- 6.53 | 182/1026 | 37.23 +/- 11.16 | 74.40 +/- 19.37 | 5.53 +/- 1.43 |

This diagnostic table uses all 30 complete worker logs per arm, including the two runs that later failed evaluation/verification. It does not promote their missing scientific metrics. Realized noise is per-run flipped unique eligible labels / eligible unique labels, excluding the protected failing input. Assignment probabilities are 0%, 5%, 10% and 20%; realized proportions differ because each adaptive run obtains a finite, variable number of labels. Pooled realized proportions are 0/889 = 0%, 43/910 = 4.725%, 106/1020 = 10.392% and 182/1026 = 17.739%; these are label-weighted proportions and differ from run-wise means.

Across 120 attempts, there are 4,135 logical human queries, 9,525 adapter role requests, 5,320 cached role requests and 8,410 physical program-role executions. Source pairs execute buggy and reference roles, so physical role executions are not distinct input counts. Cache hits and repeated logical queries are retained. All audited worker logs have zero invalid/blocked outcomes and no held-out identity collision. Total worker-process elapsed time is 627.565 seconds across 120 attempts; this excludes evaluation, verification and controller overhead and is not total campaign wall time. All workers exit 0; the two preserved scientific failures occur afterward. The continuation controller alone took 806.616 seconds, including its evidence and supervision overhead.

![Figure 2: run distributions and query diagnostics](/home/thilina-jayaranga/Documents/string-isonoise/results/rq1-ivp256-final-v1-20261119/figures/fig02_accuracy_recall_noise_queries.png)

![Figure 3: seed-by-arm accuracy](/home/thilina-jayaranga/Documents/string-isonoise/results/rq1-ivp256-final-v1-20261119/figures/fig03_seed_arm_accuracy.png)

## 6. Replay correction and preserved failures

The two preserved failures are at base seed 1010: NOISY_10, rq1-3f4181cbcc0b558b32810ea5, FAILED_EVALUATION ("Saved prediction does not reconstruct"); and NOISY_20, rq1-069ee370ce099a2755fd6e29, CAMPAIGN_FATAL, whose verifier trace reports "Complete grammar export differs from live upstream oracle". Both worker return codes are 0. The prior source-bound investigation identifies stochastic native-parser fallback and lost transition order in replay, not an observed source-contract or validation-isolation violation. Neither failed attempt has been retried, replaced, reclassified or assigned a scientific metric.

The additive replay V2 correction preserves native state/transition insertion order, captures the exact RNG state before and after the three original training predictions, and replays held-out evaluation from the captured post-training state in the frozen input order. Independent reconstruction checks predictions and terminal RNG states without a new evaluation seed. The 80 continuation runs use these captured-state proofs. The 38 previously verified results are retained under their existing finite-input invariance evidence and were independently reconstructed again in this audit. No claim of universal RNG invariance is made. The two failed jobs remain permanent missing scientific outcomes.

## 7. Controller provenance and STOPPED_NO_RETRY

The documented continuation service exited 0 and its summary is SESSION_FINISHED, failure null, processed 81 (one zero-source-call metadata import plus 80 learning runs), elapsed 806.616 s. Its launch, independent verification and final analysis receipts all exist and reconcile. A read-only invocation of the same authorization gate used at workflow.py:27 now exits 2 at profile.py:107-108: "Continuation attempt consumed; interruption needs new checkpoint-bound approval". workflow.py:49-50 reports such an exception as STOPPED_NO_RETRY before any systemd launch. This confirms the expected consumed-namespace safeguard and demonstrates no controller defect in the completed execution. No separate saved terminal transcript of the user-reported latest invocation was available in the scoped evidence; its exact historical arguments, time and emitted reason cannot be independently attested. The original successful session must not be relaunched.

## 8. Evidence integrity

The audit re-ran only read-only evidence verifiers: the historical FULL verifier reconciles 40 consumed outcomes (38 verified, two failures, 28 pairs), and the continuation verifier reconciles 80 new verified outcomes and 88 aggregate pairs. Both exit 0. All 120 original learning job objects, seeds, arms and noise seeds reconcile without duplicate IDs; 40 consumed and 80 continuation IDs are disjoint. Both hash-chained journals and all terminal inventories reconcile. Independent arithmetic checks all 30,208 saved predictions from the 118 verified runs against the exact 256 labels and reproduces every saved confusion matrix, accuracy and FAIL metric. All 120 complete worker event logs independently reconcile noise assignments, cache/query accounting and zero invalid/collision outcomes. No source or learner was executed by this audit. The input-hash index freezes over 43,000 existing files, including runtime/source dependencies and raw evidence.

| Binding | SHA-256 |
| --- | --- |
| Accepted dataset | `e19b009f19dd63d609408ddcf6c694bd86d3ec47f4fd841795e7c43a736cb7f5` |
| Original consumed checkpoint | `5e9aac236a5713966e0b8d07851922806f55c32e67328183ef9eb41e38446440` |
| Final continuation checkpoint | `16c78df5687a27ba5b929112f0b4b2641ab202e143a029bc08b11afe7e97eb6d` |
| Continuation manifest | `a868729241a0ed1c7af64dd96a92f445bbf6a1c2c8c8a44345f131db594b9d33` |
| Continuation release | `2d6076918783425e99d4fc9c1cb6a8747a043295338fc4bdbd1baad88aadda95` |
| Approved continuation authorization | `fbb79a22994069db9c8965e8a57225ee484f2e9d0a8b94f3bcfd4d5018874f25` |


Raw source observations, grammar/DFA graph exports, query logs, noise decisions, saved prediction order, source hashes, cleanup readbacks, session authorizations and process stream hashes remain under their original immutable namespaces. `EVIDENCE_INPUT_SHA256.json` identifies every existing input file checked by this audit; `AUDITED_RESULTS.json`, the 120-run CSV and 90-pair CSV provide machine-readable findings. Publication figures are available as vector PDF and SVG, with PNG previews. `ARTIFACT_SHA256.json` and `SHA256SUMS.txt` identify the derived report bundle. No implementation, source, dataset, historical result, manifest, approval or checkpoint was changed.

## 9. Interpretation and limitations

1. Only QuixBugs/is_valid_parenthesization is analyzed. The approved study was reduced after earlier multi-family incompatibilities and failed validation screening. This is prospective, feasibility-driven selection informed by observed failures; it is not an outcome-independent sample of benchmark programs.

2. The fixed 256-input population consists of strings of lengths 195-255, alphabet () and leading (. It is separated from certified native training-query support (maximum length 194), deliberately testing extrapolation to longer strings. It does not represent arbitrary program inputs or all parentheses strings.

3. PASS means buggy/reference strict-Boolean agreement; FAIL means disagreement. It does not mean syntactically valid versus invalid parentheses. Labels are source-defined agreement observations, not abstract problem-correctness judgements.

4. Class imbalance is 232 PASS and 24 FAIL (90.625% versus 9.375%). Accuracy alone rewards an all-PASS oracle. FAIL recall, false positives and undefined precision/F1 denominators must accompany accuracy.

5. The 30 seeds are repeated stochastic runs of one subject on one reused dataset, not independent subjects or independently resampled validation populations. The 30,208 verified run-input predictions are not independent experimental replicates.

6. Two seed-1010 noisy runs completed their workers but failed post-learning scientific reconstruction. Their metrics remain missing and their statuses remain FAILED_EVALUATION and CAMPAIGN_FATAL. Complete-pair summaries and all-intended missing-pair bounds are both reported; no failed result is imputed or excluded from intended counts.

7. The replay correction preserves native transition insertion order and captures the exact Python/NumPy RNG state and prediction sequence. No learning semantics or new evaluation seed was introduced. The 38 historical verified runs retain their saved predictions under the prior finite-input invariance review; the 80 new runs use captured-state replay. This provenance difference is disclosed rather than silently pooling protocols. Native final-oracle prediction may itself be stochastic; reported accuracy is conditional on the frozen input order and the recorded post-training RNG state, not a universal seed-independent classification of arbitrary inputs.

8. Runtime is descriptive for the actual host and sessions. No statistical-significance test, confidence interval, monotonic per-seed effect, generalization to other subjects/families or robustness claim is made.

## 10. Dissertation-ready RQ1 conclusion

Within this one-subject, length-separated source-agreement case study, increasing online label noise was associated with lower mean held-out accuracy: paired noisy-minus-CLEAN changes were -1.224, -10.587 and -11.086 percentage points at 5%, 10% and 20% assigned noise, respectively. Median paired changes were zero in every arm, and many learned oracles predicted PASS for every input. Higher noise sometimes increased FAIL recall while producing many false alarms. No verified run exceeded the 90.625% majority-PASS accuracy baseline. These descriptive results demonstrate sensitivity in some seeds, not a statistically established or generalizable noise effect. Two scientific-verification failures are retained, leaving 88 of 90 intended comparisons complete.

**Dissertation integration: READY for this explicitly delimited one-subject case study**, including the two preserved failures, the incomplete-pair bounds, reference-agreement label meaning and the documented controller-transcript limitation. This is not completion of the superseded multi-subject design. The replay correction and retrospective motivation of prospective amendments should be disclosed in the methods and threats-to-validity sections. No further learning execution is required to report the existing approved experiment.

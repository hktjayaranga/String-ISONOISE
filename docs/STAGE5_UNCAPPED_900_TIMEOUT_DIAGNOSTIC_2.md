# Stage 5 second 900-second timeout diagnostic

## Research scope

This diagnostic tests a predefined sample of **nine additional** original Stage 5 development units that timed out under the 600-second whole-unit watchdog. It does not replace any original result, alter the official timeout, select N/D for the final experiment, or use reserved-final subjects. The original, first diagnostic, and second diagnostic remain three separate evidence sets.

The frozen [second diagnostic plan](../results/stage5/g2f600/timeout-900-diagnostic-2/plan.json) records the exact identities, scientific settings, original receipt hashes, manifest hashes, source identity and configuration hashes. The [before-run integrity inventory](../results/stage5/g2f600/timeout-900-diagnostic-2/integrity-before.json) covers all 36,771 original experiment files and 62 first-diagnostic files. Git HEAD at preparation was `c49b850d8c4390c65fc3d246d1930bd4afb90867`; the scientific Python source identity was `9defea127a02c87e62fac8b9f300d620ce7ddcf8a6e36d12130ae9ff50982176`. The working tree already contained research development changes; source identity and file hashes, rather than Git HEAD alone, define the executed implementation.

## Verified starting evidence

Reconstruction from the original frozen plan and all 2,700 original audited receipts confirmed **2,571 completed**, **81 `OracleExecutionTimeout`**, and **48 whole-unit `timeout`** outcomes. The 48 original timeout IDs are listed in the plan. The prior [first 900-second diagnostic](STAGE5_UNCAPPED_900_TIMEOUT_PROFILE.md) was checked from its receipt hashes and completion record: three original whole-unit failures completed at 656.503, 712.337 and 312.639 seconds. Its result tree is protected by the integrity inventory above.

The original and retry workflow locks and the first diagnostic lock were free at preparation. The one-time retry campaign's `progress.json` still said `RUNNING` with three terminal retries, but its lock was free and no active Python supervisor appeared in the process snapshot. This diagnostic neither continues nor edits that retry campaign. Available disk was approximately 104 GB, with approximately 1.9 GB available RAM and 2 GB unused swap at preparation. Nine uninstrumented units execute sequentially to avoid deliberate concurrency effects.

## Deterministic selection

The sample excludes the first diagnostic's three IDs. The only original whole-unit timeout for `quixbugs:longest_common_subsequence` was already tested there, so it is not repeated. Five strata cover Codeflaws 41-C and four cover `quixbugs:lcs_length`. Across the nine, N=20 has two units, N=25 has three, and N=30 has four. D ranges from 5 to 29. All original whole-unit failures had noise rate **0.20**, so a different rate is not available for this sample. Seeds 101, 202 and 303 occur four, three and two times respectively.

The nine subject/N/D strata were fixed before execution. In listed order, each stratum selects the eligible original timeout whose seed is currently least represented in the sample; ties go to the lower numeric seed and then lexicographic original ID. The exact IDs were written to `plan.json` before any second-diagnostic unit ran.

| Order | Subject | N/D | Rate | Seed | Original unit ID |
|---:|---|---:|---:|---:|---|
| 1 | Codeflaws 41-C | 20/15 | 0.20 | 101 | `d31dea5510b18bc65e5b453a223a47de576eb82132fe01d5271602b8adfc920d` |
| 2 | Codeflaws 41-C | 20/5 | 0.20 | 202 | `62f6a397c030fb084c48cb7d107c84ac9c06d8286a056a6364711e5dab91116b` |
| 3 | Codeflaws 41-C | 25/18 | 0.20 | 101 | `b61a0b4e56450be52c1494f214d8a3b0330981e50d7fd30d73e2f0978b59e6d9` |
| 4 | Codeflaws 41-C | 30/7 | 0.20 | 303 | `6fd2d0766f58b30203acd57a6533175b360a980ead2fa009b62179ad8f88e040` |
| 5 | Codeflaws 41-C | 30/29 | 0.20 | 202 | `78a55ca6aeb0e57f9823c3e20028daeeb96919fe14374c5f4707ed430a15915b` |
| 6 | QuixBugs `lcs_length` | 25/24 | 0.20 | 101 | `5de2bbec2ad7bf33f3793f7873fea53bc1745a111622a124fd5c9654eda3aaec` |
| 7 | QuixBugs `lcs_length` | 25/6 | 0.20 | 303 | `c5ddbf5d21955ea39f89c56c155e80eb39d2a3deb005c59a45c6fdb9e9cd31d9` |
| 8 | QuixBugs `lcs_length` | 30/29 | 0.20 | 101 | `292352e68fbdfc33e94b5baad9828cc42bb650ad07b6dfeef05f1234bda30896` |
| 9 | QuixBugs `lcs_length` | 30/15 | 0.20 | 202 | `e24ad812e79e0d29a82f2b6681962799cd6f3ac2264a994cb66a207af54bc3ba` |

## Execution and verification method

The [runner](../tools/stage5/second_900_diagnostic.py) uses the existing audited unit worker. The only changed settings field is the fresh `unit_output` path; the 900-second limit is passed to the external supervisor and appears in its new receipt. Source, benchmark executables, evidence, manifests, validation, seed, rate, N/D, learner, mutation, query accounting and baselines remain frozen. The per-program oracle watchdog stays at 2 seconds. Codeflaws retains its 2-second C kill grace; the C grace field in QuixBugs settings is unused and unchanged. No maximum relabelling budget is present. A terminal 900-second timeout is retained as failure and never retried automatically.

The runner takes the original, retry, first-diagnostic and new-diagnostic locks, checks artifact hashes and source identity, writes progress atomically, and refuses to resume an unreceipted partial unit. The separate [independent auditor](../tools/stage5/audit_second_900_diagnostic.py) will recreate selection from the original plan, verify all receipt and artifact hashes, compare every scientific setting, and use the historical Stage 5 auditor to reconstruct noise, traces, query counts, baselines and recovery metrics for completed units. No unit outcome is changed by the audit.

## Verified outcomes

The [independent audit](../results/stage5/g2f600/timeout-900-diagnostic-2/independent-audit.json) reports **PASS: nine planned units, nine completed, zero 900-second whole-unit timeouts**. The [machine summary](../results/stage5/g2f600/timeout-900-diagnostic-2/summary.json) links each result and receipt hash. All nine were original 600-second whole-unit `timeout` outcomes. Wall times below are from fresh 900-second supervisor receipts, rounded to three decimals; every row passed evidence verification.

| Order | Subject | N/D | Original outcome | 900-second outcome | New wall time (s) | Passes | Disagreement trials | Verification |
|---:|---|---:|---|---|---:|---:|---:|---|
| 1 | Codeflaws 41-C | 20/15 | timeout | completed | 659.634 | 36 | 136,080 | PASS |
| 2 | Codeflaws 41-C | 20/5 | timeout | completed | 696.843 | 37 | 139,860 | PASS |
| 3 | Codeflaws 41-C | 25/18 | timeout | completed | 826.457 | 36 | 170,100 | PASS |
| 4 | Codeflaws 41-C | 30/7 | timeout | completed | 850.282 | 31 | 175,770 | PASS |
| 5 | Codeflaws 41-C | 30/29 | timeout | completed | 703.213 | 24 | 136,080 | PASS |
| 6 | QuixBugs `lcs_length` | 25/24 | timeout | completed | 694.326 | 33 | 136,125 | PASS |
| 7 | QuixBugs `lcs_length` | 25/6 | timeout | completed | 691.840 | 33 | 136,125 | PASS |
| 8 | QuixBugs `lcs_length` | 30/29 | timeout | completed | 807.163 | 33 | 163,350 | PASS |
| 9 | QuixBugs `lcs_length` | 30/15 | timeout | completed | 669.984 | 27 | 133,650 | PASS |

The new sample spans **659.634–850.282 seconds**, with median **696.843 seconds**. Three units exceeded 800 seconds; the slowest left only **49.718 seconds** before the 900-second watchdog. No new unit finished within 600 seconds. Their original 600-second records remain failures in the original 2,700-run dataset.

### Combined evidence, kept separate by campaign

| Campaign | Original failure units tested | Completed under 900 s | Still timed out at 900 s | Wall times (s) |
|---|---:|---:|---:|---|
| First diagnostic | 3 | 3 | 0 | 656.503, 712.337, 312.639 |
| Second diagnostic | 9 | 9 | 0 | 659.634, 696.843, 826.457, 850.282, 703.213, 694.326, 691.840, 807.163, 669.984 |
| Combined diagnostic observations | 12 | 12 | 0 | 11 above 600 seconds; one below 600 seconds |

By subject across **both** diagnostics: Codeflaws 41-C **6/6 completed**, `lcs_length` **5/5**, `longest_common_subsequence` **1/1**. By N: N=20 **3/3**, N=25 **4/4**, N=30 **5/5**. These are descriptive rates for selected cases, not estimated success probabilities for the 48 original timeouts. All three affected subjects appear across the combined diagnostics; the sole `longest_common_subsequence` whole-unit timeout has only one rerun. The 36 other original whole-unit timeouts have unknown 900-second outcomes. The 81 original `OracleExecutionTimeout` outcomes are separate 2-second program-watchdog failures and were not targeted by this whole-unit study.

## Computational profile and variability

In completed rate-0.20 units, the saved trace permits exact counts of scored inputs times N per correction pass. Within the **new** sample, wall time and disagreement-trial count correlate strongly: Pearson r=0.984 for five Codeflaws units and r=0.995 for four `lcs_length` units. These small, selected groups show workload association, not causal attribution. The first diagnostic's `longest_common_subsequence` rerun finished in 312.639 seconds after its original 600-second timeout, establishing material run-to-run variation for that unit. Different seeds, N/D values and occasional host load also limit direct runtime comparisons across the nine new units.

The previous [Codeflaws profiling control](../results/stage5/g2f600/timeout-900-diagnostic/profile-reference/summary.json) measured a previously successful N=10/D=9, rate-0.05 unit. Separate [QuixBugs profiling controls](../results/stage5/g2f600/timeout-900-diagnostic-2/profile-controls/lcs_length/summary.json) for `lcs_length` and [for `longest_common_subsequence`](../results/stage5/g2f600/timeout-900-diagnostic-2/profile-controls/longest_common_subsequence/summary.json) also reused previously successful rate-0.05 units in fresh output paths. In each, the new trace and outcome metrics matched the original. These profiles were run **after** the nine uninstrumented diagnostic outcomes; their wall times do not replace any 900-second measurements.

| Profiled subject | Disagreement cumulative time (s) | Fresh learner builds | Learner build cumulative (s) | Character feature `fit_transform` (s) | Decision Tree `fit` (s) | Mutation (s) | Program `run` (s) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Codeflaws 41-C | 107.19 | 13,249 | 87.37 | 37.93 | 23.58 | 1.36 | 2.63 |
| `lcs_length` | 91.63 | 13,221 | 72.52 | 24.91 | 19.70 | 1.80 | 2.98 |
| `longest_common_subsequence` | 18.43 | 3,071 | 13.78 | 4.44 | 3.92 | 0.45 | 2.44 |

These are **nested cumulative** profiler times: feature extraction and tree fit sit inside learner build, which mostly sits inside disagreement. Do not sum the columns. The measurements confirm repeated feature construction and Decision Tree retraining as substantial costs in successful reference units for all three affected subjects; string mutation is much smaller there. Program invocation costs are also smaller in these controls, though the `longest_common_subsequence` subject has separate original individual-oracle timeouts and cannot be generalized from a successful low-rate control. Original versus profiled worker times were 53.36→110.37 seconds for Codeflaws, 83.42→94.88 for `lcs_length`, and 41.37→21.00 for `longest_common_subsequence`; identical traces with such timing variation underline that profiler times are not estimates of the uninstrumented expensive units' exact function times. No algorithm optimization was made.

A possible **separate** optimization study could investigate avoiding redundant feature work or learner rebuilds. It would require proof of scientific equivalence: identical per-input disagreement scores and ranking, correction sequence, trusted labels and QR, noise and Random-baseline identities, terminal outcomes, and recovery metrics across representative subjects and seeds before any use in a revised protocol. It is not part of this timeout diagnostic.

## Integrity and independent audit

The runner's [after-run integrity record](../results/stage5/g2f600/timeout-900-diagnostic-2/integrity-after.json) and independent auditor both confirm that all **36,771 original experiment files** and **62 first-diagnostic files** match their before-run SHA-256 inventories. The new `raw` directory contains exactly the nine planned diagnostic identities, each with one new 900-second receipt and no unplanned attempt. Original-to-diagnostic settings match except for `unit_output`; the timeout change lives in the audited supervisor receipt. The original program watchdog remains 2 seconds, and Codeflaws C kill grace remains 2 seconds. Frozen noise manifests were checked by SHA-256. The auditor independently reconstructed the completed units' traces, corrections, query counts, query-matched Random baseline, detection metrics and fixed-tree recovery metrics using the existing historical Stage 5 auditing logic; only its receipt verifier was adapted to expect 900 rather than 600 seconds. Relevant tests passed: **42** in the audited-unit, runner and Stage 5 handoff suites. The original experiment's 2,700 outcomes and the first diagnostic's three outcomes were not rewritten or merged with these results.

## Recommendation and remaining decisions

**900 seconds worked for all 12 original whole-unit timeout cases actually tested** across the two diagnostics, including four new N=30 units and three new N=25 units. The second sample demonstrates that a 900-second watchdog can reduce the observed 600-second whole-unit failure count for selected development workloads. It does **not** establish that all 48 original failures would complete, nor that 900 seconds is a robust limit for a new 2,700-unit pilot: 36 remain untested, the nine-unit size was practical rather than statistically justified, selection was deliberately stratified rather than random, three measured runs ended above 800 seconds, and the longest ended within 50 seconds of the boundary. The appropriate official full-experiment timeout therefore remains **unresolved**.

**Recommended next action:** before proposing another full Stage 5 pilot, run a small, separately approved tail-risk study on the three units that completed above 800 seconds, with repeated uninstrumented timings and diagnostic-only phase timing or system-load measurements. Use that evidence to judge whether the narrow 900-second margin is stable. In parallel, scope a separate scientific-equivalence-gated performance study of repeated feature extraction and tree fitting. Then present a frozen timeout and protocol proposal for researcher approval. Any official timeout change, algorithm optimization, full Stage 5 rerun or N/D freeze requires a separate researcher decision. Stage 6, reserved-final subjects and RQ1 remain outside this work.

# Stage 5 development whole-unit timeout profile

## Scope and evidence boundary

This is a diagnostic study of the original uncapped Stage 5 development pilot. The original 600-second experiment remains the primary record. All 900-second runs write only to `results/stage5/g2f600/timeout-900-diagnostic`. The existing one-time 600-second retry campaign is separate. No Stage 6 or reserved-final subject is used.

The diagnostic runner is [`tools/stage5/profile_900_diagnostic.py`](../tools/stage5/profile_900_diagnostic.py). Its fixed three-unit plan, source identity, full original settings and original receipt hashes are in [`plan.json`](../results/stage5/g2f600/timeout-900-diagnostic/plan.json). Its `unit_output` path is the sole settings change. Fresh paths have no receipt to reuse. The runner checks the original whole-unit receipts at 600 seconds, executes with the existing audited worker at 900 seconds, then verifies each new receipt. It holds the original and retry workflow locks and hashes the complete original tree before and after. The individual oracle timeout remains 2 seconds. The Codeflaws C kill grace remains 2 seconds; QuixBugs retains its original unused C setting of 0.1 seconds.

## Original outcomes and affected configurations

An independent enumeration of all `uncapped-pilot-experiment/raw/*/receipt.json` and their paired results found **2,700 terminal units**: **2,571 completed**, **81 `OracleExecutionTimeout`**, and **48 whole-unit `timeout`**. The counts agree with the prior independent audit. Every whole-unit receipt records a 600-second watchdog and SIGKILL, with a wall duration just over 600 seconds. All 48 had noise rate 0.20. Their logs are empty; their saved artifacts end after `validation.jsonl` and before method datasets. This locates the broad phase but cannot identify the active function at termination.

| Subject | Whole-unit timeouts | Affected N/D pairs, with count per pair |
|---|---:|---|
| `codeflaws:41-C-bug-10643130-10643148` | 28 | 20/0:2, 20/5:2, 20/10:1, 20/15:1; 25/0:3, 25/6:2, 25/12:2, 25/18:2; 30/0:3, 30/7:3, 30/15:3, 30/22:2, 30/29:2 |
| `quixbugs:lcs_length` | 19 | 25/0:3, 25/6:2, 25/18:1, 25/24:1; 30/0:3, 30/7:3, 30/15:3, 30/22:2, 30/29:1 |
| `quixbugs:longest_common_subsequence` | 1 | 30/0:1 |

By N, the 48 divide into 6 at N=20, 16 at N=25 and 26 at N=30. The 81 oracle timeouts involve `lcs_length` (5) and `longest_common_subsequence` (76). These are a separate 2-second safeguard outcome.

## Existing successful-unit runtime and computational evidence

Wall times are supervisor receipt `elapsed_seconds`, not CPU times. For completed units: all subjects together **n=2,571, median 2.222 s, p95 337.760 s, maximum 595.892 s**. The affected subjects are much slower:

| Subject | Completed units | Median (s) | p95 (s) | Maximum (s) |
|---|---:|---:|---:|---:|
| Codeflaws 41-C | 197 | 209.530 | 501.276 | 594.924 |
| QuixBugs `lcs_length` | 201 | 234.785 | 526.281 | 595.892 |
| QuixBugs `longest_common_subsequence` | 148 | 207.473 | 369.444 | 585.759 |

The saved traces permit an exact count of completed disagreement trials: for each correction pass, the number of scored general inputs multiplied by N. At rate 0.20, Pearson correlation between successful-unit runtime and trial count is 0.986 for Codeflaws 41-C (47 successes), 0.971 for `lcs_length` (54), and 0.933 for `longest_common_subsequence` (13). In these groups, trial counts reach 130,410, 132,000 and 58,140 respectively. The implementation fits a fresh Decision Tree for every disagreement trial after a string mutation, then can repeat the full scored pass after a correction. Random relabelling follows String-ISONOISE and makes only the matched number of individual oracle queries; the four recovery models are evaluated after the method datasets are saved. The common timeout artifact boundary and runtime-to-trial relationship support disagreement and repeated fitting as the dominant workload. They do not by themselves measure time in mutation, feature extraction, tree fitting or external program execution individually. Per-operation timing from a separate profiler control is recorded below when available.

## Selected 900-second diagnostic sample

The sample contains one original whole-unit timeout from each affected subject and spans N=20, 25 and 30, all at D=0 and rate 0.20. It tests whether more wall time helps at three workload sizes while keeping the sample small. D>0 and the other seeds remain outside the sample.

| Subject | N/D | Rate | Seed | Original unit ID | Original wall time (s) |
|---|---:|---:|---:|---|---:|
| Codeflaws 41-C | 20/0 | 0.20 | 101 | `e2a162c237081a812974cf9b644d7c6379c4e2bc3212040556aeb3676a6e0c22` | 600.059 |
| QuixBugs `lcs_length` | 25/0 | 0.20 | 101 | `a85b48a80c877dbafd32d69cb9e3623f473c0ba4bee857d0b3765e45d50bceb6` | 600.042 |
| QuixBugs `longest_common_subsequence` | 30/0 | 0.20 | 202 | `a4a9178f7175e03026fd29bf574099dd69cc58cd18e8b9551aaa29893254779d` | 600.048 |

## Per-operation timing control

The original 48 killed workers have no function timing logs. A separate `cProfile` control used an **already successful** Codeflaws 41-C unit (N=10, D=9, rate 0.05, seed 303) with only its output path changed. It completed with an identical trace and identical outcome metrics to the original. Its original unprofiled worker runtime was 53.36 seconds; the profiled worker took 110.37 seconds. Consequently the figures below establish relative costs in this control, not uninstrumented absolute times for the three timeout units. The [control summary](../results/stage5/g2f600/timeout-900-diagnostic/profile-reference/summary.json) and [raw profile](../results/stage5/g2f600/timeout-900-diagnostic/profile-reference/worker.pstats) preserve the measurements.

| Operation in profile control | Calls | Cumulative profiled seconds |
|---|---:|---:|
| `calculate_string_disagreement` | 1,323 | 107.19 |
| `build_detection_oracle` | 13,249 | 87.37 |
| Character-count `fit_transform` | 13,249 | 37.93 |
| Decision Tree `fit` | 13,249 | 23.58 |
| `predict_many` | 26,746 | 18.52 |
| C oracle `run` | 152 | 2.63 |
| `mutate_string` | 13,230 | 1.36 |
| `random_relabelling` | 1 | 0.56 |

These are **nested cumulative** times and must not be added. `fit_transform` and Decision Tree `fit` are components of `build_detection_oracle`; the latter is inside disagreement. In this Codeflaws control, repeated feature construction and tree fitting are confirmed major costs, while C program runs and string mutations are much smaller measured costs. This control does not directly profile the two QuixBugs timeout units. The 2-second individual oracle watchdog remains relevant to their separate `OracleExecutionTimeout` outcomes.

## 900-second diagnostic outcomes

All three fresh audited receipts record `timeout_seconds: 900`. The original and diagnostic settings match in every field except `unit_output`; source identity, evidence, N/D, rate, seed, algorithm, learner, 2-second oracle limit and C program grace remain original. The three noise manifests predate the diagnostics (15 October versus diagnostic starts on 18 October). The runner found no preexisting diagnostic receipt and verified each new result. [Machine summary](../results/stage5/g2f600/timeout-900-diagnostic/summary.json) contains receipt hashes, settings comparisons and trace counts.

| Subject | N/D | Original 600-second outcome | New outcome | New wall time (s) | Passes | Disagreement trials | Corrections |
|---|---:|---|---|---:|---:|---:|---:|
| Codeflaws 41-C | 20/0 | timeout, 600.059 s | completed | 656.503 | 36 | 136,080 | 35 |
| QuixBugs `lcs_length` | 25/0 | timeout, 600.042 s | completed | 712.337 | 34 | 140,250 | 33 |
| QuixBugs `longest_common_subsequence` | 30/0 | timeout, 600.048 s | completed | 312.639 | 21 | 64,260 | 20 |

**Selected-sample result: 3 completed, 0 whole-unit timeouts.** The first two needed more than 600 seconds and finished below 900. The third completed in less than 600 seconds on rerun, demonstrating substantial run-to-run variability; the saved original artifacts cannot identify whether contention, oracle execution variation or another transient caused its first timeout. It is therefore not evidence that this subject needs a 900-second limit. The original 600-second failures remain failures in the primary experiment; diagnostic successes were not substituted into its analysis. [Diagnostic completion](../results/stage5/g2f600/timeout-900-diagnostic/completion.json) records an unchanged original tree across 36,771 hashed files.

## Interpretation and next step

The 900-second limit was **adequate for these three selected units**. Two completions between 600 and 900 seconds justify considering additional wall time for expensive development units. Three units out of 48, all at D=0, do **not** establish that 900 seconds is adequate for the full failure set or justify freezing the official timeout. The sample leaves D>0, many seeds and the upper tail of N=25/30 workloads untested. Successful units already reach almost 596 seconds, so a 900-second ceiling could still censor larger workloads. The profile control identifies repeated feature extraction and Decision Tree training as the measured bottleneck for one Codeflaws setting; function-level cost in the timed-out QuixBugs settings is still inferred from code and trace counts.

Before another full Stage 5 pilot, run a **second small, preregistered diagnostic sample** from the remaining original whole-unit timeouts, stratified across high D values and N=25/30 for Codeflaws 41-C and `lcs_length`, and repeat the anomalous `longest_common_subsequence` unit once to assess variability. Keep outputs separate, record host load and per-phase timings in diagnostics, and preserve the 2-second oracle safeguard. Review the resulting completion times and any 900-second failures before deciding whether to propose an official timeout change. Do not automatically rerun all 48 or alter the original pilot.

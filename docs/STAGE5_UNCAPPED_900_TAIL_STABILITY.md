# Stage 5 900-second tail runtime stability diagnostic

## Objective and evidence boundary

This study repeated the three slowest **successful** units in the second 900-second development diagnostic twice each. It measures stability of the 900-second whole-unit limit for those three exact scientific units. The six attempts were uninstrumented, sequential, and placed only in [`timeout-900-tail-stability`](../results/stage5/g2f600/timeout-900-tail-stability/). They are diagnostic observations, not substitutions into the original 2,700-unit Stage 5 result set. No scientific algorithm, protocol parameter, official timeout, or original artifact was changed.

The original 600-second experiment still has **2,700 terminal units: 2,571 completed, 81 `OracleExecutionTimeout`, and 48 whole-unit `timeout`**. This was independently recounted from the original `raw/*/result.json` files during this study. The [first 900-second diagnostic](../results/stage5/g2f600/timeout-900-diagnostic/summary.json) has three fresh completed receipts at **656.503, 712.337, and 312.639 seconds**; its summary values and receipt hashes were rechecked. The [second diagnostic](../results/stage5/g2f600/timeout-900-diagnostic-2/summary.json) has nine independently audited completions. Its three slowest receipt durations are exactly **850.282043689, 826.457276968, and 807.163027876 seconds**. Thus the two prior diagnostics tested **12 distinct** original 600-second whole-unit failures, all of which completed at 900 seconds. The other **36** original whole-unit failures remain untested at 900 seconds.

## Frozen selection and execution plan

The [six-attempt plan](../results/stage5/g2f600/timeout-900-tail-stability/plan.json) was saved at 2026-10-18 17:55:14 UTC, before the first attempt began, with SHA-256 `df4fdcf3e3c85307e68ca16393b8c4e501f64e765de9c42dd563a053eda3fd9b`. It selected the top three among all nine second-diagnostic completions by descending audited receipt duration. Two repetitions per selected original unit were fixed in round-robin order: ranks 1–3 for repetition 1, then ranks 1–3 for repetition 2. No selection depended on a new outcome.

| Rank | Subject | N/D | Rate | Seed | Original 600-second unit ID | Previous 900-second diagnostic ID |
|---:|---|---:|---:|---:|---|---|
| 1 | Codeflaws `41-C-bug-10643130-10643148` | 30/7 | 0.20 | 303 | `6fd2d0766f58b30203acd57a6533175b360a980ead2fa009b62179ad8f88e040` | `53b429e8e159db336a5928dd4a0cb0ec6bbd218da81e257cec2ef28cb4a6d2f2` |
| 2 | Codeflaws `41-C-bug-10643130-10643148` | 25/18 | 0.20 | 101 | `b61a0b4e56450be52c1494f214d8a3b0330981e50d7fd30d73e2f0978b59e6d9` | `119c3da0af4def2bed01b33077251484aaa8578705427d3b196916510ce46725` |
| 3 | QuixBugs `lcs_length` | 30/29 | 0.20 | 101 | `292352e68fbdfc33e94b5baad9828cc42bb650ad07b6dfeef05f1234bda30896` | `b1e3c9a4b799f0ac66ae38e838cda19dd79ac9e516c0e296736d4079b1f5cf9a` |

All three original receipts are 600-second whole-unit timeouts; all three previous diagnostic receipts are verified 900-second completions. The plan preserves each unit's original settings and only changes `unit_output` to a fresh attempt identity. The external whole-unit supervisor receives 900 seconds and records it in each new receipt. The individual oracle execution timeout remains **2 seconds**. Codeflaws retains its **2-second C kill grace**. The QuixBugs C-grace settings field is unchanged and unused for that benchmark. Original executables, N/D, seed and random streams, rate and noise manifest, training and validation data, trusted inputs, mutation, Decision Tree, disagreement, natural correction-loop termination, actual QR accounting, and query-matched Random baseline are unchanged. There is no B budget.

The plan records Git HEAD `c49b850d8c4390c65fc3d246d1930bd4afb90867`, scientific source identity `9defea127a02c87e62fac8b9f300d620ce7ddcf8a6e36d12130ae9ff50982176`, scientific file hashes, previous plan and audit hashes, original receipt and result hashes, noise-manifest hashes, exact attempt IDs, and full settings. Git had pre-existing working-tree changes; the frozen source identity and scientific file hashes were checked again by the runner. Before launch, the original, retry, first-diagnostic and second-diagnostic workflow locks were free, no relevant supervisor was observed, and approximately 104 GB of disk space was free. The old retry progress file retained a stale `RUNNING` label, but its lock was free and no retry supervisor was active.

## Six fresh outcomes

All six planned identities executed exactly once and **all six completed**. The [progress file](../results/stage5/g2f600/timeout-900-tail-stability/progress.json) is terminal (`EXECUTION_FINISHED`, six completed). Durations below are monotonic wall-clock values from the [independently audited receipts](../results/stage5/g2f600/timeout-900-tail-stability/independent-audit.json), rounded to three decimals. Each row has a fresh receipt started after plan creation; adjacent receipt timestamps establish sequential execution.

| Order | Subject | N/D | Repetition | Fresh attempt ID | Outcome | Wall time (s) |
|---:|---|---:|---:|---|---|---:|
| 1 | Codeflaws 41-C | 30/7 | 1 | `31e186d1b6b03e3b0f22c457ebbe11ecdf1a79ab424907032485106e0b563c01` | completed | 811.513 |
| 2 | Codeflaws 41-C | 25/18 | 1 | `3c825979b3146e1a5e0968027af7bf2ab28676a4c9fef49d5cf1b5a58d9f64ee` | completed | 790.943 |
| 3 | `lcs_length` | 30/29 | 1 | `68781d193bed632d3581a86c91dcf7467cd19ac74455b2dd990a1a8117bf65e2` | completed | 788.015 |
| 4 | Codeflaws 41-C | 30/7 | 2 | `35be01859a445b9354ff681cb030067823767e7ff26dd32dccd2053a8d4988c5` | completed | 816.159 |
| 5 | Codeflaws 41-C | 25/18 | 2 | `0837452db41da8918cebffbe09b6b3631a0ac6dd3d27a0daa42ca773f700ccfc` | completed | 795.730 |
| 6 | `lcs_length` | 30/29 | 2 | `b956a9a901bf2e4d7509dfb66600792216067cf844c2f3b40eaa890734e00502` | completed | 784.413 |

The six new successful runtimes range from **784.413 to 816.159 seconds**, with mean **797.795 seconds**. There were **zero** new whole-unit timeouts and **zero** new individual-oracle timeout outcomes. The [machine summary](../results/stage5/g2f600/timeout-900-tail-stability/summary.json) retains unrounded values and links to each attempt's audited receipt, result and workload record.

## Within-unit stability

The mean, minimum and maximum here use **successful completion times only**. There are no censored observations in this six-attempt campaign; any future timeout must remain a timeout, not be assigned an exact 900-second completion time.

| Subject | N/D | Previous (s) | New 1 (s) | New 2 (s) | Completed | Min (s) | Mean (s) | Max (s) | Range (s) | Minimum observed margin to 900 (s) | Timeouts |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Codeflaws 41-C | 30/7 | 850.282 | 811.513 | 816.159 | 3/3 | 811.513 | 825.985 | 850.282 | 38.769 | **49.718** | 0 |
| Codeflaws 41-C | 25/18 | 826.457 | 790.943 | 795.730 | 3/3 | 790.943 | 804.377 | 826.457 | 35.514 | 73.543 | 0 |
| `lcs_length` | 30/29 | 807.163 | 788.015 | 784.413 | 3/3 | 784.413 | 793.197 | 807.163 | 22.750 | 92.837 | 0 |

The strongest warning is the Codeflaws 30/7 unit: its largest measured runtime left **49.718 seconds**, about 5.5% of the 900-second limit. Its observed within-unit spread was **38.769 seconds**. These are three observations, not an upper bound on future time. All six new executions happened to be faster than their respective previous diagnostic runs. That direction cannot be generalized; host and process effects were not continuously instrumented.

For each unit, the previous result and both repeats have the same saved scientific trace and workload counts:

| Subject | N/D | Correction passes | Scored inputs across passes | N-weighted disagreement trials | Actual trusted queries (QR) |
|---|---:|---:|---:|---:|---:|
| Codeflaws 41-C | 30/7 | 31 | 5,859 | 175,770 | 39 |
| Codeflaws 41-C | 25/18 | 36 | 6,804 | 170,100 | 45 |
| `lcs_length` | 30/29 | 33 | 5,445 | 163,350 | 46 |

The preliminary byte-level comparisons also found identical trace, correction, method dataset, Random-baseline selection, cache and validation artifacts between each new completion and its previous diagnostic counterpart. The independent audit reconstructed those outputs rather than relying only on byte equality. Repeated full scoring after correction, multiplied by N and fresh tree fitting per trial, explains the high computational work in these units. The identical work counts alongside differing wall times confirm runtime variation for the same scientific workload; they do not identify a particular transient cause. Resource snapshots at each attempt's start and end show available memory and disk headroom, with varying 1-minute host load. Endpoint snapshots cannot rule out contention between samples or quantify its contribution.

Previous **profiling-only controls**, separate from these six uninstrumented timings, measured Codeflaws disagreement at 107.19 cumulative seconds with 13,249 learner builds; within those builds, character feature `fit_transform` took 37.93 seconds and Decision Tree `fit` 23.58 seconds. The `lcs_length` control measured 91.63 seconds of disagreement and 13,221 learner builds, including 24.91 seconds of feature construction and 19.70 seconds of tree fitting. A `longest_common_subsequence` control showed the same qualitative pattern at smaller scale. Those are nested cumulative profiler times and must not be added. Mutation and executable `run` time were much smaller in these successful controls. They confirm repeated feature construction and Decision Tree fitting as substantial measured costs in **control units**; exact per-operation time in these three expensive units was not measured. No profiling instrumentation or optimization was added to the six timing runs.

## Independent audit and preservation

The [independent audit](../results/stage5/g2f600/timeout-900-tail-stability/independent-audit.json) reports **PASS, six checked, six completed**, and records each attempt's result and receipt SHA-256. Its own SHA-256 is `f913af7d6261fafd4b9f9c80bc33a84b4c8b5e57c89b62788e5075b32e3f99c2`. It reconstructed selection from the nine prior audited rows, checked all six deterministic attempt IDs and the exact original-to-diagnostic mapping, verified fresh sequential 900-second receipts, full artifact hashes, source and noise hashes, and equality of all scientific settings except output path. It used the historical Stage 5 auditor with only its receipt-verifier expectation changed to 900 seconds to independently reconstruct noise, saved trace/ranking/corrections, trusted queries, query-matched Random baseline, detection and recovery metrics. All six completed scientific results were internally consistent. No unplanned raw identity appeared.

The [before-run SHA-256 inventories](../results/stage5/g2f600/timeout-900-tail-stability/integrity-before.json) and [saved after-run SHA-256 inventories](../results/stage5/g2f600/timeout-900-tail-stability/integrity-after-inventory.json) match exactly for all **36,771 original experiment files**, **62 first-diagnostic files**, and **167 second-diagnostic files**. The runner's [integrity result](../results/stage5/g2f600/timeout-900-tail-stability/integrity-after.json) and independent auditor repeated that full comparison. The original 600-second failures and the earlier 12 diagnostic outcomes were not overwritten or merged. Relevant audited-unit, runner and Stage 5 handoff regression suites passed: **42 tests**. The new diagnostic runner, auditor and summarizer also passed Python syntax checks.

## Interpretation and next decision

**900 seconds is a defensible candidate whole-unit timeout for planning a redesigned Stage 5 development pilot, with explicit tail risk.** It completed all **12 distinct** selected original whole-unit failures in the earlier diagnostics and all **six additional repetitions** here. The repeated N=25 and N=30 workloads retained their scientific traces while completing under 900 seconds. This is stronger evidence than one completion per slow unit, and it supports expecting some reduction in the original 48 whole-unit timeouts if a future pilot adopts 900 seconds.

It does **not** demonstrate that 900 seconds will complete every future unit or all 48 original failures. The 36 untested original whole-unit failures have unknown 900-second outcomes. The 12 distinct cases were deliberately selected, not a probability sample; the six new runs are repetitions of only three. The first diagnostic also included a unit that took only 312.639 seconds on rerun after originally reaching 600 seconds, illustrating broader run-to-run variability. The closest observed success here left 49.718 seconds, with 38.769 seconds of observed spread for that same unit, so a modest adverse timing shift could exhaust the margin. The 81 original `OracleExecutionTimeout` outcomes are a different 2-second program-watchdog issue and are unaffected by increasing the whole-unit ceiling. The proper final full-experiment timeout and acceptable failure rate remain researcher protocol decisions.

**Recommended next action:** present a proposed revised Stage 5 development protocol to the researcher with 900 seconds as a candidate limit, a prespecified way to retain and analyse whole-unit timeouts, resource-monitoring provisions, and the unresolved 36-case and narrow-margin risks. Obtain explicit approval before changing the official timeout or launching another full 2,700-unit pilot. If the research goal demands stronger assurance against tail censoring, first authorize a separate targeted performance/equivalence study of repeated feature construction and tree fitting or more tail measurements; do not select an arbitrary longer timeout from these data. Any optimization would require demonstrated identity of disagreement scores, correction sequence, trusted labels and QR, noise and Random-baseline identities, terminal outcomes, and recovery metrics across representative subjects and seeds before protocol use. N/D selection, reserved-final subjects, Stage 6 and RQ1 remain outside this diagnostic.

Reproduction and evidence: [runner](../tools/stage5/tail_stability_900.py), [frozen plan](../results/stage5/g2f600/timeout-900-tail-stability/plan.json), [progress](../results/stage5/g2f600/timeout-900-tail-stability/progress.json), [completion](../results/stage5/g2f600/timeout-900-tail-stability/completion.json), [auditor](../tools/stage5/audit_tail_stability_900.py), [audit](../results/stage5/g2f600/timeout-900-tail-stability/independent-audit.json), [summarizer](../tools/stage5/summarize_tail_stability_900.py), and [summary](../results/stage5/g2f600/timeout-900-tail-stability/summary.json).

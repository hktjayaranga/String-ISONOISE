# Stage 5 missing-group forensics: longest_common_subsequence at requested noise 0.20

**Scope:** original 600-second development pilot only. This is a read-only investigation. No experimental unit, buggy program, or oracle learner was executed.

## Evidence and method

The independent [recheck script](../tools/stage5/recheck_problem1_review.py) reads the [frozen 2,700-unit plan](../results/stage5/g2f600/uncapped-pilot-preparation/experiment-plan.json), [original independent scientific audit](../results/stage5/g2f600/uncapped-recovery/original-independent-audit.json), [noise preflight](../results/stage5/g2f600/uncapped-pilot-preparation/noise-preflight.json), [development allocation](../results/stage5/g2f600/corpus-report/clean-accepted-subjects.json), original unit result/receipt files, and the proposed selection policy. It reimplements settings and artifact hashing with Python standard-library code and computes eligibility and intersection sets without importing the revised selector or its auditor. It cross-checks, but does not rerun, the saved scientific trace audit. The complete 24-cell identities, source/receipt paths, hashes, requested and realized rates, outcomes, runtimes, failure reasons, and seed blockers are in [STAGE5_PROBLEM1_INDEPENDENT_RECHECK.json](STAGE5_PROBLEM1_INDEPENDENT_RECHECK.json).

All **2,700** planned unit identities, result and receipt hashes, 600-second receipt settings, and frozen 108-case noise-preflight identities passed this recheck. Outcomes are **2,571 completed**, **81 `OracleExecutionTimeout`**, and **48 whole-unit `timeout`**. The 25 N/D configurations have exactly 108 planned development cases each. Every configuration reaches the proposed count minimum of 98, but only these eight retain all 36 subject/requested-rate groups: **10/0, 10/2, 10/7, 10/9, 15/14, 20/19, 25/24, and 30/29**.

## Exact 24-unit status matrix

`C` means a valid completed original unit. `O` means original `OracleExecutionTimeout` from the individual 2-second watchdog. Parentheses show the saved **unit result runtime in seconds**, not the duration of the individual timed-out executable call. Every receipt passed artifact/settings validation. The full original unit ID and paths for each cell are in the machine record's `target_matrix`.

| N | D | Seed 101 | Seed 202 | Seed 303 | Group covered individually? |
|---:|---:|---|---|---|---|
| 10 | 0 | C (163.69) | C (156.48) | C (159.66) | Yes |
| 10 | 2 | C (160.66) | O (159.92) | O (202.63) | Yes |
| 10 | 7 | O (238.58) | C (309.08) | O (200.49) | Yes |
| 10 | 9 | O (240.95) | C (308.54) | O (200.10) | Yes |
| 15 | 14 | O (313.54) | C (376.68) | O (268.76) | Yes |
| 20 | 19 | C (439.48) | O (410.45) | O (339.66) | Yes |
| 25 | 24 | C (544.88) | C (515.84) | C (459.09) | Yes |
| 30 | 29 | C (577.61) | C (584.06) | O (347.22) | Yes |

The three requested-0.20 noise instances are distinct by seed and shared by N/D configurations for the *same* seed. Their preflight manifest SHA-256 values are `8e51a55ed3419acc4546e23c0d008d9b85a64aa8a0b98bc390239d09342b585d` (101), `27c3e50ab6e0a62aca757e49a47e1d2cf32ef2223699f5c21902037f725cac9f` (202), and `20a2bdbcc559c7be5ed9db42b5986393af438c7550a35953568642d4c8d8d9` (303). Each selected 20 flips from 102 eligible inputs, giving a **realized eligible rate of 20/102 ≈ 0.1961**. Requested rate 0.20 remains the case identity. The saved completed-unit audit records a realized total-training rate of 20/104 ≈ 0.1923; it is not available as a completed-unit result field for failures.

## Why no seed enters the intersection

The common-case identity is `(subject, requested noise rate, seed)`, with N/D identifying the candidate configuration. Each eligible configuration has at least one completed seed in this group, satisfying individual coverage. The exact seed blockers are:

| Seed | Configurations that did not complete | Failure type |
|---:|---|---|
| 101 | 10/7, 10/9, 15/14 | `OracleExecutionTimeout` in all three |
| 202 | 10/2, 20/19 | `OracleExecutionTimeout` in both |
| 303 | 10/2, 10/7, 10/9, 15/14, 20/19, 30/29 | `OracleExecutionTimeout` in all six |

Thus no case in this subject/rate group completed in **all eight** eligible configurations. The all-configurations intersection has **98/108 cases**, meeting the numerical minimum, but only **35/36 subject/rate groups**. This group is the sole missing group. The proposed policy correctly returns **INCONCLUSIVE** with no N/D candidate. The ten excluded common-case identities and every blocker are recorded in `common_missing_cases` in the machine report. There was no seed mismatch, missing result, invalid receipt, changed noise manifest, or other provenance exclusion in these 24 units.

## Failure categories and the 900-second question

The original `longest_common_subsequence` units contain **76** individual oracle timeouts across all N/D and rates: **13** at requested 0.05, **2** at 0.10, and **61** at 0.20. At 0.20 specifically, the 75 planned units comprise **13 completed**, **61 `OracleExecutionTimeout`**, and **one 600-second whole-unit `timeout`**. The one whole-unit timeout was N=30/D=0, seed 202, outside the eight individually eligible configurations. It later completed in a separate 900-second diagnostic in 312.64 seconds, a different observation that does not replace its original receipt.

Within the eight-configurations matrix, all **11** unsuccessful cells are `OracleExecutionTimeout`; their result runtimes range below 600 seconds and the saved failure records specify the 2.0-second individual watchdog. Increasing the whole-unit limit from 600 to 900 seconds does not itself change that watchdog, so existing evidence gives **no basis to expect 900 seconds alone to restore the missing common group**. The prior diagnostic shows that the longer limit can help an original *whole-unit* failure, but cannot predict whether these individual oracle executions would complete on a new attempt. The 2-second timeouts may include process-start overhead; the saved outcome establishes the watchdog trigger, not an underlying infinite loop.

The supplementary 95% count threshold leaves seven eligible configurations (all the above except 30/29), with **102 shared cases** and the **same 35/36 coverage**. Seed 101 is still blocked by 10/7, 10/9 and 15/14; seed 202 by 10/2 and 20/19; seed 303 by those five configurations. It is the same individual-oracle failure mechanism, not a new case-identity or policy-computation error.

## Interpretation

The missing group is the expected consequence of the predeclared all-eligible common-case rule applied to concentrated 2-second oracle failures. It does **not** show a defect in set-intersection arithmetic. It does show a methodological limitation: individual eligibility does not guarantee that the *same seed* survives across all eligible configurations. Changing the subject, coverage rule, oracle watchdog, or threshold solely to force a winner is outside this review and requires a prospective researcher decision. No N/D configuration is selected or frozen here.

# RQ1 final results: seven-subject failure-aware native Grammar2Fix study

Researcher: Thilina Jayaranga. Audit and report: 2026-11-22, Asia/Colombo.

## Evidence verdict

**RQ1_FINAL_RESULTS_INDEPENDENTLY_VERIFIED.** The fresh read-only run-level audit returned `ALL_832_RAW_RUN_GATES_INDEPENDENTLY_RECONSTRUCTED` and agrees with the frozen continuation reconciliation `SEVEN_CLASSIFIER_CONTINUATION_EVIDENCE_RECONCILED`. All 832 prospective learning identities are terminal: 360 VERIFIED (43.269%), 469 FAILED_LEARNING, one FAILED_TIMEOUT, one FAILED_VERIFICATION and one CAMPAIGN_FATAL. Zero unattempted or stranded identities remain. The original 840-cell grid partitions into these 832 attempts and eight permanently separate historical cells (four VERIFIED, four FAILED_LEARNING). Twelve original consumed outcomes remain archived overall; four belong to subjects outside this seven-subject cohort. Historical metrics are not reused.

Final checkpoint: `4366f9e7c43b988edcfcab02e92dfcd7a553f6111807935d91ef1b42f0cba4f4`. Original 718-outcome checkpoint `0a50c9cd7923c050801761dc547033093f4bc8b116a2eb783c6c419c0bdadfb8` remains an exact append-only byte/hash prefix. Its 286 VERIFIED, 430 FAILED_LEARNING, one FAILED_VERIFICATION and one CAMPAIGN_FATAL statuses are unchanged. The prospective 114-job continuation adds 74 VERIFIED, 39 FAILED_LEARNING and one FAILED_TIMEOUT. The successful V3 launch receipt records service exit 0.

## Scope, estimands and statistical protocol

This is the amended fixed-cohort study of two Codeflaws configurations, one IntroClass Syllables configuration, three IntroClass Checksum configurations and one QuixBugs LCS configuration. The completed IVP256 case study remains separate. Thirty original base seeds and CLEAN/5%/10%/20% arms define 840 original cells; consumed seed-101 cells for Codeflaws 393-A and Checksum 659a7300/002 are excluded from the prospective experiment, leaving 29 seeds for those subjects and 30 for the others. There are 624 prospective matched noisy–CLEAN pairs, rather than 630 original-grid pairs.

The primary outcome is independently verified oracle completion, with all precommitted prospective attempts in the denominator. Oracle quality is conditional on VERIFIED completion. An abort has no accepted oracle accuracy. The frozen analyser (`tools/full_rq1_nine_subject_v1/analysis.py`) supplies defined-value n, mean, sample SD (n−1), range, matched accuracy differences and missing-pair bounds. No new confidence intervals, bootstrap, p-values, significance tests or experimental estimands were introduced. An earlier draft plan for a different 18,000-unit study is not applied here.

## Independent verification and the persistent flag

`independent_run_verification_required=true` is the descriptive analyser's unconditional input-contract flag, not a result that independently proves verification and not a pending-work flag after successful reconstruction. This audit uses the unchanged frozen per-run verification functions and all per-job support assertions from `verify_job`, with shared immutable campaign/qualification admission checked once rather than rehashed for every oracle. It freshly audits every run inventory and journal binding, reconstructs each of the 360 completed oracles with `verify_completed`, and invokes local raw-failure verification for the remaining subject-level failures, including the prospective native classifier proof. All shared protected bindings are rehashed at the end; no verifier functions are patched, mocked or weakened. The 360 separate original independent-verifier process receipts also pass exit/resource and metric/noise/query consistency checks. The historical fatal is explicitly skipped by the reconciler's local-failure branch and is separately audited against immutable native source, raw traceback, source observations and the original classifier input bindings; it remains fatal. This distinction is preserved rather than claiming that the ordinary failure verifier accepted it.

The completed-oracle gates reconstruct typed source truth from saved process outputs, seeded query-label injection/cache/protected-seed behaviour, query support and training/validation separation, native grammar/DFA export, transition insertion order, the captured training RNG stream and held-out evaluation RNG continuation. They do not rerun learning, subject programs or source calls. A second arithmetic path tallies all 23,040 saved held-out predictions, reproduces all 360 confusion matrices and metrics, and replays all 832 query/noise journals. All 12 archived original consumed attempts have unchanged terminal hashes and raw inventories. 4,923 immutable protected fingerprints match; the growing checkpoint is checked by its exact historical prefix and final digest, not falsely required to retain its earlier whole-file digest.

All 1,664 saved before/after host snapshots independently pass private service identity, memory/swap/PID limits and empty-leaf cleanup checks. No nonzero OOM/PID-limit counter observation was found. This is historical receipt verification, not a live host setup or source execution. Every expected learning or metadata run directory has exactly one journal START and terminal; no unlogged directory remains.

## 1. Completion and failure denominators

FL = FAILED_LEARNING; FT = FAILED_TIMEOUT; FV = FAILED_VERIFICATION. All planned prospective cells were attempted. “Old cells” are outside these prospective metrics and are never double counted.

| Subject | Arm | Old cells | Planned | Attempted | Verified | FL | FT | FV | Fatal | Completion % |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Codeflaws 393-A | CLEAN | 1 | 29 | 29 | 29 | 0 | 0 | 0 | 0 | 100.0 |
| Codeflaws 393-A | NOISY_05 | 1 | 29 | 29 | 29 | 0 | 0 | 0 | 0 | 100.0 |
| Codeflaws 393-A | NOISY_10 | 1 | 29 | 29 | 29 | 0 | 0 | 0 | 0 | 100.0 |
| Codeflaws 393-A | NOISY_20 | 1 | 29 | 29 | 29 | 0 | 0 | 0 | 0 | 100.0 |
| Codeflaws 118-A | CLEAN | 0 | 30 | 30 | 27 | 2 | 0 | 1 | 0 | 90.0 |
| Codeflaws 118-A | NOISY_05 | 0 | 30 | 30 | 29 | 1 | 0 | 0 | 0 | 96.7 |
| Codeflaws 118-A | NOISY_10 | 0 | 30 | 30 | 28 | 2 | 0 | 0 | 0 | 93.3 |
| Codeflaws 118-A | NOISY_20 | 0 | 30 | 30 | 28 | 2 | 0 | 0 | 0 | 93.3 |
| Syllables 818f8cf4/007 | CLEAN | 0 | 30 | 30 | 0 | 30 | 0 | 0 | 0 | 0.0 |
| Syllables 818f8cf4/007 | NOISY_05 | 0 | 30 | 30 | 1 | 29 | 0 | 0 | 0 | 3.3 |
| Syllables 818f8cf4/007 | NOISY_10 | 0 | 30 | 30 | 6 | 24 | 0 | 0 | 0 | 20.0 |
| Syllables 818f8cf4/007 | NOISY_20 | 0 | 30 | 30 | 14 | 16 | 0 | 0 | 0 | 46.7 |
| Checksum 659a7300/002 | CLEAN | 1 | 29 | 29 | 0 | 29 | 0 | 0 | 0 | 0.0 |
| Checksum 659a7300/002 | NOISY_05 | 1 | 29 | 29 | 0 | 29 | 0 | 0 | 0 | 0.0 |
| Checksum 659a7300/002 | NOISY_10 | 1 | 29 | 29 | 3 | 26 | 0 | 0 | 0 | 10.3 |
| Checksum 659a7300/002 | NOISY_20 | 1 | 29 | 29 | 6 | 23 | 0 | 0 | 0 | 20.7 |
| Checksum d5cc7aca/001 | CLEAN | 0 | 30 | 30 | 0 | 30 | 0 | 0 | 0 | 0.0 |
| Checksum d5cc7aca/001 | NOISY_05 | 0 | 30 | 30 | 1 | 29 | 0 | 0 | 0 | 3.3 |
| Checksum d5cc7aca/001 | NOISY_10 | 0 | 30 | 30 | 3 | 27 | 0 | 0 | 0 | 10.0 |
| Checksum d5cc7aca/001 | NOISY_20 | 0 | 30 | 30 | 11 | 19 | 0 | 0 | 0 | 36.7 |
| Checksum 659a7300/003 | CLEAN | 0 | 30 | 30 | 0 | 30 | 0 | 0 | 0 | 0.0 |
| Checksum 659a7300/003 | NOISY_05 | 0 | 30 | 30 | 0 | 30 | 0 | 0 | 0 | 0.0 |
| Checksum 659a7300/003 | NOISY_10 | 0 | 30 | 30 | 3 | 27 | 0 | 0 | 0 | 10.0 |
| Checksum 659a7300/003 | NOISY_20 | 0 | 30 | 30 | 5 | 25 | 0 | 0 | 0 | 16.7 |
| QuixBugs LCS | CLEAN | 0 | 30 | 30 | 23 | 7 | 0 | 0 | 0 | 76.7 |
| QuixBugs LCS | NOISY_05 | 0 | 30 | 30 | 17 | 11 | 1 | 0 | 1 | 56.7 |
| QuixBugs LCS | NOISY_10 | 0 | 30 | 30 | 20 | 10 | 0 | 0 | 0 | 66.7 |
| QuixBugs LCS | NOISY_20 | 0 | 30 | 30 | 19 | 11 | 0 | 0 | 0 | 63.3 |

| Arm | Prospective planned | Verified | Equal-subject completion % | Equal-family completion % |
| --- | --- | --- | --- | --- |
| CLEAN | 208 | 79 | 38.10 | 42.92 |
| NOISY_05 | 208 | 77 | 37.14 | 39.86 |
| NOISY_10 | 208 | 92 | 44.33 | 48.36 |
| NOISY_20 | 208 | 112 | 53.91 | 57.84 |

Equal-subject means weight the seven configurations equally; equal-family means first average within each of the four families. These are descriptive finite-cohort summaries, not population estimates. They do not pool validation inputs.

![Completion](figures/01_completion.svg)

## 2. Frozen validation populations and baselines

| Subject | PASS | FAIL | Always-PASS accuracy % | Majority class | Majority accuracy % |
| --- | --- | --- | --- | --- | --- |
| Codeflaws 393-A | 46 | 18 | 71.875 | PASS | 71.875 |
| Codeflaws 118-A | 20 | 44 | 31.250 | FAIL | 68.750 |
| Syllables 818f8cf4/007 | 58 | 6 | 90.625 | PASS | 90.625 |
| Checksum 659a7300/002 | 45 | 19 | 70.312 | PASS | 70.312 |
| Checksum d5cc7aca/001 | 54 | 10 | 84.375 | PASS | 84.375 |
| Checksum 659a7300/003 | 49 | 15 | 76.562 | PASS | 76.562 |
| QuixBugs LCS | 56 | 8 | 87.500 | PASS | 87.500 |

Each dataset contains the unchanged first 64 eligible inputs from the approved 500-proposal, label-blind, no-refill procedure and passes all-defined/20–5–5 admission. The independently certified prospective separators are retained. These populations use subject-specific marker/space/separation constructions and do not represent a common random sample of natural program inputs. Labels mean exact source/reference agreement, not generic syntactic validity. For QuixBugs LCS, exact typed deterministic reference-string equality is the contract; a different but optimal LCS string can disagree under this operational label without violating the abstract LCS specification.

The always-PASS baseline is shown for every subject. It is **not** the majority-class baseline for Codeflaws 118-A, whose dataset has 44 FAIL and 20 PASS. Both baselines are therefore reported explicitly. The always-PASS baseline has FAIL recall 0 and undefined FAIL precision/F1 under the frozen convention.

## 3. Conditional oracle quality

Means below use only independently VERIFIED runs. SD is across completed seed runs. Undefined precision/F1 remain null and their defined n is explicit; means of F1 are not F1 of pooled confusion counts. Raw confusion counts, full n/SD/min/max summaries and per-seed results are in the CSV tables.

| Subject | Arm | Verified n | Accuracy % | SD pp | FAIL recall % | FAIL precision % | Precision n | FAIL F1 % | F1 n |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Codeflaws 393-A | CLEAN | 29 | 28.12 | 0.00 | 100.00 | 28.12 | 29 | 43.90 | 29 |
| Codeflaws 393-A | NOISY_05 | 29 | 28.12 | 0.00 | 100.00 | 28.12 | 29 | 43.90 | 29 |
| Codeflaws 393-A | NOISY_10 | 29 | 29.42 | 6.96 | 98.47 | 28.59 | 29 | 44.03 | 29 |
| Codeflaws 393-A | NOISY_20 | 29 | 28.83 | 4.39 | 98.66 | 28.23 | 29 | 43.83 | 29 |
| Codeflaws 118-A | CLEAN | 27 | 79.22 | 7.12 | 74.83 | 96.53 | 27 | 83.01 | 27 |
| Codeflaws 118-A | NOISY_05 | 29 | 71.44 | 8.64 | 88.40 | 78.38 | 29 | 80.63 | 29 |
| Codeflaws 118-A | NOISY_10 | 28 | 68.81 | 0.79 | 99.59 | 68.90 | 28 | 81.44 | 28 |
| Codeflaws 118-A | NOISY_20 | 28 | 68.75 | 1.28 | 99.43 | 68.90 | 28 | 81.39 | 28 |
| Syllables 818f8cf4/007 | CLEAN | 0 | — | — | — | — | 0 | — | 0 |
| Syllables 818f8cf4/007 | NOISY_05 | 1 | 10.94 | — | 100.00 | 9.52 | 1 | 17.39 | 1 |
| Syllables 818f8cf4/007 | NOISY_10 | 6 | 22.92 | 24.95 | 91.67 | 11.38 | 6 | 19.66 | 6 |
| Syllables 818f8cf4/007 | NOISY_20 | 14 | 13.84 | 5.78 | 98.81 | 9.74 | 14 | 17.72 | 14 |
| Checksum 659a7300/002 | CLEAN | 0 | — | — | — | — | 0 | — | 0 |
| Checksum 659a7300/002 | NOISY_05 | 0 | — | — | — | — | 0 | — | 0 |
| Checksum 659a7300/002 | NOISY_10 | 3 | 29.69 | 0.00 | 100.00 | 29.69 | 3 | 45.78 | 3 |
| Checksum 659a7300/002 | NOISY_20 | 6 | 30.73 | 1.89 | 100.00 | 30.01 | 6 | 46.16 | 6 |
| Checksum d5cc7aca/001 | CLEAN | 0 | — | — | — | — | 0 | — | 0 |
| Checksum d5cc7aca/001 | NOISY_05 | 1 | 17.19 | — | 100.00 | 15.87 | 1 | 27.40 | 1 |
| Checksum d5cc7aca/001 | NOISY_10 | 3 | 16.15 | 0.90 | 100.00 | 15.71 | 3 | 27.15 | 3 |
| Checksum d5cc7aca/001 | NOISY_20 | 11 | 18.04 | 4.60 | 99.09 | 15.94 | 11 | 27.45 | 11 |
| Checksum 659a7300/003 | CLEAN | 0 | — | — | — | — | 0 | — | 0 |
| Checksum 659a7300/003 | NOISY_05 | 0 | — | — | — | — | 0 | — | 0 |
| Checksum 659a7300/003 | NOISY_10 | 3 | 23.96 | 0.90 | 100.00 | 23.56 | 3 | 38.14 | 3 |
| Checksum 659a7300/003 | NOISY_20 | 5 | 30.63 | 10.16 | 96.00 | 25.00 | 5 | 39.50 | 5 |
| QuixBugs LCS | CLEAN | 23 | 91.03 | 0.85 | 84.24 | 60.64 | 23 | 69.74 | 23 |
| QuixBugs LCS | NOISY_05 | 17 | 71.14 | 24.67 | 38.24 | 29.00 | 13 | 36.88 | 11 |
| QuixBugs LCS | NOISY_10 | 20 | 43.83 | 29.14 | 58.13 | 14.62 | 18 | 21.29 | 18 |
| QuixBugs LCS | NOISY_20 | 19 | 43.09 | 19.92 | 59.87 | 13.10 | 19 | 20.60 | 19 |

![Conditional accuracy](figures/02_conditional_accuracy.svg)

Figure bars show sample SD, clipped to the metric's [0,1] range for display; exact untruncated SD is in the tables. The dashed line is the subject's always-PASS baseline. Different numbers of completed runs are visible and must not be interpreted as matched comparisons.

## 4. Matched seed comparisons and missing quality

All 624 prospective pairs have two observed terminal outcomes, so paired completion is fully observed. Only 221/624 pairs have two VERIFIED oracles: 71/208 at 5%, 75/208 at 10% and 75/208 at 20%. Thus 403 quality pairs are unavailable. Completion contingency counts 00/01/10/11 and per-pair denominators are retained in `tables/paired_comparisons.csv`.

| Subject | Noisy arm | Intended pairs | Quality pairs | Missing quality pairs | Accuracy Δ pp | SD pp | Worst-case bounds pp | Completion Δ pp |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Codeflaws 393-A | NOISY_05 | 29 | 29 | 0 | 0.00 | 0.00 | [0.00, 0.00] | 0.00 |
| Codeflaws 393-A | NOISY_10 | 29 | 29 | 0 | 1.29 | 6.96 | [1.29, 1.29] | 0.00 |
| Codeflaws 393-A | NOISY_20 | 29 | 29 | 0 | 0.70 | 4.39 | [0.70, 0.70] | 0.00 |
| Codeflaws 118-A | NOISY_05 | 30 | 27 | 3 | -7.58 | 10.56 | [-16.82, 3.18] | 6.67 |
| Codeflaws 118-A | NOISY_10 | 30 | 26 | 4 | -10.46 | 6.93 | [-22.40, 4.27] | 3.33 |
| Codeflaws 118-A | NOISY_20 | 30 | 27 | 3 | -10.42 | 7.49 | [-19.38, 0.62] | 3.33 |
| Syllables 818f8cf4/007 | NOISY_05 | 30 | 0 | 30 | — | — | [-100.00, 100.00] | 3.33 |
| Syllables 818f8cf4/007 | NOISY_10 | 30 | 0 | 30 | — | — | [-100.00, 100.00] | 20.00 |
| Syllables 818f8cf4/007 | NOISY_20 | 30 | 0 | 30 | — | — | [-100.00, 100.00] | 46.67 |
| Checksum 659a7300/002 | NOISY_05 | 29 | 0 | 29 | — | — | [-100.00, 100.00] | 0.00 |
| Checksum 659a7300/002 | NOISY_10 | 29 | 0 | 29 | — | — | [-100.00, 100.00] | 10.34 |
| Checksum 659a7300/002 | NOISY_20 | 29 | 0 | 29 | — | — | [-100.00, 100.00] | 20.69 |
| Checksum d5cc7aca/001 | NOISY_05 | 30 | 0 | 30 | — | — | [-100.00, 100.00] | 3.33 |
| Checksum d5cc7aca/001 | NOISY_10 | 30 | 0 | 30 | — | — | [-100.00, 100.00] | 10.00 |
| Checksum d5cc7aca/001 | NOISY_20 | 30 | 0 | 30 | — | — | [-100.00, 100.00] | 36.67 |
| Checksum 659a7300/003 | NOISY_05 | 30 | 0 | 30 | — | — | [-100.00, 100.00] | 0.00 |
| Checksum 659a7300/003 | NOISY_10 | 30 | 0 | 30 | — | — | [-100.00, 100.00] | 10.00 |
| Checksum 659a7300/003 | NOISY_20 | 30 | 0 | 30 | — | — | [-100.00, 100.00] | 16.67 |
| QuixBugs LCS | NOISY_05 | 30 | 15 | 15 | -20.31 | 26.53 | [-60.16, 39.84] | -20.00 |
| QuixBugs LCS | NOISY_10 | 30 | 20 | 10 | -47.27 | 29.17 | [-64.84, 1.82] | -10.00 |
| QuixBugs LCS | NOISY_20 | 30 | 19 | 11 | -48.11 | 19.60 | [-67.14, 6.20] | -13.33 |

Paired completion contingency uses CLEAN first and noisy second (1 = VERIFIED). Failure/failure pairs remain valid completion observations.

| Subject | Noisy arm | Terminal pairs | 00 neither | 01 noisy only | 10 CLEAN only | 11 both |
| --- | --- | --- | --- | --- | --- | --- |
| Codeflaws 393-A | NOISY_05 | 29 | 0 | 0 | 0 | 29 |
| Codeflaws 393-A | NOISY_10 | 29 | 0 | 0 | 0 | 29 |
| Codeflaws 393-A | NOISY_20 | 29 | 0 | 0 | 0 | 29 |
| Codeflaws 118-A | NOISY_05 | 30 | 1 | 2 | 0 | 27 |
| Codeflaws 118-A | NOISY_10 | 30 | 1 | 2 | 1 | 26 |
| Codeflaws 118-A | NOISY_20 | 30 | 2 | 1 | 0 | 27 |
| Syllables 818f8cf4/007 | NOISY_05 | 30 | 29 | 1 | 0 | 0 |
| Syllables 818f8cf4/007 | NOISY_10 | 30 | 24 | 6 | 0 | 0 |
| Syllables 818f8cf4/007 | NOISY_20 | 30 | 16 | 14 | 0 | 0 |
| Checksum 659a7300/002 | NOISY_05 | 29 | 29 | 0 | 0 | 0 |
| Checksum 659a7300/002 | NOISY_10 | 29 | 26 | 3 | 0 | 0 |
| Checksum 659a7300/002 | NOISY_20 | 29 | 23 | 6 | 0 | 0 |
| Checksum d5cc7aca/001 | NOISY_05 | 30 | 29 | 1 | 0 | 0 |
| Checksum d5cc7aca/001 | NOISY_10 | 30 | 27 | 3 | 0 | 0 |
| Checksum d5cc7aca/001 | NOISY_20 | 30 | 19 | 11 | 0 | 0 |
| Checksum 659a7300/003 | NOISY_05 | 30 | 30 | 0 | 0 | 0 |
| Checksum 659a7300/003 | NOISY_10 | 30 | 27 | 3 | 0 | 0 |
| Checksum 659a7300/003 | NOISY_20 | 30 | 25 | 5 | 0 | 0 |
| QuixBugs LCS | NOISY_05 | 30 | 5 | 2 | 8 | 15 |
| QuixBugs LCS | NOISY_10 | 30 | 7 | 0 | 3 | 20 |
| QuixBugs LCS | NOISY_20 | 30 | 7 | 0 | 4 | 19 |

The frozen bounds are [(sum observed differences − missing)/intended, (sum observed differences + missing)/intended], using the [−1,1] accuracy-difference range. These are conservative missing-outcome sensitivity bounds, **not confidence intervals** and not fabricated oracle scores. For aborted runs an oracle may not exist, so they describe a hypothetical full-grid extension, not measured accuracy of failed oracles. No missing-at-random assumption is made. The bounds for LCS include zero at every noise level; complete-pair decreases cannot establish an unconditional full-grid accuracy decrease.

![Matched accuracy differences](figures/03_paired_accuracy.svg)

### QuixBugs LCS

Verified-only mean accuracy is 91.03% CLEAN (n=23), 71.14% at 5% (n=17), 43.83% at 10% (n=20), and 43.09% at 20% (n=19). The fixed always-PASS baseline is 87.50%. Matched complete-pair noisy-minus-CLEAN accuracy is −20.31 pp (n=15), −47.27 pp (n=20), and −48.11 pp (n=19). All observed 10% and 20% pair differences are negative. No significance claim follows. Completed-run SD rises from 0.85 pp CLEAN to 24.67, 29.14 and 19.92 pp in the noisy arms. FAIL recall, precision and F1 in the quality table prevent attributing high agreement accuracy merely to majority-PASS prediction. The outcome is reference-output agreement on this fixed population, not general LCS correctness.

### Contrasting IntroClass completion

All four IntroClass subjects have zero CLEAN completions. Syllables completes 0/30, 1/30, 6/30 and 14/30 across the four arms. Checksum 659a7300/002 completes 0/29, 0/29, 3/29 and 6/29; d5cc7aca/001 completes 0/30, 1/30, 3/30 and 11/30; 659a7300/003 completes 0/30, 0/30, 3/30 and 5/30. Therefore noise-associated increases in observed completion are identifiable descriptive results, while a CLEAN-versus-noisy conditional accuracy contrast is unavailable for each of these subjects. Native adaptive querying follows corrupted answers; altered paths can avoid an undefined query, but these results alone do not isolate the cause of each additional completion or demonstrate improved oracle quality. Most observed IntroClass oracle accuracies are well below their always-PASS baselines. Completion and effectiveness must remain distinct.

### Codeflaws and cross-subject summaries

Codeflaws 393-A completes all 116 prospective cells but has 28.125% CLEAN and 5% accuracy and FAIL recall 1: these are all-FAIL predictions on a 46-PASS/18-FAIL dataset, below the 71.875% always-PASS baseline. Higher noise yields small heterogeneous paired changes. Codeflaws 118-A has 27,29,28,28 completed oracles and observed matched accuracy decreases of 7.58,10.46,10.42 pp. Its worst-case missing-pair bounds include zero. No single accuracy–noise curve describes all seven configurations.

| Arm | Available-subject mean paired Δ pp | Available-family mean paired Δ pp | Missing subjects |
| --- | --- | --- | --- |
| NOISY_05 | -9.298 | -12.052 | 4 |
| NOISY_10 | -18.810 | -25.924 | 4 |
| NOISY_20 | -19.275 | -26.483 | 4 |

These available-case cross-subject/family summaries omit the four subjects with no verified CLEAN pair. Only two families contribute to these paired-quality macro means. They are explicitly not a four-family average treatment effect; coverage is part of the result. No validation observations are pooled across subjects, and the completed IVP study is not mixed into these summaries.

## 5. Realized noise, queries and execution costs

| Subject | Arm | Attempts | Noise mean % | Noise SD pp | Flips/eligible | Logical queries mean | Physical executions mean | Worker s mean | Attempt elapsed s mean |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Codeflaws 393-A | CLEAN | 29 | 0.00 | 0.00 | 0/740 | 26.7 | 332.1 | 22.42 | 71.18 |
| Codeflaws 393-A | NOISY_05 | 29 | 5.49 | 4.86 | 41/745 | 27.0 | 332.6 | 22.23 | 70.68 |
| Codeflaws 393-A | NOISY_10 | 29 | 7.27 | 5.21 | 54/745 | 27.0 | 333.1 | 22.19 | 70.59 |
| Codeflaws 393-A | NOISY_20 | 29 | 20.48 | 6.76 | 159/776 | 28.4 | 337.1 | 22.47 | 70.90 |
| Codeflaws 118-A | CLEAN | 30 | 0.00 | 0.00 | 0/1050 | 38.1 | 305.9 | 21.95 | 111.56 |
| Codeflaws 118-A | NOISY_05 | 30 | 5.72 | 6.09 | 48/926 | 32.7 | 289.3 | 19.18 | 95.49 |
| Codeflaws 118-A | NOISY_10 | 30 | 10.10 | 5.19 | 85/819 | 28.4 | 275.2 | 18.15 | 92.97 |
| Codeflaws 118-A | NOISY_20 | 30 | 19.74 | 7.35 | 172/893 | 31.3 | 285.3 | 20.56 | 99.68 |
| Syllables 818f8cf4/007 | CLEAN | 30 | 0.00 | 0.00 | 0/418 | 14.9 | 95.7 | 6.32 | 59.94 |
| Syllables 818f8cf4/007 | NOISY_05 | 30 | 4.20 | 6.24 | 31/598 | 21.1 | 119.5 | 7.87 | 61.32 |
| Syllables 818f8cf4/007 | NOISY_10 | 30 | 8.23 | 10.60 | 48/569 | 20.3 | 115.5 | 7.58 | 61.76 |
| Syllables 818f8cf4/007 | NOISY_20 | 30 | 19.94 | 11.84 | 140/653 | 23.2 | 126.8 | 8.31 | 63.65 |
| Checksum 659a7300/002 | CLEAN | 29 | 0.00 | 0.00 | 0/125 | 5.3 | 57.2 | 3.88 | 59.54 |
| Checksum 659a7300/002 | NOISY_05 | 29 | 1.26 | 4.75 | 2/128 | 5.4 | 57.7 | 3.90 | 59.58 |
| Checksum 659a7300/002 | NOISY_10 | 29 | 5.08 | 9.50 | 22/258 | 10.0 | 75.6 | 5.05 | 61.37 |
| Checksum 659a7300/002 | NOISY_20 | 29 | 11.53 | 11.08 | 59/361 | 13.6 | 89.8 | 5.95 | 62.47 |
| Checksum d5cc7aca/001 | CLEAN | 30 | 0.00 | 0.00 | 0/130 | 5.3 | 57.3 | 3.90 | 63.19 |
| Checksum d5cc7aca/001 | NOISY_05 | 30 | 2.87 | 6.36 | 9/193 | 7.5 | 65.7 | 4.44 | 63.80 |
| Checksum d5cc7aca/001 | NOISY_10 | 30 | 7.21 | 12.62 | 32/309 | 11.5 | 81.2 | 5.41 | 65.12 |
| Checksum d5cc7aca/001 | NOISY_20 | 30 | 15.75 | 14.70 | 86/387 | 14.0 | 91.6 | 6.08 | 66.49 |
| Checksum 659a7300/003 | CLEAN | 30 | 0.00 | 0.00 | 0/130 | 5.3 | 57.3 | 3.89 | 66.11 |
| Checksum 659a7300/003 | NOISY_05 | 30 | 4.59 | 8.94 | 8/140 | 5.7 | 58.7 | 3.99 | 67.53 |
| Checksum 659a7300/003 | NOISY_10 | 30 | 4.85 | 7.72 | 23/248 | 9.3 | 73.1 | 4.91 | 67.70 |
| Checksum 659a7300/003 | NOISY_20 | 30 | 9.57 | 10.93 | 65/381 | 13.9 | 90.8 | 6.05 | 69.10 |
| QuixBugs LCS | CLEAN | 30 | 0.00 | 0.00 | 0/2933 | 110.4 | 215.8 | 11.71 | 231.26 |
| QuixBugs LCS | NOISY_05 | 30 | 5.93 | 4.81 | 93/2103 | 77.7 | 160.6 | 38.76 | 258.86 |
| QuixBugs LCS | NOISY_10 | 30 | 12.48 | 5.12 | 137/1222 | 44.7 | 101.8 | 6.55 | 277.88 |
| QuixBugs LCS | NOISY_20 | 30 | 21.89 | 6.77 | 266/1298 | 47.7 | 106.9 | 6.86 | 232.23 |

Diagnostics include failed attempts as far as their immutable traces record them, rather than only completed oracles. Requested probability and realized flips/eligible unique labels are different quantities; adaptive paths and finite denominators vary. Run-wise rates weight runs equally; the additional opportunity-weighted rate in the CSV weights eligible labels. Neither changes the assigned arm. Protected failing seeds remain unflipped, and repeated queries retain cached answers. Undefined zero-opportunity rates remain missing rather than zero.

Across all 832 prospective attempts the saved logs record 21,047 logical human queries and 130,058 physical source-role executions, with 1,580 label flips among 19,278 eligible first-unique labels. Flip directions are 1,100 PASS→FAIL and 480 FAIL→PASS. The C attempts have 712 build receipts and 2,848 compiler invocations. Existing build receipts are read, never executed.

Summed observed worker-process time is 9508.451 s; evaluation-process time 59.803 s; independent-verifier process time 1722.824 s. Sum of terminal attempt elapsed times is 80531.489 s (22.370 h). This is neither CPU time nor complete end-to-end campaign wall time: compilation, shared admission checks, orchestration and cleanup contribute differently; service gaps and failed pre-learning launches are separate. Diagnostic counts cover the recorded prefix of aborted learning. No extrapolation to a completed hypothetical trace is made.

The frozen policy is `f1742b6bf4ee83e0898e80f6d99eba79c74a83a499129aff2fdef5236b3d37d2`: concurrency 1; source calls 2 s wall/3–4 s CPU; learning 900 s wall/900–901 s CPU; evaluation and independent verification 120 s wall/120–121 s CPU each; whole-attempt bound 3600 s; fixture memory 2 GiB, swap 0 and PID limit 32. Normal per-process address space is 1.5 GiB; the approved C sanitizer diagnostic reservation is 32 TiB of virtual address space. These are resource-contract limits, not observed usage or assertions that every process terminates at an exact instant. The calibration's stated memory-evidence limitation is retained: 64 MiB leaf OOM and 2 GiB parent readback were established, not experimental demonstration of 2 GiB parent OOM enforcement. The final 114-job session ceiling was 513000 s with zero metadata imports. Consequently source TIMEOUT is a bounded-execution outcome, not a proof that the abstract source function has no result.

![Realized noise](figures/04_realized_noise.svg)

## 6. Failure taxonomy and post-PILOT amendment

| Recorded terminal / cause | Count | Analysis handling |
| --- | --- | --- |
| FAILED_LEARNING / INVALID_INPUT | 430 | First undefined query; no invented label |
| FAILED_LEARNING / TIMEOUT | 38 | Source-query execution timeout; distinct from whole learner timeout |
| FAILED_LEARNING / NATIVE_CHARACTERFUZZ_ZERO_ITERATION | 1 | Prospective proof-matched classifier only |
| FAILED_TIMEOUT / WORKER_TERMINATION | 1 | Learning worker wall limit 900 s |
| FAILED_VERIFICATION | 1 | Historical independent verification timeout; no accuracy accepted |
| CAMPAIGN_FATAL | 1 | Historical native CharacterFuzz ZeroDivisionError; status unchanged |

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

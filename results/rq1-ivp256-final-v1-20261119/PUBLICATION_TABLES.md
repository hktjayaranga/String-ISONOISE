# Publication tables

## Table 1. Run-level oracle effectiveness

| Arm | Verified / attempted | Accuracy %: mean +/- SD | FAIL recall %: mean +/- SD | FAIL precision % (defined n) | FAIL F1 % (defined n) |
| --- | --- | --- | --- | --- | --- |
| CLEAN | 30/30 | 80.83 +/- 16.52 | 20.00 +/- 33.73 | 13.85 +/- 0.00 (n=8) | 23.38 +/- 0.00 (n=8) |
| 5% noise | 30/30 | 79.61 +/- 17.11 | 22.50 +/- 34.96 | 13.85 +/- 0.00 (n=9) | 23.38 +/- 0.00 (n=9) |
| 10% noise | 29/30 | 69.91 +/- 29.96 | 32.04 +/- 42.36 | 11.92 +/- 2.24 (n=11) | 20.68 +/- 3.13 (n=11) |
| 20% noise | 29/30 | 69.41 +/- 31.59 | 28.02 +/- 41.38 | 10.08 +/- 2.56 (n=10) | 17.79 +/- 4.23 (n=10) |

Accuracy and recall average all verified runs. Precision/F1 average only archived defined values; n is explicit. Undefined values are not replaced by zero. SD describes between-seed variation, not sampling uncertainty.

## Table 2. Paired accuracy differences

| Noise | Complete / intended | Mean delta pp | SD pp | Median pp | Range pp | All-30 mean bounds pp |
| --- | --- | --- | --- | --- | --- | --- |
| 5% noise | 30/30 | -1.224 | 6.704 | 0.000 | [-36.719, 0.000] | [-1.224, -1.224] |
| 10% noise | 29/30 | -10.587 | 27.765 | 0.000 | [-81.250, 36.719] | [-13.568, -6.901] |
| 20% noise | 29/30 | -11.086 | 33.257 | 0.000 | [-81.250, 36.719] | [-14.049, -7.383] |

Delta = noisy minus CLEAN, in percentage points. Bounds use the approved [-1,1] accuracy-difference range for each missing pair, with all 30 intended pairs in the denominator; these are not confidence intervals.

## Table 3. Online noise, queries and worker time

| Arm | Realized noise %: mean +/- SD | Flips/eligible | Logical queries: mean +/- SD | Physical executions: mean +/- SD | Worker seconds: mean +/- SD |
| --- | --- | --- | --- | --- | --- |
| CLEAN | 0.00 +/- 0.00 | 0/889 | 31.47 +/- 2.52 | 65.27 +/- 2.49 | 4.92 +/- 0.61 |
| 5% noise | 4.74 +/- 3.80 | 43/910 | 32.57 +/- 6.08 | 66.67 +/- 9.50 | 4.99 +/- 0.72 |
| 10% noise | 10.52 +/- 5.71 | 106/1020 | 36.57 +/- 12.23 | 74.00 +/- 21.97 | 5.47 +/- 1.75 |
| 20% noise | 18.05 +/- 6.53 | 182/1026 | 37.23 +/- 11.16 | 74.40 +/- 19.37 | 5.53 +/- 1.43 |

All 30 complete worker logs in each arm, including the two post-learning verification failures. These are diagnostics, not accepted evaluation metrics for failed jobs. Physical executions count buggy and reference program invocations. Worker time excludes evaluation, independent verification and controller overhead.

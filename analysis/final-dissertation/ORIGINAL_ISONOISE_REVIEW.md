# Original ISONOISE analysis review

Inspected locally: `ISONOISE/README.md`, `Results/detect_accuracy_oracle_improve.R`, and all three `Results/CSV/results_*_noise.csv` files. Their hashes are included in the source provenance manifest.

The README prescribes concatenating per-run CSV output for each noise rate, copying it into `Results/CSV`, then running the R script. The script calls `knitr::opts_chunk$set`, loads ggplot2 and scales, sets `theme_bw()`, and writes PDF box plots with grayscale fills and percentage axes. Its input has 15 unnamed positional columns. The local files contain 16,061 rows/514 subject identifiers at 5%, 15,940/513 at 10%, and 15,845/510 at 20%; they are historical reference data, not observations in this dissertation's new study.

`compute_mean` filters observations with nonzero noisy-label count and corrected count no greater than noisy count, averages counts over eligible runs within subject, and caches the result in `.Rda` files. Later sections form detection/correction and oracle-quality ratios from those averaged counts. They compute per-class precision/recall/F-score, human relabelling effort, box plots by noise level, and paired Wilcoxon tests. Plot sizes are typically 7 by 4 inches scaled by 0.8; some labels are 5–7 points and one plot suppresses outlier glyphs.

Reused: grayscale, white background, percentage formatting, comparisons across noise doses, distributions of subject/configuration summaries, explicit relabelling-effort and predictive-quality plot categories, and vector PDF output.

Changed for scientific compatibility: named CSV schemas; four conditions; metric-specific defined seed denominators; seed-level metric computation before configuration aggregation; frozen-configuration weighting; matched actual-budget comparisons; exact count-based ties; explicit no-query and absent-class undefined values; complete/incomplete and historical/prospective separation; benchmark facets; visible outliers; legible labels; 400-dpi PNG alongside PDF. No original numeric results are pooled with the new data. No `.Rda` cache is reused, no ratio-of-mean-count substitution is made, and no significance test is performed.

The original paper's empirical plot categories are presentation references. The approved String-ISONOISE analysis contract remains authoritative for measurements, weighting, missingness and permitted claims.

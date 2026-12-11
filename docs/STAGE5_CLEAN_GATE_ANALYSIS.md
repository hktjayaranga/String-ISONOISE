> Historical verification record. Any references below to a maximum String-ISONOISE relabelling budget describe the superseded variant. Current algorithm and protocol: [uncapped methodology](methodology/STRING_ISONOISE_UNCAPPED.tex) and [Stage 5 protocol](STAGE5_G2F600_PILOT_PROPOSAL.md). Clean-screening decisions and measured historical checks remain preserved.

> Historical pre-approval analysis. The researcher approved Pass F1 ≥ 0.50 and Fail F1 ≥ 0.50 on 14 October 2026. See [the current Stage 5 audit](STAGE5_FINAL_AUDIT.md) for the frozen policy and completed screening. The analysis below is preserved as the decision rationale.

# Development-only clean-gate analysis — 13 October 2026

**Decision pending. Recommended, not approved:** `per_class_min_f1` with
**Pass F1 ≥ 0.50 and Fail F1 ≥ 0.50**, also rejecting one-class collapse.
The thresholds below are researcher-requested exploratory candidates. No numerical
criterion has been frozen and no reserved-final subject has been scored.

## Population and separation

The researcher approved the unchanged **54 development / 191 reserved-final**
allocation. It was frozen before model evaluation in
`results/stage5/allocation-approved-20261013/subject-allocation.json`, with a hash
receipt, exact approval statement, proposal digest, seed **17**, and related-group
constraints. Existing Stage 4 evidence, executables, Decision Tree, features and
Algorithms 1/2 remain unchanged.

All 54 development subjects completed trusted benchmark validation. Of these:

- **30** have suitable two-class held-out truth and non-collapsing predictions.
- **13** have suitable truth but collapse to one predicted class.
- **11** lack two-class held-out truth. They are unsuitable validation cases, not
  scored clean-learner rejections. Eight also have single-class training evidence;
  that is a secondary diagnostic, not an additional eight exclusions.
- **0** development execution failures, timeouts or internal errors were observed.
- **191** reserved-final subjects remain `NOT_SCREENED`.

The distributions below use exactly the 30 non-collapsing models. They do not hide
the 24 other development outcomes: those remain separately reported above. They
contain 11 Checksum, 3 Syllables, 14 Codeflaws and 2 QuixBugs subjects.

The existing benchmark suite is labelled by its trusted buggy/reference adapter;
exact overlap with Tclean is removed. Remaining labels are independently checked
through two raw executions per implementation, detecting exceptions and unstable
outputs. Only Tclean trains the frozen Decision Tree. No held-out label is inserted
into training and no additional validation input is generated.

## F1 distribution

Quartiles use Python `statistics.quantiles(n=4, method="inclusive")`: linear
interpolation at index `(n−1) × p` over sorted scores. Threshold decisions use the
unrounded values. Each subject contributes one score; these are descriptive
subject-weighted statistics, not 30 independent observations or inferential tests.

| Class | Minimum | Q1 | Median | Q3 | Maximum |
|---|---:|---:|---:|---:|---:|
| Pass | 0.000 | 0.548 | 0.667 | 0.926 | 1.000 |
| Fail | 0.000 | 0.333 | 0.606 | 0.889 | 1.000 |

The following histogram includes exact zeros separately. Interval notation marks
included/excluded endpoints; the final interval includes 1.00.

| F1 interval | Pass count | Fail count |
|---|---:|---:|
| 0 | 1 | 1 |
| (0,0.10) | 0 | 0 |
| [0.10,0.25) | 0 | 4 |
| [0.25,0.50) | 4 | 9 |
| [0.50,0.75) | 13 | 5 |
| [0.75,1.00] | 12 | 11 |

The two zero-F1 cases are:

| Codeflaws subject | Pass F1 | Fail F1 | Observation |
|---|---:|---:|---|
| `41-C-bug-17917572-17917578` | 0.000 | 0.406 | All 37 true Pass cases are missed; the sole predicted Pass is wrong. |
| `8-B-bug-37890-37891` | 0.918 | 0.000 | All 6 true Fail cases are missed; the two predicted Fail cases are wrong. |

Both models predict both labels, demonstrating why `noncollapse_only` does not
establish successful recognition of both classes. Their overall accuracies are
approximately 0.255 and 0.849, respectively; the second illustrates why overall
accuracy alone would be misleading.

## Sensitivity to the requested exploratory thresholds

Each row requires **both** class F1 scores to meet the stated threshold, as well
as suitable two-class truth and no prediction collapse. Counts are out of all
54 allocated development subjects, with the same 13 collapse and 11 unsuitable
cases excluded from every row. No subject allocation changes between candidates.

| Pass and Fail minimum F1 | Checksum | Syllables | Codeflaws | QuixBugs | Total | Distinct allocation groups |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0.10 | 11 | 3 | 12 | 2 | 28 | 11 |
| 0.25 | 11 | 3 | 8 | 2 | 24 | 9 |
| 0.50 | 5 | 3 | 2 | 2 | 12 | 7 |

The full 3×3 Pass/Fail threshold grid is also preserved in `candidate-thresholds.csv`.
For example, Pass ≥ 0.25 / Fail ≥ 0.50 retains 16 subjects, versus 12 with both ≥ 0.50.
I do not recommend that asymmetric relaxation merely to retain four extra models:
the stated objective requires meaningful performance for both labels, and no
independent rationale for a lower Pass floor was established.

## Scientific trade-offs

**0.10 / 0.10:** preserves broad development coverage (28 subjects, 11 groups) and
rejects the two zero-F1 cases. It is a weak competence floor: per class, the F1
inequality permits `FP + FN` up to **18 × TP**. Several retained Codeflaws models
have very low Fail F1. Poor clean discrimination could make recovery comparisons
hard to interpret even before noise is injected. It minimizes exclusions at the
cost of admitting weak clean baselines.

**0.25 / 0.25:** a compromise (24 subjects, 9 groups) that removes four additional
low-Fail-F1 Codeflaws subjects. It still permits `FP + FN` up to **6 × TP** and
retains substantially weak class-wise performance. It offers wider scope than
0.50 but is less aligned with a claim that both clean classes are meaningfully
recognized. The smaller exclusion rate is not, by itself, a scientific reason to
prefer it.

**0.50 / 0.50:** the most defensible of the requested candidates for the stated
objective: both classes must reach a moderate harmonic precision/recall score,
with `FP + FN ≤ 2 × TP` for each class. It rejects the low-class-performance cases
that survive the more permissive gates. It retains **12 subjects across all four
benchmark categories**, but only **7 allocation groups** and **2 Codeflaws subjects**.
This is a narrower target population. It can favor programs whose behavior is
more learnable from character n-grams and can exclude difficult cases, so later
conclusions must be conditional on the fixed clean-gate eligibility rule.

These error-count relationships follow directly from `F1 = 2TP/(2TP+FP+FN)`;
they are explanations of the cutoffs, not performance guarantees. F1 ≥ 0.50 is
**not** a chance-level test, a requirement of the original papers, proof of high
accuracy, or a demonstrated optimal cutoff. It does not independently require
both precision and recall to be ≥ 0.50.

## Recommendation and limits

Recommend the existing **`per_class_min_f1` policy, Pass ≥ 0.50 and Fail ≥ 0.50**,
with existing two-class truth and noncollapse requirements unchanged. This choice
prioritizes interpretable clean-learner behavior over maximizing retained subjects.
It is a recommendation based on the researcher-supplied candidates and development
observations; it remains unapproved.

Important limitations must accompany any later experiment:

- **Small support:** IntroClass held-out suites commonly contain only nine inputs.
  Among the 12 passing the proposed gate, Codeflaws `281-A-bug-18132658-18132720`
  has only one true Fail example, and QuixBugs `lcs_length` has only one true Pass
  example. Even perfect or high F1 on such support is uncertain. No minimum-support
  rule or extra validation generation is silently added here.
- **Related subjects:** several retained IntroClass revisions share a repository
  and test suite. The 12 subjects are not 12 independent problem families. Group
  separation prevents development/final leakage under known relationships, but
  does not eliminate within-development dependence or unrecognized semantic clones.
- **Selection bias:** any clean-performance gate conditions the evaluation on
  baseline learnability. The stricter choice narrows external validity, especially
  for Codeflaws. Report all screening failures and describe Stage 6 conclusions as
  applying to subjects passing the predeclared gate, not all 245 Stage 4 subjects.
- **Benchmark labels:** oracle labels are reference-based under the audited execution
  semantics; repeated execution does not prove correctness for all possible inputs.
- **No final look-ahead:** the 191 reserved-final subjects have not been scored.
  Their eventual eligible count is unknown. Do not lower the cutoff if too few
  later pass; a resulting feasibility problem requires a separately documented
  research decision, not silent threshold tuning.
- **No parameter evidence yet:** neither N/D/B nor the noisy-set metric, pilot
  repetitions or final evaluation protocol has been selected by these results.

No new model, feature, mutation, noise algorithm or quality metric was introduced.
The 11 unsuitable suites remain unsuitable; no failing examples were invented.

## Artifacts and reproduction

Descriptive analysis and exact subject scores are in
`results/stage5/development-validation-20261013/sensitivity-release/`:
`sensitivity.json`, `subject-scores.csv`, and `candidate-thresholds.csv`.
The JSON retains sorted score vectors, quartile method, exact subject membership,
input/allocation/handoff hashes and analysis-code hash. Numerical approval is null.

From the repository root, after checking the immutable screening artifacts:

```bash
.venv/bin/python tools/stage5/screen.py check --output results/stage5/development-validation-20261013/screening-release
.venv/bin/python tools/stage5/threshold_sensitivity.py --screening results/stage5/development-validation-20261013/screening-release/summary.json --allocation results/stage5/allocation-approved-20261013/subject-allocation.json --handoff results/stage4/final-audit-20261013/corpus/stage5-handoff.json --thresholds 0.10 0.25 0.50 --output results/stage5/development-validation-20261013/sensitivity-release
```

The output directory already exists after this audit; use a fresh output path to
repeat the analysis. These commands do not execute final-subject validation or
noisy-label experiments. The analysis refuses any input containing reserved-final
performance, duplicate identities or incomplete development results.

**Approval requested:** freeze `Pass F1 ≥ 0.50` and `Fail F1 ≥ 0.50`, or provide a
different explicit pair with its rationale. Stop here until that approval arrives.

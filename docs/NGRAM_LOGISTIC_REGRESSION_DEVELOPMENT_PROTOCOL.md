# N-gram Logistic Regression development protocol

Date: 2026-10-05. Freeze this protocol before any Logistic Regression held-out
results. This is a clean pilot, not adoption or a noisy-label experiment.

The repository starts at b8134431c035c020de1a5e84ca2d635dd1fb752c with the earlier
ngram_linear_svm development additions still uncommitted. Preserve those files
and both saved result trees byte-for-byte. The initial state and hashes are saved
under results/raw/ngram_logistic_regression-development/integrity_before.json.

## Source basis

Research Proposal (4), §3.2 suggests character n-grams and simple length/statistics.
Finalized methodology corrected(3), pp.8–9 instead specifies PTA+modified-RPNI.
ISONOISE Algorithms 1/2 require rebuilding on filtered and temporary evidence;
its numeric decision-tree setup does not prescribe Logistic Regression settings.
The saved Step 5/6 traces identify ten LCS false-Pass cases. Step 7.4 distinguishes
query-free reconstruction from the interactive Grammar2Fix stages. Existing
ngram_linear_svm protocol/results supply the fixed feature/data comparison.
No source-frozen range or predeclared classifier/range selection rule exists.

## Fixed classifier and unchanged representation

Use sklearn.linear_model.LogisticRegression in the current sklearn 1.7.2 environment:
C=1.0, penalty='l2', solver='liblinear', dual=False, tol=0.0001, max_iter=1000,
fit_intercept=True, intercept_scaling=1, class_weight=None, random_state=17,
verbose=0, warm_start=False, n_jobs=None, l1_ratio=None; retain version-default
multi_class='deprecated'. Save every resolved parameter from get_params().
liblinear supports sparse binary L2 fitting; its intercept policy also corresponds
to the neutral intercept scaling used by the SVM implementation.

These are development engineering choices and are not specified by the
String-ISONOISE proposal or ISONOISE paper.

No solver/C/class-weight/threshold search or subject-specific configuration.
Use standard classifier.predict, without probability threshold adjustments.
No convergence retry is preauthorized by this protocol: capture and report warnings.

Directly import ExactCharacterCounts, length_features, length_feature_names and
DEVELOPMENT_RANGES from ngram_linear_svm. Do not change that module. Existing
serialization, exact character counts, no lowercasing, no whitespace replacement,
no TF-IDF, no scaling. Each original component length plus serialized length,
including duplicated component/serialized length for a one-component subject.
Use precisely char-1, char-2, char-3, char-1-2, char-1-3. Fit fresh vocabulary on
current Tx only. Compare actual sparse matrices and columns with SVM before any
scientific comparison; unit tests intercept classifier.fit to check matrices.
Labels use repository Label.value strings, converted back with Label(value).
One-class or empty evidence explicitly raises a learner-specific unsupported state.
No fallback or artificial samples.

## Frozen data and protocol reuse

- Clean source: results/raw/clean-detection-smoke/seed-17-verified.
- SVM reference: results/raw/ngram_linear_svm-development-verified.
- Full two-class subjects: lcs_length and longest_common_subsequence.
- Auxiliary: is_valid_parenthesization, two held-out Pass and no Fail. Unsupported
  Fail precision/recall/F1 are null/N/A, using the existing development metrics.
- Levenshtein: evaluate only if valid frozen artifacts exist; otherwise retain
  BLOCKED_EXISTING_BASELINE_TIMEOUT. Never regenerate or change timeout policy.
- Reuse SVM tx_variants exactly: full, minus first lexical non-trusted case,
  minus first three, mutation seed 7601 neighbour for first target, and filtered
  boundary removing every general Pass. Pass Logistic Regression OD to the helper
  so its own pseudo-label builds Ti. Correct only the helper's descriptive
  label_source metadata in the new result; do not edit the helper.
- Check overlap after mutation; no validation-dependent resampling. No held-out
  input or label enters any build. Preserve Tclean and trusted f/fmin.
- One existing Algorithm-2 trial (N=1) per subject/range via learner injection,
  same mutation seed. No Algorithm 1, label corruption, HR or program execution.
- One untimed warmup plus three measured/reproducibility builds, as in SVM.
  Record vectorizer, sparse assembly, classifier fit, total build and batch
  prediction separately. Batch includes Tclean then held-out, each sorted.
  Compare vocabulary, dimensions, predictions, class order and classifier settings.
- Reuse saved PTA+RPNI and SVM timing distributions, explicitly historical and
  not simultaneous benchmarks. Reconstruct PTA+RPNI once to verify predictions;
  rebuild SVM for feature identity and frozen-output regression, never rewrite
  SVM artifacts. Record environment; no significance or acceptance-threshold claim.
- All known false-Pass identities come from Step 5/6 saved traces; trusted labels,
  not OG, define correctness. Include SVM/LR same-range per-case comparisons.
- Keep all measurements and warnings, including unsuccessful states; do not
  alter settings in response to results. No winning metric/range is preselected.

## Decision and reproduction

Report all five ranges. Unfrozen selection, one-class policy, or unresolved
Pass/Fail trade-offs require REQUIRES_METHODOLOGY_DECISION; fundamental failure
across all configurations requires NOT_VIABLE. Never adopt automatically.
These remain development/pilot subjects, not final-evaluation subjects.

```bash
PYTHONPATH=src python experiments/evaluate_ngram_logistic_regression.py \
  --source results/raw/clean-detection-smoke/seed-17-verified \
  --svm-results results/raw/ngram_linear_svm-development-verified \
  --output results/raw/ngram_logistic_regression-development
```

Outputs follow existing Git-ignored results policy. Preserve hashes of production
code, all initially present development files, SVM results, validation, frozen
context, and sibling/vendored Grammar2Fix. No production defaults change.

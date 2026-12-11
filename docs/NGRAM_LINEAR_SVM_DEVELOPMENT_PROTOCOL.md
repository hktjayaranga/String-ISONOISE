# Candidate ngram_linear_svm development protocol

ngram_linear_svm is an isolated pilot, not the finalized production learner. No candidate selection,
noise experiment, label corruption, or production algorithm change is authorized here.

Source review: Research Proposal (4), §3.2 (p.7), suggests character n-grams and
simple length/statistics but specifies no range, scaler, SVM settings or selection
rule. Finalized methodology corrected(3), pp.8–9, explicitly replaces this proposal
option with PTA/modified-RPNI. ISONOISE Algorithms 1/2 require repeated training on
filtered and temporary pseudo-labelled evidence; its original classifier was a
decision tree for numeric inputs, not a source for ngram_linear_svm parameters. Grammar2Fix
§§3.2–3.3 and the Step 5/6 and 7.4 audits distinguish the query-free surrogate
from the full interactive OG. ngram_linear_svm therefore requires a later methodology decision.

Predeclared before results:

- Exactly (1,1), (2,2), (3,3), (1,2), (1,3); no winning range selected.
- scikit-learn LinearSVC: C=1, l2, squared_hinge, dual=False, tol=0.0001,
  max_iter=1000, fit_intercept=True, intercept_scaling=1, class_weight=None,
  multi_class=ovr, random_state=17, verbose=0. Primal solver is a fixed engineering
  choice, not tuned. No retries or parameter changes based on outcomes.
- Raw character counts and raw lengths, no scaler. CountVectorizer(analyzer=char,
  lowercase=False, strip_accents=None, binary=False). Disable its internal repeated
  whitespace normalization with a never-matching regex; preserve all characters.
- Fixed subject arity from existing context; each component length plus serialized
  length (including duplicate single-component length). Fresh vocabulary per Tx.
- Three timed rebuilds after one warmup, three same-seed reproducibility builds;
  predictions measured as one batch containing Tclean and held-out inputs. Baseline
  has the same three timed builds/one warmup. Min/median/max; no acceptance threshold.
- Frozen inputs: results/raw/clean-detection-smoke/seed-17-verified. Use existing
  load_frozen checks. Step 5/6 saved traces identify the ten known false-Pass cases.
- Tx: full, remove lexically first non-trusted case, remove first three non-trusted
  cases, and replace the first removed target with an existing-mutator neighbour
  (seed 7601), labelled by ngram_linear_svm OD. Check validation overlap after generation; never
  resample using validation. A separate TN boundary removes all non-trusted Pass
  examples to expose a legitimate one-class filtered state, without running Alg.1.
- One structural disagreement trial per subject/range uses unchanged Algorithm 2,
  actual mutation, N=1 and the same mutation seed. Never run Algorithm 1.
- One-class/empty Tx explicitly unsupported; no artificial samples or fallback.
- Reuse class-wise metric implementation. For absent true classes, precision,
  recall and F1 are null (N/A); confusion counts remain available. Zero denominator
  with a supported true class follows the existing zero convention.
- Classification: unresolved range selection or reachable one-class states require
  REQUIRES_METHODOLOGY_DECISION. Pilot subjects cannot become untouched final subjects.

Run with the project Python environment containing scikit-learn 1.7.2:

```bash
PYTHONPATH=src python experiments/evaluate_ngram_linear_svm.py \
  --source results/raw/clean-detection-smoke/seed-17-verified \
  --output results/raw/ngram_linear_svm-development
```

Generated files use the existing ignored results policy. Integrity snapshots include
all initially tracked files, sibling Grammar2Fix files, frozen diagnostics, validation,
context (f/fmin), and the vendored manifest. No source paper or frozen case is edited.

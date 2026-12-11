# N-gram Decision Tree development protocol

Date: 2026-10-06. Freeze before Decision Tree held-out results. Clean development
only: no production replacement, noise experiments, or final-subject selection.
Keep all existing SVM/LR files and scientific results unchanged.

## Source investigation and limits

Pinned ISONOISE 356c711c42c8522f5fdb2bba004bb28a181ae88e:
Experiments/CustomClassifier.py imports sklearn.tree.DecisionTreeClassifier and
its DCT branch calls DecisionTreeClassifier() without arguments (line 32).
Experiments/ISONOISE.py uses CustomClassifier('DCT') for current and temporary
oracles. README installs scikit-learn without a version pin. No explicit tree
criterion, depth, pruning, sample limits, class weighting or seed is specified.
The wrapper skips fitting for single-class labels and returns Boolean constants.
Do not copy that fallback into this candidate.

The linked LEARN2FIX journal extension is locally available at commit
e29fb8ade5ff47ac4717267b0747708a983acd68. Its experiments/CustomClassifier.py:30
also calls DecisionTreeClassifier() and has the same custom one-class shortcut.
README again has no sklearn version pin; a NumPy seed in the experiment is
commented out. The older mboehme/learn2fix checkout is an SMT/INCAL implementation;
its decision-tree selection helper is not the journal oracle's configuration.

The ISONOISE paper states that its classifier is the same decision-tree learner
as LEARN2FIX, but supplies no complete parameter specification. The proposal
suggests n-gram/length features; the finalized String-ISONOISE methodology instead
specifies PTA+modified-RPNI. None freezes a tree over these string features.
Source identities/hashes are saved in tree_source_investigation.json and sources.json.

The default sklearn tree family is source-grounded; exact historical resolved
settings are not recoverable from the unpinned dependency. This candidate is NOT
an exact reproduction of the original wrapper or historical model.

## One fixed engineering configuration

Use sklearn 1.7.2 DecisionTreeClassifier with all current defaults explicit,
except random_state=17 for reproducibility:

criterion='gini', splitter='best', max_depth=None, min_samples_split=2,
min_samples_leaf=1, min_weight_fraction_leaf=0.0, max_features=None,
random_state=17, max_leaf_nodes=None, min_impurity_decrease=0.0,
class_weight=None, ccp_alpha=0.0, monotonic_cst=None.

These are development engineering choices informed by the verified default
constructor, not an assertion about historical defaults. No tuning or pruning
search. No changes after held-out results. Capture every warning/fitting error.

## Unchanged feature/data/structural protocol

Import ExactCharacterCounts, length_features, length_feature_names and
DEVELOPMENT_RANGES from the unchanged ngram_linear_svm module (also used by LR).
Use exactly its serializer, raw counts and raw component/serialized lengths,
float64 CSR inputs, no scaling or text normalization. Test actual matrices at
all three classifier.fit entry points. sklearn's tree may internally convert
sparse input to float32 CSC; this is native estimator behavior, not preprocessing.
Use only char-1, char-2, char-3, char-1-2, char-1-3. Vocabulary fits only current Tx.

Use frozen seed-17-verified clean diagnostics and saved SVM/LR results. LCS
subjects are two-class development subjects; parenthesization is auxiliary with
two held-out Pass and no Fail (Fail metrics N/A). Levenshtein remains blocked
unless valid frozen evidence is found; never regenerate or alter its timeout.
Use trusted saved labels as truth and saved OG as reference only.

Reuse metrics, query guards, tx_variants, repetitions=3 and mutation seed=7601.
Tx: full, remove first lexical non-trusted input, remove first three, and replace
first target with existing-mutator neighbour pseudo-labelled by tree OD.
Check overlap after generation; do not resample using validation. Repeat the
Fail-only TN boundary obtained by removing all general Pass. Additionally test
all Pass-only Tclean examples (without label edits); this is a classifier-domain
probe, not a trusted-f-preserving String-ISONOISE state. Both one-class sets go
through DecisionTreeClassifier.fit without a wrapper shortcut. Empty Tx remains
unsupported. No artificial samples. Probe one-class trees on all Tclean inputs
and the already-generated neighbour (no held-out data needed for these probes).
Native support does not settle its methodological acceptability for OD/ON/OT.

One unchanged Algorithm-2 N=1 trial per subject/range. No Algorithm 1, HR, buggy
or golden program, live OG, noise manifests or noisy-label experiments.

## Measurement and reporting

One warmup plus three measured rebuilds, same timing boundaries as LR/SVM:
vectorizer, assembly, classifier fit, total build, and batch prediction (sorted
Tclean followed by sorted held-out). Save min/median/max. Existing PTA/SVM/LR
timings are historical controls, not simultaneous speed/significance evidence.
Replay SVM and LR for exact frozen predictions/metrics and feature equality,
without rewriting either reference. Record source/configuration/data hashes.

For every fitted tree record depth, node/leaf counts and unique split features.
Repeated builds compare vocabulary, feature matrix, predictions, class order,
parameters, depth/nodes/leaves and tree-array fingerprint. Save nonzero feature
importances, top ten n-gram importances, and all length-feature uses; these are
diagnostics only, never feature selection. Record training/held-out accuracy
gaps without imposing a new numerical acceptance rule.

Report every range; no winning metric or range-selection rule exists. Unfrozen
selection, native one-class policy, or complexity/generalization trade-offs
require REQUIRES_METHODOLOGY_DECISION; fundamental failure across all ranges can
justify NOT_VIABLE. Never force a positive result or adopt automatically.

```bash
PYTHONPATH=src python experiments/evaluate_ngram_decision_tree.py \
  --source results/raw/clean-detection-smoke/seed-17-verified \
  --svm-results results/raw/ngram_linear_svm-development-verified \
  --logistic-results results/raw/ngram_logistic_regression-development \
  --output results/raw/ngram_decision_tree-development
```

All generated artifacts stay Git-ignored. Initial integrity hashes cover existing
uncommitted development work, frozen results/data, production and upstream source.

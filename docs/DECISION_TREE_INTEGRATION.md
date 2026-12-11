> Historical verification record. Any references below to a maximum String-ISONOISE relabelling budget describe the superseded variant. Current algorithm and protocol: [uncapped methodology](methodology/STRING_ISONOISE_UNCAPPED.tex) and [Stage 5 protocol](STAGE5_G2F600_PILOT_PROPOSAL.md). Clean-screening decisions and measured historical checks remain preserved.

# Decision Tree production integration — 2026-10-06

## 1. Starting Git state

Branch `main`, up to date with `origin/main`; commit `e74644f8b548a80d32f94b763d3264fa0898167b` (`Evaluate feature-based detection learner candidates`). `git status` reported a clean tree: no tracked modifications or untracked files. No commit was created.

Before editing, the repository inventory, specified core/evaluation/runner/DFA/test/configuration/documentation files and all 232 search occurrences were recorded. The occurrence record is `results/raw/production-integration/occurrences_before.txt`; `integrity_before.json` records source and existing generated-artifact SHA256 values. These generated records remain Git-ignored.

Occurrence decisions: Algorithms 1/2, clean_validation and runner retain the production builder. BG, clean_diagnostics and all three development evaluators explicitly name the historical builder. Historical fixture baselines and DFA adapter tests follow that same boundary. Vendor DFA code and historical protocol descriptions remain historical.

## 2. Files added

- `docs/DECISION_TREE_INTEGRATION.md`
- `experiments/verify_production_parity.py`
- `src/string_isonoise/core/detection_features.py`
- `src/string_isonoise/evaluation/production_parity.py`
- `src/string_isonoise/evaluation/pta_rpni_candidate.py`
- `tests/integration/test_production_parity.py`
- `tests/unit/test_detection_features.py`
- `tests/unit/test_pta_rpni_candidate.py`

## 3. Files modified

- `README.md`
- `UPSTREAM.md`
- `docs/AUDIT.md`
- `docs/METHOD_TRACEABILITY.md`
- `docs/REPOSITORY_TREE.txt`
- `docs/VERIFICATION.md`
- `pyproject.toml`
- `requirements.txt`
- `src/string_isonoise/core/detection_oracle.py`
- `src/string_isonoise/evaluation/bg_candidate.py`
- `src/string_isonoise/evaluation/clean_diagnostics.py`
- `src/string_isonoise/evaluation/ngram_decision_tree_development.py`
- `src/string_isonoise/evaluation/ngram_linear_svm_development.py`
- `src/string_isonoise/evaluation/ngram_logistic_regression_development.py`
- `src/string_isonoise/experiment/runner.py`
- `tests/unit/test_bg_candidate.py`
- `tests/unit/test_clean_diagnostics.py`
- `tests/unit/test_detection_oracle.py`
- `tests/unit/test_dfa_adapter.py`
- `tests/unit/test_ngram_decision_tree.py`
- `tests/unit/test_ngram_linear_svm.py`
- `tests/unit/test_ngram_logistic_regression.py`
- `tests/unit/test_pilot_freezing.py`
- `tests/unit/test_runner.py`

## 4. Intentionally unchanged

Byte-for-byte unchanged: Algorithm 1, Algorithm 2/disagreement, mutation, trusted_set,
Grammar2Fix context and serialization, every Grammar2Fix integration module and
vendored source, trusted oracle, noise injection, random/full/no-correction suite
construction, RQ1, research configuration, B1/B2/B3 learner implementations and
all three historical development protocols. Clean validation logic is unchanged.

## 5. Old production behavior

Fail strings were sorted PTA positives; Pass strings were sorted modified-RPNI
negatives. Actual upstream `gen_dfa` and `conv_rpni_merge` used the stored fmin;
DFA acceptance meant Fail and rejection meant Pass. No-Fail evidence returned
an all-Pass wrapper. Empty failing strings and conflicting serialized labels
were rejected. Those exact semantics remain in the historical candidate.

## 6–7. New architecture and exact features

`build_detection_oracle(Tx, context)` validates labels, rejects empty Tx, sorts
component tuples, serializes through `context.serialize`, fits a new count
vocabulary, appends lengths, and fits the selected tree. It returns the same
callable `ProgramInput -> Label` contract; existing builder aliases remain.

Production `SELECTED_NGRAM_RANGE = (1, 2)`. Features are float64 sparse raw character
counts followed by each original component length and the serialized string
length. The exact tested CountVectorizer subclass disables whitespace collapsing.
Case, punctuation, repeated whitespace, tabs/newlines and the existing underscore
separator are preserved. No normalization, lowercasing, TF-IDF, scaling, class
weighting, validation-derived features, shared fitted vocabulary or extra range
configuration is introduced. Labels use their repository `Pass`/`Fail` string
values during fitting and are converted back to `Label` after prediction.
Core imports no evaluation/development module.

## 8–9. Frozen classifier and environment

```python
DecisionTreeClassifier(
    criterion="gini",
    splitter="best",
    max_depth=None,
    min_samples_split=2,
    min_samples_leaf=1,
    min_weight_fraction_leaf=0.0,
    max_features=None,
    random_state=17,
    max_leaf_nodes=None,
    min_impurity_decrease=0.0,
    class_weight=None,
    ccp_alpha=0.0,
    monotonic_cst=None,
)
```

Executed in `/home/thilina-jayaranga/anaconda3/bin/python`: Python **3.13.9**,
NumPy **2.3.5**, SciPy **1.16.3**, scikit-learn **1.7.2**, PyYAML **6.0.3**.
No tuning, new learner comparison, probability threshold or classifier fallback.

## 10–11. One class and empty evidence

Pass-only and Fail-only training call native `DecisionTreeClassifier.fit`, yielding
one learned class, one leaf and constant corresponding Label predictions.
Empty Tx raises `InvalidEvidence("DETECTION_ORACLE_EMPTY_TRAINING_SET")`.
As in frozen B3, a corpus with no available character features (e.g. only the
single empty string) raises an explicit unavailable-feature error; no replacement
model or synthetic sample is invented. Empty strings can be predicted normally
and can occur in training alongside nonempty serialized evidence.

## 12–14. OD, ON and OT

Algorithm 1's unchanged default builder now creates the selected OD and ON, and
rebuilds OD after a correction. Algorithm 2's unchanged default builds OT on its
exact temporary Ti, retaining target removal and OD pseudo-labelling. Every call
allocates a fresh vectorizer, vocabulary and tree. Tests observe actual default
fit calls and exact temporary serialized training sets, including repeated OT
builds. The query-free guard forbids trusted/program/full-OG execution. Changing
only fmin preserves vocabulary, tree structure and predictions; trusted f/fmin
handling elsewhere remains unchanged.

## 15. Recovery integration

Runner suite construction and recovery comprehension are unchanged. Tests record
all four NC/RND/SISON/FULL builder calls, compare their exact training labels with
saved condition files and verify identical selected feature/parameter definitions
and distinct vectorizers. Only condition labels differ on the fixed input set.
Complete Grammar2Fix OG is still separate; RQ1 still compares full clean/noisy OG.

## 16–18. Historical learner, diagnostics and DFA adapter

`evaluation/pta_rpni_candidate.py` exposes `build_pta_rpni_candidate` and
`PTARPNICandidate`. The class and builder are AST-identical to the original after
normalizing their renamed identifiers. Historical training and held-out predictions
were replayed on all three usable subjects and matched saved diagnostic evidence.
DFA-specific assertions were relocated to candidate tests. DFA adapter tests still
compare actual pinned upstream behavior directly; no verification was weakened.
The adapter itself is unchanged. `clean_diagnostics.py` explicitly uses the
historical candidate; `clean_validation.py` still uses the current production builder.

## 19–21. B1, B2 and B3 preservation

All three learner files, shared feature helpers and protocols remain byte-identical.
Only baseline imports/calls in their development evaluators and corresponding test
fixtures were redirected to the historical builder. No pilot evaluator campaign
was rerun and no saved label was regenerated. All **712** pre-existing result/data
files matched their pre-edit hashes, including BG and EDSM evidence. Frozen B1,
B2 and B3 artifact indexes independently verified **80**, **113** and **122** files,
respectively. Stored hashes were never edited.

## 22. Executed production/B3 char-1-2 parity

| Subject | Training matrix | Nonzeros | Vocabulary | Held-out cases | Result |
|---|---:|---:|---:|---:|---|

| lcs_length | 167 × 197 | 1995 | 194 | 8 | Exact match |
| longest_common_subsequence | 104 × 182 | 1333 | 179 | 9 | Exact match |
| is_valid_parenthesization | 30 × 70 | 142 | 68 | 2 | Exact match |

Each subject matched captured classifier training labels, every sparse matrix
entry/shape/nonzero count, vocabulary, dimensions, tree fingerprint, training
predictions and held-out predictions against both the unchanged B3 implementation
and saved char-1-2 artifacts. Saved truth labels were checked without relabelling.
Levenshtein retains `BLOCKED_EXISTING_BASELINE_TIMEOUT`.

Machine-readable report: `results/raw/production-integration/parity-final.json`.
Repeat without tuning or running subjects:

```bash
PYTHONPATH=src python experiments/verify_production_parity.py   --source results/raw/clean-detection-smoke/seed-17-verified   --b3-results results/raw/ngram_decision_tree-development   --output results/raw/production-integration/parity-new.json
```

After the full test suite, the current clean gate was executed on those same saved
suites, with criteria pending (`None`) rather than an invented final threshold.
Both LCS subjects were noncollapsed and accepted provisionally. Parenthesization
remains `UnsuitableValidation`: two held-out Pass cases and no Fail. This does not
invalidate feature/prediction parity and does not authorize final experiments.

## 23. Production dependencies

Both dependency files now include `scikit-learn==1.7.2`, `scipy>=1.10,<2`,
`numpy>=1.24,<3` and existing PyYAML. Redundant baseline/classifier extras were
removed; test/dev extras remain. README install instructions now use `.[test]`.
The standard-library-only production claim was removed.

## 24. Manifest metadata

Experiment manifests retain Python and PyYAML and add NumPy/SciPy/scikit-learn
versions plus `char_1_2_length_decision_tree`, `[1,2]`, raw-count/length flags,
TF-IDF/scaling false, classifier identity, random_state 17, every frozen tree
parameter and actual/required sklearn versions. These are descriptive metadata,
not experiment knobs. Source hashing and all final-run freeze checks are unchanged.

## 25. Documentation

README, UPSTREAM, AUDIT, METHOD_TRACEABILITY, VERIFICATION and REPOSITORY_TREE now
distinguish historical PTA/RPNI and investigated candidates from selected production
Decision Tree and complete OG. The tree inventory includes previously omitted pilot
code/tests/protocols. Historical protocols and dated observations retain their meaning.

## 26–27. Executed verification

- Required focused production features/oracle, PTA/RPNI, DFA, B1/B2/B3, Algorithms
  1/2, trusted-set, mutation, runner, BG, diagnostics and freezing tests:
  **190 passed in 1.92s**.
- `python -m pytest -q tests/unit`: **281 passed in 9.21s**.
- Full suite with the existing QuixBugs checkout: **285 passed in 13.57s, no skips**.
  This includes saved B3 parity and the established bounded real Grammar2Fix
  export/online-noise integration smoke tests. These are verification tests,
  not final RQ1/RQ2/RQ3/RQ4 research experiments.
- `python -m compileall -q src experiments tools tests`: passed.
- `python -m ruff check src tests tools experiments`: passed.
- New production/parity tests and modules were Ruff-formatted; historical feature
  implementations were not reformatted.
- `git diff --check`: passed.

The initial focused run exposed five synthetic runner fixtures relying on DFA
unseen-input rejection. Replacing their held-out `z` with `bb` lets the selected
tree reach the intended runner paths; the clean gate was not bypassed. Final runs
above pass. No production/B3 parity discrepancy occurred.

```bash
QUIXBUGS_PATH=/home/thilina-jayaranga/Documents/grammar2fix-reproduction-env/benchmarks/QuixBugs   python -m pytest -q
```

Logs remain under ignored `results/raw/production-integration/`.

## 28. Scientific-code integrity

Pre/post SHA256 verification confirms Algorithms 1/2, mutation, trusted sets,
context, serialization, Grammar2Fix baseline, RQ1, noise injection, relabelling
baselines and research configuration are unchanged. Algorithm hashes also protect
ranking, lexical tie-breaking, verified-label cache, budget checks, correctionFound,
query logic and mutation/pseudo-label iteration counts. Runner changes are limited
to manifest metadata and its import. Upstream source verification passed.

The original PTA/RPNI implementation was independently compared by normalized AST
and replayed against historical predictions. `integrity-final.json` records all
protected hashes, preserved artifacts, historical replays and the new aggregate
source identity. This identity is an audit record, not a final-run freeze.
Previously frozen final source hashes are invalidated naturally; a new test proves
the existing check rejects changed source. No stored hash or guard was altered.

## 29. Remaining blockers for scientific experiments

No implementation/parity/test blocker remains. Final-subject allocation is unresolved
and unchanged. Development subjects must not be described as untouched final holdouts.
Parenthesization needs a suitable independent two-class validation suite before its
clean gate can be assessed; Levenshtein still has its prior baseline timeout.
N/D/B, acceptance policy, other unresolved protocol choices and final source/config
freeze remain future work. Required order: tested integration, clean validation,
later N/D/B pilot selection, source/configuration freeze, then untouched final
subjects. No final noisy experiments, tuning or learner reselection ran.

## 30. Final Git state and change inventory

Still on `main` at the starting commit; all integration changes are uncommitted.
No files deleted. `git diff --stat` below covers tracked modifications only;
the eight new files are listed by `git status` and in section 2.

```text
 M README.md
 M UPSTREAM.md
 M docs/AUDIT.md
 M docs/METHOD_TRACEABILITY.md
 M docs/REPOSITORY_TREE.txt
 M docs/VERIFICATION.md
 M pyproject.toml
 M requirements.txt
 M src/string_isonoise/core/detection_oracle.py
 M src/string_isonoise/evaluation/bg_candidate.py
 M src/string_isonoise/evaluation/clean_diagnostics.py
 M src/string_isonoise/evaluation/ngram_decision_tree_development.py
 M src/string_isonoise/evaluation/ngram_linear_svm_development.py
 M src/string_isonoise/evaluation/ngram_logistic_regression_development.py
 M src/string_isonoise/experiment/runner.py
 M tests/unit/test_bg_candidate.py
 M tests/unit/test_clean_diagnostics.py
 M tests/unit/test_detection_oracle.py
 M tests/unit/test_dfa_adapter.py
 M tests/unit/test_ngram_decision_tree.py
 M tests/unit/test_ngram_linear_svm.py
 M tests/unit/test_ngram_logistic_regression.py
 M tests/unit/test_pilot_freezing.py
 M tests/unit/test_runner.py
?? docs/DECISION_TREE_INTEGRATION.md
?? experiments/verify_production_parity.py
?? src/string_isonoise/core/detection_features.py
?? src/string_isonoise/evaluation/production_parity.py
?? src/string_isonoise/evaluation/pta_rpni_candidate.py
?? tests/integration/test_production_parity.py
?? tests/unit/test_detection_features.py
?? tests/unit/test_pta_rpni_candidate.py
```

```text
 README.md                                          |  67 +++++---
 UPSTREAM.md                                        |  23 ++-
 docs/AUDIT.md                                      |  20 ++-
 docs/METHOD_TRACEABILITY.md                        |  15 +-
 docs/REPOSITORY_TREE.txt                           |  46 ++++-
 docs/VERIFICATION.md                               |  11 +-
 pyproject.toml                                     |   6 +-
 requirements.txt                                   |   5 +-
 src/string_isonoise/core/detection_oracle.py       | 101 +++++++++--
 src/string_isonoise/evaluation/bg_candidate.py     |   8 +-
 .../evaluation/clean_diagnostics.py                |  12 +-
 .../evaluation/ngram_decision_tree_development.py  |   4 +-
 .../evaluation/ngram_linear_svm_development.py     |   6 +-
 .../ngram_logistic_regression_development.py       |   4 +-
 src/string_isonoise/experiment/runner.py           |   5 +-
 tests/unit/test_bg_candidate.py                    |  12 +-
 tests/unit/test_clean_diagnostics.py               |  26 +--
 tests/unit/test_detection_oracle.py                | 188 +++++++++++++++++++--
 tests/unit/test_dfa_adapter.py                     |   4 +-
 tests/unit/test_ngram_decision_tree.py             |   2 +-
 tests/unit/test_ngram_linear_svm.py                |   2 +-
 tests/unit/test_ngram_logistic_regression.py       |   2 +-
 tests/unit/test_pilot_freezing.py                  |  20 +++
 tests/unit/test_runner.py                          |  57 ++++++-
 24 files changed, 516 insertions(+), 130 deletions(-)
```

## 31. Proposed commit

`Adopt pilot-selected Decision Tree detection learner`

No commit, history rewrite, result deletion, final-subject allocation or final
experiment was performed.


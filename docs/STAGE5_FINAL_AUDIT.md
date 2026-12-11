> Historical verification record. Any references below to a maximum String-ISONOISE relabelling budget describe the superseded variant. Current algorithm and protocol: [uncapped methodology](methodology/STRING_ISONOISE_UNCAPPED.tex) and [Stage 5 protocol](STAGE5_G2F600_PILOT_PROPOSAL.md). Clean-screening decisions and measured historical checks remain preserved.

# Stage 5 audit — approved clean screening complete, 14 October 2026

**STAGE 5 PARTIALLY COMPLETE.** Clean screening is complete for all **245** verified
Stage 4 subjects. **12 development and 44 reserved-final subjects pass** the
researcher-approved clean gate. There are no unaccounted identities, screening
execution failures or infrastructure failures. No noisy-label pilot or final
experiment has been executed. Parameter selection and protocol freezing remain
unapproved and unexecuted.

## Approval and freeze order

The 54 development / 191 reserved-final allocation was previously approved and
frozen, preserving historical exposure exclusions, connected-subject grouping and
seed 17. It remains unchanged in
`results/stage5/allocation-approved-20261013/subject-allocation.json`.

On 14 October the researcher explicitly approved `per_class_min_f1` with **Pass F1
≥ 0.50 and Fail F1 ≥ 0.50**, retaining two-class held-out truth and one-class
collapse rejection. The exact approval statement, allocation/handoff hashes,
environment and source fingerprint were persisted before final screening in:

`results/stage5/screening-approved-20261014/policy/clean-policy.json`

A companion `receipt.json` hashes the policy. The pre-screening state confirms no
final performance had been inspected when this policy was frozen. Thresholds
remained unchanged throughout. The pilot/final configuration templates now contain
this approved gate; their earlier versions were saved under `config-before-approval`.
No other scientific placeholders were filled.

## Initial state and changes in this continuation

Continued in the existing dirty working tree on `main`, commit
`c49b850d8c4390c65fc3d246d1930bd4afb90867`, preserving previous integration work.
The original development directory contained 30 non-collapsing models, 13 collapsed
models and 11 insufficient validation suites. All 191 final subjects were unscored.
The preceding audit and pre-approval analysis are preserved in this run directory.

No production Python source changed in this continuation. Changes are limited to:

- `config/pilot.yaml`, `config/experiment.yaml`: record only the approved clean gate.
- `tools/stage5/reconcile_screening.py`: immutable consolidated reports, original
  result hashes, subject/group accounting, saved development validation replay and
  an explicitly non-Stage-6-ready accepted-subject manifest.
- `tests/unit/test_stage5_reconciliation.py`: seven accounting tests covering
  groups, support, duplicate/missing identities, pending rows, allocation drift and
  inconsistent acceptance.
- This audit and a historical-status note on `STAGE5_CLEAN_GATE_ANALYSIS.md`.
- Fresh policy, final-screening, reconciliation and verification artifacts.

Existing `screening.py`, `load_unit`, `load_training`, `validate_clean`, evidence
loaders, trusted adapters and Stage 4 identity checks were reused. Algorithms 1/2,
Decision Tree/features, mutation behavior, noise injection and trusted-query
accounting were not modified. Hashes of 29 protected source files match their
pre-Stage-5 snapshot. Benchmark programs and binaries were not changed/recompiled;
verified Stage 4 evidence and original development results were not overwritten.

## Validation procedure

Final subjects were processed sequentially through their existing trusted
benchmark adapters and audited per-subject builds. Exact training overlap was
removed. Both truth labels are required; lack of suitable truth is not reported
as poor model performance. Remaining held-out labels were independently checked
through two raw executions of each buggy/reference implementation. Only Tclean
trained the frozen learner. Per-class precision/recall/F1, supports, accuracy,
prediction counts, overlap, collapse diagnostics and reasons are retained per
subject. Unsuitable suites have support diagnostics but no invented F1 scores.

The original two-second program execution timeout and preceding 180-second
screening-worker bound were preserved. They are execution safeguards, not an
approval of any final noisy-experiment timeout. No worker timed out.

Development decisions were derived in a fresh consolidated report by replaying
the existing learner against saved validation labels under the approved policy.
Metrics, training-label counts, validation support, eligible-input counts and
overlap exactly match original results. No new development validation input was
generated, and original artifacts remain unchanged.

## Complete subject accounting

| Category | Dev screened | Dev accepted | Dev groups with accepted subjects | Final screened | Final accepted | Final groups with accepted subjects |
|---|---:|---:|---:|---:|---:|---:|
| checksum | 13 | 5 | 2 | 30 | 6 | 2 |
| syllables | 20 | 3 | 1 | 82 | 9 | 4 |
| codeflaws | 18 | 2 | 2 | 79 | 29 | 10 |
| quixbugs | 3 | 2 | 2 | 0 | 0 | 0 |
| **Total** | **54** | **12** | **7** | **191** | **44** | **16** |

Groups can span IntroClass tasks, so group counts by category are not generally
additive. Totals above are deduplicated. The full allocation has **77 groups**:
14 development and 63 final. The accepted subjects span **23 disjoint groups**.
Group membership/outcome counts and exact subject IDs are in `screening-report.json`.
A group with accepted subjects may also contain rejected subjects.

| Primary outcome | Development | Reserved final | Total |
|---|---:|---:|---:|
| `CLEAN_VALIDATION_ACCEPTED` | 12 | 44 | 56 |
| `CLEAN_F1_BELOW_THRESHOLD` | 18 | 38 | 56 |
| `ONE_CLASS_COLLAPSE` | 13 | 63 | 76 |
| `ONE_CLASS_TRAINING` | 0 | 11 | 11 |
| `INSUFFICIENT_VALIDATION` | 11 | 35 | 46 |
| **Total** | **54** | **191** | **245** |

There are **189 nonaccepted subjects**. No candidate was silently removed. Primary
categories are mutually exclusive. `ONE_CLASS_TRAINING` takes precedence over
collapse when training has one class and held-out truth has both; therefore the
76 primary collapse cases exclude those 11 additional one-class predictors.

There are **48 single-class training sets** as a secondary diagnostic: 8 development
and 40 final. Of these, 37 also lack two-class held-out truth and remain among the
46 insufficient-validation outcomes. Diagnostics must not be added to primary
counts. The 54 `NOT_SCREENED` rows in the standalone final-run summary represent
development subjects intentionally handled by the preserved development run;
the consolidated report has **zero pending/unattempted records**.

## Support, selection bias and feasibility limits

Accepted development subjects have Pass support min/median/max **1 / 4 / 22**, and
Fail support **1 / 5 / 29**. Accepted final subjects have Pass support **3 / 24 / 48**
and Fail support **1 / 5 / 44**. Three accepted subjects have a class supported by
only one held-out example:

- Development Codeflaws `281-A-bug-18132658-18132720`: one Fail.
- Development QuixBugs `lcs_length`: one Pass.
- Final Codeflaws `385-B-bug-17596493-17596993`: one Fail.

Many IntroClass validation suites are small and related revisions share tests.
The 44 accepted final subjects are not 44 independent problem families; they cover
16 allocation groups. No unapproved minimum-support cutoff or extra generation
protocol was added. High F1 on tiny support is uncertain, and passing this gate
is not a statistical performance guarantee.

The clean gate selects for behavior learnable by the fixed character/length
Decision Tree. Later conclusions must be conditional on the Stage 4-verified,
clean-gate-passing population under these benchmark/reference semantics, not all
245 subjects, all 348 archived candidates, or arbitrary string programs. Known
related groups stay separate across development/final allocation; unrecognized
semantic relationships may remain. Only nine of 82 final Syllables subjects pass.
No untouched QuixBugs subjects exist in the approved final allocation, so QuixBugs
coverage is development-only. The threshold was not relaxed to increase coverage.

All 56 accepted subjects have nonempty noise-eligible pools. Development pool sizes
range **4–189** (median 23); final pools **4–975** (median 26). This is a structural
diagnostic, not a noisy-run feasibility result. With four eligible inputs, the
existing rounding formula gives one flip at each requested rate 5%, 10%, 20%.
Reporting identical realized levels and seed-specific infeasibility still needs
an approved pilot protocol. No noise samples or manifests were generated here.

The accepted development population contains only two Codeflaws subjects from two
groups and three Syllables subjects from one group. This limits tuning coverage.
Final-subject scores must not be used to choose parameters or revise thresholds.

## Verification results and artifacts

- Full current regression: **513 passed, zero failures/skips**, 101.46 seconds.
  An earlier run before adding seven report tests passed 506 tests.
- New reconciliation tests: **7 passed**. The first run expected the wrong exception
  class in six tests; the guard correctly raised `ConfigurationError`. The tests
  were corrected to that specific existing type; rejection assertions were retained.
  The initial failed log remains preserved.
- Pinned Grammar2Fix SHA256 integrity: **passed**.
- Decision Tree parity: **passed individually** for `lcs_length`,
  `longest_common_subsequence` and `is_valid_parenthesization`.
- Current Stage 4 handoff identity audit: **245 valid / 0 invalid**.
- Final screening: **191 terminal outcomes**, no worker failures/timeouts.
- Independent artifact/source/build check: **passed**.
- Development replay: **54 original metric/validation records reproduced**.
- Final resume and post-run receipt checks are recorded in `completion-audit.json`;
  no successful record is overwritten or retried for a different outcome.

Run directory: `results/stage5/screening-approved-20261014/`.
The authoritative consolidated corpus is `corpus-report/screening-report.json`,
with `screening-report.csv`, all 245 reasons/metrics/support records, and
`clean-accepted-subjects.json`. The latter preserves original handoff execution
settings/build identity and references the approved report and policy. Its status
is **CLEAN_GATE_ACCEPTED_NOT_STAGE6_READY**. It does not assert completed noise
feasibility, parameter selection or final protocol approval.

The original Stage 4 campaign fingerprint represents historical source; do not
rewrite it to match Stage 5. Current handoff checks validate preserved artifacts
without claiming the old learning campaign ran under today's source.

## Exact executed reproduction commands

Run from `/home/thilina-jayaranga/Documents/string-isonoise`. Commands that create
new outputs refuse overwrite; use a fresh output path to repeat them.

```bash
QUIXBUGS_PATH=/home/thilina-jayaranga/Documents/QuixBugs .venv/bin/python -m pytest -q -rs
.venv/bin/python -m pytest -q -rs tests/unit/test_stage5_reconciliation.py
.venv/bin/python -c 'from string_isonoise.grammar2fix.dfa_adapter import verify_upstream; verify_upstream(); print("PASS: pinned Grammar2Fix SHA256 verification")'
.venv/bin/python experiments/verify_production_parity.py --source results/raw/clean-detection-smoke/seed-17-verified --b3-results results/raw/ngram_decision_tree-development --output results/stage5/screening-approved-20261014/production-parity.json
.venv/bin/python tools/stage5/prepare.py --handoff results/stage4/final-audit-20261013/corpus/stage5-handoff.json --campaign results/stage4/campaigns/full-gi-seed17 --output results/stage5/screening-approved-20261014/handoff-audit.json
.venv/bin/python tools/stage5/screen.py run --handoff results/stage4/final-audit-20261013/corpus/stage5-handoff.json --allocation results/stage5/allocation-approved-20261013/subject-allocation.json --group reserved_final --policy results/stage5/screening-approved-20261014/policy/clean-policy.json --timeout-seconds 180 --output results/stage5/screening-approved-20261014/reserved-final --resume
.venv/bin/python tools/stage5/screen.py check --output results/stage5/screening-approved-20261014/reserved-final
.venv/bin/python tools/stage5/reconcile_screening.py --handoff results/stage4/final-audit-20261013/corpus/stage5-handoff.json --allocation results/stage5/allocation-approved-20261013/subject-allocation.json --policy results/stage5/screening-approved-20261014/policy/clean-policy.json --development results/stage5/development-validation-20261013/screening-release --final results/stage5/screening-approved-20261014/reserved-final --output results/stage5/screening-approved-20261014/corpus-report
```

## Next decisions — no pilot authorization inferred

The user explicitly requested stopping after clean screening and integrity checks.
The following remain for a later researcher-approved development-only protocol:

1. **N/D/B search:** computational feasibility and candidate ranges with N > 0,
   0 ≤ D < N and B ≥ 0. Existing N=20 is a historical reference anchor, not a selected
   optimum. No D/B candidate values were invented or frozen.
2. **Detection objective:** choose precision, recall or F1 and a practical tie
   tolerance before tuning. Select `first_suspicious`, `union_suspicious` or
   `confirmed_corrections`; the last measures trusted confirmation and depends on B.
3. **Budget protocol:** retain equal maximum B for RND/SISON, identical corrupted
   inputs and trusted oracle, and actual new queries separately from cache hits.
   FULL remains the clean reference, not a budget-limited competitor. Approve the
   candidate budgets and efficiency reporting; accounting semantics stay fixed.
4. **Seeds/repetitions:** explicit distinct pilot/final seeds and repetition counts,
   with feasibility timing and scientific rationale; no final-score-based selection.
5. **Aggregation:** choose unit-weighted mean or subject-first aggregation, and
   decide how known related groups affect weighting/reporting. Equal complete
   rates/seeds make unit and subject means coincide; unequal completion does not.
   Current selector rejects candidates with failed required units. Any change needs
   explicit approval. No benchmark-specific winners are silently substituted.
6. **Feasibility and execution:** approve treatment of identical realized noise
   levels, seed-specific infeasible corruption, unresolved ties and experiment
   timeouts without changing the fixed 5%, 10%, 20% primary requested rates.

Only then may an approved development pilot select a unique configuration, followed
by a final freeze and read-only Stage 6 preflight. Those steps are not complete.
No final noisy-label evaluation has been executed.

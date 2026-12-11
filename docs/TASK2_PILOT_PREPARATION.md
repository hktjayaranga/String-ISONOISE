> Historical verification record. Any references below to a maximum String-ISONOISE relabelling budget describe the superseded variant. Current algorithm and protocol: [uncapped methodology](methodology/STRING_ISONOISE_UNCAPPED.tex) and [Stage 5 protocol](STAGE5_G2F600_PILOT_PROPOSAL.md). Clean-screening decisions and measured historical checks remain preserved.

# Task 2: LCS pilot evidence preparation

Audit date: 2026-10-10 (Asia/Colombo).

**TASK 2 STATUS: COMPLETED**

The researcher explicitly approved `noncollapse_only` for both LCS subjects in
this continuation, for minimum operational pilot eligibility. The prior evidence
and preliminary results are retained; formal results use separate output files.
The original preliminary report is preserved in the ignored audit directory as
`preliminary-preparation-report.md`. The original recovery archive retains the
preliminary raw audit artifacts.

## Methodology availability and implementation boundary

The exact requested `string-isonoise-supervisor-review-decision-tree-methodology(2).pdf`
was not found by a filename search under `/home/thilina-jayaranga`. The Downloads
folder contains a decision-tree methodology PDF without `(2)` and older PDFs.
None was substituted for the requested revision. Consequently, any policy already
approved in that exact document remains unverified. Supply the exact document or
its accessible path before claiming independent review against the latest methodology.
The continuation rechecked Documents and Downloads without finding the exact PDF.
The researcher supplied the page-10 requirements and explicitly authorized this
focused task to proceed without the PDF. This is not supervisor approval.

The requested README, UPSTREAM, METHOD_TRACEABILITY, DECISION_TREE_INTEGRATION,
subject/pilot configurations, configuration loader, evidence loader, clean
validation, detection oracle, runner and validation entry point were inspected.
METHOD_TRACEABILITY still identifies the older corrected methodology as its
historical algorithm source; it does not establish approval in the missing PDF.
The present audit follows the user's explicit frozen Decision Tree instructions.

Both LCS subjects informed learner development/selection. Their suites are held
out from Tclean fitting, but are not untouched research holdouts. Their purpose
here is development/pilot preparation. The complete interactive Grammar2Fix OG
learns through the full upstream workflow. The query-free String-ISONOISE OD
fits raw character 1–2 counts, original component lengths and serialized length
with the frozen DecisionTreeClassifier. These are separate oracles.

## Environment and execution safeguards

At the start of the initial Task 2 audit, the Git tree was clean at `29c02e0131de83622eace252271e600e41511ab9`.
The active interpreter was `/home/thilina-jayaranga/anaconda3/bin/python`.

Executed environment:

```json
{
  "numpy": "2.3.5",
  "python": "3.13.9",
  "scikit-learn": "1.7.2",
  "scipy": "1.16.3"
}
```

The local `.venv` instead reports Python 3.14.4 and sklearn 1.7.2; it was not used.
The active interpreter initially could not import this checkout through the script
entry point. `PYTHONPATH=src` resolved that without package installation.
`QUIXBUGS_PATH` was initially unset. Commands explicitly selected:

`/home/thilina-jayaranga/Documents/grammar2fix-reproduction-env/benchmarks/QuixBugs`

All three required directories exist: `json_testcases`, `python_programs`, and
`correct_python_programs`. The current checkout commit matches the exported
benchmark commit `4257f44b0ff1181dedaedee6a447e133219fcebf`.
Every recorded subject-specific benchmark hash was verified independently.

`oracle_execution_timeout_seconds` changed from null to 5 in `config/pilot.yaml`.
Five seconds matches both saved exports' settings. It is a per-process safeguard
including startup and serialization, not a scientific performance parameter.
Initial concurrent checking hit this limit for lcs_length buggy input
`("witch", "sandwich")` and, separately, golden input `("", "begcfb")`
during the additional label audit. Neither timeout was converted into a label
or used to score a partial suite. The complete CLI validation succeeded on retry
alone with the same five-second limit. The audit helper moved heavyweight
learner imports inside main so spawned oracle children did not import sklearn
unnecessarily; the complete label audit then succeeded at five seconds.
Concurrency/startup overhead is a plausible explanation, not a demonstrated
benchmark defect. Use sequential runs for reproduction.

## Evidence verification common to both subjects

`load_evidence()` succeeded independently for both saved exports. Schema 1,
condition `clean`, scope `selected_learning_run`, pinned Grammar2Fix commit,
trusted structural context, fingerprint, consecutive query orders and full
provenance coverage were checked. Raw evidence row count equals unique input
count: exactly one saved label per input, with both classes present.

The existing exporter/recorder code establishes that recording begins after
seed discovery and stops before evaluation. All observed provenance stages are
learning stages, with one trusted seed record; neither pre-scan nor evaluation
rows occur. Every saved online-event record matches the corresponding provenance
input/order and recorded training label, with true_label == recorded_label and
no injected or returned mistakes. A file named online_noise.jsonl is the common
exporter's event audit, not evidence that these clean runs used noise.

Current owned instrumentation source hashes match the saved settings. The
instrumented upstream file's original hash matches the unchanged vendored source;
`verify_upstream()` passed. The audit additionally reexecuted all 271 unique
training inputs with the existing trusted oracle: every saved label matched.
Both f and canonical fmin inputs are present as Fail and protected. The saved
minimization-stage records carry the same fmin. This verifies the exported
minimization result and failing status, without claiming a new global-minimality
proof or rerunning delta debugging.

## Validation integrity common to both subjects

The production CLI generated fresh labels from buggy/golden comparisons for all
benchmark JSON inputs; benchmark expected-output fields are not used as labels.
Successful output equality is Pass; disagreement or program exceptions follows
the existing trusted oracle's Fail semantics. Infrastructure failure raises an
error, never a class label. All successful suites are complete.

The saved companion JSONL inputs equal exactly the original unique benchmark
inputs minus Tclean, with no overlaps and both true classes remaining. A separate
read-only observation of the actual production builder, CountVectorizer fitting
and DecisionTreeClassifier fitting verified one fresh fit using exactly sorted
Tclean strings and labels. Validation data do not enter vocabulary construction
or training. Recomputed predictions/metrics match the newly executed CLI reports;
validation fingerprints also match the historical parity report.

The historical report used an already-held-out suite and recorded zero removals.
The new CLI starts from benchmark JSON and records one removal per subject.
This explains the overlap-count difference without changing the held-out suites.

## lcs_length

| Field | Verified value |
|---|---|
| Evidence directory | `results/raw/clean-detection-smoke/seed-17-verified/lcs_length/baseline` |
| Grammar2Fix commit | `84d7d8690d13f8126c94f95cb4bf0139ea45f329` |
| Benchmark commit | `4257f44b0ff1181dedaedee6a447e133219fcebf` |
| Run ID | `clean-diagnostic-17` |
| Seed (existing evidence provenance) | `17` |
| Trusted f | `('acbdegcedbg', 'begcfeubk')` |
| Raw fmin | `gc_gc` |
| Training total | `167` |
| Training Pass / Fail | `103 / 64` |
| Verified evidence SHA256 | `f988741f8dc77712ded08f65c7f2759603ca73545217166b27a8eb0dd66b45fa` |
| Provenance records | `182` |
| Provenance stages | `{"character_class_finding": 40, "delta_debugging": 137, "grammar_extension": 4, "trusted_seed": 1}` |
| Protected inputs | `[['acbdegcedbg', 'begcfeubk'], ['gc', 'gc']]` |
| Held-out source | `json_testcases/lcs_length.json; freshly labelled by trusted comparison` |
| Original rows / unique | `9 / 9` |
| Overlap removed | `1` |
| Remaining size | `8` |
| True Pass / Fail support | `1 / 7` |
| Validation SHA256 | `57439cbd3a263f047e029be5af4c2c2b2788bf2e04743ed73932f74a81686f5b` |
| Accuracy | `0.875` |
| One-class collapse | `False` |
| Applied policy | `noncollapse_only` |
| Report accepted | `True` |
| Criterion pending | `False` |
| Rejection reasons | `[]` |
| Formal outcome | `Accepted for minimum operational pilot eligibility` |

| Class | Precision | Recall | F1 | Support |
|---|---:|---:|---:|---:|
| Pass | 0.500000000 | 1.000000000 | 0.666666667 | 1 |
| Fail | 1.000000000 | 0.857142857 | 0.923076923 | 7 |

Verified benchmark file SHA256 values:

- `correct_python_programs/lcs_length.py`: `c0c66a9a499e75814743654a7a5403dc9d826ebdd0a151859047f66ddfa0fc27`
- `json_testcases/lcs_length.json`: `8ba0cd7ff227281d8435c3b37f0222e13c571b309e1965a33a4ff25684f2e9fc`
- `python_programs/lcs_length.py`: `ab35b03aa24601348e41e39b70514c9837d5d029009862c0b1d9c90e09b9f532`

Fresh formal report: `results/raw/task2-pilot/lcs_length-formal-validation.json`.
Companion: `results/raw/task2-pilot/lcs_length-formal-validation.validation.jsonl`.
The metrics in this section were freshly observed in the formal execution and
match the earlier preliminary results. The earlier `*-clean-validation.json` and
companion remain unchanged, recording the historical null criterion and
criterion_pending=true; they are not the formal acceptance artifacts.

Limitation: eight cases, with only one true Pass. Pass recall changes from 1 to 0
if that single prediction changes; the F1 estimate is fragile.

## longest_common_subsequence

| Field | Verified value |
|---|---|
| Evidence directory | `results/raw/clean-detection-smoke/seed-17-verified/longest_common_subsequence/baseline` |
| Grammar2Fix commit | `84d7d8690d13f8126c94f95cb4bf0139ea45f329` |
| Benchmark commit | `4257f44b0ff1181dedaedee6a447e133219fcebf` |
| Run ID | `clean-diagnostic-17` |
| Seed (existing evidence provenance) | `17` |
| Trusted f | `('ABCBDAB', 'BDCABA')` |
| Raw fmin | `BB_B` |
| Training total | `104` |
| Training Pass / Fail | `68 / 36` |
| Verified evidence SHA256 | `d4b8ce8c2c9f4b341204c4a0fd6b45f13bc7f1f9da98a2318683144f11135002` |
| Provenance records | `113` |
| Provenance stages | `{"character_class_finding": 20, "delta_debugging": 86, "grammar_extension": 3, "handling_special_cases": 3, "trusted_seed": 1}` |
| Protected inputs | `[['ABCBDAB', 'BDCABA'], ['BB', 'B']]` |
| Held-out source | `json_testcases/longest_common_subsequence.json; freshly labelled by trusted comparison` |
| Original rows / unique | `10 / 10` |
| Overlap removed | `1` |
| Remaining size | `9` |
| True Pass / Fail support | `6 / 3` |
| Validation SHA256 | `8d0efc3ed55848e9a896117d98c44d3a482591bdd1f94d4411d75ec14eff858d` |
| Accuracy | `0.5555555555555556` |
| One-class collapse | `False` |
| Applied policy | `noncollapse_only` |
| Report accepted | `True` |
| Criterion pending | `False` |
| Rejection reasons | `[]` |
| Formal outcome | `Accepted for minimum operational pilot eligibility` |

| Class | Precision | Recall | F1 | Support |
|---|---:|---:|---:|---:|
| Pass | 1.000000000 | 0.333333333 | 0.500000000 | 6 |
| Fail | 0.428571429 | 1.000000000 | 0.600000000 | 3 |

Verified benchmark file SHA256 values:

- `correct_python_programs/longest_common_subsequence.py`: `e59ea6754bc515a15e00d233ab082b6aa9ff7619656007082e9e439051588f6f`
- `json_testcases/longest_common_subsequence.json`: `d7a82e4de3916653fd8c04d644f35ec147bc8000d68a7023c8aac2e93cc66acc`
- `python_programs/longest_common_subsequence.py`: `93215319e44f895561f14567dd6098e2b8fc04497d4d71f5c21c9267fc2a02da`

Fresh formal report: `results/raw/task2-pilot/longest_common_subsequence-formal-validation.json`.
Companion: `results/raw/task2-pilot/longest_common_subsequence-formal-validation.validation.jsonl`.
The metrics in this section were freshly observed in the formal execution and
match the earlier preliminary results. The earlier `*-clean-validation.json` and
companion remain unchanged, recording the historical null criterion and
criterion_pending=true; they are not the formal acceptance artifacts.

Limitation: nine cases. Four of six true Pass inputs are predicted Fail;
Pass recall is only 1/3 despite noncollapsed predictions.

## Researcher-approved acceptance decision

The researcher explicitly selected the following common rule on 2026-10-10:

```yaml
clean_acceptance:
  policy: noncollapse_only
```

This checks minimum operational pilot eligibility: both true classes must remain
in the independent held-out suite after overlap removal, and predictions must
include both Pass and Fail. One-class collapse is unacceptable. Both subjects use
exactly this rule; there are no numerical F1 thresholds and none were selected
from the observed development scores. Class-wise precision, recall, F1, support
and accuracy remain mandatory descriptive results.

This is a deliberate researcher decision, not a supervisor-approved performance
standard. A model can predict both classes yet make many errors. In particular,
longest_common_subsequence misses four of six true Pass cases. The policy provides
no accuracy floor and no evidence of noisy-label detection effectiveness or
superiority over random relabelling. Both suites are small; lcs_length has just
one true Pass. Both subjects informed learner development and are not untouched
final evaluation subjects.

Historical decision context: the initial audit discussed `per_class_min_f1` as
an alternative for a performance-floor claim, and `noncollapse_only` for the
narrow operational claim. No numerical threshold was approved. The continuation
resolved that decision explicitly in favor of minimum operational eligibility.
The selected policy must remain fixed before untouched final evaluation and must
not be retuned using final-subject results.

## Registration state

The actual runner `_units()` consumes a mapping from subject to a list of run
mappings. `resolve_path()` expands environment variables and user paths, then
resolves relative paths from the repository working directory. `validation: null`
uses benchmark-derived trusted labels and removes all training overlaps.
Both formal gates passed before the registrations below were applied. Candidate definitions
and benchmark configuration are preserved; final allocation remains empty.

Final registered allocation in `config/subjects.yaml`:

```yaml
pilot_subjects:
  - lcs_length
  - longest_common_subsequence
final_subjects: []
runs:
  lcs_length:
    - evidence: results/raw/clean-detection-smoke/seed-17-verified/lcs_length/baseline
      validation: null
  longest_common_subsequence:
    - evidence: results/raw/clean-detection-smoke/seed-17-verified/longest_common_subsequence/baseline
      validation: null
```

`load_config()`, `validate_subjects(..., 'pilot')`, `resolve_path()`,
`benchmark_path()` and `load_evidence()` verified the actual configuration and
paths. Both registered subjects have accepted formal reports with the configured
policy, no duplicates, and no intersection with the empty final allocation.
`validate_acceptance_config(..., final=True)` accepts the explicit policy; this
checks the acceptance rule only, not final-experiment readiness. No Task 3
parameters were filled or selected. The full pilot validator was not used as a
Task 2 registration gate; existing regression tests still exercise its rejection
of intentionally incomplete experiment settings.

## Commands and generated audit records

Current formal reproduction commands (run sequentially) from the repository root,
using the active Python 3.13.9 interpreter. The earlier null-policy preliminary
reports are historical artifacts and must not be overwritten with current-policy
results. Their original commands are preserved in `preliminary-preparation-report.md`.

```bash
export PYTHONPATH=src
export PYTHONDONTWRITEBYTECODE=1
export QUIXBUGS_PATH=/home/thilina-jayaranga/Documents/grammar2fix-reproduction-env/benchmarks/QuixBugs
python experiments/validate_detection_learner.py --help

python experiments/validate_detection_learner.py \
  --evidence results/raw/clean-detection-smoke/seed-17-verified/lcs_length/baseline \
  --benchmark "$QUIXBUGS_PATH" --config config/pilot.yaml --mode pilot \
  --output results/raw/task2-pilot/lcs_length-formal-validation.json

python experiments/validate_detection_learner.py \
  --evidence results/raw/clean-detection-smoke/seed-17-verified/longest_common_subsequence/baseline \
  --benchmark "$QUIXBUGS_PATH" --config config/pilot.yaml --mode pilot \
  --output results/raw/task2-pilot/longest_common_subsequence-formal-validation.json

python results/raw/task2-pilot/verify_formal_validation.py
```

The two local audit helpers and their outputs are retained under ignored
`results/raw/task2-pilot/`. `evidence-verification.json` records environment,
frozen learner parameters, both manifests/contexts, source/data hashes, provenance
counts, protected inputs and successful trusted reexecution. `validation-integrity.json`
records original populations, overlap removal, training-only fit observations,
new reports and comparison with the historical parity artifact. These helpers
are audit tooling, not changes to the production implementation. The validation
helper intentionally checks the preliminary null-policy reports.

A minimal loader recheck, requiring no helper, is:

```bash
PYTHONPATH=src python - <<'PY'
from pathlib import Path
from string_isonoise.grammar2fix.evidence_loader import load_evidence
from string_isonoise.io import evidence_digest
for subject in ('lcs_length', 'longest_common_subsequence'):
    e = load_evidence(Path('results/raw/clean-detection-smoke/seed-17-verified') / subject / 'baseline')
    print(subject, len(e.T), e.context.f, e.context.fmin, evidence_digest(e.T))
PY
```

## Regression verification executed in the initial audit

With the same PYTHONPATH and QUIXBUGS_PATH settings:

```bash
python -m pytest -q -rs \
  tests/unit/test_validation.py tests/unit/test_evidence_loader.py \
  tests/unit/test_configuration.py tests/unit/test_detection_oracle.py \
  tests/unit/test_detection_features.py \
  tests/integration/test_grammar2fix_evidence.py \
  tests/integration/test_production_parity.py
python -m pytest -q -rs
```

- Focused: **58 passed, 0 failed, 0 skipped**, 5.71 seconds.
- Full suite: **374 passed, 0 failed, 0 skipped**, 13.78 seconds.
- Logs: `results/raw/task2-pilot/tests-focused.log` and `tests-full.log`.

The full suite includes existing synthetic algorithm/noise tests and bounded real
Grammar2Fix integration fixtures (including the existing online-noise fixture).
These were run solely as the requested regression suite, not a controlled-noise
research campaign or parameter-selection experiment. No LCS full baseline was
regenerated. No benchmark-dependent test was skipped.

The initial audit confirmed null acceptance was legal for preliminary mode.
The continuation validates the explicit approved policy instead. The full pilot experiment
configuration remains intentionally incomplete for later N/D/B work.

## Existing work reused and artifact recovery

Both `seed-17-verified/.../baseline` exports were reused unchanged, including
complete OG, event/provenance logs and run settings. The actual saved
`results/raw/production-integration/parity-final.json` was inspected and its LCS
training/validation fingerprints and metrics match the new checks. Its metrics
are historical comparison evidence; the tables above come from newly executed
production validation. No classifier selection campaign or full LCS Grammar2Fix
learning run was repeated.

Raw evidence, reports and local audit helpers are Git-ignored. A GitHub clone alone
does not include them. Keep a separate backup of the recovery archive described
below. The user-named `string-isonoise(20261010-143141).zip` was not used or verified
in this audit; if recovering from it, verify extracted fingerprints before reuse.
Restore into a separate directory first and compare hashes; do not overwrite
existing evidence blindly. The backup also includes the historical parity report
needed by the validation audit helper.

If no valid backup survives, regenerate only the missing/incompatible subject
using the existing exporter, into a fresh output directory. The following is a
recovery recipe, **not executed in this task**:

```bash
PYTHONPATH=src python - <<'PY'
import os
from pathlib import Path
from string_isonoise.grammar2fix.baseline import export_evidence
if __name__ == '__main__':
    # Change only to the affected subject; repeat separately if both are lost.
    subject = 'lcs_length'
    export_evidence(
        subject=subject, benchmark=Path(os.environ['QUIXBUGS_PATH']),
        output=Path('results/raw/task2-recovery') / subject / 'baseline',
        seed=17, run_id='clean-diagnostic-17', timeout=300,
        oracle_timeout=5, f=None, allowed_characters=None,
        online_rate=0.0, noise_seed=None,
    )
PY
```

These settings reproduce the saved run requests: seeded f discovery, not an
invented new pilot seed policy. Use the pinned Grammar2Fix and matching benchmark
hashes and recorded dependency environment. Compare recovered f/fmin, evidence
fingerprint and provenance with this report. If they differ, retain the new export
as distinct evidence and investigate; do not rewrite its hash or claim it is the
original. Run fresh validation and update registration only after verification.

## Scope and remaining steps

Repository changes are limited to `config/pilot.yaml`, `config/subjects.yaml`
and this report. The previously selected five-second execution safeguard is
retained. All production source, frozen learner features/parameters, upstream
files and existing evidence remain unchanged. No commit or push was made.
N/D/B, repetition policy, scientific seeds, predicted-set semantics and selection
metrics/tolerance remain untouched. Final subjects remain unallocated.

The next research stage after successful Task 2 verification is **Task 3 — Pilot
parameter selection for N, D and B**. It has not started and requires permission.
The unavailable exact PDF remains a documentation limitation, not a blocker under
the researcher's explicit continuation instructions.

Recovery archive created locally: `results/raw/task2-pilot-recovery.tar.gz`.
SHA256: `aa77e43e7ca7972b10d8441521d0f59288c768209ada423a58356ad5d382b05a`.
It contains both original baseline directories, the Task 2 audit helpers/reports/logs,
and the historical parity report. It is also ignored and is not an off-machine
backup until the researcher copies it to durable storage. Verify with `sha256sum`
and extract with `tar -xzf` into an empty recovery directory before inspection.

Final checks: `git diff --check` passed. Tracked source and vendored files have no
Git differences. A post-test recheck matched every baseline artifact byte hash
against the evidence audit and loaded both exports again. No research algorithm
or frozen learner configuration was modified.


## Formal continuation audit

The continuation began with the earlier uncommitted pilot timeout change and new
report. Python 3.13.9, NumPy 2.3.5, SciPy 1.16.3 and scikit-learn 1.7.2 remained
unchanged. `formal-preflight.json` records the matching evidence/benchmark hashes
and learner metadata. All baseline artifact hashes match `evidence-verification.json`;
`load_evidence()` and vendored source verification pass. The prior trusted
reexecution of all 271 training labels is reused, not repeated. Neither LCS
Grammar2Fix learning run was regenerated.

Formal validations were executed sequentially with the unchanged five-second
safeguard, with no timeout or failed attempt in this continuation. Both report
`criteria: {"policy": "noncollapse_only"}`, `accepted: true`,
`criterion_pending: false`, and `reasons: []`. One training overlap is removed
from each complete benchmark-derived suite. The unchanged query-free production
builder fits Tclean only. `verify_formal_validation.py` observes the actual
vocabulary and classifier fit inputs, verifies the formal JSON/JSONL pairs,
checks both classes and no overlap, and compares metrics and validation digests
with the preserved preliminary audit. Its output is
`results/raw/task2-pilot/formal-validation-integrity.json`.

No new numerical threshold, classifier parameter, feature, training example or
label was introduced. All metrics are fresh formal observations rather than
historical values copied into a new acceptance report.


## Final continuation verification results

The targeted and full commands shown in the regression section were executed
again after applying the approved policy and registering both accepted subjects:

- Targeted: **58 passed, 0 failed, 0 skipped**, 4.87 seconds.
- Full `python -m pytest -q -rs`: **374 passed, 0 failed, 0 skipped**, 14.57 seconds.
- New logs: `results/raw/task2-pilot/tests-formal-focused.log` and
  `results/raw/task2-pilot/tests-formal-full.log`.

The environment exports in the reproduction section were supplied to both runs.
Existing Grammar2Fix integration fixtures were executed as regression tests only;
no controlled-noise research campaign or Task 3 experiment was run. No
benchmark-dependent tests were skipped. The full experiment validator was not
used to select or fill missing parameters.

`git diff --check`, `git status --short`, and
`git diff -- config/pilot.yaml config/subjects.yaml docs/TASK2_PILOT_PREPARATION.md`
were executed. Because this report was already untracked from the prior task,
its changes were also inspected with `git diff --no-index` against the preserved
preliminary report. Only the two YAML files have tracked differences; this report
is the sole untracked repository document. Source, tests, experiments, vendored
Grammar2Fix and config/experiment.yaml have no differences from HEAD. A final
post-test hash check confirmed both original evidence directories are unchanged.
No files were committed, pushed or force-added.

All Task 2 completion conditions are satisfied: two verified evidence sets, the
common explicitly approved policy, two fresh accepted formal reports, two-class
independent suites and noncollapsed predictions, correct pilot run registration,
empty final allocation, retained metrics and limitations, and passing regression
checks. Task 3 remains unstarted.

Formal recovery archive: `results/raw/task2-pilot-formal-recovery.tar.gz`.
SHA256: `e8957c3eb8f16006b35ed22e874413813617bc799e8af775ce1fbdd339a66e98`.
Every archived file was read back and compared byte-for-byte to its local source.
This separate archive preserves both baseline exports, preliminary and formal
reports, local audit helpers, both test generations and the historical parity
report. The original recovery archive remains unchanged. Both archives are
Git-ignored local backups, not evidence of off-machine storage.

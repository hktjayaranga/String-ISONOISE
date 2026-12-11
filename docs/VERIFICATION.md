> Historical verification record. Any references below to a maximum String-ISONOISE relabelling budget describe the superseded variant. Current algorithm and protocol: [uncapped methodology](methodology/STRING_ISONOISE_UNCAPPED.tex) and [Stage 5 protocol](STAGE5_G2F600_PILOT_PROPOSAL.md). Clean-screening decisions and measured historical checks remain preserved.

# Current production verification

The selected learner is now the frozen B3 char-(1,2) Decision Tree. See
[DECISION_TREE_INTEGRATION.md](DECISION_TREE_INTEGRATION.md) for current executed
checks and saved-artifact parity. The dated observations below record earlier
implementations and must not be read as current production learner results.

# Implementation verification — 2026-09-29

These are software-verification observations, not final research findings or
claims that String-ISONOISE performs better than a baseline. No final subject split
or experimental parameters were selected.

## Executed checks

- Editable installation into `.venv` succeeded offline using the available runtime.
- Full pytest suite, including real QuixBugs tests: **65 passed**, no skips when
  `QUIXBUGS_PATH` was supplied.
- Ruff lint and format checks passed on all new source, tests and tool entry points.
- Mypy passed on all 36 packaged source files under the configured non-strict checks.
- Package source compilation and CLI help/entry-point checks passed.
- Supplied ZIP contents match all tracked files at both exact upstream commits.
- All 94 supplied upstream files passed their SHA256 checks locally. The portable
  Git snapshot retains all 81 non-cache files unchanged; the 13 original Python 3.7
  caches are optional and omitted from Git after their staging request was declined.
- Both original sibling upstream repositories remained unchanged.

The tests cover direct upstream DFA equivalence, labels/serialization, protected
examples, mutation boundaries/rejected draws/attempt limit, exact disagreement
trials, trusted-query absence in disagreement, ranking/cache/budget/restart,
noise-manifest replay and invalidity, baselines and fixed inputs, held-out separation,
clean gating, pilot ties/freezing, and output configuration integrity.

## Actual upstream integration smoke runs

Benchmark checkout: QuixBugs commit `4257f44b0ff1181dedaedee6a447e133219fcebf`.
Per-subject buggy/golden/testcase file hashes are saved in exported context files.
These smoke subjects do not assign the project's pilot/final partition.

| Subject | Verification result |
|---|---|
| is_valid_parenthesization | Clean full Grammar2Fix export succeeded: 30 unique learning inputs at seed 17. Repeated export reproduced evidence/provenance. |
| lcs_length | Clean full export succeeded: 167 learning inputs, including multi-component evidence and secondary-branch provenance. |
| longest_common_subsequence | Clean full export succeeded: 104 learning inputs, including multi-component evidence and HSC/CCF/GE provenance. |
| levenshtein | Full upstream smoke attempt exceeded its configured 30-second limit. Explicit timeout artifact saved; no algorithm change or successful-run claim. |

For all three successful exports, rehydrated complete OG predictions matched the
live upstream OG predictions on every supplied benchmark case. A separate real
RQ1 instrumentation smoke pair started clean/noisy runs from exactly `f=("((",)`;
seed 17, rate 0.10 and noise seed 13 produced an audited injected mistake. Repeating
the noisy run reproduced its events exactly and the trusted f was never flipped.
This verifies online instrumentation; it is not a scientifically selected noise
protocol or an RQ1 performance study.

## Historical PTA/RPNI clean learner suitability observed

The historical PTA + modified-RPNI detection learner predicted one class on the
remaining benchmark validation cases in each of the three successful seed-17 smoke
exports. The parenthesization suite also lacked a remaining true Fail case.
The validation gate rejected these runs, and a real subprocess fixed-T unit
confirmed that rejection happens before noise injection or correction.

No alternative learner was substituted. These observations require pilot work and
methodology review before claiming viable final experiments. Additional valid,
independent validation data may be supplied, but changing validation data must not
be used to conceal collapse or tune on final subjects. `levenshtein` needs a
suitable explicit runtime budget (its supplied recursive implementation can be
expensive); no longer run was claimed completed.

## Artifact locations and limits

Local smoke exports and logs are under `results/raw/smoke-*`; these generated
artifacts are ignored by Git. `results/raw/synthetic-demo.json` is explicitly a
synthetic implementation demonstration. Test-generated evidence/scores live in
pytest temporary directories and are never shipped as experimental results.

The shipped `config/subjects.yaml` retains empty pilot/final lists. Final N/D/B,
repetitions/seeds, clean-acceptance policy, metric/output semantics, tie tolerance
and explicit RQ1 sampling remain unselected. Commands with this incomplete protocol
were verified to fail with useful configuration errors. No final experiment,
optimal parameter, performance improvement, or statistically meaningful comparison
is claimed.


## Per-program timeout verification — 2026-10-03

The trusted adapter previously called each subject directly in the main process.
Whole Grammar2Fix/unit subprocess timeouts did not bound standalone validation or
RQ1's initial benchmark labelling. Each direct buggy/golden execution now runs in
its own spawned process with an explicit independent timeout. A timeout triggers
terminate/join, then kill/join if necessary; no Pass/Fail label is produced.
Ordinary exceptions retain the pinned driver's observable Fail semantics, including
identical exceptions on both sides. Worker/serialization failures are UpstreamError.

Protected paths: RQ1 initial failing-input discovery and held-out labelling,
fixed-T load_unit validation, SISON and random trusted relabelling, and standalone
validate-clean. Explicit label files bypass execution. RQ1 stores/reuses the same
held-out suite for each clean/noisy comparison and never evaluates partial labels.
Timeout artifacts preserve subject, role, input, configured limit, reason, and
available unit/seed/rate identity. Algorithm status and label/query-cache logic
remain unchanged. Config manifests include both independent timeout settings.

Executed checks for this change:

- `python3 -m pytest -q`: **113 passed, 2 skipped**. The two real QuixBugs
  integration tests require an unset `QUIXBUGS_PATH`; no benchmark was downloaded.
- `python3 -m compileall -q src experiments tools tests`: passed.
- `ruff check src tests tools experiments`: passed.
- `ruff format --check src tests tools experiments`: passed (66 files).
- `python3 -m mypy src/string_isonoise`: passed (36 source files).
- `git diff --check`: passed.
- An isolated Linux subreaper smoke check killed the oracle parent during a
  sleeping subject call, observed SIGKILL for the oracle child, and reaped it.

New tests execute deliberately sleeping buggy and golden fixture programs, verify
bounded exceptions and child PID removal after joining, and exercise escalation
when a child ignores SIGTERM. Tests also cover independent windows, child-only
execution, large/unserializable results, worker crashes, copied inputs, ordinary
exceptions, required positive configuration, validation propagation/file bypass,
fixed-T wiring and failure records, RQ1 discovery/held-out failure artifacts and
shared evaluation suites, and CLI timeout propagation/nonzero exit.

Static audit confirmed that both production QuixBugsOracle constructors supply
explicit limits, the direct `function(*copy.deepcopy(x))` call exists only in the
child executor, and full-run `subprocess.run(..., timeout=timeout)` protections
remain in baseline.py and runner.py. No changes were made to the pinned
`external/grammar2fix` snapshot, core algorithms/disagreement, scientific settings,
mutation, detection learner, noise injection, or metric definitions.

Limitations: fresh-process startup/loading/serialization count against the oracle
window and add execution overhead. Linux has an additional parent-death kill guard
for abrupt whole-unit termination; abrupt-parent cleanup on other platforms was
not verified. These fixture timings are software tests, not selected experimental
parameters; shipped oracle timeout values remain null. No final research run or
new scientific result is claimed.

## Clean detection diagnostic verification (2026-10-05)

`experiments/diagnose_clean_detection.py` is a separate development experiment;
existing Grammar2Fix integration tests retain their execution/serialization
verification purpose. No learner, mutation, Algorithm 1/2, trusted-set, noise or
query-budget definition was changed. The only baseline extension is an optional
per-execution timeout adapter reusing `QuixBugsOracle.run`; the diagnostic supplies
it explicitly. Pinned upstream sources remain unchanged.

Verification commands, from the repository root with an existing QuixBugs checkout:

```bash
PYTHONPATH=src python3 -m pytest tests/unit -q
PYTHONPATH=src python3 -m pytest tests/unit/test_clean_diagnostics.py -q
QUIXBUGS_PATH=/path/to/QuixBugs PYTHONPATH=src python3 -m pytest tests/integration -q
python3 -m compileall -q src tests experiments
python3 -m ruff check src tests tools experiments
PYTHONPATH=src python3 experiments/diagnose_clean_detection.py \
  --benchmark "$QUIXBUGS_PATH" --subjects config/subjects.yaml --seed 17 \
  --grammar2fix-timeout 300 --oracle-timeout 5 \
  --output results/raw/clean-detection-smoke/seed-17-verified
```

The diagnostic unit tests use synthetic evidence/oracles and a small actual
upstream DFA. They cover counts and fit metrics, overlap removal, empty/single-class
validation, independent OD/OG scoring, per-case output, all rejection modes,
read-only DFA traversal, training immutability and no validation leakage, forbidden
Algorithm 1/noise calls, CLI wiring, timeout propagation, partial fit persistence,
and continuation after baseline/runtime failure. Real subject campaigns are not
unit tests. Existing integration fixtures may test their own noise workflows;
the clean diagnostic never does.

The real four-subject campaign was executed with diagnostic smoke seed 17 and
explicit 300-second baseline / 5-second buggy-or-golden execution limits. Generated
measurements, case traces, baseline exports and failures are under the ignored
output directory above; they are not committed research results. Consult its
`summary.json` and subject reports for measured outcomes. A subject marked
`completed` means diagnostic collection completed, not that the formal clean
validation gate accepted it. Fail recall with zero Fail support is unassessed.

Executed verification: 150 unit tests passed (including 14 new diagnostic tests),
three existing integration tests passed with the real checkout, compilation passed,
and repository-wide Ruff lint passed. Formatting checks on the changed Python
files and `git diff --check` passed. Git ignore checks confirmed that both smoke
campaign directories are ignored by the existing `results/raw/*` policy.
For the three completed subjects, a separate adapter parity check compared the
original baseline execution with the optional bounded execution: evidence,
provenance, complete-oracle exports, and live predictions were byte-identical.
That check is saved only under ignored
`results/raw/clean-detection-smoke/baseline-timeout-adapter-parity/`.

These observations are development information. Any later learner design or tuning
informed by them invalidates a claim that those subjects were untouched final
holdouts. No pilot/final allocation or learner revision is made here.

## Saved-artifact LCS Step 5/6 audit

The `diagnose-lcs-paths` subcommand extends the existing clean diagnostic module.
It reconstructs OD only from the verified source directory's Tclean and checks
stored predictions/metrics before tracing. The saved held-out truth and complete
OG artifacts are reused; no baseline or trusted subject execution is needed by
this diagnostic. Existing integration tests retain their own baseline executions.
No learner, upstream DFA, codec, context, validation gate, or scientific algorithm
is modified.

Run the command documented in README, then:

```bash
PYTHONPATH=src python3 -m pytest tests/unit/test_clean_diagnostics.py -q
PYTHONPATH=src python3 -m pytest tests/unit -q
QUIXBUGS_PATH=/path/to/QuixBugs PYTHONPATH=src python3 -m pytest tests/integration -q
python3 -m compileall -q src tests experiments
python3 -m ruff check src tests tools experiments
git diff --check
```

Focused tests cover complete paths and missing positions, consumed prefixes,
outgoing symbols, exact-prefix versus substring coverage, all boundary regions,
real-codec round trips, deliberate synthetic collisions and ambiguity violations,
observed orientation/fmin arguments, evidence/DFA immutability, no held-out
training, and stopping on reconstruction/count/prediction/overlap discrepancies.
Generated reports and traces are under ignored
`results/raw/clean-detection-smoke/step5-step6-lcs-diagnosis-verified/`.
Readiness is limited to the checked actual datasets and verified artifact
consistency, not a universal claim about modified-RPNI or serialization domains.

Executed checks for this change: 28 clean-diagnostic tests passed (14 added for
Steps 5/6), 164 total unit tests passed, and all three existing integration tests
passed with the available QuixBugs checkout. Compilation, repository-wide Ruff
lint, changed-file formatting and `git diff --check` passed. The two-subject audit
completed from saved artifacts. Git ignore checks confirmed its reports and
traces are excluded by the existing results policy. No diagnostic baseline rerun,
new validation inputs, learner change, or noisy-label experiment was performed.

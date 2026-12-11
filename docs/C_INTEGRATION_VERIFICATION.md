> Historical verification record. Any references below to a maximum String-ISONOISE relabelling budget describe the superseded variant. Current algorithm and protocol: [uncapped methodology](methodology/STRING_ISONOISE_UNCAPPED.tex) and [Stage 5 protocol](STAGE5_G2F600_PILOT_PROPOSAL.md). Clean-screening decisions and measured historical checks remain preserved.

# Integration verification and change report — 2026-10-12

## Outcome

Integrated into the existing `/home/thilina-jayaranga/Documents/string-isonoise`.
No second implementation, branch/history rewrite, dependency upgrade, upstream
source edit, benchmark source edit, or deletion of prior results occurred. The
pre-existing untracked `results/parity-verification-20261012.json` was preserved.
All result paths below are relative to this repository.

The final suite passes **406 tests, 0 failures, 0 skipped** in Python **3.14.4**
and scikit-learn **1.7.2**, including 32 new C integration/manifest tests and both
live QuixBugs tests. Pinned Grammar2Fix SHA256 integrity and the three saved
production Decision Tree parity checks pass.

Full GE evidence exports on real checksum, syllables and Codeflaws subjects
passed label validation, serialization and deterministic replay. Syllables and
Codeflaws completed the existing four-condition fixed-T experiment. Checksum
`/006` exported valid evidence but its existing clean-validation gate correctly
rejected a single-class held-out suite. An additional checksum `/007` subject
failed independent execution validation and is explicitly recorded, not admitted.

## File-by-file changes

### Existing files modified

| File | Change and reason |
|---|---|
| `src/string_isonoise/cli.py` | C build/check commands; family/build-root/timeout export flags; family-aware clean validation (including correct environment variable) |
| `src/string_isonoise/configuration.py` | Validate all three families, C ID syntax and arity; resolve actual benchmark roots |
| `src/string_isonoise/experiment/runner.py` | Route C trusted oracle/validation, carry family/build settings, verify source/test/build/execution identity before consuming C evidence; existing controls and gates retained |
| `src/string_isonoise/experiment/rq1.py` | Route C family/build/timeouts to separate full GE clean/online runs; record initial C discovery failures |
| `src/string_isonoise/grammar2fix/baseline.py` | Family dispatch to C worker, finite timeouts, build-root/instrumentation metadata; preserve detailed worker failures |
| `src/string_isonoise/grammar2fix/query_recorder.py` | Add `benchmark_type` context metadata; default QuixBugs keeps older evidence readable |
| `README.md` | Link integrated capability, commands and actual verification |
| `UPSTREAM.md` | Document C adapter provenance and deliberate execution differences |

### New source, tests, configuration and documentation

| File | Purpose |
|---|---|
| `src/string_isonoise/oracle/c_trusted_oracle.py` | Discovery/resolution, paired test validation, isolated verified builds, bounded execution and trusted labels |
| `src/string_isonoise/grammar2fix/c_baseline_worker.py` | Disposable pinned C GE instrumentation, actual trusted query capture, branch provenance, full OG export and auditable failures |
| `tests/integration/test_c_subject_evidence.py` | 32 tests, including parametrized cases: both C layouts/compilers, error paths, full learning, replay/noise, secondary branches, CLI/RQ1 routing and inventory exclusions |
| `tools/grammar2fix_candidate_inventory.py` | Archived candidate inventory, stage counts, local discovery, source/test identities, shell filters and actual smoke-status association |
| `tools/verify_c_subject.py` | Reusable one-subject real integration verifier and small fixed-T experiment |
| `config/subjects-introclass-smoke.yaml` | Explicit local checksum/syllables IDs; only verified syllables allocated for smoke experiments |
| `config/subjects-codeflaws-smoke.yaml` | Explicit verified Codeflaws smoke ID |
| `config/c-smoke-pilot.yaml` | Small engineering parameters and separate RQ1 configuration; not research parameter selection |
| `docs/C_INTEGRATION_MERGE_PLAN.md` | Pre-edit investigation, ZIP comparison, source trace and merge decisions |
| `docs/C_BENCHMARK_INTEGRATION.md` | Usage commands, semantics and limitations |
| `docs/C_INTEGRATION_VERIFICATION.md` | This report |

New generated artifacts are under `results/c-integration-20261012/`; isolated
compiler artifacts are under ignored `build/c-subjects/`. Earlier diagnostic
attempts are retained. The canonical final smoke artifacts use `release-*`.

The protected components were also compared byte for byte with Git HEAD.
`results/c-integration-20261012/preserved-components.json` records unchanged core
source, noise/baseline implementations, QuixBugs worker, dependency files and
upstream manifest hashes. The final C execution backend includes a GNU timeout
watchdog: a regression kills the Python worker during an infinite C loop and
verifies the child is stopped independently.

### Attached files not incorporated verbatim

- `docs/APPLY_C_INTEGRATION.md`: omitted; its blind-overwrite ZIP instruction was
  incompatible with the requested review and merge.
- `docs/IMPLEMENTATION_VERIFICATION.md`: omitted; its foreign Python/sklearn
  results are not this machine's verification. Replaced by this report.
- `docs/C_BENCHMARK_INTEGRATION.md`: rewritten to correct build isolation, actual
  dataset roots, execution semantics, subject status and commands.
- `README.md` and `UPSTREAM.md`: reviewed appended information was rewritten;
  existing documentation was retained.
- All ten attached implementation/test/tool files were integrated and reviewed.
  C building/execution required substantial corrections; routing was reused with
  additional identity and failure checks. No complete development ZIP was found.

No original algorithm or detection-learner function was replaced. Existing
`validate_subjects`, `benchmark_path`, export and runner routing were extended
with C branches while retaining their QuixBugs behavior. The new C worker wraps
upstream methods only in an isolated process/copy; pinned originals are untouched.

## Commands executed and results

Initial baseline, before edits:

```bash
.venv/bin/python -m pytest -q -rs
```

**372 passed, 2 skipped** in 10.11s. The only skips were live QuixBugs tests because
`QUIXBUGS_PATH` was not set; both ran in the final suite.

Final full regression command:

```bash
QUIXBUGS_PATH=/home/thilina-jayaranga/Documents/QuixBugs .venv/bin/python -m pytest -q -rs
```

**406 passed, 0 failed, 0 skipped** in 35.36s. Exact output:
`results/c-integration-20261012/regression-release.log`.
Intermediate checkpoints (retained logs) passed 400, 402 and 404 tests while new
regressions were still being added. The standalone C test command
`.venv/bin/python -m pytest tests/integration/test_c_subject_evidence.py -q -rs`
passed 30 tests before the manifest and worker-death regressions were added.
The final focused C run passed **32 tests** in 17.90s (`watchdog-c-tests.log`); all
32 also pass in the final full suite. Focused first routing pass: 53 passed.

Integrity check executed via `.venv/bin/python`:

```python
from string_isonoise.grammar2fix.dfa_adapter import verify_upstream
verify_upstream()
```

PASS, unchanged 94-entry manifest; SHA256:
`ca0aff1625e88b1412b06eddff508c92bac08172af8c3166b3d8d3acdc527d0f`.
Log: `results/c-integration-20261012/integrity-final.log`.

Production parity command:

```bash
.venv/bin/python experiments/verify_production_parity.py \
  --source results/raw/clean-detection-smoke/seed-17-verified \
  --b3-results results/raw/ngram_decision_tree-development \
  --output results/c-integration-20261012/production-parity-final.json
```

| Subject | Exact parity | Sparse shape | Nonzeros |
|---|---|---|---|
| lcs_length | true | 167 × 197 | 1995 |
| longest_common_subsequence | true | 104 × 182 | 1333 |
| is_valid_parenthesization | true | 30 × 70 | 142 |

Also passed:

```bash
ruff check src/string_isonoise tests/integration/test_c_subject_evidence.py \
  tools/grammar2fix_candidate_inventory.py tools/verify_c_subject.py
git diff --check
```

Ruff was available on the system PATH; `.venv/bin/ruff` was absent. No package was
installed to change the pinned environment.

## Real subjects and reproducibility

Real verification executed `tools.verify_c_subject.verify` from a Python loop for
the three IDs below, with seed 17, GE timeout 180s and per-execution timeout 2s,
writing `results/c-integration-20261012/release-<category>`. Each run:

- compiled the actual buggy and reference versions using the verified isolated
  build; executed original full GE with runtime instrumentation;
- checked every T label against the trusted oracle, plus two independent raw
  buggy/reference stdout comparisons per training input;
- loaded the exported evidence through the existing schema/invariants;
- checked serialized complete-OG predictions against the live upstream predictions;
- repeated the same seeded GE run and compared evidence, provenance, online-query
  records, complete OG and predictions byte for byte;
- invoked the existing fixed-T experiment with N=2, D=0, B=2, rate=0.10. These
  are explicit integration-test parameters, not research conclusions.

| Real subject | T size | fmin | GE/labels/replay | Fixed-T result |
|---|---:|---|---|---|
| checksum, student `08c7ea4a…91a5c433a`, version 006 | 26 | `W` | pass | UnsuitableValidation: held-out set lacks both classes |
| syllables, student `0cea42f9…1592abe3ff6`, version 000 | 25 | `i` | pass | NC/RND/SISON/FULL completed; RND/SISON each 2 queries |
| Codeflaws `113-A-bug-683826-683913` | 57 | `lios initis` | pass | NC/RND/SISON/FULL completed; RND/SISON each 2 queries |

Full IDs and all raw records are in the respective `verification.json`, subject
configs and usage guide. Complete-OG round trips checked 10, 10 and 343 unique
benchmark inputs respectively. All three real seed-17 runs happened to have only
an initial branch; a separate full-GE synthetic regression explicitly exercises
secondary-branch labels/minima. Stages are recorded when trusted queries occur;
no stage or branch is fabricated when it makes no queries.

Additional checksum version **007**, from the same student, initially compiled
and exported but failed independent verification on `(' ',)`: its buggy stdout
contained invalid UTF-8. Its failure and original artifacts remain under
`checksum-007-verification/`; this subject is not treated as verified or eligible.
The earlier `/006` clean-validation rejection also remains recorded.

CLI checks executed:

```bash
.venv/bin/python -m string_isonoise.cli check-c-subject \
  --benchmark-type Codeflaws --benchmark /home/thilina-jayaranga/Documents/codeflaws \
  --subject 113-A-bug-683826-683913

env QUIXBUGS_PATH=/home/thilina-jayaranga/Documents/QuixBugs \
  .venv/bin/python -m string_isonoise.cli validate-clean \
  --evidence results/c-integration-20261012/validated-syllables/baseline \
  --config config/c-smoke-pilot.yaml \
  --output results/c-integration-20261012/cli-syllables-clean.json
```

Both passed, including C validation with a simultaneously set QuixBugs root.

## Existing orchestration and separate RQ1

The actual family CLI runs used these environment values:

```bash
export INTROCLASS_PATH=/home/thilina-jayaranga/Documents/IntroClass
export CODEFLAWS_PATH=/home/thilina-jayaranga/Documents/codeflaws
export STRING_ISONOISE_C_BUILD_ROOT=/home/thilina-jayaranga/Documents/string-isonoise/build/c-subjects
export C_SMOKE_OUTPUT=/home/thilina-jayaranga/Documents/string-isonoise/results/c-integration-20261012/release-introclass-orchestration
.venv/bin/python -m string_isonoise.cli select-parameters \
  --subjects config/subjects-introclass-smoke.yaml --config config/c-smoke-pilot.yaml
export C_SMOKE_OUTPUT=/home/thilina-jayaranga/Documents/string-isonoise/results/c-integration-20261012/release-codeflaws-orchestration
.venv/bin/python -m string_isonoise.cli select-parameters \
  --subjects config/subjects-codeflaws-smoke.yaml --config config/c-smoke-pilot.yaml
```

Each completed **3/3 units** at 5%, 10%, 20% controlled offline noise, seed 17,
with unchanged fixed-T controls and budget accounting. No unit was silently
excluded. The one-candidate smoke parameter files are not research tuning results.

Separate RQ1 commands executed:

```bash
export C_SMOKE_OUTPUT=/home/thilina-jayaranga/Documents/string-isonoise/results/c-integration-20261012/release-introclass-rq1
.venv/bin/python -m string_isonoise.cli evaluate-grammar2fix-noise-impact \
  --subjects config/subjects-introclass-smoke.yaml --config config/c-smoke-pilot.yaml --group pilot
export C_SMOKE_OUTPUT=/home/thilina-jayaranga/Documents/string-isonoise/results/c-integration-20261012/release-codeflaws-rq1
.venv/bin/python -m string_isonoise.cli evaluate-grammar2fix-noise-impact \
  --subjects config/subjects-codeflaws-smoke.yaml --config config/c-smoke-pilot.yaml --group pilot
```

Both completed one clean-versus-online-noisy full-OG comparison. The noisy runs
recorded respectively 1 and 9 newly injected mistakes. Their evidence/queries
remain separate from primary clean evidence and offline noise manifests.

## Subject manifest and remaining limits

`results/c-integration-20261012/subject-manifest-release.json` records 348 distinct
GI candidates (4 QuixBugs, 52 checksum, 136 syllables, 156 Codeflaws), per-stage
counts, hashes, local availability, shell-filter outcomes, build status and all
four actual subject-verification outcomes. All 348 archived candidates' basic
source/reference/test files were present locally. Discovery found 230 local
checksum/syllables submission IDs and 3904 Codeflaws-shaped directories; those
counts are availability observations, not publication membership or support claims.

There is no authoritative exact 329-subject selection in the inspected artifacts.
The archived GE Codeflaws CSV equals the repair CSV; IntroClass cached flaky checks
cannot prove independent repeatability. No subjects were arbitrarily removed to
force counts to match. No full 329-subject experiment was launched.

The checksum held-out limitation and `/007` execution failure need subject-level
research decisions or additional genuinely independent validation data. The broad
C dataset, other seeds, stronger clean-accuracy criteria, full final experiment,
and cross-family aggregation have not been validated by these engineering smokes.
Build/execution isolation is POSIX resource containment, not a security sandbox.

Use the exact next-run commands and fresh-output guidance in
[C_BENCHMARK_INTEGRATION.md](C_BENCHMARK_INTEGRATION.md). The repository is ready
for expanding individual benchmark verification while retaining these exclusions
and the existing scientific validation gates.

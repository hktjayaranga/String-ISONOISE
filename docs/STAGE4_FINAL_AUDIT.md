# Stage 4 final independent audit — 13 October 2026

**STAGE 4 COMPLETE.** All 348 declared GI candidates have terminal outcomes:
245 independently reverified clean-evidence subjects, 103 documented unsuccessful
subjects, and zero pending/unattempted subjects. No Stage 5 screening, parameter
tuning or final noisy-label evaluation was performed.

## Initial state actually observed

The campaign had already finished after the earlier interrupted conversation.
The campaign lock was free, no actual Python campaign process was visible in the
execution namespace, and the persisted log ended with a reconciled final summary.
The saved 345-attempt/243-verified snapshot was obsolete: current records showed
348 attempted, 245 verified and 103 unsuccessful before this audit began.
`lcs_length` and `longest_common_subsequence` were already verified. `levenshtein`
had a recorded two-second buggy-execution timeout for the original benchmark input
`('amanaplanacanalpanama', 'docnoteidissentafastneverpreventsafatnessidietoncod')`.

Repository: `main`, commit `c49b850d8c4390c65fc3d246d1930bd4afb90867`. The existing integration and
Stage 4 changes were uncommitted. They were inspected and preserved; no reset,
clean, commit, branch replacement, dependency upgrade or benchmark edit occurred.
Initial manifests, summary and ready-index copies are retained in
`results/stage4/final-audit-20261013/initial-*.json`, with inspection metadata in
`initial-state.json`.

The current archive was regenerated and compared exactly with the frozen inventory:
4 QuixBugs, 52 Checksum, 136 Syllables and 156 Codeflaws. GI/BG/HSC/CCF/GE's union
is also 348, with no other-stage-only identities. All declared source/reference/test
files remain available. The GE Codeflaws CSV equals the repair CSV; it does not
establish original GE metric parity. The cohort is the archived GI population,
not a claim to reproduce the paper's selected 329 subjects.

## Actions and resulting verification

1. Inspected Git state, README, Stage 4 implementation/configuration, actual CLI,
   process evidence, lock and all candidate/attempt records. Validated the frozen
   manifest fingerprint, complete cohort, stable identities, absence of orphan newer
   attempts, source/environment identity and all successful phase receipts.
2. Ran the existing completed-campaign resume. It reused 245 successful attempts
   after hash checks and preserved 103 failures. The final summary was byte-equivalent
   as parsed JSON to the initial summary. There are still exactly 348 attempts:
   no duplicate attempts, retries, changed timeouts or selective reruns.
3. Classified all 103 unsuccessful subjects using saved diagnostics and logs.
   Exact IDs, underlying failure records, log paths and log hashes are in
   [failure-classification.json](../results/stage4/final-audit-20261013/corpus/failure-classification.json)
   and its adjacent CSV. No unknown/unclassified outcome remains.
4. Added and executed a separate independent inspector. It invokes the existing
   clean verifier and trusted execution adapters for every accepted subject, with
   the original two-second program timeout, 180-second verification bound and two
   independent raw executions per implementation. All 245 passed again, covering
   **11,153 training inputs summed over subjects**. Context, f, raw fmin, branch
   minima, exact component serialization, deduplicated labels, contradictory-label
   rejection, query order, cache/query accounting and stage provenance were checked.
   All inputs remain genuine selected-learning oracle queries; no pseudo-labelled
   neighbours were introduced.
5. Replayed **6,729 saved live-upstream predictions** through the exported complete
   Grammar2Fix oracle. Compared evidence, provenance, query events, complete OG and
   predictions byte-for-byte between the two saved independently executed full seeded
   learning runs. This audit did **not** claim to run a third full learning campaign.
   Complete OG remains distinct from the frozen detection Decision Tree.
6. Checked every original completion/artifact manifest and generated an explicit
   handoff. Its 245 identities exactly match `stage5-ready.json`. All **242 C build
   roots and buggy/reference executable pairs** resolve to the original binaries,
   source hashes, build manifests and execution identities; the three QuixBugs entries
   retain Python execution. No trusted-identity check was bypassed.
7. Rechecked hashed inspector receipts using its resume command, regenerated campaign
   summaries, reran campaign integrity, full regression, upstream integrity and parity.

File integrity, structural checks, fresh trusted-label execution, saved seeded
learning replay, complete-OG prediction replay, and original-paper metric parity
are separate claims. The first five passed under the recorded protocol.
**Original-paper metric parity is not claimed.**

## Final accounting

| Benchmark | Candidates / attempted | Verified | Unsuccessful | Pending |
|---|---:|---:|---:|---:|
| QuixBugs | 4 | 3 | 1 | 0 |
| IntroClass Checksum | 52 | 43 | 9 | 0 |
| IntroClass Syllables | 136 | 102 | 34 | 0 |
| Codeflaws | 156 | 97 | 59 | 0 |
| **Total** | **348** | **245** | **103** | **0** |

| Terminal status | Count |
|---|---:|
| BLOCKED | 13 |
| COMPILE_FAILED | 25 |
| EVIDENCE_INVALID | 3 |
| EVIDENCE_VERIFIED | 245 |
| EXECUTION_FAILED | 10 |
| EXECUTION_TIMEOUT | 2 |
| GRAMMAR2FIX_FAILED | 32 |
| GRAMMAR2FIX_TIMEOUT | 18 |

Missing-data, unsupported-status, infrastructure-error and unattempted counts are
zero. Unsupported representation cases retain their original `GRAMMAR2FIX_FAILED`
status and are separately classified as benchmark/representation limitations;
statuses were not rewritten merely to change aggregate presentation.

The identity-by-identity campaign CSV and JSON remain under
`results/stage4/campaigns/full-gi-seed17/`. Each unsuccessful row identifies its
attempt, phase and logs. `245 + 103 + 0 = 348`; attempts are not counted as new subjects.

## Failure analysis and limitations

| Category | Count | Observed causes |
|---|---:|---|
| A: benchmark/representation limitation | 32 | 13 have no trusted failing seed in available tests; 19 reach unsupported single-string representation in pinned upstream learning. |
| B: execution or label reliability failure | 25 | 10 preflight execution failures, 2 program timeouts, 10 program failures during learning, and 3 evidence label/output failures. |
| C: upstream learning limitation | 21 | 18 learning timeouts under the frozen 180-second bound and 3 recursion-limit failures. |
| D: environment/compiler compatibility | 25 | GCC 15.2 rejects legacy undeclared functions, implicit types or incompatible declarations under the original compile recipes. |
| E: confirmed Stage 4 implementation defect | 0 | No observed outcome required a runtime implementation correction. |

The pinned DeltaMinimize splits underscores even for a single-string C subject;
joining/truncating the resulting components would change upstream behavior. Those
cases remain explicit unsuccessful outcomes. C failures include stack-smashing,
segmentation faults and invalid UTF-8. The `123-A-bug-1869815-1869826` evidence
label mismatch on `'#'` is consistent with both versions indexing a 26-element
array by `character - 'a'`; that subscript is out of bounds for this query.
Two Checksum evidence failures involve unreliable or non-UTF-8 whitespace behavior.

Compiler failures are compatibility limits of legacy source under the frozen
GCC 15.2 environment, not evidence of missing sources or incorrect executable paths.
No program logic, compiler flag, dependency, timeout, recursion limit or seed was
changed to make a failed subject pass. Trying another compiler or bound would be
a separately declared campaign, not an undisclosed retry of this one.

The 103 unsuccessful outcomes remain unsuccessful; none is unresolved or silently
omitted from accounting. No retry was justified by a confirmed mapping, cache,
path, compilation-command or campaign defect. Two repeated executions are observed
repeatability checks, not a proof that C programs lack undefined behavior on all
possible inputs. An accepted Codeflaws implementation is an operational reference,
not a universally perfect specification. Stage 4 completion does not imply all
subjects are runnable under other settings or eligible for final experiments.

## Current verification commands and results

Environment actually checked: Python 3.14.4; scikit-learn 1.7.2; NumPy 2.5.3;
SciPy 1.18.1; GCC `(Ubuntu 15.2.0-16ubuntu1) 15.2.0`.

| Check | Current executed outcome | Saved log/artifact under `results/stage4/final-audit-20261013/` |
|---|---|---|
| Full pytest regression | **450 passed, 0 failed, 0 skipped** in 49.34s | `full-regression.log` |
| New inspector/handoff focused tests | 10 passed, 34 deselected | `auditor-focused-tests.log` |
| Pinned Grammar2Fix SHA256 | PASS | `upstream-integrity.log` |
| lcs_length production parity | True; shape 167×197, nnz 1995 | `production-parity.json`, `.log` |
| longest_common_subsequence production parity | True; shape 104×182, nnz 1333 | same |
| is_valid_parenthesization production parity | True; shape 30×70, nnz 142 | same |
| Completed campaign resume | 245 reused, 103 preserved; 0 additional attempts | `completed-resume.log` |
| Current campaign integrity | PASS, 348 terminal outcomes | `final-integrity.log` |
| Fresh complete-corpus audit | 245 PASS, 0 FAIL | `corpus.log`, `corpus/audit-summary.json` |
| Inspector receipt resume | All 245 hashed receipts pass | `audit-resume.log` |
| Explicit handoff identity/build checks | 245 entries; 242 verified C builds | `handoff-validation.json` |

The older 440-test record is historical. Ten new inspector tests increased the
current total to 450. An initial new synthetic handoff fixture omitted its completion
file; the fixture was corrected, the focused tests rerun, and the full suite passed.
The initial test log remains preserved. Existing regression tests exercise their
existing noise-related code paths; **no new Stage 5/6 research experiment was run**.

Executed commands (repository root):

```bash
QUIXBUGS_PATH=/home/thilina-jayaranga/Documents/QuixBugs .venv/bin/python -m pytest -q -rs
.venv/bin/python -c 'from string_isonoise.grammar2fix.dfa_adapter import verify_upstream; verify_upstream(); print("PASS: pinned Grammar2Fix SHA256 verification")'
.venv/bin/python experiments/verify_production_parity.py --source results/raw/clean-detection-smoke/seed-17-verified --b3-results results/raw/ngram_decision_tree-development --output results/stage4/final-audit-20261013/production-parity.json
.venv/bin/python tools/run_grammar2fix_campaign.py run --campaign full-gi-seed17 --resume
.venv/bin/python tools/run_grammar2fix_campaign.py summary --campaign full-gi-seed17
.venv/bin/python tools/run_grammar2fix_campaign.py check --campaign full-gi-seed17
.venv/bin/python tools/stage4/audit_campaign.py --campaign results/stage4/campaigns/full-gi-seed17 --output results/stage4/final-audit-20261013/corpus
.venv/bin/python tools/stage4/audit_campaign.py --campaign results/stage4/campaigns/full-gi-seed17 --output results/stage4/final-audit-20261013/corpus --resume
```

## File modifications in this finishing task

- **Added** `tools/stage4/audit_campaign.py`: separate inspector, complete-accounting
  validation, explicit failure classification, fresh invocation of the existing clean
  verifier, saved-replay comparison and explicit Stage 5 handoff. It is outside the
  frozen learning runtime; its own digest is recorded in the audit manifest. The
  existing source-identity checker was not weakened or modified.
- **Modified** `tests/integration/test_stage4.py`: ten inspector tests covering exact
  C handoff paths, wrong-build rejection, failure categories and unknown-cause rejection.
- **Modified** `docs/STAGE4.md`: inspector commands and handoff/replay semantics.
- **Added** `docs/STAGE4_FINAL_AUDIT.md`: this report.
- **Added** `results/stage4/final-audit-20261013/`: initial snapshots, logs, classification,
  per-subject fresh audit receipts, explicit handoff and machine-readable final verdict.
- **Regenerated** only derived campaign summaries/ready index using existing tools.
  All original attempts, builds, evidence, logs and completion manifests are unchanged.

No existing runtime function was replaced. All frozen runtime source identities
still match, including Algorithms 1 and 2, character 1–2 gram/length features,
Decision Tree, mutations, noise mechanism, relabelling budgets and evaluation
implementations. No benchmark file, upstream source, integrity manifest or virtual
environment was modified. Pre-existing uncommitted integration changes remain intact.

## Reproduction and continuation

From `~/Documents/string-isonoise`:

```bash
# Inspect exact counts and subject outcomes.
cat results/stage4/campaigns/full-gi-seed17/campaign-summary.json
# Rebuild derived summary; this does not execute benchmarks.
.venv/bin/python tools/run_grammar2fix_campaign.py summary --campaign full-gi-seed17
# Check pinned runtime/source identity and all accepted artifact hashes.
.venv/bin/python tools/run_grammar2fix_campaign.py check --campaign full-gi-seed17
# Safe continuation if an identical campaign was interrupted; the completed one skips all entries.
.venv/bin/python tools/run_grammar2fix_campaign.py run --campaign full-gi-seed17 --resume
# Revalidate saved independent audit receipts and regenerate the explicit handoff.
.venv/bin/python tools/stage4/audit_campaign.py --campaign results/stage4/campaigns/full-gi-seed17 --output results/stage4/final-audit-20261013/corpus --resume
# Locate the compatibility index and explicit audited subject/build settings.
cat results/stage4/campaigns/full-gi-seed17/stage5-ready.json
cat results/stage4/final-audit-20261013/corpus/stage5-handoff.json
```

For a **fresh trusted re-execution** of the corpus, use the same inspector command
with a new, empty `--output` directory and omit `--resume`. The command syntax is
implemented and tested by the fresh audit above. Resume rechecks completed receipts;
it does not pretend to repeat executions already recorded in that audit.
Do not start a campaign while its lock is held. The original campaign configuration
is frozen in `campaign-config.json`; changed code, source data or settings require
an explicit new campaign rather than bypassing identity checks.

## Stage 5 handoff

Compatibility index: [stage5-ready.json](../results/stage4/campaigns/full-gi-seed17/stage5-ready.json).
Explicit audited handoff: [stage5-handoff.json](../results/stage4/final-audit-20261013/corpus/stage5-handoff.json).

Both identify exactly **245 subjects technically ready for Stage 5 screening**.
The explicit handoff includes family, original subject ID, evidence/context/provenance
paths, arity, trusted f, source/reference identity, original oracle timeout, seed,
C build root/executables where applicable, and original/fresh verification receipts.
The original compatibility index also locates these settings through each evidence
`request.json`. No algorithm-side workaround or relaxed identity check is needed.

These subjects have **not** passed Stage 5 clean Decision Tree validation and are
**not** declared final noisy-label evaluation subjects. Stage 4 ends here.

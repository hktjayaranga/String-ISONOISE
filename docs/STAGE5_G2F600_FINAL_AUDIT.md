# Stage 5 g2f600 audit — clean screening complete; uncapped pilot tracked separately

**STAGE 5 PARTIALLY COMPLETE.** Rebuilt clean screening is complete and independently
checked for all 245 subjects. **12 development and 44
reserved-final subjects pass** the approved clean gate. There are 189
nonaccepted subjects and no missing identities. No parameter-selection pilot,
final Stage 6 evaluation, or separate RQ1 experiment was run. No pilot parameter winner or
final experimental configuration is frozen. Recorded: 2026-10-14T12:19:44.883668+00:00.

## Scope, environment and Stage 4 admission

Repository `main`, HEAD `c49b850d8c4390c65fc3d246d1930bd4afb90867`; pre-existing dirty
work was preserved. Python 3.14.4, GCC 15.2.0, scikit-learn 1.7.2, NumPy 2.5.3,
SciPy 1.18.1; full environment/source records are in `results/stage5/g2f600`.
No compiler/dependency migration, benchmark edit, original Grammar2Fix change,
or scientific detection/noise algorithm change occurred.

Authoritative Stage 4: `full-gi-seed17-g2f600`. Before changing source, the original
campaign manifest, 348 terminal outcomes, current archived inventory, 245 unique
handoff entries, 245 independent PASS / zero FAIL, every source/build/completion
identity and independent receipt were checked. The Stage 4 handoff SHA256 is
`54d91045858d66c6016b6651d3e89dffe931f6b630969e1eb2a778ec558d159f`.
Stage 4 was not rerun. A complete before/after file-hash snapshot confirms its
results remain unchanged. Stage 5 records its changed adapter identity separately;
the frozen Stage 4 source manifest was not rewritten to match later code.
The archived population is 348 identities, not an asserted reconstruction of the
paper's selected 329 subjects.

## Historical cleanup and approval preservation

Existing verified archive: `/home/thilina-jayaranga/Documents/string-isonoise/results/historical/stage4-before-g2f600-20261014T070624Z`.
Archive SHA256: `c0fab5f10f8dc63234bff09e3068aa6c42b1b706fed1c518420656ae458c2fb7`.
Stored checksums passed and all 2568 historical
Stage 5 files were read from the archive and compared to their active originals.
No duplicate large archive was created. Canonical paths, absence of symlinks,
host processes and locks were checked before deleting precisely:

- `results/stage5/preparation-20261013/`
- `results/stage5/allocation-approved-20261013/`
- `results/stage5/development-validation-20261013/`
- `results/stage5/screening-approved-20261014/`
- `results/stage5/HISTORICAL_STAGE4_DEPENDENCY.md`

The exact original approval statements and allocation/exposure records are
preserved in `docs/protocol-records/stage5-historical-approvals.json`, with archive
member paths and hashes. Original audit documents remain historical. No old
screening or allocation output was reused as current experimental evidence.

## Execution integration and technical restart

Explicit `c_kill_grace_seconds` is propagated through C identity validation,
clean-validation execution, independent held-out repeats, mixed pilot unit settings
and trusted experiment execution. Normal C execution remains **2 seconds**, with
SIGTERM followed by at most **2 seconds of termination grace** before SIGKILL.
Timeouts/execution errors are never Pass/Fail labels. Other callers retain default
0.1-second grace. Stage 5's whole screening-worker bound remains 180 seconds;
it is an engineering safeguard, not Grammar2Fix's 600-second learning limit.

Only `experiment/runner.py`, `stage5/handoff.py`, and `stage5/screening.py` changed
among the protected runtime files. Frozen features, tree parameters, Algorithms
1/2, mutation, noise injection and trusted comparison code remain unchanged.
Tests verify old/default and explicit grace, successful validation execution,
rejection of mismatched grace, and preservation in proposed pilot-unit settings.
The existing real-process termination tests remain passing.

An initial development run was interrupted after discovering omitted grace
propagation in the pilot-unit builder. The shell interrupt did not stop its
supervisor, so the identified supervisor received SIGINT and the released lock
was verified. All partial artifacts and the earlier policy are preserved under
`technical-attempts/`. After correction, the complete development screening was
restarted from scratch under one source fingerprint; **none** of that partial
run's results entered the authoritative corpus. No selective outcome-seeking retry.
The clean threshold and allocation remained unchanged. Reserved-final scores had
not been accessed before the new policy freeze.

## Allocation and clean policy

Exact old/new identity intersection: 245; recovered: 0; missing: 0. The 77 related
groups, exposure records and every assignment match exactly. The existing
performance-blind recipe (seed 17, four additional IntroClass and four additional
Codeflaws groups beyond historical exposure groups) regenerated the approved
**54 development / 191 reserved-final** split. Fresh allocation provenance and
receipts bind the new handoff, using the original approval verbatim plus the
current user's explicit authorization to retain unchanged membership/grouping.
No clean scores were used to construct this allocation. Exact duplicate C buggy
sources do not cross groups; related revisions/problems remain on one side.

The frozen policy is the researcher-approved `per_class_min_f1`: **Pass F1 >= 0.50
and Fail F1 >= 0.50**, independent two-class held-out truth, and one-class collapse
rejection. This is a researcher-selected rule, not a Grammar2Fix/ISONOISE paper
threshold. It was not relaxed or retuned. No additional support cutoff was added.

## Fresh validation and measured results

Every subject loads its new clean Grammar2Fix evidence and existing benchmark
suite. The existing adapter labels the candidate suite with trusted buggy/reference
executions. Exact training overlap is removed before evaluation; retained truth
is checked by two independent raw executions per implementation. Invalid/unstable
executions would be explicit failures. No generated validation inputs or labels
were added to training. The frozen tree fits only Tclean with case-sensitive,
whitespace-preserving raw character 1–2 counts plus component and serialized
lengths; no TF-IDF/scaling. Its random_state remains 17. The complete Grammar2Fix
grammar oracle is a separate component and is not the clean detection learner.

| Category | Dev screened | Dev accepted | Final screened | Final accepted |
|---|---:|---:|---:|---:|
| checksum | 13 | 5 | 30 | 6 |
| codeflaws | 18 | 2 | 79 | 29 |
| quixbugs | 3 | 2 | 0 | 0 |
| syllables | 20 | 3 | 82 | 9 |
| Total | 54 | 12 | 191 | 44 |

| Primary outcome | Development | Reserved final | Total |
|---|---:|---:|---:|
| CLEAN_F1_BELOW_THRESHOLD | 18 | 38 | 56 |
| CLEAN_VALIDATION_ACCEPTED | 12 | 44 | 56 |
| INSUFFICIENT_VALIDATION | 11 | 35 | 46 |
| ONE_CLASS_COLLAPSE | 13 | 63 | 76 |
| ONE_CLASS_TRAINING | 0 | 11 | 11 |

`ONE_CLASS_TRAINING` takes precedence over prediction collapse when two-class
held-out truth exists. `INSUFFICIENT_VALIDATION` is a suitability outcome, not
an invented poor F1 score. Infrastructure/worker failures are separate categories;
none occurred in the authoritative completed runs. The per-group screening
summaries list opposite-allocation subjects as NOT_SCREENED by design; the
reconciled corpus has all 245 terminal records and zero pending identities.

Class-wise precision/recall/F1 distributions for scored subjects and accepted
subjects are in `metric-distributions.json`. Accepted support and F1 ranges:

| Allocation | Class | Support min / median / max | F1 min / median / max |
|---|---|---|---|
| development | Pass | 1 / 4.0 / 22 | 0.500 / 0.944 / 1.000 |
| development | Fail | 1 / 5.0 / 29 | 0.600 / 0.962 / 1.000 |
| reserved_final | Pass | 3 / 24.0 / 48 | 0.545 / 0.933 / 1.000 |
| reserved_final | Fail | 1 / 5.0 / 44 | 0.500 / 0.818 / 1.000 |

3 accepted subjects have a class supported by only one held-out
example; identities are in `pilot-feasibility-limitations.json`. Such scores are
uncertain, not guarantees. Accepted development subjects span
7 related groups and accepted final subjects
span 16 groups; subjects/revisions are not
independent problem families. IntroClass group counts can span assignments and
must not simply be summed across categories. Historical final eligibility scores
were already available; “reserved final” means excluded from tuning, not never
observed for eligibility. No final scores influenced this pilot proposal.

## Historical comparison

| Measurement | Historical | New |
|---|---:|---:|
| Stage 4 handoff | 245 | 245 |
| Development / reserved final | 54 / 191 | 54 / 191 |
| Accepted development | 12 | 12 |
| Accepted reserved final | 44 | 44 |
| Total clean accepted | 56 | 56 |
| Total nonaccepted | 189 | 189 |
| Clean gate | Pass/Fail F1 >= 0.50 | Unchanged |
| C grace | 0.1 s | 2 s |
| Parameter selection | Not completed | Approval pending; not run |
| Stage 6 readiness | Not established | Not established |

Subject-level outcome changes: 0. Metric/support changes:
0. Exact comparisons are in `historical-comparison.json`.
Matching aggregate values were measured, never targeted. Historical score data
were read only for this post-screening descriptive comparison.

## Independent verification and tests

All 245 current identities, handoff/allocation/policy hashes, source/build hashes,
screening completion receipts, exact overlap removal, protected/eligible counts,
raw-repeat receipt policy, and accepted membership passed independent checks.
Fresh frozen-tree predictions and direct confusion counts reproduce the metrics
and decisions for all eligible subjects; missing-class suitability is independently
checked. This audit checks the real raw execution receipts; it does not claim
another unperformed trusted execution campaign.

Full regression: **524 passed in 115.89s (0:01:55)**. Pinned Grammar2Fix SHA256: PASS.
All three production Decision Tree parity checks: PASS. Development and reserved
final resume/integrity commands passed without changing result-summary hashes or
adding attempts. Final handoff audit: 245 valid / zero invalid. Stage 4 artifact
hashes remain unchanged. Exact commands, exit codes, runtimes and log hashes are
in `continuation-steps.json`; earlier focused test logs are retained separately.

The accepted manifest is `results/stage5/g2f600/corpus-report/clean-accepted-subjects.json`,
SHA256 `0bdcc1c3f9e8ae3e1bad6caac19015f40ee677b39d8f7c9b020e9a074cc84f3d`. Its explicit status
is **CLEAN_GATE_ACCEPTED_NOT_STAGE6_READY**. Each entry retains allocation/group,
new Stage 4 evidence, trusted settings/builds, source hashes and policy/result
receipts. All rejected subjects remain in the full report and CSV.

## Current pilot methodology

The clean-screening measurements above are preserved. The former capped pilot
and its proposal have been superseded and removed by researcher authorization.
Current Stage 5 uses uncapped SISON, query-matched Random and the approved
25-pair N/D grid (2,700 units). See STAGE5_G2F600_PILOT_PROPOSAL.md and
STAGE5_G2F600_PILOT_FINAL_AUDIT.md. Final execution remains separately authorized.

## Reproduction

From `/home/thilina-jayaranga/Documents/string-isonoise`, use the saved handoff/allocation/policy and fresh output directories
for new screening. Existing successful results may be hash-checked with the saved
resume commands; changed source or policy must not bypass identity validation.
The following commands actually ran (the development command preceded the list):

```bash
.venv/bin/python tools/stage5/screen.py run --handoff results/stage4/final-audit-g2f600/corpus/stage5-handoff.json --allocation results/stage5/g2f600/allocation/subject-allocation.json --group development --policy results/stage5/g2f600/policy/clean-policy.json --timeout-seconds 180 --output results/stage5/g2f600/development-screening
/home/thilina-jayaranga/Documents/string-isonoise/.venv/bin/python tools/stage5/screen.py run --handoff results/stage4/final-audit-g2f600/corpus/stage5-handoff.json --allocation results/stage5/g2f600/allocation/subject-allocation.json --policy results/stage5/g2f600/policy/clean-policy.json --timeout-seconds 180 --group reserved_final --output /home/thilina-jayaranga/Documents/string-isonoise/results/stage5/g2f600/reserved-final-screening
/home/thilina-jayaranga/Documents/string-isonoise/.venv/bin/python tools/stage5/reconcile_screening.py --handoff results/stage4/final-audit-g2f600/corpus/stage5-handoff.json --allocation results/stage5/g2f600/allocation/subject-allocation.json --policy results/stage5/g2f600/policy/clean-policy.json --development /home/thilina-jayaranga/Documents/string-isonoise/results/stage5/g2f600/development-screening --final /home/thilina-jayaranga/Documents/string-isonoise/results/stage5/g2f600/reserved-final-screening --output /home/thilina-jayaranga/Documents/string-isonoise/results/stage5/g2f600/corpus-report
/home/thilina-jayaranga/Documents/string-isonoise/.venv/bin/python tools/stage5/audit_g2f600_screening.py
/home/thilina-jayaranga/Documents/string-isonoise/.venv/bin/python -m pytest -q -rs
/home/thilina-jayaranga/Documents/string-isonoise/.venv/bin/python -c from string_isonoise.grammar2fix.dfa_adapter import verify_upstream; verify_upstream(); print("PASS: pinned Grammar2Fix SHA256")
/home/thilina-jayaranga/Documents/string-isonoise/.venv/bin/python experiments/verify_production_parity.py --source results/raw/clean-detection-smoke/seed-17-verified --b3-results results/raw/ngram_decision_tree-development --output /home/thilina-jayaranga/Documents/string-isonoise/results/stage5/g2f600/production-parity.json
/home/thilina-jayaranga/Documents/string-isonoise/.venv/bin/python tools/stage5/screen.py run --handoff results/stage4/final-audit-g2f600/corpus/stage5-handoff.json --allocation results/stage5/g2f600/allocation/subject-allocation.json --policy results/stage5/g2f600/policy/clean-policy.json --timeout-seconds 180 --group development --output /home/thilina-jayaranga/Documents/string-isonoise/results/stage5/g2f600/development-screening --resume
/home/thilina-jayaranga/Documents/string-isonoise/.venv/bin/python tools/stage5/screen.py check --output /home/thilina-jayaranga/Documents/string-isonoise/results/stage5/g2f600/development-screening
/home/thilina-jayaranga/Documents/string-isonoise/.venv/bin/python tools/stage5/screen.py run --handoff results/stage4/final-audit-g2f600/corpus/stage5-handoff.json --allocation results/stage5/g2f600/allocation/subject-allocation.json --policy results/stage5/g2f600/policy/clean-policy.json --timeout-seconds 180 --group reserved_final --output /home/thilina-jayaranga/Documents/string-isonoise/results/stage5/g2f600/reserved-final-screening --resume
/home/thilina-jayaranga/Documents/string-isonoise/.venv/bin/python tools/stage5/screen.py check --output /home/thilina-jayaranga/Documents/string-isonoise/results/stage5/g2f600/reserved-final-screening
/home/thilina-jayaranga/Documents/string-isonoise/.venv/bin/python tools/stage5/prepare.py --handoff results/stage4/final-audit-g2f600/corpus/stage5-handoff.json --campaign results/stage4/campaigns/full-gi-seed17-g2f600 --output /home/thilina-jayaranga/Documents/string-isonoise/results/stage5/g2f600/final-handoff-audit.json
/home/thilina-jayaranga/Documents/string-isonoise/.venv/bin/python tools/stage5/propose_g2f600_pilot.py
```

The audit/proposal tools refuse to overwrite their evidence. No command above
runs the parameter-selection pilot or final evaluation. The approved clean-gate
and unchanged-allocation records precede authoritative screening; pilot approval
must be recorded separately before any future experiment.


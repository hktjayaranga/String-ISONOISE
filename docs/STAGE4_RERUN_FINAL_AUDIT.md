# Stage 4 rerun final audit

**STAGE 4 RERUN COMPLETE.** `full-gi-seed17-g2f600` has 348 terminal subject outcomes:
245 independently verified, 103 unsuccessful, zero pending/unattempted.
Completion time: 2026-10-14T11:07:51.050879+00:00. No Stage 5 screening/pilot or final noisy-label experiment ran.

## Protocol and preservation

The objective is a fresh clean-evidence rerun with a 600-second learning bound.
See [the protocol](STAGE4_RERUN_PROTOCOL.md) for the verified local paper passage,
pinned script locations, exact execution boundary, original compiler recipes,
archive coverage, removal allowlist, environment and limitations. The paper gives
10 minutes per grammar oracle; released experiment scripts use a distinct 900-second
outer invocation. This campaign uses 600 seconds for each complete instrumented
worker and 610 seconds for each learning/repeat phase supervisor. It does not
implement the released 900-second invocation boundary. Preflight/verification
180-second limits and compile 120-second limits are engineering safeguards.

C programs receive SIGTERM at 2 seconds and SIGKILL after a 2-second termination
grace, tested using real synthetic processes including a killed Python parent.
This reproduces the original C-driver deadline/grace, with retained resource
containment and stricter execution-error rejection. A timeout is never a label.
Non-Stage-4 defaults stay at 0.1-second grace. This is not full historical runtime parity.

The verified historical archive is `results/historical/stage4-before-g2f600-20261014T070624Z`.
Archive SHA256: `c0fab5f10f8dc63234bff09e3068aa6c42b1b706fed1c518420656ae458c2fb7`.
All 13,959 members were verified against original file hashes before the old
campaigns and audit outputs were removed. Old Stage 5 files and decisions remain
historical and are not repointed. Original audit documents are preserved.

The unchanged archived GI inventory contains 4 QuixBugs, 52 Checksum, 136 Syllables,
and 156 Codeflaws identities. All sources/references/tests were checked and the
independently regenerated inventory exactly matched the frozen inventory. These
348 candidates are not the paper's 329 selected subjects.

## Measured results

| Property | Historical Stage 4 | New Stage 4 |
|---|---|---|
| Candidates | 348 | 348 |
| Learning bound | 180 s | 600 s |
| Individual C execution | 2 s + 0.1 s termination grace | 2 s + 2 s termination grace |
| Compile / preflight / verification bounds | 120 / 180 / 180 s | 120 / 180 / 180 s |
| Seed / trusted repeats / complete learning runs | 17 / 2 / 2 | 17 / 2 / 2 |
| Verified | 245 | 245 |
| Unsuccessful | 103 | 103 |
| Learning timeouts | 18 | 18 |
| Complete clean evidence | Historically verified | 245 independently audited |
| Handoff | Archived historical handoff | `/home/thilina-jayaranga/Documents/string-isonoise/results/stage4/final-audit-g2f600/corpus/stage5-handoff.json` |

| Family | Candidates | Verified | Unsuccessful |
|---|---:|---:|---:|
| quixbugs | 4 | 3 | 1 |
| checksum | 52 | 43 | 9 |
| syllables | 136 | 102 | 34 |
| codeflaws | 156 | 97 | 59 |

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

Previously unsuccessful now verified: **0**. Previously verified no longer
verified: **0**. Net verified change: **+0**. Learning-timeout
change: **+0**. Exact identity transitions,
old/new reasons and byte comparisons of shared verified evidence are in
`results/stage4/final-audit-g2f600/historical-comparison.json`. Both the learning
bound and kill grace changed; observational differences alone do not prove that
a specific change caused an outcome. Environment/undefined behavior/timing remain
possible influences. No count was targeted and no selective success-seeking retry occurred.

Each unsuccessful subject's phase, diagnostics, logs and SHA256 hashes appear in
`corpus/failure-classification.json` and CSV. All attempts and source/build records
remain in the campaign. Per-phase wall times, exit codes and supervisor commands
are in `phase-runtimes.json` and original attempt receipts.

## Verification and handoff

Fresh independent verification passed for 245 subjects, covering 11153
training inputs summed over subjects and 6729 saved complete-oracle
predictions. Trusted initial/minimized failing inputs, clean labels, source/build
identity, structure, duplicate/contradictory labels, query order/accounting, hashes
and execution policy passed. Complete Grammar2Fix oracle replay is separate from
the detection Decision Tree. The two recorded seeded learning runs match under
the existing evidence-replay criterion; no third learning run is claimed.

Full regression: **518 passed in 92.52s (0:01:32)**. Pinned Grammar2Fix SHA256: PASS.
All three production Decision Tree parity checks: PASS. Completed-campaign resume
and independent-auditor receipt resume: PASS, with no added attempts. Exact command
logs and hashed receipts are in `results/stage4/final-audit-g2f600/`.

Handoff: `/home/thilina-jayaranga/Documents/string-isonoise/results/stage4/final-audit-g2f600/corpus/stage5-handoff.json`; SHA256 `54d91045858d66c6016b6651d3e89dffe931f6b630969e1eb2a778ec558d159f`.
245 valid entries; 242 verified C build roots;
zero invalid entries. Includes subject/family, clean evidence/context/provenance,
trusted source/reference, binaries, hashes, 2-second execution and explicit
2-second C grace, campaign request, completion and independent audit records.

Stage 5 must first propagate the handoff's explicit C grace in its consumers; its
current global default remains unchanged. Then re-establish allocation/exposure
handling, independent two-class held-out clean screening, reproducibility and
accepted-subject manifests for this cohort. The approved Pass F1 >= 0.50 and Fail
F1 >= 0.50 thresholds and collapse rejection remain unchanged. Old 12-development /
44-final acceptance is historical. Pilot decisions require their own later work;
none was performed here.

## Reproduction and limits

Environment and source hashes are frozen in `campaign-manifest.json`: Python
3.14.4, GCC 15.2.0, scikit-learn 1.7.2, NumPy 2.5.3 and SciPy 1.18.1. No compiler
migration, dependency upgrade, benchmark edit or scientific algorithm change.
The campaign records its exact current environment rather than asserting the
original paper's hardware/software setup. Two clean seeded runs are not the
paper's 30 repetitions, and clean-evidence admission is not detection screening
or final noisy-label evaluation. No full original-paper metric reproduction claim.

Run from `/home/thilina-jayaranga/Documents/string-isonoise`. Fresh campaigns require a new empty campaign ID. For identical
interrupted work use `run --campaign full-gi-seed17-g2f600 --resume`; changed source,
configuration or environment requires investigation/new identity, never bypassing
integrity checks. No `--retry-failed` was used. Preserve partial audit failures
before selecting a justified new audit attempt.

```bash
.venv/bin/python tools/run_grammar2fix_campaign.py dry-run
.venv/bin/python tools/run_grammar2fix_campaign.py run --campaign smoke-gi-seed17-g2f600 --subjects-file config/stage4_pilot.json
.venv/bin/python tools/run_grammar2fix_campaign.py run --campaign full-gi-seed17-g2f600
/home/thilina-jayaranga/Documents/string-isonoise/.venv/bin/python tools/stage4/audit_campaign.py --campaign /home/thilina-jayaranga/Documents/string-isonoise/results/stage4/campaigns/full-gi-seed17-g2f600 --output /home/thilina-jayaranga/Documents/string-isonoise/results/stage4/final-audit-g2f600/corpus --resume
/home/thilina-jayaranga/Documents/string-isonoise/.venv/bin/python tools/run_grammar2fix_campaign.py check --campaign full-gi-seed17-g2f600
/home/thilina-jayaranga/Documents/string-isonoise/.venv/bin/python tools/run_grammar2fix_campaign.py run --campaign full-gi-seed17-g2f600 --resume
/home/thilina-jayaranga/Documents/string-isonoise/.venv/bin/python tools/stage4/audit_campaign.py --campaign /home/thilina-jayaranga/Documents/string-isonoise/results/stage4/campaigns/full-gi-seed17-g2f600 --output /home/thilina-jayaranga/Documents/string-isonoise/results/stage4/final-audit-g2f600/corpus
/home/thilina-jayaranga/Documents/string-isonoise/.venv/bin/python -m pytest -q -rs
/home/thilina-jayaranga/Documents/string-isonoise/.venv/bin/python experiments/verify_production_parity.py --source results/raw/clean-detection-smoke/seed-17-verified --b3-results results/raw/ngram_decision_tree-development --output /home/thilina-jayaranga/Documents/string-isonoise/results/stage4/final-audit-g2f600/production-parity.json
/home/thilina-jayaranga/Documents/string-isonoise/.venv/bin/python -c from string_isonoise.grammar2fix.dfa_adapter import verify_upstream; verify_upstream(); print("PASS: pinned Grammar2Fix SHA256")
```

The smoke campaign is separate and none of its attempts was promoted. All
required completion checks are supported by the saved receipts; the explicit
limitations above remain. Source changes are limited to configurable timeout
plumbing, accurate execution metadata, phase runtime receipts and related checks.
Algorithms 1/2, original Grammar2Fix, frozen detection features/Decision Tree and
noise injection remain unchanged.

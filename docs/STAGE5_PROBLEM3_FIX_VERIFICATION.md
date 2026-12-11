# Problem 3 implementation verification

Implementation review date: 2026-10-23 (Asia/Colombo). Scientific status: **PENDING_RESEARCHER_APPROVAL**. No genuine approval record was created, and no real experimental unit was executed.

## A. Problem and verified original behavior

The frozen development evidence has integer label pools. `plan_noise` in `src/string_isonoise/experiment/noise_injection.py:8` requests `max(1, round(rate * eligible_count))`, using Python ties-to-even rounding, and samples without replacement. `trusted_inputs` and `general_inputs` in `src/string_isonoise/core/trusted_set.py:7` protect the initial failing input and all inputs serializing to `fmin`. The eligible pool is the primary noise denominator; the total clean training set is a separate denominator. Same-input duplicates do not enlarge the dictionary training set. The injector, protection logic, RNG, seeds and historical manifest bytes were not changed.

`runner.load_training` validates the bound clean selected-learning evidence without executing a benchmark oracle. The runner's noise identity depends on subject, run, evidence digest, requested rate and derived seed; N/D are absent. Thus 25 configurations share each of 108 noise assignments. Saved assignments establish preparation observations, not revised detection/query/recovery results.

## B. Provenance recheck

Before implementation, every input hash in the external `~/string-isonoise-problem3-preflight/problem3_evidence_manifest.json` matched the current repository. The existing read-only preflight independently reopened allocation, historical plan/receipt, all 12 bound development evidence runs and all 108 saved manifests. It reproduced seven three-level runs, zero two-level runs and five one-level runs with no validation warnings. New source identities naturally differ after this implementation; historical identities remain recorded separately and historical results are not promoted into revised results.

The derived `docs/STAGE5_PROBLEM3_POLICY_PREFLIGHT.json` records all 108 conditions with canonical subject IDs, evidence identities, exact numerators/denominators, expected/observed counts, both realized rates and errors, selected input IDs, manifest hashes, classification and policy digest. Its mode is `historical_proposal_only`; it cannot authorize a revised unit. Fresh generation in memory reproduced that file exactly.

## C. Verified affected subjects

| Canonical subject | Eligible | Training | Requested 5/10/20% flip counts | Realized eligible rates |
|---|---:|---:|---|---|
| codeflaws:281-A-bug-18132658-18132720 | 26 | 28 | [1, 3, 5] | 3.85% (1/26), 11.54% (3/26), 19.23% (5/26) |
| codeflaws:41-C-bug-10643130-10643148 | 189 | 191 | [9, 19, 38] | 4.76% (9/189), 10.05% (19/189), 20.11% (38/189) |
| introclass:checksum/08c7ea4ac39aa6a5ab206393bb4412de9d2c365ecdda9c1b391be963c1811014ed23d2722d7433b8e8a95305eee314d39da4950f31e01f9147f90af91a5c433a/010 | 4 | 6 | [1, 1, 1] | 25.00% (1/4), 25.00% (1/4), 25.00% (1/4) |
| introclass:checksum/08c7ea4ac39aa6a5ab206393bb4412de9d2c365ecdda9c1b391be963c1811014ed23d2722d7433b8e8a95305eee314d39da4950f31e01f9147f90af91a5c433a/011 | 4 | 6 | [1, 1, 1] | 25.00% (1/4), 25.00% (1/4), 25.00% (1/4) |
| introclass:checksum/08c7ea4ac39aa6a5ab206393bb4412de9d2c365ecdda9c1b391be963c1811014ed23d2722d7433b8e8a95305eee314d39da4950f31e01f9147f90af91a5c433a/013 | 4 | 6 | [1, 1, 1] | 25.00% (1/4), 25.00% (1/4), 25.00% (1/4) |
| introclass:checksum/d5cc7acaad4f01271abd8e5e7aecd52ad0fd82b2ea0c14dec8df934c2339b522dd2ed9549605a6405048bcbd89256e7ec818001899fecaa1ec147265783608f9/001 | 4 | 6 | [1, 1, 1] | 25.00% (1/4), 25.00% (1/4), 25.00% (1/4) |
| introclass:checksum/d5cc7acaad4f01271abd8e5e7aecd52ad0fd82b2ea0c14dec8df934c2339b522dd2ed9549605a6405048bcbd89256e7ec818001899fecaa1ec147265783608f9/002 | 4 | 6 | [1, 1, 1] | 25.00% (1/4), 25.00% (1/4), 25.00% (1/4) |
| introclass:syllables/0cea42f9680f35f5a84c724c396d4d588b65c303453f9585562f2e2af8db74f5096a83a70b17c5126538222b111a0795a34e9fb6db95d62d771d01592abe3ff6/000 | 23 | 25 | [1, 2, 5] | 4.35% (1/23), 8.70% (2/23), 21.74% (5/23) |
| introclass:syllables/0cea42f9680f35f5a84c724c396d4d588b65c303453f9585562f2e2af8db74f5096a83a70b17c5126538222b111a0795a34e9fb6db95d62d771d01592abe3ff6/001 | 23 | 25 | [1, 2, 5] | 4.35% (1/23), 8.70% (2/23), 21.74% (5/23) |
| introclass:syllables/0cea42f9680f35f5a84c724c396d4d588b65c303453f9585562f2e2af8db74f5096a83a70b17c5126538222b111a0795a34e9fb6db95d62d771d01592abe3ff6/002 | 23 | 25 | [1, 2, 5] | 4.35% (1/23), 8.70% (2/23), 21.74% (5/23) |
| quixbugs:lcs_length | 165 | 167 | [8, 16, 33] | 4.85% (8/165), 9.70% (16/165), 20.00% (33/165) |
| quixbugs:longest_common_subsequence | 102 | 104 | [5, 10, 20] | 4.90% (5/102), 9.80% (10/102), 19.61% (20/102) |

All five checksum runs have 1/4 = 25% eligible corruption at each requested rate; their full-training fraction is 1/6 = 16.67%. Maximum eligible-pool deviation is 20 percentage points at requested 5%. Every run excludes two protected labels. No reserved-final evidence was used for noise analysis. The policy document contains the complete primary/secondary grouping.

## D. Scientific policy and N/D reconciliation

The versioned policy is `stage5-noise-rate-analysis-v1`, represented by `config/stage5_noise_rate_policy.json` and `docs/STAGE5_PROBLEM3_NOISE_RATE_POLICY.md`. It proposes primary noise-intensity interpretation only for three-level runs and separate interpretation for collapsed runs, while retaining all evidence and assignments. There is no 20-label minimum or fidelity tolerance. Classification is determined from exact rational rates, not family names or formatted percentages.

N/D selection remains all 12 subjects and all 36 nominal subject/rate groups. Individual and common 90% completion requirements, exact common cases, complete group coverage, balanced aggregation, F1 ranking, exact 0.01 near-ties, actual-query tie-breaking and INCONCLUSIVE behavior are unchanged. The seven-subject interpretation is not a seven-subject N/D selector. Both the prior selection policy and the new P3 proposal remain pending researcher approval; no conflicting approved P1 amendment was found.

## E. Actual changes

| File | Component | Change and reason |
|---|---|---|
| `config/stage5_noise_rate_policy.json` | New machine policy | Versioned pending rules; no minimum-count or error threshold. |
| `docs/STAGE5_PROBLEM3_NOISE_RATE_POLICY.md` | New policy proposal | P3.1–P3.7, full canonical group identities, approval requirements and selection reconciliation. |
| `src/string_isonoise/stage5/noise_policy.py` | New records, independent audit and authorization | Derive exact records, check full frozen plan and byte-identical saved assignments, independently reconstruct records, require explicit bound approval. |
| `tools/stage5/preflight_noise_policy.py` | New read-only command | Write a new derived sidecar or historical proposal; refuse overwrite; never execute units or create manifests. |
| `tools/stage5/revised_timeout_900.py` | `planned_units`, `run_revised_unit`, `verify_revised_unit` | Bind policy digest and revised manifest namespace into unit identities; require P3 authorization at execution and scientific receipt checks. Timeout calculations are unchanged. |
| `src/string_isonoise/experiment/runner.py` | `run_unit`, `execute_unit`, missing-manifest branch | Gate revised entry paths; refuse to regenerate a missing preflighted manifest. Historical injection behavior remains unchanged. |
| `src/string_isonoise/experiment/audited_unit.py` | `run` entry | Check P3 before creating supervisor output or launching a worker. No deadline/process cleanup changes. |
| `tools/stage5/revised_selection.py` | `load_official_evidence` | Require P3 verification and attach its provenance to official selection evidence. No ranking logic change. |
| `tests/unit/test_stage5_noise_policy.py` | New focused tests | Arithmetic, manifests, exact grouping, approval, tampering, entry-path enforcement, preservation and historical regression. |
| `tests/unit/test_stage5_revised_selection.py` | Two existing P1 gate fixtures | Mock only P3 authorization so tests still reach the intended P1 rejection path. Real pending-approval rejection has separate P3 tests. |
| `tests/unit/test_stage5_official_selection.py` | Existing saved-outcome fixture | Isolate P1's synthetic scientific audit from P3; fixture manifests deliberately are not genuine noise assignments. |
| `tests/unit/test_stage5_revised_timeout_900.py` | Existing timeout/receipt fixture | Mock P3 authorization to keep exercising timeout and receipt semantics. |
| `tests/unit/test_stage5_problem2_timeout_policy.py` | Two shared-deadline fixtures | Mock only P3 authorization; original process/deadline assertions remain active. |
| `docs/STAGE5_PROBLEM3_POLICY_PREFLIGHT.json` | New derived diagnostic | All 108 verified preparation records, explicitly non-authoritative for execution. |
| `docs/STAGE5_PROBLEM3_FIX_VERIFICATION.md` | This report | Evidence, integration, test outcomes, limitations and preservation. |

## F. Enforcement and future preparation

There is no revised campaign CLI or completed revised workflow. The real existing helper `revised_timeout_900.run_revised_unit` calls the P3 gate before `runner.run_unit`. The runner, direct audited supervisor and direct worker also enforce the gate. The supervisor checks before output creation; worker checking occurs before validation/oracle work and uses the existing whole-unit budget. Missing approval, inputs or inconsistent records stop launch. If a verified manifest disappears after entry checks, the revised runner reports `InfeasibleNoise` instead of regenerating it.

The production gate resolves fixed locations, verifies the complete plan against frozen development settings, reopens original evidence and saved manifests through the existing artifact verifier, requires byte-identical assignments in the revised manifest namespace, and audits every derived record. It does not accept caller-supplied verified rows or an editable supervision flag. Unit settings must exactly match a member of the approved plan. Historical commands retain their historical protocol; the historical diagnostic cannot authorize revised execution.

The revised output namespace also activates the gate when protocol tags are omitted. Historical callers outside the repository retain a package-only dispatch path; repository tooling is imported only when the revised gate is actually needed. Both behaviors have dedicated regressions.

A later authorized preparation must supply the full revised plan, existing-assignment copies with unchanged filenames/content, the complete noise index and `noise-rate-preflight.json` under the revised output namespace. This task creates none of those experimental outputs. The sidecar command reads the prepared inputs and cannot start a pilot. The pending policy alone never opens the gate.

## G. Approval and independent audit

The repository's existing approval convention uses `approved_by: researcher` and a nonempty statement. The new fixed approval record additionally requires status `APPROVED_REVISED_STAGE5_PROTOCOL`, explicit scopes for P3, revised selection and the benchmark timeout policy, and exact hashes for the plan, index, sidecar, policy/document, selection/timeout policies, subject overrides, relevant preparation/selection/audit tools and scientific source. No actual record was created. Synthetic tests write clearly identified test approvals only under pytest temporary directories.

`audit_records` does not call the record producer or classifier. It separately reconstructs counts, rational rates/errors, classification, primary/secondary membership and every material record field from verified source evidence and raw saved manifests. The trusted artifact-validation dependency is the existing read-only historical preflight, which verifies label membership/protection, original/flipped labels, derived seeds, duplicate selection, evidence binding and hashes. Full scientific-unit auditing remains in the existing auditor. The official selection loader and its independent audit both require this new P3 check before their existing checks.

Local records establish consistency with trusted local reference evidence, not cryptographic proof of researcher authorship. A person with write access to all approval/reference files can forge local records; this is an existing architectural limitation, not an authentication guarantee. A real explicit researcher decision and trusted recording process remain necessary.

## H. Problem 1 compatibility

The selector's eligibility/scoring/ranking implementation and independent `audit_selection` arithmetic were not changed. Only the official evidence-loading boundary gained P3 requirements/provenance. Regression tests retain 97/108 versus 98/108 eligibility, all nominal groups, exact common-case behavior, balanced scoring, near-ties, unresolved ties and report-tampering rejection. The selection policy YAML is byte-for-byte preserved.

## I. Problem 2 compatibility

No timeout value, shared-deadline calculation, child isolation, process-group termination, receipt timeout or oracle comparison was changed. QuixBugs retains no independent 2-second limit only under its existing finite supervisor; C limits and grace stay at 2 seconds; total revised unit budget remains 900 seconds. The supervisor file gained an entry guard only. Existing synthetic process-termination and deadline tests remain in the regression command.

## J. Preservation

The pre-task working tree already contained extensive tracked changes and untracked research files. Snapshot `/tmp/p3-implementation-before.json` recorded that status and hashes before editing. Only the eight pre-existing files listed above changed in this task; additions are listed separately in the table. No pre-existing change was reset or discarded. Hash comparisons include untracked source/configuration/doc files, so status alone is not the preservation evidence.

The protected Stage 4, Stage 5 and historical inventory before and after is 52,213 files, aggregate sorted path-and-SHA-256 hash `3e82a264da045b08e8d737c41f133afd9a854b84b4cf29080aa065217f7ee47d`. This includes frozen plans, historical receipts/results, historical noise manifests and existing timeout diagnostics. No revised output directory or real approval file exists.

| Protected file | Matching before/after SHA-256 |
|---|---|
| config/pilot.yaml | a4a9dac6552adec745bb09b8eea454025188ce9543e2b8d8ee98b9ad3dc6611e |
| config/subjects_stage5_g2f600_pilot.yaml | 824e7af0819fb7609c0e739b4ab3a4a0bebee9d8aece49922bc998f4907b4aec |
| config/stage5_revised_benchmark_timeout_900.yaml | 4838d87158f5c9759dd36ff42e45fe81741403a217a8b34fd4cf3f68a987a3d6 |
| config/stage5_revised_selection_policy.yaml | ac6db39118baa2d849813c0a9e2ed786bb0bab2f1c78e21f106ca58593274d27 |
| src/string_isonoise/experiment/noise_injection.py | b367eea01d15e43f56cb39a1e28a051e53cd7d8d73658eb10ce26e4c16d5a201 |
| src/string_isonoise/core/algorithm.py | 8e98416f7c523a9afd780aab312e6a71464afec51f11da8cdd9c066a14fb3a6b |
| src/string_isonoise/oracle/trusted_oracle.py | f344c0757491715eb5bc570f141f76a13bb5967e7804c4518433f9d59223e0b7 |

## K. Test evidence

From the repository root, the complete combined regression run completed with **154 passed, 0 failed, 0 skipped**:

```bash
PYTHONPATH=. PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -q -p no:cacheprovider tests/unit/test_stage5_noise_policy.py tests/unit/test_stage5_revised_selection.py tests/unit/test_stage5_official_selection.py tests/unit/test_stage5_problem1_review.py tests/unit/test_stage5_revised_timeout_900.py tests/unit/test_stage5_problem2_timeout_policy.py tests/unit/test_noise_injection.py tests/unit/test_stage5_problem3_noise_preflight.py tests/unit/test_audited_pilot_unit.py
```

That run covered the new namespace dispatch guard. A read-only portability probe demonstrated an unnecessary import of repository tooling for historical callers outside the repository. The import was made lazy, a dedicated regression was added, and the affected P3/P2/historical-supervisor suites were rerun with:

```bash
PYTHONPATH=. PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -q -p no:cacheprovider tests/unit/test_stage5_noise_policy.py tests/unit/test_stage5_revised_timeout_900.py tests/unit/test_stage5_problem2_timeout_policy.py tests/unit/test_audited_pilot_unit.py
```

Final targeted result: **62 passed, 0 failed, 0 skipped**, in 68.85 seconds. The combined run took 170.00 seconds. These counts are separate runs and must not be added as a count of distinct tests. The selection/ranking source was unchanged by the portability correction.

Development failures were resolved: an initial new fixture generated a plan with a production output path rather than its temporary namespace (20 passed, 1 setup error); two prior P1 tests expected their old gate to run before the new P3 boundary (106 passed, 2 failed). Fixtures now isolate the intended gate, while separate P3 tests exercise the real pending-approval behavior. Subsequent intermediate combined runs passed 148 and 149 tests before the final namespace and portability additions.

The historical derived sidecar was generated with:

```bash
PYTHONPATH=. PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m tools.stage5.preflight_noise_policy --historical-proposal --output docs/STAGE5_PROBLEM3_POLICY_PREFLIGHT.json
```

A fresh read-only reconstruction equals the saved JSON exactly. Manual inspection of the actual (unmocked) approval gate reports PENDING_RESEARCHER_APPROVAL; the real approval file and revised experiment output directory are absent. `git diff --check` passes. No benchmark execution, real noise injection, learning experiment or parameter selection was performed.

## L. Remaining limitations

Collapsed conditions are still physically collapsed; no code changes can turn them into three different doses without changing the design. Primary interpretation has family counts 2 Codeflaws / 3 IntroClass / 2 QuixBugs, and related variants are not independent problem families. No new inference, weighting or fidelity threshold was approved. Repeated 25% nominal conditions remain in the frozen 12-subject N/D weighting by explicit proposal. Only one bound evidence run per subject exists in this plan.

P3 preflight consistency is not evidence of detection effectiveness, query efficiency or recovery. Fresh verification at each entry boundary favors integrity over startup speed and may add preparation overhead; no execution performance claim is made. A complete revised preparation/campaign workflow and an explicit combined protocol approval are still required. No new evidence generation, subject replacement, query budget or experimental execution was authorized by this implementation.

## M. Final status

Technical verdict: **IMPLEMENTED_WITH_LIMITATIONS**. Required technical support and synthetic verification are complete; local approval authenticity and complete future campaign preparation retain the limitations described above. Scientific approval: **PENDING_RESEARCHER_APPROVAL**. Revised experimental execution: **BLOCKED**. The researcher should review P3.1–P3.7, the exact primary/secondary groups and preservation of the 12-subject nominal selection design, then resolve remaining selection/timeout/full-workflow approvals before any real protocol approval record is created.

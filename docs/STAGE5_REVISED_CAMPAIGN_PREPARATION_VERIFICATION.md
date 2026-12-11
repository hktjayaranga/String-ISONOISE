# Revised Stage 5 campaign preparation verification

**Verdict:** `REVISED_CAMPAIGN_PREPARED_AND_INDEPENDENTLY_VERIFIED` for preparation only. The combined revised-protocol approval is absent, so experimental execution remains blocked. No experimental unit was executed.

## Revision and pre-existing state

- Branch: `main`; HEAD: `c49b850d8c4390c65fc3d246d1930bd4afb90867`.
- The working tree was already dirty before this task, with tracked changes and many untracked research files. It was not cleaned, reset, committed, or represented as a clean checkout.
- The final scientific Python source identity from `runner.source_identity()` is `c6dd5cd6d7a23f93d7bca6554ea7791775b10a9159e54a18307ec42057f36140`. This task did not modify `src/string_isonoise/`.
- The authoritative namespace remains `results/stage5/g2f600/revised-benchmark-timeout-pilot`. The older `revised-pilot-experiment` path in the timeout-only v1 historical document is not the active v2 namespace. The bound P1 and P2 policy documents were left intact to preserve their approval identities.

## Preparation boundary and files

The preparation-only entry point is `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:. .venv/bin/python tools/stage5/prepare_revised_campaign.py --prepare-only`. Its call chain validates scoped P1/P2/P3 approvals and historical source evidence, obtains settings through `revised_timeout_900.planned_units()`, copies already verified manifest bytes, and derives the read-only P3 sidecar. It never calls `run_unit`, `run_revised_unit`, a trusted oracle, label sampling, Grammar2Fix training, or an experimental DFA. It refuses to overwrite an existing revised package.

The future launcher is `tools/stage5/launch_revised_campaign.py --execute-approved-campaign`. It calls `require_approved_preflight()`, requires the future combined approval record to carry `preparation_freeze_sha256` equal to the current freeze digest, and runs the independent package audit before acquiring a lock or starting its first unit. It checks these again under the lock, verifies existing terminal receipts for resume, and invokes only the supervised `run_revised_unit()` helper for unreceipted planned units. An interrupted unreceipted unit requires explicit recovery. This launcher was **not invoked** in this task. The absent combined approval makes it unusable for real execution now.

New or edited implementation and test files in this task:

| File | Change |
|---|---|
| `tools/stage5/prepare_revised_campaign.py` | New preparation-only command and package freeze. |
| `tools/stage5/audit_revised_preparation.py` | New independent read-only package auditor. |
| `tools/stage5/launch_revised_campaign.py` | New future campaign launcher with combined authorization and receipt-safe resume. |
| `tests/unit/test_stage5_revised_campaign_preparation.py` | New synthetic full-grid, tampering and launch-gate tests. |
| `tests/unit/test_stage5_p1_approval.py` | Changed a historical absence assertion to assert no revised unit output, so it remains valid after preparation. |
| `tests/unit/test_stage5_p2_approval.py` | Same preparation-aware assertion. |
| `tests/unit/test_stage5_revised_timeout_900.py` | Kept its synthetic planner preview in a temporary namespace, independent of the prepared package. |
| `docs/STAGE5_REVISED_CAMPAIGN_PREPARATION_VERIFICATION.md` | This verification report. |

The generated package has **112 new files**: `experiment-plan.json`, `noise-preflight.json`, `noise-rate-preflight.json`, `preparation-freeze.json`, and 108 byte-identical copies under `noise-manifests/`. The complete 108-file path and SHA-256 list is in `noise-preflight.json`. There is no `raw/`, receipt, result, scientific performance audit, selection-evidence freeze, or combined launch approval in this namespace.

## Frozen design and evidence

The real prepared plan contains 12 development subjects, 25 unchanged N/D configurations, requested rates 0.05/0.10/0.20, and seeds 101/202/303: 108 subject/rate/seed cases per configuration and **2,700 unique units**. The independent auditor compared every setting against the historical frozen plan transformed only by the current v2 source, policy, manifest namespace, and approved benchmark timeout identity. It checked the complete Cartesian product, no duplicates or extras, all per-configuration counts, canonical outputs, and no use of the 44 reserved-final subjects.

Each unit's subject/evidence/rate/seed fields and `noise_manifests` root determine its canonical saved assignment under `runner.execute_unit()`; `noise-preflight.json` binds that case to its exact file path and SHA-256. All 25 N/D settings for a given case use that same assignment. The auditor reverified all 108 originals with the existing evidence and manifest verifier, then checked the copies' byte hashes and independently reconstructed every derived P3 record. No labels were resampled or manifests regenerated.

The actual derived classifications are seven subjects with three distinct realized levels and five IntroClass checksum subjects with one realized level. The checksum eligible pool is four labels; each nominal 5%, 10%, and 20% condition flips one label and realizes 25% in that pool. The records separately report requested rate, eligible-pool and full-training-set fractions, integer counts, source and manifest identities, and verified preparation status. These are saved preparation assignments, not revised experimental results. All 12 subjects and all 36 nominal subject/rate groups remain in official Problem 1 N/D selection; the seven-subject noise-intensity interpretation does not alter selection.

## Timeout and policy compatibility

All revised QuixBugs settings have no independent numeric oracle watchdog, use the approved supervised finite shared deadline, and carry `whole_unit_timeout_seconds: 900`. IntroClass and Codeflaws settings retain two-second executable timeout and two-second C kill grace; every unit has the same 900-second overall limit. Neither `audited_unit.py`, `runner.py`, the oracle implementations, nor the timeout policy was changed here. Existing process-supervision limitations documented for Problem 2 remain applicable, including the bounds of managed process-group cleanup and local caller authority.

Independent scoped-approval audits returned **P1 PASS, P2 PASS, P3 PASS** both before and after preparation. The combined `docs/protocol-records/stage5-revised-protocol-approval.json` is absent. A direct nonexecuting call to `require_approved_preflight()` failed with `PENDING_RESEARCHER_APPROVAL: no revised protocol approval record`. Preparation did not change the Problem 1 ranking code, P3 injector, or any scientific metric.

## Independent package audit and integrity

Command: `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:. .venv/bin/python tools/stage5/audit_revised_preparation.py`

Result: **PASS**. The audit recomputed the plan and group grid from the frozen allocation, independently compared all 2,700 settings against historical evidence and current timeout/source identities, checked all 108 saved assignment hashes and the exact copied file set, reconstructed noise-rate records from the verified source evidence, checked the freeze bindings and tool identities, and rejected experiment result/receipt files in preparation mode. It shares the repository's existing evidence/manifest verifier; local SHA-256 bindings establish consistency with trusted reference files, not external signer authentication.

Frozen package hashes:

| Artifact | SHA-256 |
|---|---|
| `experiment-plan.json` | `322fb2fbc482352739a39cde5e685704ec61f9471ae52b0a0711a7cbe34efd53` |
| `noise-preflight.json` | `e29cfa1b7993ca789f0404b6a09e94a6fca03022f9f82516aed99cb487a6923c` |
| `noise-rate-preflight.json` | `6d8c17b1d55c1ef89dfed257f53482d7421e1e84dcdc8d24ed5e187823a8d5bb` |
| `preparation-freeze.json` | `04e91e0190776d6571633defb9380d5033d3c3e30df5eb0758f2fe762919c491` |

The freeze also binds current P1/P2/P3 approval files, the three policies, frozen config and allocation, final source identity, and the preparation, audit and launcher tool hashes. The launcher binding was refreshed once during this task when its final approval-hash check was added; the plan, manifest index, and rate preflight did not change. The independent audit was rerun and passed against the final freeze. Any later change to a bound tool, policy, source, or package file invalidates the audit and requires refreezing before authorization.

## Tests actually run

| Command | Result |
|---|---|
| `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:. .venv/bin/python -m pytest -q -x -p no:cacheprovider tests/unit/test_stage5_revised_campaign_preparation.py` | 13 passed, 0 failed, 0 skipped before package creation. |
| `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:. .venv/bin/python -m pytest -q -p no:cacheprovider tests/unit/test_stage5_revised_campaign_preparation.py` | 16 passed, 0 failed, 0 skipped after package creation, including synthetic authorized dispatch and rejection of missing/wrong freeze bindings. |
| `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:. .venv/bin/python -m pytest -q -p no:cacheprovider tests/unit/test_stage5_p1_approval.py tests/unit/test_stage5_p2_approval.py tests/unit/test_stage5_noise_policy.py tests/unit/test_stage5_revised_selection.py tests/unit/test_stage5_official_selection.py tests/unit/test_stage5_revised_timeout_900.py tests/unit/test_stage5_problem2_timeout_policy.py` | 181 passed, 0 failed, 0 skipped. |
| `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:. .venv/bin/python -m pytest -q -p no:cacheprovider tests/unit/test_stage5_p1_approval.py tests/unit/test_stage5_p2_approval.py tests/unit/test_stage5_revised_timeout_900.py` | 47 passed, 0 failed, 0 skipped after real package creation. |

The synthetic suite rejects missing/changed manifest bytes, missing/extra units, reserved-final or changed source identities, wrong timeout values, changed derived rates, stale freeze bindings, forged receipts, and execution without combined approval. An interrupted earlier development test run found an empty synthetic `raw/` cleanup error; that test was corrected and the complete 13-test run passed. No benchmark subject was executed by these tests.

## Historical preservation and remaining steps

Before preparation, the protected Stage 4, Stage 5 and historical evidence inventory was **52,213 files**, aggregate sorted path/SHA-256 digest `3e82a264da045b08e8d737c41f133afd9a854b84b4cf29080aa065217f7ee47d`. After preparation, excluding only the newly created revised namespace, the same 52,213 files produced the **same aggregate digest**. The historical `config/pilot.yaml` hash remains `a4a9dac6552adec745bb09b8eea454025188ce9543e2b8d8ee98b9ad3dc6611e`; frozen subject bindings remain `824e7af0819fb7609c0e739b4ab3a4a0bebee9d8aece49922bc998f4907b4aec`. P1/P2/P3 policy and approval SHA-256 bindings were unchanged. No historical result, receipt, noise manifest or reserved-final evidence was rewritten.

The researcher must review the frozen package and independently audited result, then separately provide a genuine combined revised Stage 5 protocol authorization bound to the final plan, manifest index, and rate preflight through the existing `approval_bindings()` mechanism. The future combined record must additionally contain `preparation_freeze_sha256: 04e91e0190776d6571633defb9380d5033d3c3e30df5eb0758f2fe762919c491` for this launcher to proceed. The current local approval mechanism verifies consistency, not external identity. The runner must still be launched only after all authorization and execution-environment checks pass. Scientific receipts, performance results, the independent scientific-unit audit, selection-evidence freeze, N/D selection, and the approved checksum ranking sensitivity analysis can occur only after actual authorized experiments; none were created during preparation.

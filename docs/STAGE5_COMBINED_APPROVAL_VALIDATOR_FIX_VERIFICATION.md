# Revised Stage 5 combined approval validator repair

**Implementation verdict:** `COMBINED_APPROVAL_VALIDATOR_FIXED_WITH_LIMITATIONS`. The decision validator now rejects the reported rejection statement through the production gate. The active combined approval record is absent, the source-bound P2 record and preparation freeze are stale after this code edit, and the campaign remains **NO-GO**. This task executed **zero** real experimental units.

## A–D. Defect, source evidence, and corrected decision contract

Before the repair, `src/string_isonoise/stage5/noise_policy.py:validate_approval()` accepted any nonempty string in `statement` if the other fields matched. An isolated temporary record with valid package bindings passed `require_approved_preflight()` both before and after its statement was changed to `I reject this package.` The pre-repair check printed `DEFECT_REPRODUCED_negative_accepted`. No production approval record was used.

The repaired `validate_approval()` at `src/string_isonoise/stage5/noise_policy.py:265` requires the exact existing record fields, the approved status and researcher/source declarations, the three combined scopes, unchanged expected bindings, and the current preparation-freeze digest. Its statement must equal the canonical affirmative sentence at line 18 with that same digest. It rejects free-form, negative, pending, contradictory, missing, malformed, or unrelated statements. This exact-text rule is intentional; substring matching cannot establish an unambiguous decision. It changes validation of the local record, not the scientific protocol. A future researcher decision must explicitly authorize the newly verified freeze before a record using that sentence can be created.

`require_approved_preflight()` at line 291 resolves and rechecks the real frozen inputs, scoped P1/P2/P3 approvals, preflight, combined record and current freeze digest. The official launcher calls this gate before creating a lock or running a unit (`tools/stage5/launch_revised_campaign.py:28–48`), and repeats it under the lock. `run_revised_unit()` and the revised runner paths also reach the gate. The launcher was inspected, never invoked.

## E. Files changed

| File | Function/component | Focused change |
|---|---|---|
| `src/string_isonoise/stage5/noise_policy.py` | `COMBINED_APPROVAL_STATEMENT`, `validate_approval()`, `require_approved_preflight()` | Require one exact affirmative statement bound to the current freeze and preserve existing scope/binding checks. |
| `tests/unit/test_stage5_noise_policy.py` | Synthetic combined approval fixture and regression tests | Exercise the real production gate with an affirmative record and an otherwise identical rejection record; cover malformed, stale, contradictory and unrelated decisions. Isolate synthetic gates from the intentionally stale real P2 source binding. |
| `tests/unit/test_stage5_revised_campaign_preparation.py` | Synthetic preparation fixture | Isolate preparation and launch-gate fixtures from the intentionally stale real P2 record. No real approval was changed. |
| `docs/STAGE5_COMBINED_APPROVAL_VALIDATOR_FIX_VERIFICATION.md` | This report | Record reproduction, verification, preservation and outstanding authorization work. |

## F–I. Regression and independent check

The positive synthetic fixture passed the production `require_approved_preflight()` gate. With only its statement replaced by `I reject this package.`, the same gate raised `ConfigurationError` for the canonical affirmative statement. The fixture did not create a worker or `raw/` output. Tests also reject empty and missing statements, pending and change requests, contradictory prose, wrong status/source/scope, wrong freeze, wrong source or policy bindings, malformed records, and a different frozen campaign. A separate direct invocation of the production `validate_approval()` accepted the canonical record and rejected rejection, contradictory, pending and empty statements for the **decision-specific** reason, with the other fields unchanged. These checks do not rely on a stale hash to reject the statement.

The independent source review found the official launcher still calls the repaired gate before `run_revised_unit()`. No ranking, noise, timeout or benchmark execution path was changed. The preparation auditor was invoked read-only after the edit; it rejected the package at the expected stale P2 source binding. That is a fail-closed outcome, not a new experimental result.

## J–K. Scoped approvals and source identities

The P1 approval passed production and independent validation; P3 passed production validation. P2's **scientific decision record remains unchanged**, but production and independent P2 validators now reject its old `source_identity` binding. The prior scientific source identity was `c6dd5cd6d7a23f93d7bca6554ea7791775b10a9159e54a18307ec42057f36140`; after the validator edit it is `04e930f78f77dc21c3732fd6e80240441e9188bd9a0aa2cf67ecebb0878bea58`. The P2 record and the unchanged `preparation-freeze.json` both bind the former identity. The frozen plan also retains its prior source identity. No binding was reconciled and no preparation artifact was rebuilt here.

The pre-existing combined approval record was absent before and after this task. `require_approved_preflight()` rejects the current production state at the stale P2 approval; an isolated test with P2 validation controlled separately confirms that an absent combined record is rejected as `PENDING_RESEARCHER_APPROVAL`. Thus the launch gate remains closed for independent reasons.

## L. Research preservation

Branch `main`, HEAD `c49b850d8c4390c65fc3d246d1930bd4afb90867`. The working tree was already dirty; its pre-existing changes were preserved. Before and after, the protected historical inventory excluding the new revised namespace contained **52,213 files** with sorted path/SHA-256 aggregate `3e82a264da045b08e8d737c41f133afd9a854b84b4cf29080aa065217f7ee47d`. The revised namespace still has **108** manifest copies; all 108 current bytes match their recorded noise-preflight SHA-256 digests. It has no `raw/` directory and no receipt files.

| Preserved artifact | SHA-256 before and after |
|---|---|
| Frozen experiment plan | `322fb2fbc482352739a39cde5e685704ec61f9471ae52b0a0711a7cbe34efd53` |
| Noise preflight | `e29cfa1b7993ca789f0404b6a09e94a6fca03022f9f82516aed99cb487a6923c` |
| Noise-rate preflight | `6d8c17b1d55c1ef89dfed257f53482d7421e1e84dcdc8d24ed5e187823a8d5bb` |
| Preparation freeze | `04e91e0190776d6571633defb9380d5033d3c3e30df5eb0758f2fe762919c491` |
| P1 / P2 / P3 scoped approval records | `edbe17e6edb820c7d78f9d37de2dd24f62b584ff1a0c186efe944b64d634ad58` / `c963b5215f9e043b16509c440ab7cc0c5683d5a17b81f407b8b753e3e527dcbc` / `5965b4db4fc3b0e2c14108228cd2e16b7c427703be14e43d806ca0894b0a2328` |
| P1 / P2 / P3 policy configurations | `357374fddaa7540247d2bdac338da0eb84e563eda08c6231f8c3cb5b02c8ead1` / `642cb6cbfc5196047551e4a20d03102bb53924256212ec4e649a47984455b8c8` / `2f33c1f3d801bacd27492c7649b1fe1cb79ee175ef0c6e90413425c34943e1a3` |

Research algorithms, N/D selection rules, timeout execution implementation and historical evidence were not edited. The validator source SHA-256 changed from `258a1b96c5bf4ace66b9a59f09224a0f37dc0943f0894a90d1a1c1a97a79aaa4` to `c0b3c062cc925140b769551a1cae5b37752b4c3388c00a13abad414b438f3159`.

## M. Test results

All commands ran only inspected, synthetic or read-only code paths:

```text
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:. .venv/bin/python -m pytest -q --tb=short -p no:cacheprovider tests/unit/test_stage5_noise_policy.py -k 'combined_validator or production_combined'
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:. .venv/bin/python -m pytest -q --tb=short -p no:cacheprovider tests/unit/test_stage5_noise_policy.py tests/unit/test_stage5_revised_campaign_preparation.py
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:. .venv/bin/python -m pytest -q --tb=short -p no:cacheprovider tests/unit/test_stage5_p1_approval.py tests/unit/test_stage5_p2_approval.py
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:. .venv/bin/python -m pytest -q --tb=short -p no:cacheprovider tests/unit/test_stage5_revised_selection.py tests/unit/test_stage5_problem2_timeout_policy.py
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:. .venv/bin/python -m pytest -q --tb=short -p no:cacheprovider tests/unit/test_stage5_revised_selection.py tests/unit/test_stage5_problem2_timeout_policy.py -k 'not test_all_frozen_development_settings_use_family_policy'
```

| Test files / filter | Result |
|---|---|
| `tests/unit/test_stage5_noise_policy.py -k 'combined_validator or production_combined'` | 24 passed, 0 failed, 0 skipped; 51 deselected. |
| `tests/unit/test_stage5_noise_policy.py tests/unit/test_stage5_revised_campaign_preparation.py` | 91 passed, 0 failed, 0 skipped. |
| `tests/unit/test_stage5_p1_approval.py tests/unit/test_stage5_p2_approval.py` | 39 passed, 3 failed, 0 skipped. The failures require the now-stale P2 source binding, or expect the later missing-combined error before P2 validation. |
| `tests/unit/test_stage5_revised_selection.py tests/unit/test_stage5_problem2_timeout_policy.py` | 71 passed, 1 failed, 0 skipped. The failing test calls `planned_units()` against the already existing revised output; the planner intentionally refuses an ambiguous output path. |
| Same files, excluding that preparation-state test | 71 passed, 0 failed, 0 skipped; 1 deselected. |

The direct isolated production-validator check passed for one affirmative and four rejected decision statements. The read-only independent preparation audit returned `AssertionError: Problem 2 approval audit: stale or incompatible file/source identity`, as expected after the source edit. No test result is described as a pilot result.

A separate read-only manifest check initially failed its own path-set assertion because it compared absolute paths from the index with relative paths returned by `glob()`. After normalizing both sides, all 108 indexed manifest files matched their recorded SHA-256 values and the on-disk file set exactly. This was a check-script path error, not an evidence mismatch.

## N–P. Limitations, launch status, next steps

The fixed record check proves local consistency and an unambiguous decision format; it does **not** authenticate the human signer. The reviewed timeout boundary begins after preparation/preflight, and managed process-group cleanup does not guarantee capture of deliberately escaping descendants. Five checksum subjects have repeated 25% realized eligible-pool noise and remain a separate interpretation group.

**Stage 5 is NO-GO.** No combined approval record exists, the P2 source binding is stale, the existing preparation freeze has the old source identity, and zero real units were executed. The next separate task is to reconcile the P2 source binding through the established authorized procedure, rebuild the affected frozen preparation package, and independently audit it. Present the **new exact freeze digest** for a **new explicit combined researcher decision**. Only after that decision may a combined record be created and independently validated; this task grants no execution authorization.

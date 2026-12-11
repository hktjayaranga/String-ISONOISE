# Revised Stage 5 combined authorization: pre-decision review

**Pre-authorization verdict:** `READY_FOR_RESEARCHER_AUTHORIZATION`. This is a review of the frozen development campaign, not a combined approval or permission to run it. The combined record is absent and the production authorization gate rejects execution. No real revised unit was executed in this review.

## Repository and preservation baseline

- Branch `main`; HEAD `c49b850d8c4390c65fc3d246d1930bd4afb90867`.
- The working tree was already dirty: 30 tracked modified files, one tracked deletion, and 89 untracked entries in `git status --short` before this report. Existing work was not reset, cleaned, committed, or attributed to this review.
- The active namespace is `results/stage5/g2f600/revised-benchmark-timeout-pilot`, as fixed by `tools/stage5/revised_timeout_900.py:REVISED_OUTPUT` and the approved timeout policy.
- `runner.source_identity()` is `c6dd5cd6d7a23f93d7bca6554ea7791775b10a9159e54a18307ec42057f36140`. It hashes `src/string_isonoise/**/*.py`; this review document is outside that source identity and outside the preparation freeze's file bindings.
- The protected historical inventory under `results/stage5/g2f600`, `results/stage4`, and `results/historical`, excluding only the new revised namespace, has **52,213 files** and aggregate sorted path/SHA-256 digest `3e82a264da045b08e8d737c41f133afd9a854b84b4cf29080aa065217f7ee47d`, matching the earlier preparation baseline.

## Scoped scientific approvals

The current production validators and separate P1/P2 audits were run against the real records. P3's production validator checked its scoped record and current bound policy, document, allocation, and historical evidence; the independent preparation audit separately reconstructed every derived P3 preflight record from verified evidence and saved manifests.

| Scope | Current result | Record SHA-256 | Policy SHA-256 |
|---|---|---|---|
| P1.1–P1.7 selection | Production PASS; independent `audit_p1_approval()` PASS | `edbe17e6edb820c7d78f9d37de2dd24f62b584ff1a0c186efe944b64d634ad58` | `357374fddaa7540247d2bdac338da0eb84e563eda08c6231f8c3cb5b02c8ead1` |
| P2.1–P2.8 timeout | Production PASS; independent `audit_p2_approval()` PASS | `c963b5215f9e043b16509c440ab7cc0c5683d5a17b81f407b8b753e3e527dcbc` | `642cb6cbfc5196047551e4a20d03102bb53924256212ec4e649a47984455b8c8` |
| P3.1–P3.7 plus diagnostic checksum sensitivity | Production `validate_p3_approval()` PASS; independent noise-record reconstruction PASS | `5965b4db4fc3b0e2c14108228cd2e16b7c427703be14e43d806ca0894b0a2328` | `2f33c1f3d801bacd27492c7649b1fe1cb79ee175ef0c6e90413425c34943e1a3` |

The P1 and P2 independent audits also verified the unchanged 12-subject development allocation, 44 disjoint reserved-final subjects, frozen 25-candidate grid, three requested rates, and three seeds. All three scoped records explicitly exclude combined Stage 5 execution authorization. The older P3 policy document describes some then-pending workflow states; its scientific P3 terms and approved record remain bound and valid. The current launcher and preparation audit provide the later workflow state without altering that approved document.

## Frozen campaign package and independent audit

The read-only command `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:. .venv/bin/python tools/stage5/audit_revised_preparation.py` returned **PASS** against the existing package. It checked the complete Cartesian grid, every unit's evidence and timeout identity, current source identity, every saved manifest's byte hash against its verified original, the derived noise-rate sidecar, the exact freeze bindings and all three scoped approvals. Its result was 12 development subjects, 0 reserved-final subjects used, **2,700 unique planned units**, **108 unique noise assignments**, 7 subjects with three realized levels, and 5 with one realized level. No minimum eligible-label count was imposed; all 12 subjects and 36 nominal subject/rate groups remain in official N/D selection. The five checksum subjects' 5%, 10%, and 20% assignments each flip one of four eligible labels, realizing 25% in that pool. These are prepared assignments, not completed experiment outcomes.

| Frozen artifact | Current SHA-256 |
|---|---|
| `experiment-plan.json` | `322fb2fbc482352739a39cde5e685704ec61f9471ae52b0a0711a7cbe34efd53` |
| `noise-preflight.json` | `e29cfa1b7993ca789f0404b6a09e94a6fca03022f9f82516aed99cb487a6923c` |
| `noise-rate-preflight.json` | `6d8c17b1d55c1ef89dfed257f53482d7421e1e84dcdc8d24ed5e187823a8d5bb` |
| `preparation-freeze.json` | **`04e91e0190776d6571633defb9380d5033d3c3e30df5eb0758f2fe762919c491`** |

The preparation freeze binds the three approval records, policies, historical configuration and subject allocation, plan, both noise preflights, current source identity, preparation tool, independent auditor and launcher. The package contains 112 files: these four JSON artifacts and 108 manifest copies. The independent auditor found no `raw/` directory, receipt, result, or unplanned output. Current actual revised experimental units completed or attempted in this namespace: **0**.

## Timeout and authorization path

The approved settings specify QuixBugs with no separate numeric oracle watchdog, IntroClass and Codeflaws with two-second executable limits and two-second C kill grace, and a 900-second whole-unit limit for all units. `tools/stage5/revised_timeout_900.py:check_revised_settings()` validates these values, frozen subject binding, current source and canonical output fingerprint. `run_revised_unit()` calls the combined preflight gate and then `runner.run_unit()`. The audited supervisor starts the worker in a new session, shares one monotonic deadline with QuixBugs oracle calls, terminates the managed group at expiry, and writes an unsuccessful terminal receipt.

The **official future launcher** is `tools/stage5/launch_revised_campaign.py --execute-approved-campaign`. Its `launch()` function first calls `noise_policy.require_approved_preflight()`, checks the combined record's `preparation_freeze_sha256`, and runs the independent preparation audit. It repeats those gates under a campaign lock before any unit, verifies an existing terminal receipt for resume, and sends only planned unreceipted settings to `run_revised_unit()`. It does not call the historical `select-parameters` campaign. The launcher was inspected, **not invoked**.

The production nonexecuting call to `require_approved_preflight()` rejected the current state with `PENDING_RESEARCHER_APPROVAL: no revised protocol approval record`. The authoritative location `docs/protocol-records/stage5-revised-protocol-approval.json` is absent. Direct `runner.run_unit()`, `audited_unit.run()` and `runner.execute_unit()` routes call `check_if_revised()`, which also requires this combined record for revised identities or outputs. These internal entry points are not the official campaign launcher and do not themselves repeat its full preparation-freeze audit. In particular, a direct C worker invocation is not the approved supervised campaign route; no successful scientific receipt would arise from it. The reviewed authorization is for the official launcher and exact frozen package.

## Decision scope and limitations

The proposed combined decision would authorize **only** the frozen, 2,700-unit revised Stage 5 development campaign in the namespace above, using the 108 verified assignments, current source identity, approved P1/P2/P3 policies, and freeze SHA-256 above. It would not authorize reserved-final subjects, Stage 6, other source revisions or manifests, changed timeouts or selection rules, or execution by this review task. The existing local approval mechanism checks hashes and a researcher statement; it does not cryptographically authenticate the researcher. The production combined validator binds the plan and preflights; the official launcher additionally binds the preparation freeze.

The 900-second clock begins in `audited_unit.run()` after lock acquisition, source verification and settings-file preparation, and before worker startup. Preflight time is outside that worker budget. Managed worker and oracle descendants are subject to process-group termination and Linux parent-death guards; deliberately escaping descendants are not universally contained. A separately supervised C process can briefly outlive a worker killed at the outer deadline, while retaining its independent two-second watchdog and kill grace. The seven-subject primary noise-intensity population is uneven across benchmark families (Codeflaws 2, IntroClass 3, QuixBugs 2); checksum subjects remain at repeated 25% realized levels and stay in the official 12-subject N/D design. These limitations do not claim experimental outcomes.

## Tests and authorization status

The focused synthetic and approval regression command was:

```text
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:. .venv/bin/python -m pytest -q --tb=short -p no:cacheprovider tests/unit/test_stage5_revised_campaign_preparation.py tests/unit/test_stage5_p1_approval.py tests/unit/test_stage5_p2_approval.py tests/unit/test_stage5_noise_policy.py
```

Result: **109 passed, 0 failed, 0 skipped**. Synthetic cases reject changed source and timeout identities, missing/changed manifests, missing/extra/reserved units, corrupted derived rates or freeze, forged receipts, absent combined approval, and missing/wrong freeze binding. The synthetic authorized-dispatch test replaces unit execution with a recorder. No real benchmark subject or experimental unit is part of this command.

**Current blockers to execution:** a specific, explicit researcher decision on this exact frozen package has not yet been received; the combined authorization record is absent. This review does not record approval, create that record, or launch the campaign. Once the researcher decides, record only an affirmative decision through the existing combined schema, independently validate it and the unchanged freeze, then require a separate instruction for any real launch.

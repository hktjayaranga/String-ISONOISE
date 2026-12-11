# Revised Stage 5 combined authorization verification

**Final verdict: `BLOCKED`.** The researcher explicitly replied “Approve this exact frozen package” to the preceding review of preparation-freeze SHA-256 `04e91e0190776d6571633defb9380d5033d3c3e30df5eb0758f2fe762919c491`. This is a genuine decision in the chat, limited to that revised Stage 5 development package and a separately requested future launch. During required negative validation, the production combined approval gate accepted a temporary record whose nonempty approval statement had been changed to “I reject this package.” Because the user required altered statements to be rejected, the combined record created during this task was withdrawn. The official launch gate is closed. **Zero real experimental units were executed.**

## Verified package and scoped policies

- Branch `main`; HEAD `c49b850d8c4390c65fc3d246d1930bd4afb90867`; scientific Python source identity `c6dd5cd6d7a23f93d7bca6554ea7791775b10a9159e54a18307ec42057f36140`.
- Authoritative namespace: `results/stage5/g2f600/revised-benchmark-timeout-pilot`.
- Frozen plan: **12** development subjects, **44** disjoint reserved-final subjects excluded, **25** N/D candidates, rates 0.05/0.10/0.20, seeds 101/202/303, **2,700** unique planned units, **108** verified unique noise assignments.
- P1 scoped approval: production and independent audit PASS; approval SHA-256 `edbe17e6edb820c7d78f9d37de2dd24f62b584ff1a0c186efe944b64d634ad58`.
- P2 scoped approval: production and independent audit PASS; approval SHA-256 `c963b5215f9e043b16509c440ab7cc0c5683d5a17b81f407b8b753e3e527dcbc`.
- P3 scoped approval: production validation PASS; independent derived noise-record reconstruction PASS; approval SHA-256 `5965b4db4fc3b0e2c14108228cd2e16b7c427703be14e43d806ca0894b0a2328`.
- Independent preparation audit: **PASS** before attempting the combined record and again after withdrawing it. The `--allow-results` audit also returned PASS while the record briefly existed. Seven subjects have three distinct realized levels; five checksum subjects have one 25% eligible-pool level across the three nominal rates. All 12 remain in official N/D selection.

| Frozen artifact | SHA-256, unchanged |
|---|---|
| `experiment-plan.json` | `322fb2fbc482352739a39cde5e685704ec61f9471ae52b0a0711a7cbe34efd53` |
| `noise-preflight.json` | `e29cfa1b7993ca789f0404b6a09e94a6fca03022f9f82516aed99cb487a6923c` |
| `noise-rate-preflight.json` | `6d8c17b1d55c1ef89dfed257f53482d7421e1e84dcdc8d24ed5e187823a8d5bb` |
| `preparation-freeze.json` | `04e91e0190776d6571633defb9380d5033d3c3e30df5eb0758f2fe762919c491` |

## Combined approval record and failed negative check

The existing authority location is `docs/protocol-records/stage5-revised-protocol-approval.json`. Using the repository's `approval_bindings()` and deterministic JSON writer, a record was briefly created with the researcher's verbatim decision, scopes `noise_rate_policy_v1`, `revised_selection_policy`, and `benchmark_timeout_900`, freshly calculated policy/source/plan/preflight hashes, and the exact preparation-freeze SHA-256. Its SHA-256 was `1f112ced9c0856d82335f59dd01dac7df56d6c9dd1e128d90e4e0e1067d98a7d`. While it existed, the production nonexecuting `require_approved_preflight()` and launcher's `require_frozen_launch_binding()` both passed; the independent package audit returned PASS. This established correct current artifact bindings but **did not satisfy the required negative authorization checks**.

The failure mechanism is in `src/string_isonoise/stage5/noise_policy.py:validate_approval`: it requires `statement` to be a nonempty string, but it does not pin the statement's exact text or digest. `require_approved_preflight()` uses that validator. In an isolated temporary file, changing only the record's statement to “I reject this package” while keeping all other bindings intact was accepted by `require_approved_preflight()` and by `require_frozen_launch_binding()`. The check printed `ALTERED_STATEMENT_ACCEPTED`, rather than rejecting the altered record. No genuine frozen file was tampered with for this test.

The record was **removed in the same task** after this defect was confirmed. It was created by this task, not a pre-existing researcher record. A subsequent production nonexecuting check rejected the now-absent record with `PENDING_RESEARCHER_APPROVAL: no revised protocol approval record`. The approval decision remains in the chat; the repository currently has **no active combined approval record**. The official launcher was never invoked.

Correcting the validator would change `src/string_isonoise/**/*.py` source identity. That would make the P2 scoped approval's source binding stale and invalidate the preparation freeze's source binding. The user expressly prohibited changing the frozen package during authorization and required stopping rather than silently refreezing a different package. No source, policy, launcher, scoped approval or freeze change was made to mask this defect. The local SHA-256 convention checks file consistency; it does not authenticate the human author.

## Tests, launch gate, and preservation

The existing focused synthetic/approval suite was run with:

```text
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:. .venv/bin/python -m pytest -q --tb=short -p no:cacheprovider tests/unit/test_stage5_revised_campaign_preparation.py tests/unit/test_stage5_p1_approval.py tests/unit/test_stage5_p2_approval.py tests/unit/test_stage5_noise_policy.py
```

Result: **109 passed, 0 failed, 0 skipped**. Existing synthetic checks cover altered plans, manifest bytes, source and timeout identities, reserved subjects, derived preflight rows, freeze bindings, forged receipts and absence of combined approval. They did not cover changing a nonempty combined-approval statement. A separate isolated negative command directly called the production nonexecuting `require_approved_preflight()` gate with a temporary record containing `statement: "I reject this package"`, then called `require_frozen_launch_binding()`. Its result was **FAIL for the required rejection case** (`ALTERED_STATEMENT_ACCEPTED`). The real authorization gate was checked after record withdrawal and correctly rejected missing combined approval. No test invoked a real benchmark, trusted oracle or Stage 5 unit.

The pre-existing working tree was dirty and was preserved. The only durable file created by this task is this verification report. The historical inventory under `results/stage5/g2f600`, `results/stage4`, and `results/historical`, excluding the revised namespace, retained **52,213 files** and aggregate sorted path/SHA-256 digest `3e82a264da045b08e8d737c41f133afd9a854b84b4cf29080aa065217f7ee47d`. The frozen package, P1/P2/P3 policies and approval records, selection algorithm, timeout implementation, noise-injection algorithm and reserved-final subjects were unchanged. The revised namespace still has no `raw/`, receipt, result or worker log: **0 real units executed**.

## Remaining limitations and next action

Problem 2's reviewed 900-second clock begins after preflight and settings preparation; managed process-group cleanup does not prove containment of arbitrary deliberately escaping descendants. Problem 3's five checksum subjects still realize repeated 25% eligible-pool noise and must be interpreted separately. These are previously documented limitations, not new experimental findings.

**NO-GO.** Repair the combined approval validator so a changed researcher statement is rejected by the production gate, and add a targeted negative regression. Because that repair changes a bound source identity, reconcile the affected P2 approval binding through the authorized procedure, rebuild and independently audit the resulting preparation freeze, and present the **new exact freeze identity** for a new explicit combined decision. Do not reuse this task's withdrawn record or launch the campaign under the current gate.

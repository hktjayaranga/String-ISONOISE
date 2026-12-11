# Problem 1 scientific-policy approval verification

**Result:** The researcher's direct instruction in this chat approves only the existing revised N/D selection rules P1.1–P1.7. The scoped record at `docs/protocol-records/stage5-problem1-selection-approval.json` validates. It does not select N/D, approve the benchmark-specific timeout methodology, or authorize a revised Stage 5 launch. No benchmark or pilot unit was executed for this approval task.

## Terms checked before recording approval

The actual `config/stage5_revised_selection_policy.yaml`, `docs/STAGE5_REVISED_PARAMETER_SELECTION_POLICY.md`, `tools/stage5/revised_selection.py`, and `tools/stage5/audit_revised_selection.py` agree with the authorized rules:

| Scope | Verified existing rule |
|---|---|
| P1.1 | Frozen allocation has 12 development and 44 reserved-final subjects. The configured 25 N/D pairs, rates 0.05/0.10/0.20, and seeds 101/202/303 yield 108 cases per pair and 2,700 planned units. All 12 development subjects remain in official selection. |
| P1.2 | At least `ceil(0.90 × 108) = 98` independently valid completions per configuration; unsuccessful or invalid units do not count. |
| P1.3 | Exact common completed `(subject, requested rate, seed)` intersection across individually eligible configurations; at least 98 shared cases and all 36 subject/rate groups. Inadequate evidence is `INCONCLUSIVE`. |
| P1.4 | Matched detection F1; equal subjects, equal requested-rate groups within subjects, mean common seeds within groups. |
| P1.5 | Exact absolute F1 gap `<= 0.01`, followed by fewer actual SISON trusted relabelling queries; exact rational means determine the query tie. |
| P1.6 | Insufficient coverage or an unresolved exact tie remains `INCONCLUSIVE`; no historical or arbitrary N/D winner is frozen. |
| P1.7 | The 95% completion and equal-benchmark-family analyses remain diagnostic and cannot replace the official 90% equal-subject rule. |

The machine policy's scientific values were preserved. Its status alone changed from `proposed_pending_researcher_approval` to `approved_researcher`. The policy document now states the scoped approval and preserves the separation from Problem 3's seven-subject noise-intensity interpretation. The historical 600-second feasibility report remains historical; its old policy digest was not rewritten to disguise this status change.

## Record and integrity checks

The scoped record identifies version `stage5-revised-matched-selection-v1`, explicit scopes P1.1–P1.7, the source as this chat's direct researcher message, and the approved statement. It contains no signature, authentication claim, or invented approval timestamp. The statement's SHA-256 is pinned independently in the official validator and selection auditor. File bindings use actual SHA-256 digests:

| Bound item | SHA-256 |
|---|---|
| Approved machine policy | `357374fddaa7540247d2bdac338da0eb84e563eda08c6231f8c3cb5b02c8ead1` |
| Approved policy document | `b45c7706e2eb58305c0a8b8a11a2a89b0d68601f21dcf8be764a0205319dfe9a` |
| Development subjects configuration | `824e7af0819fb7609c0e739b4ab3a4a0bebee9d8aece49922bc998f4907b4aec` |
| Candidate/rate/seed configuration | `a4a9dac6552adec745bb09b8eea454025188ce9543e2b8d8ee98b9ad3dc6611e` |
| Frozen allocation | `0bdcc1c3f9e8ae3e1bad6caac19015f40ee677b39d8f7c9b020e9a074cc84f3d` |
| Historical plan used to verify the grid | `9495d2a8095b3af669231b43c6b817df6bd1540bdb75d5d184335ccc44bdc49e` |

The approval record itself is SHA-256 `edbe17e6edb820c7d78f9d37de2dd24f62b584ff1a0c186efe944b64d634ad58`. `audit_p1_approval()` independently loaded the policy, record, allocation, candidate grid, and plan and returned `PASS` for 12 development subjects, 44 reserved-final subjects, 25 configurations, and 2,700 units. The production `require_p1_approval()` returned the same approval-record digest. These local hashes detect changes relative to the repository's accepted sources; they do not cryptographically authenticate the human author of the chat instruction.

## Changes made for scoped approval

| File | Change |
|---|---|
| `config/stage5_revised_selection_policy.yaml` | Marked the unchanged scientific terms `approved_researcher`. |
| `docs/STAGE5_REVISED_PARAMETER_SELECTION_POLICY.md` | Recorded the P1-only approval and its distinction from launch authorization. |
| `docs/protocol-records/stage5-problem1-selection-approval.json` | Added the researcher-authorized scoped approval and current local bindings. |
| `tools/stage5/revised_selection.py` | Required the exact approved status and terms; validated the scoped record before official evidence loading. Selection arithmetic and ranking were untouched. |
| `tools/stage5/audit_revised_selection.py` | Added an independent scoped approval and frozen-grid audit before official report auditing. |
| `src/string_isonoise/stage5/noise_policy.py` | Required valid P1 approval at the revised launch gate and included its digest in future full-protocol bindings. The P3-only approval bindings were untouched. |
| `tests/unit/test_stage5_p1_approval.py` | Added approval, forged/stale record, changed terms, P3 compatibility, and closed-launch-gate tests. |
| This report | Recorded actual verification and remaining requirements. |

## Tests and preservation

The final non-benchmark regression command was:

```text
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:. .venv/bin/python -m pytest -q -p no:cacheprovider tests/unit/test_stage5_p1_approval.py tests/unit/test_stage5_revised_selection.py tests/unit/test_stage5_official_selection.py tests/unit/test_stage5_problem1_review.py tests/unit/test_stage5_noise_policy.py tests/unit/test_stage5_revised_timeout_900.py tests/unit/test_stage5_problem2_timeout_policy.py
```

**Result: 162 passed, 0 failed, 0 skipped.** The narrower approval suite passed 18/18 after statement-integrity hardening. A first attempted broad command named a nonexistent timeout test file and collected zero tests; the corrected command above was run to completion. Tests exercised forged nonempty statements, changed record scope/version/hash, policy threshold tampering even with a recomputed file hash, absent approval, and an official selector rejection of a forged scoped record. Existing selection, P3, and timeout regression tests passed without running experimental units.

The pre-change and final protected `results/stage4`, `results/stage5/g2f600`, and `results/historical` inventories each contained **52,213 files** with the same sorted path-and-SHA-256 aggregate `3e82a264da045b08e8d737c41f133afd9a854b84b4cf29080aa065217f7ee47d`. The historical config, subject bindings, plan, and allocation hashes above remained unchanged. The Problem 2 timeout-policy hash remained `4838d87158f5c9759dd36ff42e45fe81741403a217a8b34fd4cf3f68a987a3d6`; its status remains `benchmark_timeout_pending_protocol_approval`. The existing P3 approval record remained SHA-256 `5965b4db4fc3b0e2c14108228cd2e16b7c427703be14e43d806ca0894b0a2328` and passed its independent scoped validator. Pre-existing dirty-tree changes outside the listed files were preserved.

## Combined launch remains blocked

`require_approved_preflight()` now checks scoped P1 and P3 records, then still requires the separate full revised-protocol approval. The latter is absent. The revised output package directory is also absent, so no verified revised plan, manifests, noise preflight, or scientific-audit package is available. The Problem 2 scientific timeout policy remains pending. Before launching, the researcher must separately decide and record the Problem 2 policy and the combined revised protocol, and the authorized preparation workflow must produce and independently verify the complete revised evidence package. This P1 approval supplies none of those authorizations or results.

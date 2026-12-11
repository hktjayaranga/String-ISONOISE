# Problem 2 timeout-policy approval verification

**Approval result:** The researcher's direct instruction in this chat approves only the existing revised Stage 5 benchmark execution timeout policy P2.1–P2.8. The scoped record `docs/protocol-records/stage5-problem2-timeout-approval.json` passes the production validator and an independent audit. This approval does **not** authorize a pilot or a combined revised Stage 5 protocol. No benchmark or experiment unit was run during this approval task.

## Reviewed policy and execution boundary

The authoritative policy is `config/stage5_revised_benchmark_timeout_900.yaml`, consumed by `tools/stage5/revised_timeout_900.py:load_policy`. The older `config/stage5_revised_timeout_900.yaml` remains a distinct, unchanged timeout-only proposal with a universal two-second executable limit. The active policy's scientific values, execution identity `stage5-revised-benchmark-timeout-900-v2`, protocol version `uncapped-query-matched-benchmark-timeout-v2`, and output namespace `results/stage5/g2f600/revised-benchmark-timeout-pilot` were preserved. Only its approval status changed from `benchmark_timeout_pending_protocol_approval` to `approved_researcher`.

| Benchmark | Individual executable limit | C kill grace | Worker limit | Verified route |
|---|---:|---:|---:|---|
| QuixBugs | No independent fixed per-call watchdog | Not applicable | One shared 900-second deadline | `runner.unit_oracle_timeout` → `audited_unit.worker_deadline` → `QuixBugsOracle` |
| IntroClass | 2 seconds | 2 seconds | 900 seconds | `CProgramTrustedOracle` → GNU `timeout --kill-after=2s 2s` |
| Codeflaws | 2 seconds | 2 seconds | 900 seconds | Same C supervisor |

The 900-second monotonic clock starts in `src/string_isonoise/experiment/audited_unit.py:run` after the settings file is written and before supervisor environment/pipe setup and worker spawn. It covers worker startup, clean validation, noise-manifest use, String-ISONOISE and comparator work, metrics, and result writing. Lock acquisition, source-identity verification, settings-file preparation, and the independent launch preflight occur before this worker clock; this is the existing reviewed timing boundary and was not changed. The worker receives one absolute deadline through a pipe and uses the remaining time for every QuixBugs oracle child; subsequent calls do not restart it. The outer supervisor independently waits only for the remaining budget, kills the worker process group on expiration, reaps the direct worker, and records an unsuccessful `timeout` result and a hash-bound receipt. A prior terminal receipt is reused only if its settings fingerprint and 900-second timeout still verify. An interrupted, unreceipted attempt is refused rather than silently restarted.

`src/string_isonoise/experiment/audited_unit.py:worker_deadline` checks the live parent PID, new session, FIFO deadline capability, and finite deadline. Its worker installs a parent-death guard. `src/string_isonoise/oracle/trusted_oracle.py:QuixBugsOracle` rejects `timeout_seconds=None` without a finite `UnitDeadline`; its isolated child inherits the worker group and installs a Linux parent-death signal. Official revised execution additionally checks the frozen subject, family-specific timeout, policy hashes, source identity, namespace and unit fingerprint in `tools/stage5/revised_timeout_900.py:check_revised_settings`. A directly constructed finite `UnitDeadline` is a bounded API value, not proof that its caller belongs to the audited experiment; only the official revised worker path verifies supervisor authority. No unsupervised *unbounded* direct construction is accepted.

For C subjects, `src/string_isonoise/oracle/c_trusted_oracle.py:bounded_run` uses GNU `timeout` and an independent process session. SIGTERM arrives at the two-second executable limit; the two-second kill grace is termination escalation, never a successful extra execution allowance. C timeouts become `OracleExecutionTimeout`; nonzero exits and transport failures become `UpstreamError`. A C session can briefly outlive a worker killed exactly at the outer deadline, but remains bounded by its separate watchdog and cleanup. The process-group tests cover ordinary managed descendants; the implementation does not promise containment of arbitrary descendants that deliberately escape their group. QuixBugs subject-function exceptions retain the existing trusted-oracle FAIL semantics; infrastructure crashes, missing results, oracle timeouts and whole-unit expiration do not become fabricated labels or completed scientific units.

## Approval scope and integrity

The record identifies P2.1–P2.8, protocol version `uncapped-query-matched-benchmark-timeout-v2`, and this chat's explicit researcher instruction. It has no invented signature, authentication proof, or historical approval time. The statement digest is independently pinned by both validators. Important locally computed identities are:

| Item | SHA-256 or source identity |
|---|---|
| Approved timeout policy | `642cb6cbfc5196047551e4a20d03102bb53924256212ec4e649a47984455b8c8` |
| Scoped P2 approval record | `c963b5215f9e043b16509c440ab7cc0c5683d5a17b81f407b8b753e3e527dcbc` |
| Reviewed pre-approval timeout verification document | `420c8fb7b95e2e5f830b055a8d510c5e0ed34704b15209d22e34f10bd303bb21` |
| Revised development-only subject overlay | `555b758e0b50ce7461603fdb1ddbc23255fd28d3665160230062fb3b144fb4e9` |
| Current experimental source identity | `c6dd5cd6d7a23f93d7bca6554ea7791775b10a9159e54a18307ec42057f36140` |
| Historical 600-second config | `a4a9dac6552adec745bb09b8eea454025188ce9543e2b8d8ee98b9ad3dc6611e` |

The record also binds the frozen development subjects, allocation and historical grid, plus the current timeout planner and scientific-audit adapter code. `tools/stage5/audit_revised_timeout_900.py:audit_p2_approval` independently compares the complete policy dictionary and runner constants, verifies SHA-256 bindings and source identity, checks the 12/44 allocation and development-only QuixBugs overlay, and checks the existing P1 and P3 scoped approvals. It returned `PASS`, with 12 development subjects, 44 reserved-final subjects, and both other approvals valid. Local hashes establish consistency with the reviewed repository state; they do not authenticate the human author.

## Files changed

| File | Focused change |
|---|---|
| `config/stage5_revised_benchmark_timeout_900.yaml` | Changed approval status only; all timeout values and protocol identities stayed fixed. |
| `docs/protocol-records/stage5-problem2-timeout-approval.json` | Added the scoped P2 approval and current bindings. |
| `tools/stage5/revised_timeout_900.py` | Added scoped approval validation, current-path policy check, and binding calculation; no execution logic changed. |
| `tools/stage5/audit_revised_timeout_900.py` | Added independent P2 approval audit; existing scientific adapter behavior was untouched. |
| `src/string_isonoise/stage5/noise_policy.py` | Requires P2 approval at the already existing combined launch gate and binds its record to any future combined authorization. P3-only bindings were untouched. |
| `tests/unit/test_stage5_p2_approval.py` | Added missing, forged, stale, changed-term, compatibility and closed-gate cases. |
| `tests/unit/test_stage5_p1_approval.py` | Updated only the expected P2 approval status. |
| `tests/unit/test_stage5_noise_policy.py` | Adjusted synthetic P3 fixtures to accept the new P2 policy-validator call and isolate their original checks. |
| This report | Records verification and limits. |

## Tests and preservation

The broad non-benchmark regression command, run after the launch-gate and synthetic-fixture changes, was:

```text
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:. .venv/bin/python -m pytest -q --tb=short -p no:cacheprovider tests/unit/test_stage5_p2_approval.py tests/unit/test_stage5_problem2_timeout_policy.py tests/unit/test_stage5_revised_timeout_900.py tests/unit/test_trusted_oracle.py tests/unit/test_audited_pilot_unit.py tests/unit/test_stage5_p1_approval.py tests/unit/test_stage5_revised_selection.py tests/unit/test_stage5_official_selection.py tests/unit/test_stage5_problem1_review.py tests/unit/test_stage5_noise_policy.py tests/unit/test_stage5_problem3_noise_preflight.py tests/integration/test_c_subject_evidence.py::test_build_resolve_and_oracle tests/integration/test_c_subject_evidence.py::test_execution_errors_never_become_labels tests/integration/test_stage4_timeout_protocol.py::test_original_c_term_deadline_and_kill_grace
```

**Result: 234 passed, 0 failed, 0 skipped.** A final audit-only assertion then checked the frozen C subject bindings. The post-assertion command was `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:. .venv/bin/python -m pytest -q --tb=short -p no:cacheprovider tests/unit/test_stage5_p2_approval.py tests/unit/test_stage5_revised_timeout_900.py tests/unit/test_stage5_p1_approval.py`: **47 passed, 0 failed, 0 skipped**. The scoped P2 suite separately passed 24/24. Initial development runs exposed a captured-default-policy-path issue in the new approval validator and incompatible synthetic P3 mocks. Both were corrected before the passing runs. Focused synthetic tests cover a QuixBugs call exceeding two seconds, shared-deadline reuse, a short hanging-child outer timeout with terminal receipt and no label, C watchdog and grace, wrong family settings, and historical receipt identity rejection. No test ran a real research benchmark unit.

Before and after this task, the protected `results/stage4`, `results/stage5/g2f600`, and `results/historical` inventories each contained **52,213 files**, with identical sorted path-and-SHA-256 aggregate `3e82a264da045b08e8d737c41f133afd9a854b84b4cf29080aa065217f7ee47d`. The historical 600-second config, subject bindings, earlier 900-second/2-second proposal, revised subject overlay, and P1/P3 approval files kept their pre-change hashes. The current experimental source identity changed from `3e413ca60666d06cfb8fad2d421f34c883b2dd419566250663d3b0e6f8fd7112` to `c6dd5cd6d7a23f93d7bca6554ea7791775b10a9159e54a18307ec42057f36140` because the revised launch gate now checks scoped P2 approval; historical receipts retain their saved identities. The original P1 selection rules and P3 noise-injection policy were not edited. Numerous unrelated tracked and untracked working-tree changes existed before this task and were left intact. The old Problem 2 verification document remains a historical pre-approval review snapshot; this report records the later scoped approval.

## Combined launch remains closed

`src/string_isonoise/stage5/noise_policy.py:require_approved_preflight` now checks valid P1, P2 and P3 scoped approvals, then separately requires `docs/protocol-records/stage5-revised-protocol-approval.json`. That combined record is absent. The revised output namespace is also absent, so no complete frozen revised plan, revised noise manifests, independently checked noise preflight, or other preparation package is available. This P2 record does not create any of them. The next work is to prepare and independently verify the complete revised package under the existing protocol, then seek a separate researcher decision on the combined, hash-bound Stage 5 launch. No revised pilot was started, resumed or rerun.

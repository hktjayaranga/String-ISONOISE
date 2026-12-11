# Stage 5 Problem 3 — noise-rate analysis policy

Version: `stage5-noise-rate-analysis-v1`  
Status: **APPROVED_RESEARCHER (P3.1–P3.7 only)**

The researcher explicitly approved P3.1–P3.7 and diagnostic checksum ranking sensitivity in a direct message in this chat. The scoped record is `docs/protocol-records/stage5-problem3-policy-approval.json`. This approval does not approve Problem 1, Problem 2, or launch of a revised pilot. No signature, historical approval timestamp, or cryptographic authentication is claimed.

## P3.1 — Frozen evidence

Preserve the development allocation, clean selected-learning evidence, historical manifests, requested rates, seeds and 25 N/D pairs. Reserved-final subjects remain excluded. Do not regenerate, pad, duplicate or relabel evidence to improve rate fidelity. Existing injection remains `max(1, round(requested_rate * eligible_count))`, with Python ties-to-even rounding and sampling without replacement. Protect the initial failing input and every input serializing to `fmin`.

## P3.2 — Two explicit denominators

Every subject/run/requested-rate/seed record retains the requested rate, expected and observed flip counts, eligible and total training counts, both exact fractions, both realized percentages and percentage-point errors, evidence and manifest identities, derived seed, verification status and policy digest. Eligible labels are the primary intensity denominator. The full clean training set is a separate secondary denominator. Unknown observations are null and unverifiable, never zero. Saved preparation assignments are not completed experimental outcomes.

## P3.3 — Exact level classification

Classify each bound evidence run using distinct rational flip-count/eligible-count values: THREE_DISTINCT_REALIZED_LEVELS, TWO_DISTINCT_REALIZED_LEVELS, ONE_REALIZED_LEVEL or UNVERIFIABLE. Display rounding cannot affect equality. No minimum of 20 labels and no error tolerance is introduced. Equal rates do not imply identical selected inputs; retain every nominal-rate/seed manifest identity.

## P3.4 — Primary noise-intensity interpretation

Only verified runs with three distinct realized levels support the approved primary analysis of increasing noise intensity. Report actual rates, including rounding differences. Current evidence identifies seven subjects: two Codeflaws, three IntroClass syllables and two QuixBugs. The exact canonical identities are listed below and derived in the diagnostic sidecar; classification logic uses verified counts, not benchmark family.

## P3.5 — Separate collapsed-rate interpretation

Retain collapsed runs in a separate small-label-pool analysis. Current evidence identifies five IntroClass checksum subjects, each with four eligible labels and one flip (25%) at every nominal rate. Preserve all nominal conditions and input identities. Do not interpret variation between these conditions as a response to increasing noise dose. Two-level runs would likewise require separate interpretation rather than silent exclusion.

## P3.6 — Reconciliation with Problem 1

**N/D selection remains all 12 frozen development subjects and all 36 subject/requested-rate groups.** Preserve the 90% individual and common completion requirements, complete group coverage, exact matched intersection, equal subject/equal requested-rate/mean seed aggregation, F1 ranking, exact 0.01 near-tie window, actual-query secondary criterion and INCONCLUSIVE rules. This is selection over the frozen nominal-rate design; repeated 25% conditions are not proof of distinct physical intensities. The seven-subject analysis is not a replacement N/D selection population. Problem 1 itself remains proposed pending approval; no conflicting approved amendment was found.

## P3.7 — Approval and execution boundary

The scoped P3 approval is recorded at `docs/protocol-records/stage5-problem3-policy-approval.json`. It uses the existing `approved_by: researcher` and nonempty `statement` convention, binds this document and machine policy to the frozen development allocation and historical preparation evidence, and expressly covers P3.1–P3.7 plus diagnostic checksum ranking sensitivity. Local hashes establish consistency with reviewed files, not cryptographic proof of authorship.

The separate full revised-experiment authorization location remains `docs/protocol-records/stage5-revised-protocol-approval.json`. It is deliberately absent until separate authorization covers all remaining scientific policies. A valid full record requires:

- `status: APPROVED_REVISED_STAGE5_PROTOCOL`;
- scopes, in order: `noise_rate_policy_v1`, `revised_selection_policy`, `benchmark_timeout_900`;
- exact `bindings` returned by `noise_policy.approval_bindings`: hashes of the complete revised plan, noise index, derived sidecar, this document, machine policy, the scoped P3 record, selection and timeout policies, subject overrides, preflight/planner source and current scientific source identity.

Changing any bound input invalidates the corresponding approval. The P3-only record never authorizes the other pending scientific policies or experimental execution. No function creates a full approval automatically.

## Supplementary checksum influence on N/D rankings — diagnostic only

The five checksum subjects remain in every official N/D eligibility, matched-case, weighting, near-tie and selection calculation. A separate diagnostic may recompute balanced detection F1 after removing their cases **from the same already validated common-case set** and display rank changes. It may not replace the official ranking, choose N/D, redefine eligible configurations or weaken the required 36-group coverage. Repeat the diagnostic on new audited revised-pilot evidence if such evidence is ever collected.

Read-only historical 600-second evidence provides a limited feasibility check. Eight individually eligible configurations shared 98 cases from 35 of 36 required groups. Excluding the 45 checksum cases leaves 53 common cases from 20 of the 21 non-checksum groups. Both populations lack `quixbugs:longest_common_subsequence` at requested rate 0.20, so **neither has a valid revised-policy N/D ranking**. The following score order is exploratory partial-coverage sensitivity only; each score applies equal subject/requested-rate/seed weighting to the represented groups and is not a candidate decision.

| Exploratory rank | All 12 nominal subjects: N/D, F1 | Seven non-checksum subjects: N/D, F1 |
|---:|---|---|
| 1 | 10/7, 0.625826017 | 10/7, 0.781839310 |
| 2 | 10/2, 0.599997562 | 10/2, 0.721688943 |
| 3 | 10/0, 0.553448621 | 10/0, 0.655118270 |
| 4 | 15/14, 0.437399268 | 15/14, 0.511732078 |
| 5 | 10/9, 0.437009063 | 10/9, 0.511063155 |
| 6 | 20/19, 0.393554132 | 20/19, 0.436568989 |
| 7 | 25/24, 0.369333049 | 30/29, 0.395498035 |
| 8 | 30/29, 0.323299780 | 25/24, 0.395047131 |

The checksum cases change these exploratory scores and exchange the bottom two rank positions. The historical plan, scientific audit and noise preflight SHA-256 values are respectively `9495d2a8095b3af669231b43c6b817df6bd1540bdb75d5d184335ccc44bdc49e`, `c288cf60cc24c22ce4bd37a8d9cb6fc0a2c96c90acd4d1a7aafc3c41a2a6d208`, and `94debfdef5798dd3999210e8b18ad4bf9ec94359e7fabb19c4195b085e503c8c`. Original receipts were reverified read-only for this calculation. It does not predict rankings under the unrun 900-second protocol.

## Workflow and independent checks

There is no complete revised campaign CLI. The existing `revised_timeout_900.run_revised_unit` helper delegates to `runner.run_unit` and the audited supervisor. P3 checks execute before launch, before supervisor output creation, and at direct worker entry. The official selection loader and revised scientific receipt adapter also require the approved preflight. All use fixed package locations and reopen evidence; no caller-supplied validation flag authorizes execution.

A future authorized preparation must freeze the full revised plan in its existing output namespace and place byte-identical copies of the verified saved assignments under `noise-manifests` with unchanged manifest filenames/content. It must write the complete noise index and a derived `noise-rate-preflight.json`. The read-only command `python -m tools.stage5.preflight_noise_policy --output <new-sidecar>` prepares that sidecar from existing inputs, and refuses overwrite. It does not generate/copy manifests or execute units. The historical diagnostic option is `--historical-proposal`; its result cannot authorize revised execution.

The independent P3 audit shares frozen evidence/manifest validation with the existing read-only preflight but separately reconstructs arithmetic, grouping and every derived record field. The existing scientific-unit and selection audits remain required. A fresh full preflight is deliberately rechecked at entry boundaries; preparation is outside the unit budget and worker-entry checking shares the existing finite unit budget. Timeout values and process cleanup are unchanged.

## Limitations and remaining decisions

The seven-subject primary population has family counts 2/3/2 and represents fewer related problem groups than independent subject variants. This policy does not freeze a new statistical weighting or inference procedure for that population. The five checksum subjects retain repeated intensities in N/D selection, as explicitly approved. Any future change to weights, population, fidelity tolerance or evidence generation needs separate approval. No performance conclusion follows from these manifests.

P3.1–P3.7 are approved. The remaining selection/timeout/full-workflow decisions and the complete revised evidence package still require their own authorization before execution.

## Verified current subject groups

| Canonical subject | Eligible | Exact flip counts at 5/10/20% | Approved interpretation |
|---|---:|---|---|
| codeflaws:281-A-bug-18132658-18132720 | 26 | [1, 3, 5] | primary intensity |
| codeflaws:41-C-bug-10643130-10643148 | 189 | [9, 19, 38] | primary intensity |
| introclass:checksum/08c7ea4ac39aa6a5ab206393bb4412de9d2c365ecdda9c1b391be963c1811014ed23d2722d7433b8e8a95305eee314d39da4950f31e01f9147f90af91a5c433a/010 | 4 | [1, 1, 1] | small-label-pool secondary |
| introclass:checksum/08c7ea4ac39aa6a5ab206393bb4412de9d2c365ecdda9c1b391be963c1811014ed23d2722d7433b8e8a95305eee314d39da4950f31e01f9147f90af91a5c433a/011 | 4 | [1, 1, 1] | small-label-pool secondary |
| introclass:checksum/08c7ea4ac39aa6a5ab206393bb4412de9d2c365ecdda9c1b391be963c1811014ed23d2722d7433b8e8a95305eee314d39da4950f31e01f9147f90af91a5c433a/013 | 4 | [1, 1, 1] | small-label-pool secondary |
| introclass:checksum/d5cc7acaad4f01271abd8e5e7aecd52ad0fd82b2ea0c14dec8df934c2339b522dd2ed9549605a6405048bcbd89256e7ec818001899fecaa1ec147265783608f9/001 | 4 | [1, 1, 1] | small-label-pool secondary |
| introclass:checksum/d5cc7acaad4f01271abd8e5e7aecd52ad0fd82b2ea0c14dec8df934c2339b522dd2ed9549605a6405048bcbd89256e7ec818001899fecaa1ec147265783608f9/002 | 4 | [1, 1, 1] | small-label-pool secondary |
| introclass:syllables/0cea42f9680f35f5a84c724c396d4d588b65c303453f9585562f2e2af8db74f5096a83a70b17c5126538222b111a0795a34e9fb6db95d62d771d01592abe3ff6/000 | 23 | [1, 2, 5] | primary intensity |
| introclass:syllables/0cea42f9680f35f5a84c724c396d4d588b65c303453f9585562f2e2af8db74f5096a83a70b17c5126538222b111a0795a34e9fb6db95d62d771d01592abe3ff6/001 | 23 | [1, 2, 5] | primary intensity |
| introclass:syllables/0cea42f9680f35f5a84c724c396d4d588b65c303453f9585562f2e2af8db74f5096a83a70b17c5126538222b111a0795a34e9fb6db95d62d771d01592abe3ff6/002 | 23 | [1, 2, 5] | primary intensity |
| quixbugs:lcs_length | 165 | [8, 16, 33] | primary intensity |
| quixbugs:longest_common_subsequence | 102 | [5, 10, 20] | primary intensity |

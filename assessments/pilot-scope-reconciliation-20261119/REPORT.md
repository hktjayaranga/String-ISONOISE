# Pilot qualification and scope reconciliation

RETROSPECTIVE_ELIGIBLE_DEVELOPMENT_SENSITIVITY_NOT_PARAMETER_FREEZE

**Decision: REVISED PILOT REQUIRED**

Eligible-only sensitivity changes the approved-rule winner; it cannot replace a prospective freeze. Final allocation also contains exposed development identities.

| Exact historical subject | Current status | Exact reason |
|---|---|---|
| `codeflaws:281-A-bug-18132658-18132720` | EXCLUDED | EXCLUDED_INSUFFICIENT_EVIDENCE: Held-out class support missing |
| `codeflaws:41-C-bug-10643130-10643148` | QUALIFIED | ALL_FROZEN_ELIGIBILITY_CONDITIONS_EVIDENCED: Recorded fixed-evidence eligibility; not universal native-workflow safety |
| `introclass:checksum/08c7ea4ac39aa6a5ab206393bb4412de9d2c365ecdda9c1b391be963c1811014ed23d2722d7433b8e8a95305eee314d39da4950f31e01f9147f90af91a5c433a/010` | EXCLUDED | REQUIRED_BLANK_QUERY_UNINITIALIZED_STATE: Confirmed source defect on required blank query |
| `introclass:checksum/08c7ea4ac39aa6a5ab206393bb4412de9d2c365ecdda9c1b391be963c1811014ed23d2722d7433b8e8a95305eee314d39da4950f31e01f9147f90af91a5c433a/011` | EXCLUDED | REQUIRED_BLANK_QUERY_UNINITIALIZED_STATE: Confirmed source defect on required blank query |
| `introclass:checksum/08c7ea4ac39aa6a5ab206393bb4412de9d2c365ecdda9c1b391be963c1811014ed23d2722d7433b8e8a95305eee314d39da4950f31e01f9147f90af91a5c433a/013` | EXCLUDED | REQUIRED_BLANK_QUERY_UNINITIALIZED_STATE: Confirmed source defect on required blank query |
| `introclass:checksum/d5cc7acaad4f01271abd8e5e7aecd52ad0fd82b2ea0c14dec8df934c2339b522dd2ed9549605a6405048bcbd89256e7ec818001899fecaa1ec147265783608f9/001` | EXCLUDED | REQUIRED_BLANK_QUERY_UNINITIALIZED_STATE: Confirmed source defect on required blank query |
| `introclass:checksum/d5cc7acaad4f01271abd8e5e7aecd52ad0fd82b2ea0c14dec8df934c2339b522dd2ed9549605a6405048bcbd89256e7ec818001899fecaa1ec147265783608f9/002` | EXCLUDED | REQUIRED_BLANK_QUERY_UNINITIALIZED_STATE: Confirmed source defect on required blank query |
| `introclass:syllables/0cea42f9680f35f5a84c724c396d4d588b65c303453f9585562f2e2af8db74f5096a83a70b17c5126538222b111a0795a34e9fb6db95d62d771d01592abe3ff6/000` | QUALIFIED | ALL_FROZEN_ELIGIBILITY_CONDITIONS_EVIDENCED: Recorded fixed-evidence eligibility; not universal native-workflow safety |
| `introclass:syllables/0cea42f9680f35f5a84c724c396d4d588b65c303453f9585562f2e2af8db74f5096a83a70b17c5126538222b111a0795a34e9fb6db95d62d771d01592abe3ff6/001` | QUALIFIED | ALL_FROZEN_ELIGIBILITY_CONDITIONS_EVIDENCED: Recorded fixed-evidence eligibility; not universal native-workflow safety |
| `introclass:syllables/0cea42f9680f35f5a84c724c396d4d588b65c303453f9585562f2e2af8db74f5096a83a70b17c5126538222b111a0795a34e9fb6db95d62d771d01592abe3ff6/002` | QUALIFIED | ALL_FROZEN_ELIGIBILITY_CONDITIONS_EVIDENCED: Recorded fixed-evidence eligibility; not universal native-workflow safety |
| `quixbugs:lcs_length` | QUALIFIED | ALL_FROZEN_ELIGIBILITY_CONDITIONS_EVIDENCED: Recorded fixed-evidence eligibility; not universal native-workflow safety |
| `quixbugs:longest_common_subsequence` | QUALIFIED | ALL_FROZEN_ELIGIBILITY_CONDITIONS_EVIDENCED: Recorded fixed-evidence eligibility; not universal native-workflow safety |

Counts: {'historical': 12, 'qualified': 6, 'excluded': 6}

## Retrospective sensitivity (not a new selection)

Historical: {'D': 22, 'N': 30}; eligible-only: {'N': 10, 'D': 7}.

| N | D | Eligible-only F1 | Actual queries |
|---|---|---|---|
| 10 | 7 | 0.7949236636 | 11.7962962963 |
| 30 | 15 | 0.7773978856 | 12.5000000000 |
| 25 | 12 | 0.7746753062 | 12.5185185185 |
| 20 | 10 | 0.7743690417 | 12.7407407407 |
| 15 | 7 | 0.7725626605 | 12.9259259259 |
| 10 | 5 | 0.7700389782 | 12.8333333333 |
| 20 | 5 | 0.7475825328 | 13.5925925926 |
| 30 | 7 | 0.7465921437 | 13.3888888889 |
| 25 | 6 | 0.7446892850 | 13.2962962963 |
| 15 | 3 | 0.7428528075 | 13.8148148148 |
| 10 | 2 | 0.7380164666 | 13.8888888889 |
| 15 | 11 | 0.7344755111 | 11.3888888889 |
| 25 | 18 | 0.7301762072 | 11.7592592593 |
| 30 | 22 | 0.7242201627 | 11.2777777778 |
| 15 | 0 | 0.6803526254 | 14.3333333333 |
| 30 | 0 | 0.6801752691 | 14.3333333333 |
| 20 | 15 | 0.6776544875 | 11.4814814815 |
| 25 | 0 | 0.6748673790 | 14.5185185185 |
| 10 | 0 | 0.6733206198 | 14.3518518519 |
| 20 | 0 | 0.6542724047 | 14.4444444444 |
| 15 | 14 | 0.5335270677 | 10.4629629630 |
| 10 | 9 | 0.4954009639 | 10.4814814815 |
| 20 | 19 | 0.4519205834 | 9.9629629630 |
| 25 | 24 | 0.4125647579 | 9.7037037037 |
| 30 | 29 | 0.4088273039 | 9.1481481481 |

## Scope, leakage and timeouts

Fixed Grammar2Fix evidence, char-(1,2)+length Decision Trees; detection-oracle recovery only

Latest canonical fixed-evidence decisions plus later 95-subject preparation metadata; native online RQ1 qualification is a different contract

Verification: {'units': 2700, 'receipt_artifacts': 32400, 'final_outcomes_read': 0, 'scientific_source_identity': 'a14e42ca6dffc19abd9e537642ba1c6daa6fb99fea24b66aa14824e9a170567d', 'trial_level_replay': False, 'source_executions': 0}

Historical allocation overlap: []; recorded group flags: 0; conservative related-source/task flags: 57 (pairs in JSON).

Later proposed 95-subject final cohort overlaps development:
- `codeflaws:41-C-bug-10643130-10643148`
- `introclass:syllables/0cea42f9680f35f5a84c724c396d4d588b65c303453f9585562f2e2af8db74f5096a83a70b17c5126538222b111a0795a34e9fb6db95d62d771d01592abe3ff6/000`
- `introclass:syllables/0cea42f9680f35f5a84c724c396d4d588b65c303453f9585562f2e2af8db74f5096a83a70b17c5126538222b111a0795a34e9fb6db95d62d771d01592abe3ff6/001`
- `introclass:syllables/0cea42f9680f35f5a84c724c396d4d588b65c303453f9585562f2e2af8db74f5096a83a70b17c5126538222b111a0795a34e9fb6db95d62d771d01592abe3ff6/002`
- `quixbugs:lcs_length`
- `quixbugs:longest_common_subsequence`

Related-subject metadata flags: 66; full pairs are in JSON. These are review flags, not proof of outcome leakage.

Historical methodology: 600 seconds. Revised campaign: approved 900-second policy, verified in all 2,700 receipts. No timeout histories were pooled.

## Remaining decisions

- Review prospective confirmation/pilot scope; do not adopt the retrospective winner automatically
- Remove or explicitly reclassify development-exposed identities and review related groups in the proposed final cohort
- Bind new development seeds, completion rule, budgets and freeze before final outcomes

Smallest suggested revised cohort (development only):

- `codeflaws:41-C-bug-10643130-10643148`
- `introclass:syllables/0cea42f9680f35f5a84c724c396d4d588b65c303453f9585562f2e2af8db74f5096a83a70b17c5126538222b111a0795a34e9fb6db95d62d771d01592abe3ff6/000`
- `quixbugs:lcs_length`

## Limits and preservation

- Qualified means recorded fixed-evidence eligibility, not fresh execution or universal source safety
- Only three base seeds and six subjects (including related versions) remain
- No complete Grammar2Fix DFA recovery or per-trial learning replay is claimed

All read inputs rehashed unchanged before return; checker writes stdout only

No freeze, eligibility decision or execution authorization is created. Exact input hashes and pair-level metadata are in the companion JSON.

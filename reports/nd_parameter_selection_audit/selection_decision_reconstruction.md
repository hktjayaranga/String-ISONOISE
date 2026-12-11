# Reconstructing the selection decision

## Chronology and authority

The 600-second uncapped pilot was prospectively specified in `docs/STAGE5_G2F600_PILOT_PROPOSAL.md:7-23`: 25 pairs, 108 cases each, union-suspicious detection F1, all 108 required, 0.01 absolute near-tie, then fewer actual SISON queries. Its observed 2,571 completed, 81 oracle timeouts and 48 unit timeouts led to a provisional N10/D0 under its strict completeness rule; it is not the later selection (`docs/STAGE5_REVISED_PARAMETER_SELECTION_POLICY.md:5-7`).

The researcher subsequently approved a revised rule in `docs/protocol-records/stage5-problem1-selection-approval.json`, bound by SHA-256 to `config/stage5_revised_selection_policy.yaml` and the allocation. The document describes the revised 900-second run as future and the historical feasibility analysis as already observed (`docs/STAGE5_REVISED_PARAMETER_SELECTION_POLICY.md:26-46`). Thus the revision was informed by the earlier pilot's failure pattern. It was intended to be fixed before the separate revised run; independent authenticated approval timestamps establishing precise ordering are **NOT VERIFIED**. The revised receipts span 2026-10-25 09:32:13 to 2026-10-28 14:35:06 UTC; saved independent scientific audit completed 2026-10-29 15:28 UTC. The researcher freeze approval explicitly references the selection report and caveats (`docs/protocol-records/stage5-revised-development-parameter-freeze-approval.json`), establishing a post-selection acceptance, not an independent preregistration timestamp.

## Applicable rule

`config/stage5_revised_selection_policy.yaml:3-16` and `docs/STAGE5_REVISED_PARAMETER_SELECTION_POLICY.md:11-18`: ≥ceil(0.9×108)=98 verified completions per configuration and at least one in all 36 subject/rate groups; all eligible candidates must share ≥98 identical subject/rate/seed cases and all 36 groups; matching manifest digests must agree. Mean seed metrics within subject/rate, then equal requested rates within each subject, then equal subjects. Rank detection F1 on common cases. All candidates within 0.01 of best are near-ties; choose fewest balanced actual SISON queries; exact query tie or insufficient evidence is inconclusive. No minimum recall, precision, correction score or runtime constraint. Runtime does not determine the winner. Query count is a secondary effort objective, not confirmations per query. The 95% and family-weighted variants are sensitivity analyses. Selection script `tools/stage5/revised_selection.py:222-260` implements matched weighting; exact rational decision handling is documented in policy lines 17–18.

## Independent reconstruction

`recalculate.py` reads every planned unit, validates receipt hashes, case settings, successful outcomes, noise digests and common case keys; recomputes detection sets from `trace.json` against `noise-manifests/*.json`. All 25 pairs have 108 matched completed units, all 36 groups and no duplicate case keys; all qualify under 90% and 95% counts. The independent arithmetic reproduces every stored precision/recall/F1 to at most 5.56e-17. Full table and F1 rank: `all_configurations_verified.csv`.

| Pair N/D | F1 rank | Detection F1 | Actual queries/case | Decision |
|---|---:|---:|---:|---|
| 30/22 | 1 | 0.6358534676065858 | 6.138888888888889 | selected; fewest queries among near-ties |
| 10/7 | 2 | 0.6289550299365372 | 6.453703703703703 | within 0.01 |
| 20/10 | 3 | 0.6275621987180341 | 7.444444444444445 | within 0.01 |
| 20/15 | 4 | 0.6258759974602242 | 6.2592592592592595 | within 0.01 |

The script uses floating values for the independent near-tie demonstration; these four are separated from the 0.01 boundary by more than floating precision, so this cannot alter the outcome here. The official selector uses exact rational handling. Independent winner: **N30/D22**, consistent with the hash-bound freeze. It is both F1 leader and the query-minimizing near-tie candidate. No claim that the 0.01 window is scientifically optimal follows from its approval.

## Freeze and final usage

`results/stage5/g2f600/revised-benchmark-timeout-pilot/development-parameter-freeze.json` SHA-256 `a86b93ad058f921ac76dd5180d1427239eecdceefd0d67f60a1288eba465dc55`; it binds source identity `a14e42ca6dffc19abd9e537642ba1c6daa6fb99fea24b66aa14824e9a170567d`, report SHA `030dfa79f9bd9ba15c80d76ae0851d46bd646b77ace22b7c60e6a59620c704db`, policy SHA `357374fddaa7540247d2bdac338da0eb84e563eda08c6231f8c3cb5b02c8ead1`, allocation and approvals. This source identity is not shown to equal Git HEAD. The approved 44-subject reserved preparation protocol binds N30/D22; the later 95-subject `assessments/final-experiment-95-v1-20261106/unit_manifest_8550_PENDING.json` lists N30/D22 for all 8,550 planned keys. We did not inspect every final execution receipt or establish all execution dates; therefore full subsequent usage consistency and freeze-before-every-independent-evaluation remain **NOT VERIFIED**. Do not infer authorization from the pending manifest alone.

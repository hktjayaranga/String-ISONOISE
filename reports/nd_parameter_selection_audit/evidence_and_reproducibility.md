# Evidence, reproducibility and outstanding checks

Audit 2026-12-03, Asia/Colombo. `git rev-parse HEAD`: c49b850d8c4390c65fc3d246d1930bd4afb90867. At start `git status --short` contained 349 entries; numerous research files and results are modified/untracked. HEAD is not a complete representation of the evidence. `git log` shows HEAD 2026-10-10, preceding revised receipts; no claim that HEAD is the executed source. No existing research artifact was intentionally modified and no experiment was started, stopped or rerun. No global before/after checksum inventory was made, so that statement is based on actions performed, not a complete filesystem integrity proof.

## Sources

- `docs/STAGE5_G2F600_PILOT_PROPOSAL.md:7-23`: earlier 600-second grid and rule.
- `docs/STAGE5_REVISED_PARAMETER_SELECTION_POLICY.md:5-18,26-40`: historical outcomes, approved revised rule, diagnostic comparison, limitations.
- `config/stage5_revised_selection_policy.yaml:3-17`, SHA-256 `357374fddaa7540247d2bdac338da0eb84e563eda08c6231f8c3cb5b02c8ead1`; `docs/protocol-records/stage5-problem1-selection-approval.json`: rule and researcher-scoped approval.
- `config/subjects_stage5_g2f600_pilot.yaml`: pilot/final allocation, subject identities and Stage 4 evidence bindings. Pilot set equals the experiment plan's subject keys and has no exact identity overlap with its 44 reserved subjects; underlying relatedness and later 95-subject overlap not fully checked.
- `results/stage5/g2f600/revised-benchmark-timeout-pilot/experiment-plan.json`, `raw/<unit_id>/{settings.json,receipt.json,result.json,trace.json,confirmed_noise.json,random_selected.json}`, and receipt-linked `noise-manifests/*.json`: 2,700 raw units; one example is unit `71b9fa3bc539a122e0ad1b9a7796bb194e15243249ef948b734b626ad4396f2b` and manifest `9e70f20253fa7a26eb61824589ea1b4587e0c0955c762f9ba274475d456f312d.json`.
- Same directory `selection-report.json`, SHA `030dfa79f9bd9ba15c80d76ae0851d46bd646b77ace22b7c60e6a59620c704db`, and `scientific-audit.json`: matched summary and prior saved audit.
- Same directory `development-parameter-freeze.json`, SHA `a86b93ad058f921ac76dd5180d1427239eecdceefd0d67f60a1288eba465dc55`; `docs/protocol-records/stage5-revised-development-parameter-freeze-approval.json`: post-report freeze and explicit caveats.
- `src/string_isonoise/core/disagreement.py:21-35`, `algorithm.py:61-104`, `mutation.py:8-50`, `trusted_set.py:7-20`; `src/string_isonoise/experiment/noise_injection.py:8-18`; `src/string_isonoise/evaluation/detection_metrics.py:4-17,27-33`, `query_metrics.py:1-8`: working-tree mechanisms. Source identity binding to exact working tree not independently checked.
- `tools/stage5/revised_selection.py:222-260`; exact rational comparison and rules documented `docs/STAGE5_REVISED_PARAMETER_SELECTION_POLICY.md:13-18`.
- `/home/thilina-jayaranga/Documents/ISONOISE/Experiments/ISONOISE.py:177-205,426-440`; [original ISONOISE paper](https://arxiv.org/pdf/2506.13273), Algorithms 1–2 and §IV-C: original numeric mechanism and parameters. Its pilot threshold selection detail is not reported there.
- `docs/protocol-records/stage5-revised-reserved-final-protocol-approval.json`, `assessments/final-experiment-95-v1-20261106/unit_manifest_8550_PENDING.json`: final design bindings; every 95-subject manifest row specifies N30/D22, but this is not a complete receipt audit or proof of protocol precedence.

## Reproduction

From repository root: `python3 reports/nd_parameter_selection_audit/recalculate.py`. It reads the frozen plan and 2,700 unit outputs, checks receipt artifact and manifest SHA-256, plan keys, outcome, result metric and query agreement, common manifests; recomputes set metrics, candidate means and leave-one-out sensitivity; writes only `all_configurations_verified.csv` and emits a textual diagnostic. Audit run captured the output as `recalculation_output.txt`. The CSV's `valid_checked` is restricted to those specified checks and does not mean an independent model fit or trust-oracle revalidation. The script compares independently recomputed floating metrics to the saved official report and uses a tiny tolerance for its diagnostic near-tie decision; the actual decision is well away from the boundary. It does not calculate a bootstrap or pretend correlated subjects are independent.

## Missing or conflicting evidence

Authenticated time of original and revised approvals, exact freeze-before-all-final-execution chronology, exact experiment source bytes versus current working tree, all final execution settings/receipt hashes, and all 95-subject cohort overlap are not verified. Outcome-informed historical amendment is documented, but cannot alone establish improper cherry-picking. The related-variant selection and fixed clean gates limit independence and external validity. Previous audit conclusions were checked against raw records rather than accepted as authority. See the other reports for interpretation.

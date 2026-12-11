# Approved uncapped Stage 5 development pilot

The current researcher instruction authorizes removing the maximum relabelling budget B and replacing the earlier capped pilot. The researcher explicitly clarified that the required experiment has **2,700 units**, resolving the obsolete references to 756. This authorization is recorded at preparation time, not assigned an invented earlier approval date.

Original ISONOISE Section IV-C distinguishes the initial LEARN2FIX 20-label learning limit from additional uncapped ISONOISE relabelling ([paper](https://arxiv.org/pdf/2506.13273)). The local original correction-loop source corroborates this. Grammar2Fix's initial clean-evidence learning and String-ISONOISE relabelling remain distinct. The former project proposal's budget restriction is superseded by the current explicit revision.

| N | D candidates |
|---|---|
| 10 | 0, 2, 5, 7, 9 |
| 15 | 0, 3, 7, 11, 14 |
| 20 | 0, 5, 10, 15, 19 |
| 25 | 0, 6, 12, 18, 24 |
| 30 | 0, 7, 15, 22, 29 |

All 25 pairs satisfy 0 ≤ D < N; suspiciousness uses score > D. Each pair has 12 development subjects × three requested noise rates (0.05, 0.10, 0.20) × three seeds (101, 202, 303), or 108 units. The 44 clean-accepted reserved-final subjects are excluded. Related development groups: seven.

The frozen Decision Tree, features, mutations, noise injection, initial and structural trusted inputs remain unchanged. The correction loop stops naturally after a pass without confirmed corrections. A verified-label cache prevents duplicate trusted queries. QR counts actual new trusted calls; it is not capped. Random runs after SISON and samples exactly QR distinct inputs from the same eligible pool with its reproducible stream. Zero SISON queries means zero Random queries. NC retains noisy labels; FULL uses the clean-label reference and is not a free human intervention.

The primary predicted set is union_suspicious. Selection uses arithmetic mean detection F1 over a complete balanced 108-unit grid. Any unsuccessful required unit makes a candidate ineligible. Candidates within absolute F1 0.01 of the best eligible mean are compared by minimum mean actual SISON queries. An unresolved tie requires researcher resolution. Equal-weight related-group means are descriptive sensitivity analysis only.

Whole-unit timeout: 600 seconds. Individual oracle watchdog: 2 seconds. C termination grace: 2 seconds. These safeguards are not query budgets. Failed executions never become Pass/Fail labels. No timeout, grid, seed or selection-policy change is permitted after execution begins.

Noise uses the existing max(1, round(rate × eligible count)) rule. Five four-input pools realize one flip (25%) for every requested rate. No subject is excluded because its rates coincide. Every configuration shares the same noise instance for a given subject/rate/seed.

Frozen machine records: `results/stage5/g2f600/pilot-proposal.json`, `uncapped-pilot-preparation/protocol-receipt.json`, `experiment-plan.json` and `noise-preflight.json`. Main output: `uncapped-pilot-experiment`; smoke: `uncapped-pilot-smoke`. Old capped outputs are removed and cannot be resumed as this protocol. Stage 4, clean screening and allocation are preserved. Stage 6 and RQ1 are not authorized.

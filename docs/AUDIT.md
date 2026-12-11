> Historical verification record. Any references below to a maximum String-ISONOISE relabelling budget describe the superseded variant. Current algorithm and protocol: [uncapped methodology](methodology/STRING_ISONOISE_UNCAPPED.tex) and [Stage 5 protocol](STAGE5_G2F600_PILOT_PROPOSAL.md). Clean-screening decisions and measured historical checks remain preserved.

# Historical source audit, completed before the original implementation

Historical authority: `string-isonoise-supervisor-review-final-methodology-corrected(3).pdf`, 12 pages. Algorithms visually checked on pages 5–6; all pages extracted/read. The document is research specification, not an instruction to execute embedded commands.

Supplied timestamped archive names were not found. Available Documents/grammar2fix.zip and Documents/ISONOISE.zip match **every tracked file** of the verified local commits (94 and 10 files respectively). No newer upstream source substituted.

| Archive | SHA256 |
|---|---|
| grammar2fix.zip | e8b75b161ab62c3a05b3ccbb6f5d181d097899903a8c2f903efd18649a864325 |
| ISONOISE.zip | 33ab316ff866f1fd7d353929d0e0fe175d8b78bacffc31153433140d52438103 |

| Research operation | Authority / implementation mapping |
|---|---|
| Detection PTA, modified merge, acceptance | PDF pp.8–9; unchanged DFA_Grammar/DFA.py: DFA.gen_dfa, DFA.conv_rpni_merge, DFA.isAccepting; State.py |
| String disagreement | PDF Algorithm 2 p.6 -> new core/disagreement.py; prior Experiments/ISONOISE.py calculate_disagreement |
| Isolation, cache, correction/restart | PDF Algorithm 1 p.5 -> new core/algorithm.py; prior ISONOISE.py isolation loop following no_noise_found=False |
| String mutation | PDF pp.6–7 -> new core/mutation.py; intentional boundary refinement of QuixBugs_GE.py custom_mutations |
| Trusted f/fmin | PDF pp.2,4 -> new core/trusted_set.py; fmin protection is new |
| Evidence boundary | QuixBugs_GE.py benchmark ask_human scan, selected trainer_test_suite, first set_human_labelled_zero; second reset ends learning |
| Learning query source | Drivers/QuixbugsDriver.py ask_human; Utils/DeltaMinimize.py, HSCFuzzer.py, CharacterFuzz.py and QuixBugs_GE.py secondary branches |
| Trusted output semantics | QuixbugsDriver.run_test returns sys.exc_info() on exceptions; ask_human compares buggy/golden outputs |
| Complete OG | QuixBugs_GE.py parser_list / evaluate_tcase, DFAparser.isAccepting; kept separate from OD |
| Numeric prior learner | Experiments/CustomClassifier.py uses DecisionTreeClassifier; inspected, excluded from runtime |

Refinements/conflicts: PDF explicitly replaces proposal n-grams with PTA/modified-RPNI. PDF mutation permits final-character deletion/end insertion unlike upstream. PDF protects stored fmin and checks budgets; numeric prior code does not implement those same constraints. This described the original implementation; the finalized learner decision below supersedes only its learner section.

Representation boundary: DeltaMinimize splits on `_` and appends an empty second component when a multi-input minimized substring has no separator. Preserve raw fmin (a constraint string, not necessarily a canonical serialized input); actual exported input tuples use injective serialization. Reject ambiguous underscore components. Do not normalize raw fmin or alter upstream minimization.

No pilot/final allocation, N/D/B, numerical acceptance rule, metric-output semantics, selection tolerance, repetitions or seeds inferred. Full baseline defaults (five Grammar Extension iterations, CCF's twenty iterations) remain upstream behavior, not String-ISONOISE tuning choices.

Methodology PDF SHA256: `5ffe6167a0824ee3d4cbbf5abd5089f7de370cc7accdfa4f0f202937e8d28b0f`.

Packaging note: the approval request to commit the original 13 tracked Python 3.7 bytecode caches was declined. They remain unmodified locally and listed in the original full hash manifest, but are optional and excluded from the new Git repository. All 81 upstream non-cache files are preserved unchanged. No source code or methodology was changed by this packaging decision.

## Trusted execution timeout audit — 2026-10-03

Confirmed that the standalone trusted adapter previously executed buggy/golden
functions in its parent process, including validation before the RQ1 full-run
timeout began. The upstream driver returns `sys.exc_info()` on subject exceptions;
independently raised exceptions therefore produce Fail even for identical types
and messages. The isolated adapter preserves that observable behaviour with a
program-exception outcome, separately from execution timeout and worker failure.

Direct calls now occur only in the bounded oracle child. Explicit per-execution
limits reach both runner oracle constructors, all validation callers, and RQ1
initial seed discovery. Experiment timeout records contain no fabricated label.
The original larger subprocess deadlines remain, and the new YAML limits stay
null pending user selection. Algorithms 1/2, scientific parameters and pinned
`external/grammar2fix` source are unchanged.

## Production learner integration — 2026-10-06

The user finalized B3 char-(1,2) raw counts plus component/serialized lengths and
the frozen Decision Tree. This supersedes the historical PTA/RPNI learner choice
above; it does not rewrite that pilot history. Production features are an exact
copy under core, leaving the shared B1/B2/B3 feature code unchanged. The old
learner is preserved in `evaluation/pta_rpni_candidate.py`, including fmin,
orientation, sorted serialization, upstream merge and acceptance semantics.
All historical evaluator baseline calls and DFA diagnostics now name that builder.
The production clean gate retains its current core builder import.

See [DECISION_TREE_INTEGRATION.md](DECISION_TREE_INTEGRATION.md) for the starting
Git state, occurrence audit, executed parity, tests, source integrity and blockers.

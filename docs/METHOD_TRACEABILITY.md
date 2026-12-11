# Final-methodology implementation map

Historical algorithm source: supplied 12-page `string-isonoise-supervisor-review-final-methodology-corrected(3).pdf`.
The finalized Decision Tree supersedes the historical learner section. The researcher-authorized uncapped revision additionally removes the former B input/check/outcome; the current editable specification is methodology/STRING_ISONOISE_UNCAPPED.tex.
The complete source audit preceded implementation; see AUDIT.md.

| Specification | Implementation | Verification |
|---|---|---|
| pp.1–2: X, labels, unique evidence, representation | models.py; grammar2fix/serialization.py; evidence_loader.py | evidence/serialization tests |
| pp.2,4: trusted f and stored fmin; exact Gamma | core/context.py, trusted_set.py | protected inputs/seed/arity tests |
| p.5 Algorithm 1 inputs and lines 1–5 | core/algorithm.py: explicit tf, initially empty C/V, zero QR, build OD | trusted-test validation/algorithm/query-accounting tests |
| p.5 lines 6–21 | score only Tgen, strict d>D, TN, descending RS with lexical ties, ON | threshold/protection/ranking tests |
| p.5 lines 22–37 | selective condition, V, explicit HR and QR | candidate/cache/natural-stop tests |
| p.5 lines 38–49 | update one label, append C, rebuild OD, break/restart; ordinary completion | restart/rebuild/no-correction tests |
| p.6 Algorithm 2 | core/disagreement.py: target removal, N usable neighbours, OD pseudo-label, temporary Ti/OT | exact trials/removal/no permanent insertion tests; HR absent from API |
| pp.6–7 mutation | core/mutation.py: 64 chars, uniform Delete/Insert/Shuffle candidate draws, K=1..19 per component, boundaries, 1000 attempts | boundary/redraw/attempt/representation tests |
| Selected production learner | core/detection_features.py and core/detection_oracle.py: Tx-only char-(1,2) raw counts + lengths, frozen Decision Tree | exact parameters, fresh OD/ON/OT, native one-class, fmin independence, saved B3 parity |
| Historical pp.8–9 PTA + modified RPNI | evaluation/pta_rpni_candidate.py and grammar2fix/dfa_adapter.py | preserved upstream comparison; all-Pass, empty-Fail and missing-transition tests |
| p.10 clean validation gate | evaluation/clean_validation.py | overlap/collapse/class-wise tests; gate-before-noise test |
| p.10 RQ1 separation | experiment/rq1.py and full baseline worker | real fixed-f online-noise/repeat integration |
| pp.10–11 controlled recovery | experiment/runner.py and NC/RND/FULL modules | fixed-input-set end-to-end runner fixture |
| pp.11–12 QR and QG | core/algorithm.py; evaluation/query_metrics.py | exact cache-miss queries, query-matched Random tests; primary QG=0 |
| p.12 truth/recorded/prediction separation | minimal core API; separate manifests/validation/provenance | separation tests; no manifest/HR dependency in learner/disagreement |

The implementation explicitly accepts `tf=<f,Fail>`, matching the finalized
Algorithm 1 specification. The invariant `input(tf) == Gamma_G2F.f` is validated
at runtime, together with the Fail label on `tf` and its presence in `T` as Fail.
`Gamma_G2F` retains `f`; trusted inputs are `{input(tf)}` union the stored inputs
whose serialization equals `fmin`.

Implementation choices beyond the final PDF, explicitly requested by the project:

- Stable JSONL/JSON exports and SHA256 input identities.
- Archive/file pinning and isolated legacy imports.
- Python nearest-even rounding for the supplied offline `max(1, round(...))` formula.
- Independent named RNG streams; lexical deterministic training/ranking order.
- RQ1 configurable Bernoulli-first-unique-input cached sampling, separately audited.
- Explicit detection-set semantic options and selection tolerance; no default research choice.
- Full OG JSON graph round-trip for independent evaluation.
- Rejection of validation suites lacking either ground-truth class, since both class
  recalls cannot be assessed; this is reported as a suitability limitation.
- Incomplete/failed pilot units make a candidate ineligible; no silent partial aggregation.

Optional full-OG evidence-replay recovery (PDF pp.11–12) is not implemented; it is
not required for the primary fixed-T recovery or RQ1. No QG replay claims are made.
No attempt was made to repair upstream algorithms, optimize the specified learner,
choose subjects, tune final settings or report method superiority.

Infrastructure timeout protection: `oracle/trusted_oracle.py` bounds each direct
buggy/golden call in a killable spawned process. `runner.py`, `rq1.py`, and `cli.py`
propagate explicitly configured `oracle_execution_timeout_seconds` for fixed-T
validation, SISON/RND trusted relabelling, standalone clean validation, and both
RQ1 discovery/validation paths. Timeouts raise `OracleExecutionTimeout`, never a
label or AlgorithmRun status; failed validation populations are not evaluated.
Existing full-run timeouts and Algorithms 1/2 remain unchanged. Slow buggy/golden,
exception semantics, cleanup, configuration, and path-wiring tests cover this
infrastructure boundary. The pinned Grammar2Fix source is unchanged.

Historical DFA diagnostics and BG/B1/B2/B3 baseline reconstruction explicitly use
`build_pta_rpni_candidate`; classifier-agnostic clean validation and all four
NC/RND/SISON/FULL recovery conditions use the production `build_detection_oracle`.
The selected representation preserves exact whitespace via the evaluated
`ExactCharacterCounts` override. Labels round-trip as repository Pass/Fail strings.
No normalization, TF-IDF, scaling, weights, pruning tuning or classifier selection
is introduced. `f`/`fmin` remain in trusted structural handling; `fmin` is not read
by production training. Complete OG, full Grammar2Fix and RQ1 remain separate.

# Data contracts (schema version 1)

All JSON is UTF-8, with explicit `Pass`/`Fail` strings. Input identities are SHA256
of ASCII-escaped, compact JSON for the ordered component array. They do not depend
on labels, underscore serialization, Python hash seeds or provenance.

## Frozen Grammar2Fix evidence

- `evidence.jsonl`: one record per unique actual input, with `input: [string,...]`,
  `label: "Pass" | "Fail"`, and canonical `id`. Identical duplicate labels can be
  deduplicated; conflicting labels are rejected. The reader validates component
  types, identities and the manifest fingerprint.
- `context.json`: subject, actual trusted `f` array, raw nonempty serialized `fmin`,
  `multiple_inputs`, optional allowed-character restriction, upstream commit,
  benchmark path and identity (Git revision when available and per-subject source
  hashes), run seed and run identifier. The in-memory Gamma contains only f, fmin,
  m and the serialization functions. It does not contain metadata or HR.
- `provenance.jsonl`: input array, consecutive `query_order` beginning at zero,
  stage, branch ID, branch-specific fmin when available, cache-hit marker. The
  zero record is `trusted_seed`, explicitly inserted from the selected trusted f;
  subsequent records represent actual learning calls. Duplicate calls remain here,
  not duplicated in T. Stages: `delta_debugging`, `handling_special_cases`,
  `character_class_finding`, `grammar_extension`; branches: `initial`, `secondary-N`.
- `manifest.json`: schema, `scope: selected_learning_run`, `condition: clean` or
  `online_noisy`, evidence fingerprint, seeds/settings and query/noise accounting.
  The Tclean loader rejects online-noisy exports. Never label such exports Tclean.
- `online_noise.jsonl`: per-learning-call audit with true and returned recorded
  labels, input, query order, cache status, first-input status, whether an error
  was injected now, and whether this returned answer was mistaken. Present for
  clean runs too (zero errors), kept out of Algorithm 1/2 inputs.
- `complete_oracle.json`: schema, `oracle_kind: OG_complete_Grammar2Fix`, arity flag,
  and upstream DFAparser graphs with start/final states, concrete or symbolic
  transitions, raw fmin, character assignments and negative assignments. Rehydration
  uses the original upstream DFAparser acceptance function without re-generalising
  an already generalised graph. This is not OD. No unsafe pickle is used.
- `upstream_predictions.jsonl`: original live-OG predictions on baseline benchmark
  inputs, used to verify export fidelity; not clean labels or held-out evaluation.
- `instrumentation.json`: original and patched temporary QuixBugs_GE.py hashes.
- `request.json`: requested settings, Python version and instrumentation source hashes, preserved even on failure.
- `upstream.log`: full process output. `failure.json` records timeout/upstream errors.

A multi-component input `("a", "")` serializes to `"a_"`. Underscores inside
components are unsupported. Single-component input `("a_b",)` is unambiguous at
the adapter level; full upstream minimization itself splits underscores, so a full
baseline producing unsupported arity is rejected instead of conflating inputs.
Raw fmin is intentionally not required to deserialize to k components.

## Validation labels

The same `input`/`label` JSONL schema is used; `id` may be omitted for an external
validation suite. Supplied labels must be correct. If a path is omitted, benchmark
JSON inputs are labelled by buggy/golden output comparison. Any input in learning
T is removed. For RQ1, the union of both runs' learning inputs is removed.
Validation predictions are evaluated separately and never inserted into evidence.

## Offline noise manifests

`NoiseManifest` records schema, subject, evidence/run identifier,
`evidence_sha256`, rate, derived RNG seed, sorted eligible component arrays,
selected corrections (`input`, `old` original label, `new` flipped label), and
requested/applied counts. The manifest filename incorporates subject, run ID,
evidence fingerprint, rate and seed. Loading verifies the fingerprint, protected
set exclusion, exact seeded sample and counts before replay. The same noisy suite
feeds all four comparison conditions.

If the selection is infeasible (e.g. empty Fail), `infeasible_noise.json` stores
its attempted manifest, zero applied labels, and an explicit reason. It is not
replayable as a successful noise manifest. No replacement sample is drawn. Empty
eligible pools fail explicitly before any draw.

## Unit results

The unit directory stores:

- `settings.json`, `result.json`, `worker.log`;
- `validation.jsonl`, four final suites `NC.jsonl`, `RND.jsonl`, `SISON.jsonl`, `FULL.jsonl`;
- `trace.json`: each iteration's scores (canonical IDs), suspicious and ranked
  input arrays, candidate decision, old/predicted/trusted labels, cache hit,
  budget block, correction and cumulative QR;
- `confirmed_noise.json`, `verified_cache.json`, `random_selected.json`.

`result.json` records the chosen predicted-set semantics, evaluation-only detection
metrics, SISON/RND query metrics, class-wise recovery metrics, seeds, configuration
fingerprints, runtime and upstream commits. `outcome: completed` means unit
execution finished; its `algorithm_status` is `completed` or `budgetExhausted`.
`MutationSpaceExhausted`, `InfeasibleNoise`, `UnsuitableValidation`,
`clean_validation_rejected`, `timeout`, and `unexpected_failure` are distinct
experimental outcomes, not extra formal Algorithm 1 statuses. Mutation exhaustion
retains partial T, cache, confirmed corrections, QR and completed trace entries.
A timeout may kill the worker before a complete trace is available; its outcome
never implies Algorithm 1 completed.

## Parameter freezing

Pilot output includes per-unit raw artifacts, the complete configuration/environment
manifest, candidate mean metric/query summaries, excluded configurations with
reasons, and explicit ties. `frozen_parameters.json` is emitted only for a unique
winner with an explicit clean acceptance rule. It binds N/D/B, criterion, predicted
set, pilot subject names, summary fingerprint and implementation fingerprint.
Final execution checks the bound values and rejects pilot/final overlap. Keep
pilot artifacts with the frozen file as the audit trail.

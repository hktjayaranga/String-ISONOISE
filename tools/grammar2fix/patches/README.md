# Minimal integration instrumentation

The pinned external/grammar2fix tree is never edited. `baseline.export_evidence`
copies it into a temporary directory and runs one `QuixBugs_GE.py` subprocess.
`baseline_worker.instrument_source` verifies three exact source anchors before
editing **only the temporary QuixBugs_GE.py**:

1. Route initial seed selection through a configured-f/seeded-selection hook.
2. Start capture after the first driver-label reset, injecting the already trusted f.
3. End capture before the second reset (benchmark evaluation).

Runtime method wrappers (no on-disk edits) touch these upstream symbols:
- Drivers/QuixbugsDriver.py: `QuixbugsDriver.ask_human` (all learning calls, cache, optional online noise).
- Utils/DeltaMinimize.py: `DeltaMinimize.find_minimize_input` (branch/fmin provenance).
- Utils/HSCFuzzer.py: `prefix_fuzz`, `suffix_fuzz` (stage tagging).
- Utils/CharacterFuzz.py: `get_character_class` (stage tagging).

DFAparser generalisation itself is query-free at this commit; all actual oracle
requests anywhere in the selected run go through the wrapped driver. GE calls
outside the above routines carry `grammar_extension`; subsequent branches carry
`secondary-N`. Minimization provenance is backfilled with its resulting raw fmin.

No algorithmic repairs to upstream are applied. Upstream failures/timeouts remain
explicit failures with logs. Original mutation boundaries remain in full OG runs;
String-ISONOISE's distinct mutation semantics apply only to Algorithms 1/2.

The RQ1 wrapper samples Bernoulli(rate) once per distinct eligible learning input
and caches that noisy label, consistent with the upstream driver's caching. It
updates driver lists so the returned answer affects all subsequent learning.
Pre-scan labels stay clean; the initial f is never flipped. Both unique-injection
and all-returned-query rates are recorded. This sampling choice is new experimental
instrumentation and must be explicitly selected in RQ1 configuration.

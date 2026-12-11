# Stage 4: clean Grammar2Fix evidence

This pipeline prepares clean evidence only. It neither trains the detection learner
nor injects noise, tunes parameters, or executes NC/RND/SISON/FULL experiments.
The original full GE learning exporter, trusted execution adapters, compiler,
serialization and evidence loader are reused. All upstream source remains pinned.

## Cohort and roots

The default cohort is the unique compound `(benchmark, subject_id)` identities in
original GI CSVs. The current pinned archives contain 348: 4 QuixBugs, 52 checksum,
136 syllables and 156 Codeflaws. The deduplicated GI/BG/HSC/CCF/GE union is also
348. Stage membership and archive hashes are recorded per identity. Different
stage files record stages/runs of the same subjects, not additive populations.
The GE Codeflaws CSV equals the repair CSV; it is not authoritative GE parity
output. No claim of matching the paper's selected 329 subjects is made.

Both Codeflaws metadata layouts are supported. If root and `all-script` copies
exist they must be byte-identical; otherwise resolution fails. No datasets are
downloaded. File availability is distinct from executability and evidence validity.

Edit a copy of `config/stage4_campaign.yaml` for other installations. Paths expand
`~` and environment variables; unresolved variables are rejected. The archive
root is separate from the pinned execution tree `external/grammar2fix` (optionally
`STRING_ISONOISE_G2F` with the existing integrity manifest). The current local
archive checkout is the pinned commit and its 15 stage CSV hashes match the vendor
snapshot. One seed per campaign keeps subject accounting unambiguous; create a
separate campaign/configuration for another seed. Seed 17 and time limits are
engineering reproducibility settings, not final experimental parameter selection.

## Commands (from repository root)

```bash
# Create a fresh inventory; refuses to overwrite an existing inventory.
.venv/bin/python tools/run_grammar2fix_campaign.py inventory
# Validate roots, sources and metadata without building or executing programs.
.venv/bin/python tools/run_grammar2fix_campaign.py dry-run
# Single real subject.
.venv/bin/python tools/run_grammar2fix_campaign.py run --campaign single-parentheses --benchmark quixbugs --subject is_valid_parenthesization
# Explicit development pilot: one subject from each of four categories.
.venv/bin/python tools/run_grammar2fix_campaign.py run --campaign pilot --subjects-file config/stage4_pilot.json
# Deterministic first three subjects of one family (not a random research sample).
.venv/bin/python tools/run_grammar2fix_campaign.py dry-run --benchmark introclass --limit 3
# Full sequential GI cohort, only after the real pilot is verified.
.venv/bin/python tools/run_grammar2fix_campaign.py run --campaign full-gi-seed17
# Resume with identical selection/configuration/code; verified results are rehashed.
.venv/bin/python tools/run_grammar2fix_campaign.py run --campaign full-gi-seed17 --resume
# Retry failed/corrupted outcomes explicitly, preserving previous attempts.
.venv/bin/python tools/run_grammar2fix_campaign.py run --campaign full-gi-seed17 --resume --retry-failed
# Regenerate reconciled summaries, and check accepted artifact/source integrity.
.venv/bin/python tools/run_grammar2fix_campaign.py summary --campaign full-gi-seed17
.venv/bin/python tools/run_grammar2fix_campaign.py check --campaign full-gi-seed17
```

Use `--config PATH` with every command when using another configuration. Use the
same filters/subjects file when resuming a selected campaign; selection is frozen.
A new configuration, code/environment fingerprint or cohort needs a new campaign
ID. An interrupted `DISCOVERED` attempt is retried automatically on resume; other
failures require `--retry-failed`. Successful outputs are never overwritten.
The pipeline is sequential and holds an exclusive campaign lock. Per-phase GNU
`timeout` guards continue bounding worker groups even if the controller dies.
Compiler/program adapters also retain their existing per-process bounds.

## Verification and semantics

Each subject is resolved, built in its attempt directory, and independently run
twice on available benchmark inputs. A failing seed must exist. The full original
GE workflow selects its seed, minimizes, generalizes and explores applicable
character classes and secondary branches. Only genuine selected-learning oracle
queries enter Tclean. Grammar construction itself need not query the oracle.

The verifier loads the existing evidence schema, checks identity, query/events,
cache counts, branch minima, pinned instrumentation and source hashes. Every
training input and recorded minimum is independently executed twice. Complete OG
predictions must replay on the original exported prediction inputs. A second
full seeded GE run must reproduce evidence, provenance, query events, OG and
predictions byte-for-byte. Metadata/log timestamps and build paths are excluded
from this equivalence comparison but included in the artifact checksum manifest.
This verifies structure, trusted labels, determinism and OG serialization; it is
not original-paper numerical parity. OG remains separate from the detection tree.

For multi-argument QuixBugs minima without an underscore, verification uses the
pinned DeltaMinimize rule that appends an empty second component. It retains the
original raw `fmin` without synthesizing a different serialized minimum.

C output comparison retains the existing GNU echo input, UTF-8 universal-newline
stdout comparison and original compiler recipes. No new normalization is added.
The accepted/reference program is the operational oracle, not a proof of a
perfect specification on arbitrary strings. Execution errors and nonrepeatable
outputs invalidate Stage 4 admission. Historical QuixBugs exceptions-as-Fail
behavior is unchanged in its adapter/exporter, but Stage 4 admission rejects
exception-based labels because comparable reference behavior is not established.
These are technical evidence checks, not clean Decision Tree eligibility tests.

## Files and statuses

Inventory outputs include JSON, CSV and summary, with archive membership and
source/test/metadata hashes. Each campaign freezes resolved configuration, inventory,
commit plus dirty source-file hashes, environment and compiler identity. Each
numbered attempt retains phase logs, requests, builds, complete evidence, seeded
repeat evidence, status and completion checksums. Atomic JSON writes and completion
checks prevent partial directories from counting as success. Corrupted successes
are never reused and are reported invalid; explicit retry creates another attempt.

`DISCOVERED` means unattempted or interrupted (distinguished by attempt path/phase).
`MISSING_DATA` means missing files; `BLOCKED` means metadata, no failing seed or
source drift prevents admission; `UNSUPPORTED` is reserved for unsupported subjects.
`COMPILE_FAILED`, `EXECUTION_FAILED`, `EXECUTION_TIMEOUT`, `GRAMMAR2FIX_FAILED`,
`GRAMMAR2FIX_TIMEOUT`, `EVIDENCE_INVALID`, and `INFRASTRUCTURE_ERROR` preserve the
failing phase/reason/log. A verification phase timeout is `EVIDENCE_INVALID` with
the explicit timeout reason, not a learner failure. Only `EVIDENCE_VERIFIED` enters
`stage5-ready.json`. All 348 inventory identities appear in every campaign summary;
pilot-unselected identities remain explicitly unattempted. Earlier attempts remain
on disk even when a later retry changes the latest outcome.

The initial development inventory at `results/stage4/candidate-inventory.json`
was superseded by `results/stage4/verified-inventory/candidate-inventory.json` after
correcting QuixBugs JSON-lines handling. The draft is preserved, not used by campaigns.

## Independent final corpus audit

The separate inspector in `tools/stage4/audit_campaign.py` leaves the frozen
learning runtime and existing attempt artifacts unchanged. Its own SHA256 is
recorded in each audit manifest. It checks complete-cohort accounting, source and
configuration identities, all completion hashes and phase receipts, and failure
classifications. For every accepted subject it performs fresh repeated trusted
executions and complete OG prediction replay, then compares the two saved full
seeded learning runs. This is not a third Grammar2Fix learning run.

```bash
# Fresh independent audit. Choose a new output directory for another fresh audit.
.venv/bin/python tools/stage4/audit_campaign.py \
  --campaign results/stage4/campaigns/full-gi-seed17 \
  --output results/stage4/final-audit-20261013/corpus
# Recheck saved audit receipts and regenerate its handoff without re-executing
# already audited subjects. Completed receipts and logs must match their hashes.
.venv/bin/python tools/stage4/audit_campaign.py \
  --campaign results/stage4/campaigns/full-gi-seed17 \
  --output results/stage4/final-audit-20261013/corpus --resume
```

The campaign's `stage5-ready.json` remains the compatibility index. Its `evidence`
path identifies `context.json`, `provenance.jsonl`, and `request.json`; the request records the original C build
root. The independently generated `stage5-handoff.json` in the audit output makes
those paths, source/reference identities, C executables, binary hashes and subject
settings explicit. Each row links its original completion and fresh audit receipt.
Neither manifest establishes clean detection-learner or final-experiment eligibility.

An audit refuses unknown failure causes, unfinished subjects, changed identities,
or changed receipts. A partially written audit entry without a receipt is preserved;
start a fresh audit output in that case. No failed campaign subject is automatically
retried by the independent audit.

> Historical verification record. Any references below to a maximum String-ISONOISE relabelling budget describe the superseded variant. Current algorithm and protocol: [uncapped methodology](methodology/STRING_ISONOISE_UNCAPPED.tex) and [Stage 5 protocol](STAGE5_G2F600_PILOT_PROPOSAL.md). Clean-screening decisions and measured historical checks remain preserved.

# Grammar2Fix C benchmark integration

This extends the existing repository. Algorithms 1/2, the frozen sklearn 1.7.2
Decision Tree and character-count/length features, mutations, noise injection,
protected tests, relabelling cache/budgets, and QuixBugs worker are unchanged.
The complete Grammar2Fix DFA oracle remains separate from the detection learner.
See [the investigation](C_INTEGRATION_MERGE_PLAN.md) and
[actual verification report](C_INTEGRATION_VERIFICATION.md).

## Subject layouts and builds

- IntroClass IDs: `checksum/<128-hex-student>/<NNN>` or
  `syllables/<128-hex-student>/<NNN>`. Source:
  `<root>/<ID>/<assignment>.c`; reference:
  `<root>/<assignment>/tests/<assignment>.c`; tests:
  `<root>/<assignment>/tests/whitebox/*in`, excluding names containing `_`.
- Codeflaws IDs: `N-A-bug-BUGGY-GOLDEN`. Sources:
  `<root>/<ID>/N-A-BUGGY.c` and `N-A-GOLDEN.c`; tests: all files containing
  `input-`, paired with `output-`. This includes files named `heldout-input-*`
  because the original driver includes them. That name alone does not establish
  independence from learning; the existing runner removes overlaps with T.
- A metadata-only Codeflaws checkout is insufficient. Subject resolution requires
  both C sources and every selected input/output pair. The local actual dataset
  is `/home/thilina-jayaranga/Documents/codeflaws`, not `all-script/`.

Builds are explicit, in `${STRING_ISONOISE_C_BUILD_ROOT}` (default
`<this repository>/build/c-subjects`), indexed by family, dataset-root fingerprint,
and full subject ID. No original C file, executable, object, or benchmark test is
written. Builds record commands, compiler version/hash, source and binary hashes.
Stale/tampered builds fail; use a fresh build root to rebuild after source/compiler
changes. Failed builds retain `failure.json`. Compilation timeout defaults to 120
seconds **per compiler invocation**, configurable with `--compile-timeout-seconds`.

## Execution and deliberate differences from upstream

The compiler flags follow the pinned `introclass_experiments.sh` and
`codeflaws_experiments.sh`, including Codeflaws' two-stage compilation. One input
component is passed as a single argument to the external GNU `echo`, as upstream;
`-n`/escape behavior is preserved. Test files lose trailing LF characters as in
the original drivers. UTF-8 stdout decoding uses universal newline normalization
(CRLF/CR to LF), matching `check_output(encoding="utf-8")`. Pass means equal buggy
and reference stdout. The reference executable is selected by the verified layout,
never guessed from output files or a generated oracle.

Intentional, recorded execution differences:

1. Nonzero exit, signal, timeout, OS failure, and invalid UTF-8 abort a label query.
   The original drivers suppress these errors and return empty stdout, which can
   incorrectly produce Pass. There is no error-to-Pass fallback here.
2. Executables and their working directories are isolated from benchmark sources.
   A process group is killed after execution or timeout, including descendants.
   An independent GNU timeout watchdog enforces the deadline even if the Python
   worker is killed; it allows 0.1s termination grace before forced kill.
   File-backed capture avoids growing in-memory output; program output/files are
   capped at 4 MiB each and core dumps are disabled. This POSIX resource containment
   is **not** a hostile-code security sandbox.
3. Test filenames are sorted. Upstream uses filesystem enumeration order; sorting
   gives a reproducible mapping from seed to failing input. Historical seed numbers
   alone therefore do not imply identical historical trajectories.
4. A trusted truth cache serves instrumented learning queries and keeps original
   driver counters/noisy-answer caches consistent. Independent verification executes
   raw outputs again, bypassing caches. The upstream IntroClass cached 'flaky' loop
   is retained but is not considered proof of repeatability.

Execution timeout is explicit per echo/program invocation (`--oracle-timeout-seconds`);
GNU timeout reserved exit statuses 124/137 are treated as timeout failures (never Pass).
The whole learning workflow has a separate `--timeout-seconds` bound. A failed run
retains logs, failure details and, where learning started, partial query/provenance
records. Partial records are never exported as complete clean evidence.

## Learning and evidence

Only disposable copies of `Introclass_GE.py` and `Codeflaws_GE.py` receive anchored
source instrumentation. The original minimization, grammar inference/basic
generalization, HSC, character classes, five Grammar Extension iterations and
secondary-branch learning execute unchanged. `ask_human` is the capture boundary.
Minimization/HSC/CCF wrappers annotate stages and branch minima. Grammar inference
and basic generalization consume labels already obtained by minimization; they
make no additional human calls, so no fictional stage queries are added.

`evidence.jsonl` contains deduplicated trusted T, not final-DFA predictions or
String-ISONOISE pseudo-labelled neighbours. Context records f, serialized fmin,
arity, representation, family/subject/root, source/test/build/execution identity
(including echo hash, platform and libc), and seed. Provenance records order,
stage, branch, branch minimum and cache hits. The manifest records settings,
instrumentation hashes and query totals. Complete OG state and its validation
predictions are exported separately and checked for a lossless round trip.

Clean evidence is accepted by the existing loader and fixed-T runner. Offline
noise still changes only labels and uses NC/RND/SISON/FULL on identical inputs;
RND and SISON share the configured query budget. Full Relabelling remains the
existing clean-reference ceiling. RQ1 runs separate clean and online-noisy full
GE workflows and cannot supply its noisy evidence as primary Tclean.

## Commands on this machine

Run from the existing repository. No install or dependency upgrade is needed.
Choose a fresh output path for each export/verification/campaign.

```bash
cd /home/thilina-jayaranga/Documents/string-isonoise
export INTROCLASS_PATH=/home/thilina-jayaranga/Documents/IntroClass
export CODEFLAWS_PATH=/home/thilina-jayaranga/Documents/codeflaws
export QUIXBUGS_PATH=/home/thilina-jayaranga/Documents/QuixBugs
export STRING_ISONOISE_C_BUILD_ROOT="$PWD/build/c-subjects"
export CHECKSUM_SUBJECT='checksum/08c7ea4ac39aa6a5ab206393bb4412de9d2c365ecdda9c1b391be963c1811014ed23d2722d7433b8e8a95305eee314d39da4950f31e01f9147f90af91a5c433a/006'
export SYLLABLES_SUBJECT='syllables/0cea42f9680f35f5a84c724c396d4d588b65c303453f9585562f2e2af8db74f5096a83a70b17c5126538222b111a0795a34e9fb6db95d62d771d01592abe3ff6/000'
export CODEFLAWS_SUBJECT='113-A-bug-683826-683913'

.venv/bin/python -m string_isonoise.cli build-c-subject \
  --benchmark-type IntroClass --benchmark "$INTROCLASS_PATH" \
  --subject "$SYLLABLES_SUBJECT" --compile-timeout-seconds 120
.venv/bin/python -m string_isonoise.cli check-c-subject \
  --benchmark-type IntroClass --benchmark "$INTROCLASS_PATH" --subject "$SYLLABLES_SUBJECT"
.venv/bin/python -m string_isonoise.cli export-evidence \
  --benchmark-type IntroClass --benchmark "$INTROCLASS_PATH" --subject "$SYLLABLES_SUBJECT" \
  --seed 17 --run-id syllables-next-17 --timeout-seconds 180 --oracle-timeout-seconds 2 \
  --output results/raw/syllables-next-17
.venv/bin/python -m string_isonoise.cli validate-clean \
  --evidence results/raw/syllables-next-17 --config config/c-smoke-pilot.yaml \
  --benchmark "$INTROCLASS_PATH" --output results/syllables-next-clean-validation.json

.venv/bin/python -m string_isonoise.cli build-c-subject \
  --benchmark-type Codeflaws --benchmark "$CODEFLAWS_PATH" --subject "$CODEFLAWS_SUBJECT"
.venv/bin/python tools/verify_c_subject.py \
  --benchmark-type Codeflaws --benchmark "$CODEFLAWS_PATH" --subject "$CODEFLAWS_SUBJECT" \
  --seed 17 --timeout-seconds 180 --oracle-timeout-seconds 2 \
  --output results/raw/codeflaws-next-verification
```

`verify_c_subject.py` builds, exports the complete learning workflow, verifies every
trusted label with independent executions, repeats the seeded workflow byte for
byte, checks complete-OG predictions, and calls the existing experiment runner.
Its N=2, D=0, B=2 and noise rate 0.10 are **engineering smoke settings**, not selected
research parameters. It records a clean-gate rejection without weakening the gate.

The supplied smoke subject configs point to the verified evidence retained in
`results/c-integration-20261012/release-*/baseline`. To exercise orchestration:

```bash
export C_SMOKE_OUTPUT="$PWD/results/raw/introclass-next-orchestration"
.venv/bin/python -m string_isonoise.cli select-parameters \
  --subjects config/subjects-introclass-smoke.yaml --config config/c-smoke-pilot.yaml

# Separate full-OG online-noise experiment, not the offline isolation experiment:
.venv/bin/python -m string_isonoise.cli evaluate-grammar2fix-noise-impact \
  --subjects config/subjects-introclass-smoke.yaml --config config/c-smoke-pilot.yaml --group pilot

# For Codeflaws, use config/subjects-codeflaws-smoke.yaml and a fresh C_SMOKE_OUTPUT.
.venv/bin/python tools/grammar2fix_candidate_inventory.py \
  --grammar2fix external/grammar2fix --quixbugs "$QUIXBUGS_PATH" \
  --introclass "$INTROCLASS_PATH" --codeflaws "$CODEFLAWS_PATH" \
  --out results/next-subject-manifest.json
```

The smoke pilot command writes ordinary frozen artifacts because it reuses the
existing runner. Those artifacts are for wiring verification only; do not use them
as a scientifically selected final configuration. Existing historical frozen pilot
source hashes remain untouched and will correctly reject this changed source tree.

## Scope and limitations

Archived GI results contain 4 QuixBugs, 52 checksum, 136 syllables, 156 Codeflaws
IDs (348), whereas the paper reports 4+52+121+152=329. Other stages also differ,
and the archived GE Codeflaws file equals the repair CSV. No authoritative exact
329-member population was established. The manifest records all observed IDs,
local discovery, sources/tests, shell filters, build status, verification successes
and failures without deleting inconvenient candidates.

Only individually reported real subjects are verified. The checksum `/006` smoke
exports valid evidence but lacks a two-class held-out validation set. The `/007`
trial exhibits invalid/nonrepeatable stdout on a generated whitespace input and
is not admitted as a verified subject. Codeflaws smoke clean accuracy is low even
though it passes the existing noncollapse gate; integration success is not a claim
of research effectiveness. The short re-execution checks are not proof of absence
of undefined C behavior or broader flakiness. A full mixed-family 329-subject
campaign, exact publication membership, final parameter selection and cross-family
aggregation remain outside this integration. No full campaign was launched.

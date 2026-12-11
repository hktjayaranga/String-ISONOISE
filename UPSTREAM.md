# Upstream provenance and boundaries

## Pinned source identities

| System | Repository | Exact commit | Role |
|---|---|---|---|
| Grammar2Fix | https://github.com/charakageethal/grammar2fix.git | `84d7d8690d13f8126c94f95cb4bf0139ea45f329` | Full OG/baseline evidence and historical DFA candidates |
| ISONOISE | https://github.com/charakageethal/ISONOISE.git | `356c711c42c8522f5fdb2bba004bb28a181ae88e` | Algorithmic reference only; no runtime dependency |

`external/grammar2fix/` contains the unchanged source from the specified commit.
All 94 upstream tracked files were inspected and hashed. The publication candidate
contains the 81 non-cache files; 13 upstream-tracked Python 3.7 `.pyc` cache files
are excluded after the request to commit them was declined. The local supplied
cache files remain untouched, but are optional for a fresh checkout and are never
used by the adapter or baseline worker. This is an explicitly documented packaging
exclusion, not a source-code modification.

`external/grammar2fix.sha256.json` retains the original hashes for all 94 files.
Verification requires all 81 non-cache files and also verifies the original caches
if present. The adapter loads actual source, not historical bytecode. No newer
version was downloaded or substituted. ISONOISE source is not copied into this
repository and its numeric classifier is never imported.

The available `grammar2fix.zip` and `ISONOISE.zip` differ in filename from the
requested timestamped archives. Every tracked file was compared against the
specified local Git commits and matched. Archive hashes and the pre-implementation
mapping are in [docs/AUDIT.md](docs/AUDIT.md).

## Exact reuse

| Upstream file | Reused functions / purpose |
|---|---|
| `DFA_Grammar/DFA.py` | `DFA.gen_dfa`, `DFA.conv_rpni_merge`, `DFA.isAccepting`; transitive `rpni_fold`, `isAllNegativeFail`, `findStates`, state accessors |
| `DFA_Grammar/State.py` | `State` and transition/acceptance operations |
| `DFA_Grammar/DFAparser.py` | Full OG generalisation, acceptance, and parser state; never OD/ON/OT construction |
| `QuixBugs_GE.py` | Complete sequential clean/noisy baseline workflow, `evaluate_tcase`, `parser_list` |
| `Drivers/QuixbugsDriver.py` | Full baseline `run_test`, `get_test_cases`, `ask_human`, counter/cache resets |
| `Utils/DeltaMinimize.py` | Full baseline minimization; not called by detection learner |
| `Utils/HSCFuzzer.py` | Full baseline special-case exploration; not called by detection learner |
| `Utils/CharacterFuzz.py` | Full baseline character-class finding; not called by detection learner |

The adapter executes the original DFA and State source. Its only legacy-import
compatibility intervention substitutes an isolated module for `from State import
State`; it does not substitute a different RPNI implementation or install a global
`State` module. Sorted serialized training examples determine PTA construction
order. The current isolation loop breaks equal disagreement-score ties by the context-serialized input string (`core/algorithm.py`); historical adapters may use their own recorded ordering.

`BuildDetectionOracle` and `UpdateDetectionOracle` are **String-ISONOISE
operations**, not upstream function names. They now train the selected char-(1,2)
raw-count/length Decision Tree. The historical `build_pta_rpni_candidate` preserves
the original adapter: failing strings are positive DFA examples; accepted strings
mean Fail. Missing transitions already reject in the
upstream `isAccepting`, implementing the formal nonaccepting sink semantics.

## Instrumentation inventory

No pinned file or original sibling repository is modified. Only a disposable copy
of **`QuixBugs_GE.py`** is edited on disk. Three anchored edits select a configured
or seeded failing input, start recording after the first driver-label reset, and
stop recording before the evaluation reset. See the exact owned patch and protocol
in [tools/grammar2fix/patches](tools/grammar2fix/patches/README.md).

The isolated worker also wraps methods from the following original files in memory:

- `Drivers/QuixbugsDriver.py`: `QuixbugsDriver.ask_human`.
- `Utils/DeltaMinimize.py`: `DeltaMinimize.find_minimize_input`.
- `Utils/HSCFuzzer.py`: `HSCFuzzer.prefix_fuzz`, `HSCFuzzer.suffix_fuzz`.
- `Utils/CharacterFuzz.py`: `CharacterFuzz.get_character_class`.

These are the complete touched-source inventory. `DFA.py`, `State.py`, and
`DFAparser.py` are reused without source edits. The worker seeds Python random,
NumPy's legacy RNG, and the process hash seed explicitly. The new algorithm uses
explicit independent `random.Random` streams and does not use NumPy randomness.
No global mutable experiment state is shared between runs.

The simulated trusted oracle in `oracle/trusted_oracle.py` loads the four supported
buggy/golden functions in private modules. It reproduces the driver's deep-copy,
output-equality and `sys.exc_info()` exception-return behavior. Exception results
are not normalized: even two failing executions can compare unequal, as upstream.
This compatibility choice is documented and tested, not silently “corrected.”

## Intentional differences and research ownership

The finalized learner decision supersedes the historical PDF learner section;
Algorithms 1/2 and their other refinements remain as originally implemented:

- Detection rebuilds fit a fresh Tx-only char-(1,2) raw-count vocabulary plus
  component/serialized lengths and the frozen B3 Decision Tree (sklearn 1.7.2,
  random_state=17). No fmin constraint enters training. PTA/modified-RPNI with
  its original fmin constraint remains a historical evaluation candidate.
- Stored `fmin` examples join the trusted initial f in the protected set.
- Mutation operates on actual components, allows end insertion and final-character
  deletion, rejects unavailable Delete draws, and fails after 1000 attempts.
- The current Algorithm 1 correction loop is uncapped and caches trusted labels. QR counts first unique successful trusted queries; external execution timeouts remain separate failure outcomes. The RND baseline matches actual SISON QR. Historical capped protocols are superseded for the reported fixed-evidence study.
- Controlled noise and recovery hold all program inputs fixed across NC/RND/SISON/FULL.
- RQ1 separately runs complete OG, with an explicitly configured new online
  Bernoulli-on-first-unique-learning-input sampling mechanism and cached answers.

The numeric prior source inspected was `Experiments/ISONOISE.py`
(`calculate_disagreement` and the isolation loop) and `Experiments/CustomClassifier.py`.
Its arithmetic mutations, program-output features, NumPy numeric tests and
numeric classifier implementation are excluded. Production independently uses the
pilot-selected string-feature DecisionTreeClassifier configuration. Its hardcoded N/D values do not become final
String-ISONOISE parameters.

Raw multi-input `fmin` may lack an underscore because upstream minimization pads
missing arguments when querying. Preserve that raw structural context (and the historical RPNI constraint). Only actual input
tuples must round-trip through canonical serialization. This boundary and the
intentional mutation refinements are documented in the audit.

## IntroClass and Codeflaws adapters (2026-10-12)

The additional C worker instruments disposable copies of `Introclass_GE.py` and
`Codeflaws_GE.py`, with the same three seed/recording-boundary anchors as QuixBugs.
It wraps `DeltaMinimize`, `HSCFuzzer`, and `CharacterFuzz` to annotate learning
provenance. Original DFA construction/generalization and Grammar Extension run
unchanged, including secondary branches. `ask_human` delegates genuine labels to
verified buggy/reference C executables, maintaining driver counters and cached
online-noise answers. Final parser predictions are never used to construct T.

The compile recipes reproduce the pinned C shell scripts. Builds, working
files and generated executables stay outside the source datasets. GNU echo input,
UTF-8 stdout equality and universal newline normalization reproduce driver I/O.
Unlike the original broad exception suppression, execution errors abort labelling.
Sorted filename order replaces unspecified filesystem enumeration for seeded
reproducibility. Tests verify timeout/error behavior and secondary-branch evidence.
These differences, raw-output replay checks, exact path conventions and local
verification results are documented in `docs/C_BENCHMARK_INTEGRATION.md` and
`docs/C_INTEGRATION_VERIFICATION.md`.

No pinned upstream source or SHA256 manifest was modified. The GI archived CSVs
contain 348 candidate IDs; no authoritative exactly-329 publication manifest was
established. The GE Codeflaws CSV duplicates the repair CSV and cannot establish
the original selected population. Available local datasets are checked explicitly;
file presence is distinguished from compilation, repeatability and experiment
eligibility in the saved subject inventory.

## Benchmark notices and paper-text boundary

Verified local/pinned benchmark license notices and their scope caveats are in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). QuixBugs and Codeflaws have MIT-form notices; IntroClass has a BSD-3-Clause-form notice at the inspected revisions. These are local checkout identities, not a substitute for per-experiment source hashes or permission for every downloaded submission. The SVM public derivative replaces unnecessary extracted paper copies with verified references, while privately preserving complete originals. No root license is selected.

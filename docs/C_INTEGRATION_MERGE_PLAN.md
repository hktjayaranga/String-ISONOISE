# C benchmark integration: investigation and merge plan

Inspected 2026-10-12, before source changes. Repository initially had only the
untracked user artifact `results/parity-verification-20261012.json`; preserved.
No AGENTS.md was present. Environment: Python 3.14.4, sklearn 1.7.2.
Baseline: `.venv/bin/python -m pytest -q -rs`: 372 passed, 2 skipped (unset
QUIXBUGS_PATH). No dependency or upstream source changes planned.

## Candidate archive comparison

Every member of `string_isonoise_c_integration_patch.zip` was read, staged outside
the repository, and overlapping source compared using unified diffs. No second
`string_isonoise_c_benchmark_integration.zip` was found locally.

| Archive path | Comparison and decision |
|---|---|
| README.md | Existing + appended C section; merge a corrected section |
| UPSTREAM.md | Existing + appended C section; merge corrected semantics |
| docs/APPLY_C_INTEGRATION.md | New; reject blind unzip/branch instructions |
| docs/C_BENCHMARK_INTEGRATION.md | New; rewrite paths/build/test claims after verification |
| docs/IMPLEMENTATION_VERIFICATION.md | New; reject foreign-environment results as local evidence; write actual report |
| src/string_isonoise/cli.py | C subcommands and export/validation routing; integrate and extend |
| src/string_isonoise/configuration.py | Family validation/root lookup; integrate |
| src/string_isonoise/experiment/rq1.py | Family routing only; preserve separate online experiment |
| src/string_isonoise/experiment/runner.py | C oracle/validation routing; integrate with identity checks |
| src/string_isonoise/grammar2fix/baseline.py | Family dispatch; integrate and add build settings |
| src/string_isonoise/grammar2fix/c_baseline_worker.py | New; reuse staged instrumentation, correct deterministic discovery and error reporting |
| src/string_isonoise/grammar2fix/query_recorder.py | One added benchmark_type context field; integrate |
| src/string_isonoise/oracle/c_trusted_oracle.py | New; replace in-dataset build design with isolated, verified builds |
| tests/integration/test_c_subject_evidence.py | New synthetic tests; integrate and expand |
| tools/grammar2fix_candidate_inventory.py | New archived GI inventory; extend source/test/selection status |

No duplicated files within the ZIP, no identical overlapping files, and no core
algorithm, feature extraction, mutation, noise injection, or learner replacements.

## Verified upstream execution differences

QuixBugs imports Python functions and compares returned objects (including its
historical exception behavior). IntroClass resolves
`{checksum,syllables}/<128-hex-student>/<NNN>/<assignment>.c` against
`<assignment>/tests/<assignment>.c`, with whitebox tests. Codeflaws resolves
`N-A-bug-B-G/{N-A-B,N-A-G}.c`; its driver reads all filenames containing `input-`,
including heldout inputs. Both C drivers use GNU echo, UTF-8 stdout equality,
and one string component with trailing newlines stripped from test files.
Compiler recipes were read from the pinned experiment shell scripts.

C GE programs run the same minimization, RPNI/basic generalization, HSC,
character-class finding, five GE mutations, secondary branches, and evaluation.
Grammar inference/basic generalization consume collected labels without new
trusted queries. Labels must be intercepted at ask_human, with stage wrappers
for minimization/HSC/CCF and branch minima; DFA predictions remain separate.
The upstream IntroClass 'flaky' loop reads a cache and is not a real independent
repeatability test. Strict execution must not return empty stdout on errors.

## Ordered implementation

1. Reuse reviewed routing changes; isolated C builds, finite timeouts, explicit
   errors, source/executable identity, stable test ordering.
2. Adapt the C worker using original source identifiers and isolated executables;
   retain pinned source and verify disposable patches; record failures.
3. Extend candidate inventory with actual local availability and original shell
   filters. Do not infer exact published membership from result CSVs.
4. Test fixtures and real subjects with trusted-label, evidence/OG round trips,
   deterministic replay, and small fixed-T isolation runs.
5. Run full suite with QuixBugs available, upstream SHA256, and saved B3 parity.
6. Publish actual file report, limitations, and executable commands.

## Methodological references checked

Local Proposed String-ISONOISE Algorithm Design (decision-tree-methodology PDF),
Grammar2Fix ISSTA 2022 paper §4.2/4.3, ISONOISE paper, pinned GE drivers and shell
scripts. The design separates complete OG from frozen OD and defines T from
trusted learning queries. The paper excludes flaky/no-failure IntroClass subjects
and mixed-input programs; archived result presence alone cannot reconstruct those
exclusions. No full research campaign is authorized by this smoke-test plan.

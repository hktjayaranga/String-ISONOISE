# Third-party provenance and distribution review

This notice identifies upstream materials; it does not choose a root license or grant rights over every benchmark submission or generated artifact.

| Material | Verified identity / notice | Reuse boundary |
|---|---|---|
| Grammar2Fix | [Repository](https://github.com/charakageethal/grammar2fix), commit `84d7d8690d13f8126c94f95cb4bf0139ea45f329`; original [GPLv3 license](external/grammar2fix/LICENSE.md) | 81 selected non-bytecode source/license/result files remain unchanged. Integration executes pinned source and instruments disposable copies; see UPSTREAM.md. |
| ISONOISE | [Repository](https://github.com/charakageethal/ISONOISE), commit `356c711c42c8522f5fdb2bba004bb28a181ae88e` | Algorithmic reference; numeric implementation is not copied/imported. No standalone license file was found at the inspected local pinned checkout. This does not license copying that source. |
| QuixBugs | Local checkout HEAD `4257f44b0ff1181dedaedee6a447e133219fcebf`; [MIT-form notice](external/benchmark-notices/QuixBugs-LICENSE.txt), copyright James Koppel | [Pinned notice](https://github.com/jkoppel/QuixBugs/blob/4257f44b0ff1181dedaedee6a447e133219fcebf/LICENSE). Not a certification that every experiment input used this checkout HEAD; exact source identities remain in experimental manifests. |
| IntroClass | Local checkout HEAD `897fd9ca72a4cd2fa0884b6d2d9d09a95603cb65`; [BSD-3-Clause-form notice](external/benchmark-notices/IntroClass-LICENSE.txt), copyright ProgramRepair | [Pinned notice](https://github.com/ProgramRepair/IntroClass/blob/897fd9ca72a4cd2fa0884b6d2d9d09a95603cb65/LICENSE). Source/binary notice retention and non-endorsement conditions apply where this grant covers the material. |
| Codeflaws | Local checkout HEAD `aefae75d8546b5e49e7d9489d51a908d5ee9eddd`; [MIT notice](external/benchmark-notices/codeflaws-LICENSE.txt), copyright Shin Hwei Tan | [Pinned notice](https://github.com/codeflaws/codeflaws/blob/aefae75d8546b5e49e7d9489d51a908d5ee9eddd/LICENSE). Downloaded Codeforces submissions and other imported content need scope/ownership review. |

## Licensing decisions still required

GPLv3 sections 4–5 address notice/license retention, modified-work notices and licensing of covered combinations; corresponding-source obligations also matter if binaries are later distributed. Keeping a license file alone does not resolve the combined work's obligations. Whether adapters/independently authored modules form a covered combination requires an appropriate copyright/institutional assessment. A GPLv3-compatible licensing route for the combined software is an option for review, not a selection here. Do not assume that a permissive root license can override upstream copyleft.

Preserve existing upstream copyright, license and warranty notices. Original vendor bytes are unchanged; disposable-copy instrumentation and independently authored adapters are described in UPSTREAM.md. Exact changes and ownership of the original contribution require author/institutional confirmation before release. Benchmark repository licenses do not automatically settle every downloaded submission, test, paper extract or derivative dataset. Numerical research observations, benchmark-derived input strings, mirrored source and documentation should be reviewed as distinct materials. No blanket data license is assigned.

## Research references instead of paper-text redistribution

- Grammar2Fix: *Human-in-the-Loop Oracle Learning for Semantic Bugs in String Processing Programs*, [publisher record](https://doi.org/10.1145/3533767.3534406).
- ISONOISE: *Isolating Noisy Labelled Test Cases in Human-in-the-Loop Oracle Learning*, [arXiv record](https://arxiv.org/abs/2506.13273).

The SVM public derivative omits `grammar2fix.txt` and `isonoise.txt`, plus historical `methodology.txt` and `proposal.txt`. These are not scientific measurements or model features. Historical LR/DT runners nevertheless verify their hashes through the original artifact index; the public derivative is not a drop-in replacement for that complete historical input. Complete originals are privately preserved; their permissions are not inferred. The historical artifact_index.json remains unchanged and may name the omitted documents; results/pilots/index.json is the public member allowlist. Cite/link the research records rather than redistributing unnecessary extracted copies. The proposal's personal administrative details are not published in the derivative.

Historical rerun boundary: `ngram_logistic_regression_development.py` checks every SVM artifact-index entry, and `ngram_decision_tree_development.py` checks both prior indices. The derivative deliberately lacks four indexed documents. Use the privately preserved original bundle for exact historical gate verification, subject to permissions; do not rewrite old hashes, silently skip checks or describe the public derivative as a complete historical execution package. Mode A saved-result reporting does not use this index.

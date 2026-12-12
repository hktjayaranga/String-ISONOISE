# String-ISONOISE

String-ISONOISE investigates noisy-label isolation in human-in-the-loop oracle learning for string-input programs. The official full research title and citation author list await confirmation against the final dissertation; the software project name is **String-ISONOISE**.

## Overview

Human-in-the-loop oracle learning builds an automatic test oracle from labels supplied by a person. Incorrect labels can affect the learned oracle and subsequent debugging. String-ISONOISE extends the disagreement-based isolation idea of [ISONOISE](https://github.com/charakageethal/ISONOISE) to string inputs with [Grammar2Fix](https://github.com/charakageethal/grammar2fix) integration. It identifies suspicious training labels, obtains trusted relabelling responses and rebuilds its detection oracle.

The production **detection oracle is a feature-based Decision Tree**, using raw character unigram/bigram counts and component/serialized-input lengths. It is distinct from the native Grammar2Fix grammar/DFA oracle. This repository contains the implementation, experiment source, relevant pilot evidence, saved experimental measurements and reporting code—not the complete development workspace.

## Reproduction scope

| Level | Scope | Status |
|---|---|---|
| 1 — Core algorithm | Inspect/use the checkout implementation and synthetic demonstration | Tested software scope with scientific dependencies; benchmark integrations require additional inputs |
| 2 — Saved results | Regenerate analysis, tables, figures and qualified summaries from included measurements | Verified in the recorded reporting environment |
| 3 — Scientific experiments | Recreate original benchmark learning, pilots and fixed-evidence campaigns | Unverified; external evidence, historical environments and guarded execution bindings required |

Level 2 verification does not independently validate the experiments or establish Level 3.

## Repository guide

| Directory | Contents |
|---|---|
| `src/` | Authoritative 63-file String-ISONOISE implementation and Grammar2Fix/oracle adapters |
| `experiments/` | Existing classifier, diagnostic and experiment interfaces |
| `tools/` | Final/versioned workers, benchmark preparation, metrics and guarded controllers |
| `config/` | Preserved scientific configurations and subject/policy definitions |
| `assessments/` | Scientific qualification, protocol and reconciliation source/documents |
| `external/` | Pinned Grammar2Fix files, integrity manifest and benchmark license notices |
| `results/` | Pilot bundles, selected RQ1 evidence and parameter-selection/audit products |
| `analysis/` | Compressed analysis inputs, unchanged R calculations and environment provenance |
| `reproduction/` | Portable saved-result runner, validation, restoration and reference fingerprints |
| `environment/` | Reporting requirements and recorded versions |
| `tests/` | Scientific/software tests; some historical suites require external fixtures |
| `docs/` | Scientific interfaces, limitations, external-evidence plan and verification scope |

Retained historical audits/reports also contain links to omitted or unavailable earlier products. They are historical evidence, not a complete executable provenance package; see the external-evidence and limitations documents.

Small versioned modules remain where final workers, dynamic imports or historical bindings require them. The public interface does not require navigating every historical controller.

## Installation and quick start

### Core scientific software

The package declares Python **>=3.10**, scikit-learn **1.7.2**, PyYAML, NumPy and SciPy. The bounded software-check environment used Python 3.13, NumPy 2.3.5, SciPy 1.16.3, PyYAML 6.0.3 and pytest 8.4.2. These are software-check versions, not certification of every historical scientific epoch. The upstream Python 3.7 environment is not the final core environment.

The declared checkout installation recipe is:

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[test]'
```

This recipe follows pyproject.toml; fresh dependency installation/solver availability was not tested during final publication preparation. Use the checkout for source-relative vendor resources. With the scientific dependencies available, run the tested interface from the repository root:

```bash
PYTHONPATH=src python3 -m string_isonoise.cli --help
demo_output=$(mktemp -d)
PYTHONPATH=src python3 -m string_isonoise.cli demo --output "$demo_output/demo.json" --seed 17 --N 30 --D 22
```

The fresh temporary directory avoids overwriting existing evidence. This **synthetic demonstration is a software usage example, not a benchmark result**. The Python API, accepted tuple/label representation and trusted-oracle contract are documented in [Scientific interfaces](docs/SCIENTIFIC_INTERFACES.md). The installed console entry point is `string-isonoise`; installed-wheel/vendor relocation remains unverified.

### Saved-result reporting

Mode A uses standard-library Python (3.9+) and the recorded R **4.4.3**, ggplot2 **3.5.2**, scales **1.4.0** and transitive package/rendering versions, including Cairo/font support. With your own Conda installation, the exact Linux x86_64 package specification is:

```bash
conda create --prefix "$PWD/.reporting-env" --file analysis/final-dissertation/provenance/conda-explicit-linux-64.txt
conda activate "$PWD/.reporting-env"
```

The recorded explicit package set was tested using verified cached packages in a fresh isolated environment. Availability of old remote URLs and other hosts is not guaranteed. The alternative environment/reporting.yml solver request is not an exact tested lock. See [environment instructions](environment/README.md); nothing installs automatically. Scientific campaigns require separate historical toolchains and benchmark environments.

## Experimental workflows and scientific settings

Included source covers classifier development/feature comparison, the revised 900-second parameter pilot and selection, two distinct native RQ1 studies (seven configurations and IVP256), and final fixed-evidence RQ2–RQ4 execution. Help/import checks do not certify campaign execution. Most scientific workflows **require external artifacts and environment preparation**; [Scientific interfaces](docs/SCIENTIFIC_INTERFACES.md) lists actual arguments, safeguards and status labels.

The reported fixed-evidence study preserves:

- Decision Tree random_state=17; raw character (1,2) counts and length features.
- N=30, D=22, strict score > D and uncapped correction.
- 95 subject identities and 90 exact configurations; quality observations cover 89/90 configurations.
- Requested noise rates 5%, 10%, 20%; 30 repetitions; 8,550 planned units and 8,347 verified units.
- NC, actual-query-matched RND, SISON and offline clean-reference FULL conditions. FULL is not a cost-free human intervention.
- RQ4 feature-based detection-oracle predictive recovery; distinct RQ1 populations/continuation boundaries.

Retrospective N10/D7 is sensitivity evidence and does not replace reported N30/D22. No unsupported performance claim is made.

## Experimental results and restoration

The 28 `analysis/final-dissertation/data/*.csv.gz` files include complete published run-level, condition, detection, pairing and disposition evidence, plus supporting exported summaries. Their compressed and original-byte identities, schemas and row counts are pinned in reproduction/inputs.json. Missing measurements are not imputed as zero.

| Fixed-evidence disposition | Units |
|---|---:|
| VERIFIED | 8,347 |
| FAILED | 199 |
| INTERRUPTED_UNRESOLVED | 2 |
| ATTEMPTED_UNVERIFIED | 1 |
| TERMINAL_TIMEOUT | 1 |
| Total | 8,550 |

Four `results/pilots/*.tar.gz` collections contain **456 preserved members**. The SVM public derivative excludes four non-experimental paper/proposal/methodology extracts; the complete historical bundle remains private. Retained scientific members are byte-identical. Seventeen duplicate RQ1 CSV paths restore from canonical saved CSVs:

```bash
evidence_parent=$(mktemp -d)
python3 -B reproduction/restore_evidence.py --collection all --output "$evidence_parent/evidence"
```

This restores 473 included files, not every historical artifact. [Pilot documentation](results/pilots/README.md) records the exclusions and original-index boundary. The November 19 reconciliation, N30/D22 freeze and independent parameter audit remain present. Regenerable tables/figures are generated outside the source tree rather than duplicated in Git; compact reference fingerprints preserve comparison identities.

## Reproduce saved results

After preparing the reporting environment, run:

```bash
bash reproduction/run_saved_results.sh --validate-only
bash reproduction/run_saved_results.sh --check
bash reproduction/run_saved_results.sh
```

The first command verifies inputs and CSV accounting. The second also checks reporting dependencies. The third decompresses original input bytes into a fresh output directory, runs unchanged R calculations, generates tables, 18 figure-input CSVs, 18 PDF/PNG figure pairs and qualified summaries, and checks 76 compact references. The default is a new reproduction-output/ directory; existing output directories are refused. Use `--output /absolute/path/to/new-results` for another fresh location. [Detailed instructions](reproduction/README.md) explain logs, actual environment records and validation boundaries.

No raw exporter, scientific campaign or historical raw-evidence sealing workflow runs in Mode A. The analysis is descriptive; no new significance test, confidence interval or effect-size method is introduced.

## Verification and limitations

Recorded Phase 4 reproduction passed **76/76 references**, with zero numerical differences across **445,164 CSV rows**. Phase 5 selected tests passed: 145 scientific synthetic/unit tests, 14 reproduction tests and 10 additional restoration/security fixtures. CSV validation passed 283,798 counted assertions. The authoritative source and original R calculations remain preserved. These are identified historical checks; fresh preparation checks and any rerun are summarized in [verification scope](docs/VERIFIED_REPRODUCTION.md).

[Scientific limitations](docs/LIMITATIONS.md) include pilot eligibility/exposure, related-task/source exposure, retrospective parameter sensitivity, 203 incomplete units, configuration coverage, RQ1 continuation/undefined-F1 conventions, multiple environment epochs, RQ4 scope and missing historical sources/toolchains. Final dissertation alignment remains pending. Reproducing saved measurements does not establish independent experimental validity.

## External artifacts, citation and licensing

Full scientific reproduction needs original raw runs, frozen clean/validation packages, noise/trusted-call/failure evidence, native RQ1 records, selected benchmarks and immutable source/environment/authority bindings. These are **not publicly deposited**; there are no verified download links or archive DOIs. [External artifact plan](docs/EXTERNAL_ARTIFACTS.md) distinguishes required scientific evidence from comparison-only and optional historical records. The lightweight artifact supports Levels 1–2 without claiming Level 3.

Final citation authorship and official title are pending author confirmation; the CITATION.cff draft remains private. No repository URL, DOI, release date or version is invented. No root license has been selected or approved. See [third-party notices](THIRD_PARTY_NOTICES.md), [UPSTREAM.md](UPSTREAM.md) and [release review](docs/RELEASE_REVIEW.md). This is a publication candidate; public release requires outstanding licensing, privacy, redistribution and author/institutional approvals.

## Experimental Evidence

The final experimental execution status is available
in the [evidence directory](evidence/).
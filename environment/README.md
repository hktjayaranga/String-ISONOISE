# Reporting environment (Mode A)

Python 3.9+ uses only its standard library. R 4.4.3, ggplot2 3.5.2 and scales 1.4.0 are recorded direct dependencies. `reporting-versions.json` preserves the full recorded installed-package list, platform and BLAS evidence. The bounded R preflight checks the recorded namespace/dependency versions and Cairo/PNG capabilities. Fonts, locale (`C.UTF-8`), timezone data (`Asia/Colombo`), Cairo, fontconfig and FreeType affect rendering. A sans font must be available. Font substitution and system rendering differences require comparison against the recorded figure fingerprints.

Phase 3 prepared a fresh isolated environment from the recorded explicit Linux x86_64 package set using verified cached packages. R 4.4.3, recorded R package versions, Cairo/PNG support and the complete saved-result reporting workflow passed. All 76 reference comparisons passed. This establishes the tested explicit environment on that host; remote package availability, the alternative solver request and other operating systems remain unverified.

To prepare the recorded Linux x86_64 environment with your own Conda installation:

```bash
conda create --prefix "$PWD/.reporting-env" --file analysis/final-dissertation/provenance/conda-explicit-linux-64.txt
conda activate "$PWD/.reporting-env"
```

This uses recorded package URLs/builds, not the bundled runtime directory. Availability of old URLs and compatibility with a new host are not guaranteed. Review that immutable specification before use. Alternatively, a portable solver request is provided:

```bash
conda env create --prefix "$PWD/.reporting-env" --file environment/reporting.yml
conda activate "$PWD/.reporting-env"
bash reproduction/run_saved_results.sh --check
```

`reporting.yml` is deliberately labelled an untested solver request, not an exact lock. Transitive versions may differ; strict preflight will report differences instead of silently accepting them. Use the explicit recorded environment when possible, or obtain a separately reviewed environment derivative. Do not weaken checks or silently change statistical behavior. No R `renv` installation or package cache is required by the workflow. No scientific-execution environment is specified here.

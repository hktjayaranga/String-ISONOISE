# Reproduce analysis from saved results (Mode A)

Mode A uses saved measurements, not new String-ISONOISE experiments. It was tested in a fresh isolated reporting environment with the original workspace hidden. Full scientific reproduction (Mode B) remains unverified and requires external evidence.

1. Prepare the recorded reporting environment in [environment/README.md](../environment/README.md). R 4.4.3, ggplot2 3.5.2 and scales 1.4.0 are required; nothing installs automatically.
2. Check inputs and dependencies:

```bash
bash reproduction/run_saved_results.sh --validate-only
bash reproduction/run_saved_results.sh --check
```

3. Reproduce all tables, 18 figure-input CSVs, 18 PDF/PNG figure pairs and the qualified report:

```bash
bash reproduction/run_saved_results.sh
# Alternatively choose a new output directory:
bash reproduction/run_saved_results.sh --output /absolute/path/to/new-results
```

The script locates the repository from its own location, so it also works by absolute script path from another working directory. Set `REPORTING_RSCRIPT` or `REPORTING_PYTHON` to select executables. The default output is `reproduction-output/`; existing output directories are refused. Original evidence and private preparation locations cannot be output targets. No exporter, historical raw validator, scientific controller or sealing workflow runs.

## Lossless inputs and comparisons

All 28 CSVs are published once as `.csv.gz` under `analysis/final-dissertation/data/`. `inputs.json` preserves each original name, SHA-256, byte size, schema and row count, plus its compressed identity. The wrapper verifies both identities and decompresses only into memory for validation or a fresh output's `data/` directory. The original R analysis reads the original uncompressed byte sequences and is unchanged.

Fresh CSV checks preserve planned/failed dispositions, matched budgets, confusion arithmetic, undefined reasons, exact-rational paired outcomes, secondary-panel/environment accounting and separate RQ1 populations. The eight frozen undefined seven-study F1 values remain unchanged. These are CSV-scoped checks, not raw-data provenance, ground-truth, training/held-out-isolation or experimental-validity certification.

`comparison_inventory.json` contains 76 compact reference fingerprints established by Phase 3: byte-exact CSV/PNG/caption identities, strict Cairo-PDF logical-object fingerprints and an exact scientific-report-section fingerprint. PDF dates and derived stream lengths/xref offsets are excluded; drawing/font objects are retained. No original figures/tables or private preparation records are runtime dependencies. Unexpected differences fail closed; restore the verified historical reference for investigation rather than widening tolerances. PNG byte checks can fail on another rendering environment even when a figure appears similar; review it explicitly.

Outputs include staged CSVs, tables, figure inputs, figures, report/captions, actual R session/package data, command logs, `SAVED_INPUT_VALIDATION.json` and `SAVED_OUTPUT_COMPARISON.json`. Failures retain logs. Automatic fingerprints do not claim fresh visual inspection or scientific validity. Complete 76-reference comparison and visual verification are recorded separately during publication preparation.

## Restore supporting evidence

Four pilot collections preserve 456 included original-byte members. The SVM public-v1 derivative intentionally omits four non-experimental paper/proposal/methodology text documents; it does not restore the entire historical460-member set. Duplicate sealed RQ1 CSV tables have canonical representations among the 28 compressed CSVs. To materialize their original paths into a fresh generated workspace:

```bash
python3 -B reproduction/restore_evidence.py --collection all --output /absolute/path/to/new-evidence-workspace
```

The utility validates bundle/member hashes and rejects unsafe members and existing outputs. It does not restore absent raw campaigns, benchmarks, approvals or historical toolchains; see [external artifacts](../docs/EXTERNAL_ARTIFACTS.md). Tests: `python3 -B reproduction/test_saved_results.py`.

The analysis remains descriptive: no new significance test, confidence interval, aggregation, endpoint or effect-size method is introduced. Missing-pair bounds are not confidence intervals. See [limitations](../docs/LIMITATIONS.md) and [scientific workflows](../experiments/README.md). Licensing/privacy, authoritative dissertation alignment and public deposition remain unresolved; this is a local candidate, not approved public release.

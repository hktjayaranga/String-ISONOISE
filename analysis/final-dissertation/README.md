# Saved reporting inputs and original analysis source

Use `bash reproduction/run_saved_results.sh` from the repository root (or invoke that script by absolute path). The original `run.sh`, exporter, raw validator and seal are historical source requiring external evidence; they are not the portable Mode A command.

All 28 original CSV byte sequences are published as deterministic `.csv.gz`. The Mode A adapter verifies compressed and original identities and stages originals into a new output directory. `scripts/analysis.R` is unchanged. Generated tables, figures, figure inputs, reports and historical raw-validation receipts are privately preserved instead of tracked here. Their compact verified identities are in `reproduction/comparison_inventory.json`; no private reference is opened during reproduction.

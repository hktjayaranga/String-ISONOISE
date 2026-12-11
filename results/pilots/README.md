# Classifier-development and clean-diagnostic evidence

The four deterministic `.tar.gz` collections publish **456 original-byte members** (460 historical members minus four explicitly excluded non-experimental text documents), from clean-detection diagnostics, SVM, Logistic Regression and Decision Tree development. This includes structured nested/run/fit records, configuration, reproducibility and summary evidence, and valid negative results. No schema conversion or observation filtering was performed; aggregate summaries are not relabelled as run-level data. The index records each original relative path, size, mode and SHA-256.

Restore into a new workspace with:

```bash
python3 -B reproduction/restore_evidence.py --collection pilots --output /absolute/path/to/new-pilot-workspace
```

Review `report.md`/`summary.json`, `configuration.json`, fit/prediction records, feature-size/importances and direct-comparison records inside each applicable collection. The SVM public-v1 derivative omits grammar2fix.txt, isonoise.txt, methodology.txt and proposal.txt. These documents are not measurements or features, but historical LR/DT integrity gates require them through artifact_index.json; complete originals remain private. See THIRD_PARTY_NOTICES.md for verified research references. The unchanged historical artifact_index.json still lists original documents; index.json is the public transport membership, and omission is intentional. Other provenance/benchmark redistribution review remains. For final learner parity and feature selection read `docs/DECISION_TREE_INTEGRATION.md` and the retained production-parity implementation. Do not infer a completed systematic mutation-strategy comparison from these collections.

The revised 900-second pilot freeze/selection report remains under `results/stage5/g2f600/revised-benchmark-timeout-pilot/`. Its independent audit is in `reports/nd_parameter_selection_audit/`. The November 19 reconciliation is retained at `assessments/pilot-scope-reconciliation-20261119/REPORT.md`. Six historical subjects were later ineligible; development exposure and retrospective N10/D7 sensitivity are disclosed. The reported final experiment remains N30/D22.

BG mixed staging outputs and source-incomplete EDSM material are privately preserved, not presented as verified final comparisons. Their missing verified/source evidence and implications remain in `docs/LIMITATIONS.md`. Historical exact execution, toolchains, references and redistribution permissions are not certified simply because saved files are available. No pilot was rerun.

Historical rerun boundary: `ngram_logistic_regression_development.py` checks every SVM artifact-index entry, and `ngram_decision_tree_development.py` checks both prior indices. The derivative deliberately lacks four indexed documents. Use the privately preserved original bundle for exact historical gate verification, subject to permissions; do not rewrite old hashes, silently skip checks or describe the public derivative as a complete historical execution package. Mode A saved-result reporting does not use this index.

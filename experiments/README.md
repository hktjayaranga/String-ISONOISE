# Scientific workflow map

See [scientific interfaces and command status](../docs/SCIENTIFIC_INTERFACES.md) for exact arguments, evidence/environment requirements and software-test boundaries. Generic early CLI pilot/final commands are historical interfaces and do not replace the final versioned worker workflows.

Mode A is the tested public entry point: `bash reproduction/run_saved_results.sh`.

The scientific interfaces below are retained source, not newly certified full reproduction commands. Install the separate scientific dependencies in `pyproject.toml`/`requirements.txt` and restore external inputs first. Do not use reporting Python/R alone as the scientific environment. Inspect help before constructing requests; this document does not grant or manufacture execution authorizations.

| Workflow | Actual retained implementation | Boundary |
|---|---|---|
| Core tooling | `PYTHONPATH=src python3 -m string_isonoise.cli --help` | Actual CLI; scientific subcommands require explicit parameters and inputs. No scientific defaults are introduced. |
| SVM/LR/DT development | `experiments/evaluate_ngram_linear_svm.py`, `evaluate_ngram_logistic_regression.py`, `evaluate_ngram_decision_tree.py` | Each argparse interface requires saved source evidence/output paths; DT additionally requires SVM/LR results. Restore pilot paths into an isolated scientific workspace. |
| Classifier parity | `experiments/verify_production_parity.py`, `src/string_isonoise/evaluation/` | Preserve recorded learner/feature evidence; no new pilot is authorized by documentation. |
| Parameter pilot/selection | `tools/stage5/`, `experiments/select_parameters.py`, `reports/nd_parameter_selection_audit/` | Revised 900-second evidence, freeze/report and audit retained. Historical gates/manifests require restoration. N30/D22 remains the final setting. |
| Benchmark preparation | `tools/expanded_v7` through `expanded_v18`, `assessments/`, core CLI C-build/export commands | Requires pinned benchmark/input identities and toolchains; versions are transitive dependencies, not disposable copies. |
| RQ1 seven configurations | `tools/full_rq1_seven_subject_v1/__main__.py`, shared `full_rq1_campaign_v3/` and fatal/replay modules | Actual inspect/static/workflow/session/verify hierarchy retained. Historical manifests, qualification and service bindings remain external requirements. |
| RQ1 IVP256 full / continuation | `tools/full_rq1_ivp_full_v1/cli.py`, `tools/full_rq1_continuation_v2/cli.py` | Actual inspect/check/run/resume/verify/analyze interfaces; no new simplified run command bypasses guards. |
| RQ2–RQ4 | `tools/final_95/worker.py` → `expanded_v11/execution_worker.py` → `expanded_v10/worker.py` → `expanded_v9/unit.py` | Worker takes a bound request path, not generic arbitrary parameters. Original authorization, domain, resource, seed, noise, budget and failure checks remain. |
| Scientific verification | Versioned worker verification modules, assessment audits and original analysis exporter/validator | Requires original raw evidence; not used by Mode A and not a fresh raw-validation claim. |

Most small versioned/controller source is deliberately retained: dynamic loaders, subprocess commands and historical hash bindings make aggressive pruning unsafe without full scientific reproduction. `docs/RETENTION.md` records this limitation. Existing README/config/protocol text may describe superseded pilots; it does not supersede the final reported scope or authorize new execution. No scientific campaign was run during minimization.

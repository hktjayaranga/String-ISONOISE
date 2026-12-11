# Scientific interfaces and verification boundaries

The authoritative implementation is `src/string_isonoise/` (63 original Python files). The tested saved-result workflow is separate from scientific execution. Old versioned workers remain because final execution imports them. Do not substitute the early generic CLI final/pilot runner for the reported final campaign.

## Status vocabulary

**TESTED** means the named bounded action actually ran. A tested `--help` or import does not test a campaign. **STATICALLY VERIFIED** means code/arguments were inspected. **REQUIRES EXTERNAL ARTIFACTS** and **REQUIRES ENVIRONMENT PREPARATION** identify execution blockers. **HISTORICAL ONLY** identifies superseded interfaces for interpreting old evidence. **UNVERIFIED** means the relevant execution has not been demonstrated. None grants new campaign authorization or public-release permission.

## Core interface — TESTED with synthetic data

From the checkout root, with Python >=3.10 and the scientific dependencies from `pyproject.toml`/`requirements.txt` available:

```bash
PYTHONPATH=src python3 -m string_isonoise.cli --help
PYTHONPATH=src python3 -m string_isonoise.cli demo --output NEW_DEMO_JSON --seed 17 --N 30 --D 22
```

Replace `NEW_DEMO_JSON` with a fresh output filename outside preserved evidence. The historical scientific CLI writer can overwrite an existing file; it does not inherit Mode A's output-directory refusal. The synthetic demo interface was executed with these parameters into a new isolated output. Its result is an implementation demonstration, never empirical performance. No benchmark or external campaign package is required. The package declares the installed console entry point `string-isonoise = string_isonoise.cli:main`; installed-wheel/vendor relocation was not tested. Use the checkout for source-relative vendor resources. Scientific test runtime used Python 3.13, scikit-learn 1.7.2, numpy 2.3.5, scipy 1.16.3, PyYAML 6.0.3 and pytest 8.4.2; this is a software-check environment, not certification of every historical experiment epoch.

The actual Python API is `string_isonoise.core.algorithm.string_isonoise(T, tf, D, N, HR, context, rng, *, learner=..., disagreement=...)`. Inputs are nonempty tuples of string components; `T` maps them to explicit `Label.PASS`/`Label.FAIL` enum values (serialized values `Pass`/`Fail`). `tf` is a failing `LabelledTest`; `context` is `Grammar2FixContext.from_input(f, fmin, allowed_characters=None)`. Inputs must satisfy the context's serialization round trip and arity/domain restrictions; JSON evidence represents tuples as arrays. `HR` returns an explicit Label; `rng` is an explicit `random.Random`. Pass a copied T if the caller must retain its original labels. The result includes corrected T, rebuilt OD, corrections C, unique trusted-query count QR, cached labels V, trace and completion status. Exceptions may carry partial audit state and must not be counted as successful observations.

| Component | Actual source / function | Preserved behavior |
|---|---|---|
| Isolation | `core/algorithm.py:string_isonoise` | Strict score > D, serialized-input tie order, uncapped correction, cached trusted labels, OD rebuild after correction |
| Disagreement/neighbourhood | `core/disagreement.py:calculate_string_disagreement` | Remove target, generate N eligible mutations, pseudo-label with OD, fit alternatives, count disagreement with recorded target label; HR is not an input |
| Mutation | `core/mutation.py:mutate_component`, `mutate_string` | Delete/Insert/Shuffle on components; 1–19 operations per component, fixed insertion alphabet, redraw inapplicable deletion, at most 1,000 eligibility attempts; exhaustion is a failure |
| Features | `core/detection_features.py:ExactCharacterCounts`, `length_features` | Raw case-preserving character unigram/bigram counts plus component/serialized lengths; fresh training-only vocabulary |
| Learner | `core/detection_oracle.py:classifier_parameters`, `build_detection_oracle` | DecisionTreeClassifier, random_state=17, unchanged frozen parameters; no ground-truth access in detection fitting |
| Trusted protection | `core/trusted_set.py:trusted_inputs`, `general_inputs` | Protect initial f and stored inputs serializing to fmin |
| Random baseline | `experiment/random_relabelling.py:random_relabelling` | Sample eligible inputs without replacement to actual SISON QR; fixed-evidence worker audits actual calls |
| Grammar2Fix | `grammar2fix/baseline.py`, `grammar2fix/baseline_worker.py`, `grammar2fix/c_baseline_worker.py`, `grammar2fix/evidence_loader.py`, `oracle/` | Pinned vendor source, disposable-copy instrumentation, clean evidence/context loading and genuine buggy/reference oracle adapters; see UPSTREAM.md |

Paths in the component table are relative to `src/string_isonoise/`. The named scientific entry point is also aliased as StringISONOISE. Software tests cover threshold boundaries, trusted inputs, mutation boundaries/exhaustion, target removal/pseudo-labels, feature parity, label correction/rebuild and query matching. They do not establish empirical effectiveness.

## Classifier development and clean diagnostics

The following help commands are **TESTED**. Scientific reruns are **REQUIRES EXTERNAL ARTIFACTS / REQUIRES ENVIRONMENT PREPARATION**, with exact historical reproduction **UNVERIFIED**:

```bash
PYTHONPATH=src python3 experiments/evaluate_ngram_linear_svm.py --help
PYTHONPATH=src python3 experiments/evaluate_ngram_logistic_regression.py --help
PYTHONPATH=src python3 experiments/evaluate_ngram_decision_tree.py --help
PYTHONPATH=src python3 experiments/verify_production_parity.py --help
PYTHONPATH=src python3 experiments/diagnose_clean_detection.py --help
```

SVM requires `--source --output`. LR additionally requires `--svm-results`; DT requires both `--svm-results --logistic-results`. Parity requires `--source --b3-results --output`. Source means the clean-detection evidence tree expected by the evaluator, not an arbitrary CSV. Clean diagnostics require seed, Grammar2Fix/oracle timeout and output arguments, with subjects/benchmark paths as shown by help. It can execute full Grammar2Fix work and is not a bounded check. The four pilot bundles restore byte-exact original paths using `reproduction/restore_evidence.py`; see `results/pilots/README.md`. Restoring the 456 included members does not provide missing benchmark programs or historical environments. Four non-experimental SVM paper/proposal/methodology extracts are intentionally omitted from the public derivative; complete originals remain private. Evaluators write configuration, summary/report and nested fit/prediction/comparison artifacts; detailed original products remain in the bundles. BG mixed staging and source-incomplete EDSM are not certified final comparisons. No completed systematic mutation-strategy comparison is claimed.

## Revised parameter selection

`tools/stage5/launch_revised_campaign.py` is the actual guarded development launcher: its argparse flag is `--execute-approved-campaign`. It invokes approval/preflight and frozen-package audits before units, then `revised_timeout_900.run_revised_unit`. `revised_timeout_900.py` is a library, not a standalone campaign CLI. Relevant config files are `config/pilot.yaml`, `subjects_stage5_g2f600_pilot.yaml`, `stage5_revised_benchmark_timeout_900.yaml`, `subjects_stage5_revised_timeout_overrides.yaml`, `stage5_revised_selection_policy.yaml` and `stage5_revised_noise_rate_policy.yaml` (where present; inspect actual policy references before execution). The launcher and `python3 -m tools.stage5.postrun_selection_optimized --help` were **TESTED for help only**. Actual execution is **REQUIRES EXTERNAL ARTIFACTS**: frozen experiment plan/preparation, clean allocation, raw receipts, noise/preflight and immutable approval bindings, plus benchmark/watchdog environments. Historical revised source identities must not be silently rebound to current source.

The selection interface offers `show-authorization` and `create-selection-report`, not an unrestricted standalone selector. Its original output is `results/stage5/g2f600/revised-benchmark-timeout-pilot/selection-report.json`; the development freeze is beside it. Both retained files record N30/D22. Independent audit is `reports/nd_parameter_selection_audit/`; November 19 reconciliation is `assessments/pilot-scope-reconciliation-20261119/REPORT.md`. Retrospective N10/D7 remains sensitivity evidence. Generic `experiments/select_parameters.py` and generic CLI `run-all`/metric views are **HISTORICAL ONLY** for final-campaign instructions and must not be advertised as the revised/final execution interface.

## Native RQ1: separate studies

These help commands are **TESTED**, not executed studies:

```bash
PYTHONPATH=src python3 -m tools.full_rq1_seven_subject_v1 --help
PYTHONPATH=src python3 -m tools.full_rq1_ivp_full_v1.cli --help
PYTHONPATH=src python3 -m tools.full_rq1_continuation_v2.cli --help
```

Seven-study `inspect`/`verify` take `--manifest`; `static-check`, `workflow`, `session`, `host-only` additionally require exact `--authorization --phase PILOT|FULL`, with separate resume authority where applicable. Preparation/regression commands shown in help are historical guarded operations, not shortcuts. IVP full exposes `inspect/check/host-check/run/resume/verify/analyze`, `--manifest`, `--authorization`, `--phase FULL`, `--readiness` and `--resume-authorization`. Continuation uses its frozen internal manifest and `--authorization`, readiness/resume arguments. Run/resume require fresh same-service readiness; do not bypass that gate.

Full execution is **REQUIRES EXTERNAL ARTIFACTS / REQUIRES ENVIRONMENT PREPARATION**: native Grammar2Fix benchmark/input packages, original manifests/qualification/approval hashes, consumed-job/checkpoint ledgers, original service/cgroup/timeouts and historical toolchain. Source profiles bind the IVP full-release and 80-job continuation assessments, not a newly pooled population. Outputs include per-job learning/evaluation records, ledgers and completion/failure verification, later sealed by separate reporting workflows. Keep seven-configuration and IVP256 results separate; 40 consumed continuation jobs and 80 never-started jobs have distinct historical boundaries. The saved CSVs preserve the final accounting; full run portability is **UNVERIFIED**.

## Fixed-evidence RQ2–RQ4

The finite public dispatch interface is `PYTHONPATH=src python3 -m tools.final_95.controller --help` (**TESTED for help only**). Its positional arguments are `inspect|check|run CAMPAIGN_JSON`; `run` also requires `--batch` naming an exactly approved finite batch. Actual inspect/check/run are **REQUIRES EXTERNAL ARTIFACTS / REQUIRES ENVIRONMENT PREPARATION**, not newly executed checks. The controller validates acceptance/authority, builds requests with the frozen 900-second unit limit, dispatches the same worker chain and stops on unsuccessful completion without retry. Do not invent a campaign JSON or batch authority.

The final module command shape is `PYTHONPATH=src python3 -m tools.final_95.worker REQUEST_JSON`. It is **STATICALLY VERIFIED / REQUIRES EXTERNAL ARTIFACTS / REQUIRES ENVIRONMENT PREPARATION**, not a ready-to-run campaign. This sys.argv interface has no argparse `--help`; do not pass `--help` as a request file. Imports of all four chain modules were **TESTED** without calling main/execute:

`final_95/worker.py` → `expanded_v11/execution_worker.py` → `expanded_v10/worker.py` → `expanded_v9/unit.py:execute`.

The request binds `scope`, subject/source identities, campaign, output, evidence/receipt, validation, build, seed/rate, unit_timeout, algorithm/environment hashes and resource mode. Campaign bindings include accepted_manifest, dataset_acceptance_receipt, production_dataset, unit_manifest, parameters, implementation, runtime_policy, environment and cohort; authorizers validate more than field presence. Required external clean packages contain context/manifest/evidence/provenance and source mirrors; held-out validation must be disjoint. Accepted 95-subject/90-configuration membership, package/split checksums and original authorizations must be restored, never fabricated.

`expanded_v9/unit.py` calls String-ISONOISE with D22/N30, matches RND to actual SISON QR and independently audits trusted calls before evaluating NC/RND/SISON/FULL. It writes raw_evidence_bundle.json, trace.json, trusted-call JSONL, four condition JSONs and result.json; outer workers add profiling/resource/failure records. Historical systemd/cgroup limits, approved memory policy, watchdog/compiler and environment identities remain execution requirements. No wrapper bypasses those checks. Saved-result reproduction does not require this infrastructure.

## Saved results, restoration and release boundary

The three commands in `reproduction/README.md` are **TESTED**: validation and environment preflight were rerun during this interface review; complete 76-reference numerical/figure reproduction remains the successful Phase 4 run. No reporting code/input/environment change was made here, so full regeneration was not repeated. Compressed restoration, traversal/symlink rejection, integrity failure and overwrite refusal were freshly checked using private synthetic fixtures.

`docs/EXTERNAL_ARTIFACTS.md` defines the required unavailable external evidence. Earlier protocol drafts, capped descriptions and old final/go statements are historical evidence, not the authoritative final scope or fresh release approval. `docs/LIMITATIONS.md` preserves eligibility/exposure, sensitivity, incomplete units, RQ1 and RQ4 scope, historical sources/toolchains and dissertation limitations. Citation and root licensing remain for author/institutional review. No scientific campaign or new pilot was run for this guide.

Public SVM derivative qualification: four non-experimental documents are omitted, while the original artifact_index.json is retained. LR/DT historical runners iterate that complete index before execution. The derivative is therefore suitable for inspecting saved pilot observations, but exact LR/DT reruns need the original full bundle and its historical environment/inputs. No guard was weakened; Mode A does not depend on these documents.

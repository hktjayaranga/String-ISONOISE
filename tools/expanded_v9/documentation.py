"""Create prospective review documents; never approves a policy or dataset."""
from .common import *


def write(name,text):
    with (OUT/name).open('x') as f:f.write(text.strip()+'\n')


def main():
    write('README.md',f'''
# V9 pre-execution compatibility and reporting audit

All outputs in subject_smokes are disposable engineering evidence. No reserved-final units or full Grammar2Fix RQ1 experiment were run. Fresh clean Grammar2Fix generation here only prepares fixed-evidence smoke inputs. All scientific decisions remain pending.

Read production_readiness_verification.json and compatibility_matrix_200_FINAL.csv for verified counts, exact stages and failure evidence. Source identities are the unchanged V7 200-subject archive-derived manifest: 81 Codeflaws, 80 Syllables, 35 Checksum, four QuixBugs; 132 source/reference/original-suite configurations. Proposed unit manifest contains 18,000 design identities, each with four conditions. These are not 18,000 unique programs.

Deliverables:

1. compatibility_matrix_200_FINAL.csv/json: all 200 accounted for, including independent clean-label audit and final-controller revision outcomes.
2. subject_smokes/000..199/: source mirrors, compilation commands/diagnostics, original/proposed input probes, fresh learning evidence, independent label checks, noise replay, condition raw evidence, trusted-call logs, controller claims/completions and errors.
3. controller_usage.md and `{ROOT/'tools/expanded_v9/controller.py'}`: guarded final controller, create-only unit publication and safe explicit resume.
4. final_regression_tests.xml/log and controller_test_report.json: actual tests, limits and untested production approval path.
5. proposed_unit_manifest_18000.json and proposed_unit_manifest_verification.json.
6. result_schema.md/json and executable schema.py reconstruction checks.
7. prespecified_statistical_analysis_plan.md.
8. `{ROOT/'tools/expanded_v9/analysis.py'}`, results_index.py and regenerate.py: reusable genuine-data pipeline.
9. synthetic_fixture_verified/ and synthetic_figures_verified/: deliberately synthetic fixtures, six PDF/SVG/PNG plot families and tables. NEVER scientific findings or dissertation results.
10. production_readiness_verification.json, historical_preservation.json and verification_commands.md.
11. remaining_scientific_approvals.md: all D1–D7 and exact additional runtime/input bindings.
12. next_safe_action.md: preparation and approval gate.

The initial namespace_precheck_failed_attempt contains a preserved containment-check defect: the unchanged V7 helper intentionally rejected a V9 destination before any programs ran. V9 now has an isolated namespace bridge; no historical guard was weakened. Earlier synthetic_plot_tests are intermediate layout checks; use only synthetic_figures_verified for plot QA. No synthetic figure belongs in a final scientific results chapter.
''')
    write('controller_usage.md',f'''
# Prospective controller and usage

The historical final entry points in src/string_isonoise/experiment/runner.py and tools/stage5 bind different frozen cohorts and legacy reporting policies. They remain unchanged. The new `{ROOT/'tools/expanded_v9/controller.py'}` invokes the same frozen algorithm/model/mutations and independently corrected V7 metric adapter. Its final mode is not enabled by this assessment.

## Design

Unit = exact subject/family × nominal rate × indexed seed; N=30 mutation/disagreement trials per target, strict D>22 suspicion. N does not require 30 clean inputs. Seeds are 101*i for i=1..30, rates .05/.10/.20. All four conditions share the exact clean T and corruption manifest. NC keeps noise, RND uses exactly actual completed SISON HR calls, SISON runs the frozen algorithm, FULL is an offline clean-label upper bound. FULL is never described as free human intervention. New output summaries preserve requested rate and actual dose separately.

The controller verifies explicit D1–D7 evidence and expanded scope before output creation. It binds cohort, split, scientific protocol, parameters, implementation, environment, production dataset, runtime policy and exact unit manifest. It refuses disposable production data, changed sources, incomplete/mislabeled clean reference audits, missing evidence fingerprints, mismatched environment and unknown units. The approval attestation is an external human-authored record checked for structure/content integrity. It is not cryptographic identity authentication; researcher provenance must be independently reviewed. No signature is manufactured here.

Per unit: atomic exclusive mkdir claim; durable create-only JSON via fsync and exclusive link; supervised process group and parent-death guard; four paired outputs, raw labels/predictions/corruption manifest, actual trusted-call events; independent schema/metric reconstruction; durable completion receipt with artifact fingerprints. Failures publish null metrics and explicit partial completed/attempted query costs, not invented final scores. A failed/incomplete unit halts the campaign. No automatic retry exists.

Explicit --resume reuses only matching, fingerprint-verified terminal artifacts. It never reruns an unfinished claim and never overwrites results. An interrupted claim requires a researcher-approved amendment/new execution identity; repeated resume cannot silently replace it. Concurrent duplicate unit claims fail exclusively. The append-only campaign checkpoint is an event log, not an independent-results count. Indexing uses unit IDs and durable artifacts.

## Proposed limits requiring D6 approval

Final unit: 900 s wall; CPU 930 s hard guard; address space 1,536 MiB; file size 64 MiB; core dumps off; UID-scoped process limit 4,096; one final unit at a time; one BLAS/OpenMP/MKL thread. C calls: 2 s plus 2 s kill grace; Levenshtein: 2 s direct Python call; other QuixBugs: finite remaining unit deadline. Program-specific existing file/output limits still apply. Resource containment is not a security sandbox. The UID process cap is not a per-cgroup quota. These prospective limits and stop/resume policies require approval.

Smoke policy: 3 subjects concurrently, 240 s outer subject limit, 60 s fresh generation and 60 s conditions (65 s supervisor margin), 2 s direct preparation probes; base seed 7601 at .10. These are development limits, not approved final limits. A smoke timeout is not proof a 900 s final unit would fail. All 30 planned seed manifests and all three rates are replayed on each successfully generated evidence set without running those final units.

## Commands (do not execute final mode without authorization)

Read-only enumeration, create-only destination:

```bash
cd {ROOT}
PYTHONPATH=src:. .venv/bin/python -m tools.expanded_v9.controller enumerate /tmp/proposed-expanded-units.json
```

Future explicitly approved campaign:

```bash
PYTHONPATH=src:. .venv/bin/python -m tools.expanded_v9.controller run /ABSOLUTE/APPROVED/campaign.json
PYTHONPATH=src:. .venv/bin/python -m tools.expanded_v9.controller run /ABSOLUTE/APPROVED/campaign.json --resume
```

The placeholder is not an existing campaign or approval. No valid production campaign was created. Campaign JSON supplies approval/cohort/split/protocol paths, approved parameters/implementation/environment/production_dataset/unit_manifest/runtime_policy paths, actual algorithm/environment fingerprints and a fresh output under results/expanded-fixed-v9. No historical namespace is allowed.

Production dataset contract: scope APPROVED_PRODUCTION_TRAIN_ONLY; 200 exact subject/family rows; each contains receipt, evidence directory, validation rows and their hash, verified build root, mandatory context/manifest/evidence/provenance artifact hashes, plus the complete independent clean-reference JSONL path and hash. Clean reference records must cover every unique T identity with matching true/recorded labels. All generated training and validation identities must be disjoint. Dataset preparation is approval-dependent; no disposable V9 package is promoted.

Positive disposable controller fixtures and all-200 development execution are separate from positive approved-production authorization, which is NOT_TESTED because no genuine approval/dataset exists. Review controller_test_report.json for the exact distinction.
''')
    write('result_schema.md',f'''
# Results schema V9

Executable authority: `{ROOT/'tools/expanded_v9/schema.py'}`; structural companion result_schema.json. Validation reconstructs metrics from fingerprinted raw labels, predictions, condition training sets, eligible identities and corruption manifests. It rejects duplicate observations, wrong/absent labels, leakage, count contradictions, query mismatches and fabricated metrics. Final results require trusted context and deterministic noise replay; earlier non-final revision records remain identifiable.

Unit fields: schema_version; scope; unit_id; subject_id/family/configuration; source/reference/original-suite SHA-256; requested_rate; mutable_count; flipped_count; realized_fraction; flip_directions; base seed and derived noise_seed; evidence/validation hashes; frozen algorithm and environment hashes; N/D; status/runtime/failure_reason; four conditions; raw-evidence path/hash; query-budget check. The result artifact must be bound to its approved design identity and dataset by the controller/indexer. Unit IDs alone are not approval.

Each condition contains name/status; actual trusted relabelling calls; confirmed and corrected noise where applicable; detection counts/P/R/F1 for SISON only; held-out PASS/FAIL confusion counts, support, predicted positives, P/R/F1 and reason codes; validation count; runtime/failure reason; query selection yield for RND/SISON. FULL query cost is null with OFFLINE_CLEAN_REFERENCE_NOT_COST_FREE_HUMAN_INTERVENTION; NC relabelling cost is measured 0. Non-detecting conditions have null detection and an explicit applicability reason. Raw training/predictions for all four conditions are in the bundle; per-condition exports are also produced by the final revision.

All unavailable metrics are JSON null with reason, never NaN or invented zero. With positive truth and no predictions: P=null, R=0, F1=0. With truth and predictions but TP=0: P=R=F1=0. With no truth positives: recall and study F1=null; false alarms remain counted and precision can be defined as 0. Zero actual queries is a measured count; yield=null. Timeout, exception and missing/incomplete execution produce no measured model scores. Failed unit summaries preserve partial completed/attempted call costs separately from unavailable final QR and metric fields.

Supporting raw files: raw_evidence_bundle.json, trace.json, SISON/RND_trusted_calls.jsonl, four condition exports, execution worker.log/failure_traceback.log, claim.json and completion.json. The durable completion manifest hashes all published raw artifacts. Fresh generation and independent reference-label audits are recorded separately from correction QR; they are never added to SISON's selection budget.

Metric support is not a benchmark-performance gate. Single-class training remains supported by the native frozen Decision Tree. Held-out class absence yields explicit unavailable class metrics, not scientific success or invented failure. Production validation follows the approved class-supported split and preserves its small-set interpretation.
''')
    create(OUT/'result_schema.json',{'$schema':'https://json-schema.org/draft/2020-12/schema',
        'title':'String-ISONOISE V9 saved experimental unit','type':'object',
        'required':['schema_version','scope','unit_id','subject_id','family','configuration','source_sha256','reference_sha256','suite_sha256','seed','requested_rate','algorithm_sha256','environment_sha256','status','runtime_seconds'],
        'properties':{'schema_version':{'const':9},'scope':{'enum':['APPROVED_FINAL','DISPOSABLE_NONFINAL_SMOKE','SYNTHETIC_TEST_DATA']},
        'status':{'enum':['COMPLETED','TIMEOUT','PROCESS_FAILED','INTERRUPTED','FAILED','INCOMPLETE']},
        'conditions':{'type':'object'},'runtime_seconds':{'type':'number','minimum':0}},
        '$comment':'Structural subset only. schema.py additionally reconstructs all scientific invariants and metrics from raw evidence; a structural success flag is insufficient.'})
    write('prespecified_statistical_analysis_plan.md',f'''
# Prespecified fixed-evidence analysis — DRAFT, D6 pending

No final outcomes were examined. The real subject smokes establish engineering compatibility and label integrity only. Graph development uses deliberately synthetic data. This plan does not authorize final execution or inferential claims.

## Scope and estimands

200 archive identities, four families and 132 exact source/reference/original-suite configurations. Retain original identities, report diversity as 132 configurations, and do not claim exact membership in the Grammar2Fix paper's 329. Separate full OG RQ1 and optional OG recovery remain outside this task and this 18,000-unit grid. Here recovery means the frozen lightweight detection oracle OD.

For original RQ4 efficiency, propose one principal paired endpoint: SISON minus RND noisy-query selection precision at equal actual distinct completed HR calls. A zero-query pair has unavailable yield; report its frequency and query cost 0 separately. No different sample size or resampling can turn such unavailable yield into 0. Query counts are descriptive because equality is a design constraint, not evidence that one method spends fewer queries within a paired unit. Detection P/R/F1 and recovery Fail-F1 are complementary endpoints. No clean-learner quality threshold screens subjects.

## Exact metrics

Detection universe = eligible stored mutable training identities. Ground-truth positive = identity actually flipped by the saved corruption manifest. Prediction = union of suspicious identities across SISON iterations, not merely confirmed corrections. TP=|P∩F|, FP=|P−F|, FN=|F−P|. Precision=TP/(TP+FP), recall=TP/(TP+FN), study F1=2TP/(2TP+FP+FN) with positive truth support. Use null/reasons when undefined; a defined zero stays zero.

For FAIL→PASS and PASS→FAIL reports, stratify by the CLEAN original label. Restrict both predicted identities and true flipped identities to that clean-label stratum. Uncorrupted false alarms remain eligible FP opportunities within the stratum; do not invent a historical flip direction for an unflipped input. Report stratum sizes, actual flips, counts and unavailable support.

Query selection precision = number of actual queried identities in F / actual distinct completed queries, not number of all suspicious predictions. Corrections equal verified observed label changes; false alarms may consume a query. Cache reuse contributes zero queries. Zero-query yield is unavailable. FULL is an offline all-clean upper bound with an information/cost distinction, not a free-human baseline. NC has no trusted relabelling queries.

For recovery, use the same unique held-out identities across NC/RND/SISON/FULL; FAIL-positive TP/FP/FN determine Fail-F1 and corresponding P/R. Also preserve PASS metrics, class support and validation sample counts. No duplicated case is an independent observation. Tiny augmented held-outs measure performance on those fixed sets, not the original unmodified test distribution.

## Aggregation and dependence

1. Preserve one row per subject/rate/base-seed unit and four paired conditions. Never pool 30 repetitions as independent programs.
2. For nominal reporting, average defined values across repetitions within subject and requested rate. Preserve per-metric defined/missing denominators and failure counts; means of F1 are not F1 of pooled confusion counts.
3. For primary fixed-T realized-dose reporting, first collapse aliased nominal settings at the same realized intensity within subject/seed. Average seeds within exact dose, then average distinct dose means within subject. Aliases may flip different identities; this is a prespecified weighting policy, not independent noise amounts. Recompute aliases on every actual production evidence set and seed.
4. Report every family and the equal-family mean of subject means; also report transparent identity-weighted and configuration-weighted sensitivity. Within each family, average identities sharing a configuration for the configuration-weighted estimate. Duplicates add benchmark identities, not independent program diversity.
5. Paired differences come from the same subject/rate/seed, then follow the same subject/dose aggregation. Do not subtract unpaired global means. The shared evidence across repetitions and duplicate configurations induces dependence.

## Uncertainty, multiplicity and missingness

Recommend pointwise configuration-cluster bootstrap within family, retaining duplicate identities and their repeated units together; average seeds before resampling subjects/configurations. Proposed 10,000 resamples and seed 20261104 require D6 approval. Existing V7 cluster primitives are reused and tested. These intervals are conditional on fixed curated validation inputs and the seed schedule; purposive benchmark selection does not justify population-wide sampling claims. Four QuixBugs configurations provide especially unstable interval estimates. Do not resample repeated predictions as independent data.

The pipeline enables these intervals only for exact approved genuine analysis settings. Synthetic plotting uses descriptive summaries only. The principal paired efficiency contrast receives the prespecified interval. Secondary detection/recovery intervals are pointwise descriptive, not simultaneous confirmatory tests; no unadjusted multiplicity-based significance claims or p-values are produced. Any family of confirmatory tests or multiple primary contrasts needs an explicit prospective multiplicity amendment before execution.

Keep completed, timed out, crashed, interrupted, unexecuted and undefined observations distinct. Never replace missing scores with zero, silently remove failed subjects, select validation cases by comparative outcomes, or retry unsuccessful seeds automatically. Completed-pair estimates must report their changing denominators and possible outcome-dependent failure bias. A complete campaign index includes every planned design slot; genuine figure generation refuses an unexecuted/incomplete campaign or contradictory/missing required raw evidence.

## Tables and figures

Tables: family population/completeness; per-subject completion/runtime; detection and direction strata; actual queries/selection precision; paired differences; recovery; missing/failed/undefined; raw confusion/support counts; requested/realized dose summaries; configuration sensitivity and approved cluster intervals.

Figures: (1) detection P/R/F1 against requested and realized intensity; (2) direction-stratified detection; (3) actual queries, selection precision and paired SISON−RND differences; (4) four-condition OD recovery Fail-F1; (5) family-stratified recovery with family-specific detection/query tables; (6) completion, runtime and configuration sensitivity. All are driven by validated saved data and emitted in PDF, SVG and PNG. Every synthetic output is watermarked and filename-prefixed and requires --synthetic.

Presentation reference: the locally inspected ISONOISE paper `{next((ROOT.parent/'research/papers').glob('Isolating*.pdf'))}`, pages 5–6, Figures 1 and 2a/2b. It presents per-subject averages over repeated runs, direction groups, query counts and query-target probabilities. Its plotted 'detection accuracy' is not relabelled as String-ISONOISE precision or F1; this study uses the explicit denominators above and predicts no corresponding numerical outcome.
''')
    write('remaining_scientific_approvals.md',f'''
# Remaining scientific approvals — all pending

- D1: exact archive-derived 200 identities; identity-level and configuration-aware interpretation. No automatic cohort reduction based on these smokes.
- D2: exact V4 disjoint split and amendments; fresh production train-only generation, full clean-reference audit and leakage stop policy. V9 evidence remains disposable.
- D3: exact independently verified parenthesization held-outs and generated provenance.
- D4: exact Levenshtein split/exclusions and two-second direct-oracle policy; unlabelled timeouts and their completion implications.
- D5: frozen offline noise rule, protected trusted context, all-seed replay and nominal/realized-dose reporting; alias map must be rebuilt from production data.
- D6: corrected metrics, actual equal HR budgets, paired estimands, dependence/uncertainty/multiplicity settings; new V9 controller, schema and analysis/environment hashes; exact CPU/memory/process/oracle limits and stop/resume/no-retry policy. Separate full OG RQ1 remains in V8, not this fixed-evidence run. No OG recovery claim is authorized.
- D7: historical mixed-input interpretation and continued block of old 44-subject continuation. Its seven published units remain unchanged.

Additional bindings are concrete requirements inside the approval gate: cohort, split, protocol, parameters, implementation, production dataset with independently checked labels, 18,000-unit manifest, runtime policy and environment. The final external authorization must explicitly cover EXPANDED_200_FIXED_EVIDENCE. The old historical approvals cannot satisfy these bindings. No signature, human identity, timestamp or chosen option is generated by V9.

Technical evidence blockers are listed per subject in compatibility_matrix_200_FINAL and production_readiness_verification.json. Resolve actual clean-label disagreement/nondeterminism and investigate smoke timeouts with approved bounded policies. Do not alter archived sources, frozen algorithms, evidence labels or cohort membership to make counts pass. Poor model performance is not a blocker. Fresh production evidence and a positive fully approved production gate remain unavailable, so final mode is blocked.
''')
    write('next_safe_action.md','''
# Next safe action

Review the exact 200-row outcomes and their logs first. Independent clean-label disagreements and unlabelled execution cases need a documented scientific disposition; smoke timeouts are engineering observations at the stated 60-second limit, not semantic failures or proof of failure at 900 seconds. Preserve every first outcome when reviewing repeated controller checks. Do not silently exclude difficult subjects or keep only a successful repetition.

Record explicit D1–D7 choices and the new V9 controller/reporting/resource-policy bindings. Then authorize a preparation-only phase to generate fresh candidate production clean evidence, independently audit every label and split, replay all actual noise manifests, bind the final dataset and test its fully approved runtime gate. A valid researcher-authored authorization artifact is required; the tool cannot sign for the researcher.

Only after those gates pass should the researcher separately freeze the final protocol and authorize scientific execution. The full Grammar2Fix RQ1 study remains separate and is not started by this controller. No reserved-final unit may be run from this assessment alone.
''')
    write('verification_commands.md',f'''
# Actual checks and reproduction

Commands ran from `{ROOT}`. Exact per-subject worker argv, deadlines, return codes, logs and timings are stored in subject_smokes/*/execution.json and controller completion receipts; compilation commands/diagnostics are in build.json/failure.json under each subject build root. No command invoked the historical final launcher.

Executed: `PYTHONPATH=src:. .venv/bin/python -m tools.expanded_v9.compatibility` (first V7 destination-guard failure preserved, then corrected isolated namespace sweep); `... controller enumerate assessments/pre-execution-compatibility-v9-20261104/proposed_unit_manifest_18000.json` (18,000); `... reference_audit`; `... final_controller_smoke`; and fixture generation `... fixtures assessments/pre-execution-compatibility-v9-20261104/synthetic_fixture_verified`.

Executed plotting with the installed analysis runtime: `/home/thilina-jayaranga/anaconda3/bin/python3 -m tools.expanded_v9.analysis --index assessments/pre-execution-compatibility-v9-20261104/synthetic_fixture_verified/index.json --output assessments/pre-execution-compatibility-v9-20261104/synthetic_figures_verified --synthetic`. An invocation without --synthetic was rejected before output creation. Six PNGs were visually inspected; PDF/SVG/PNG exports were independently checked for repeatable hashes by tests.

Executed pytest with `-q -p no:cacheprovider --junitxml=assessments/pre-execution-compatibility-v9-20261104/final_regression_tests.xml`: tests/unit/test_expanded_v9.py; test_expanded_v7.py; test_expanded_v7_runtime.py; test_metrics.py; test_trusted_oracle.py; test_noise_injection.py; test_query_accounting.py; test_evidence_loader.py; test_serialization.py; test_algorithm.py; test_disagreement.py; test_baseline_instrumentation.py. Actual counts/failures/skips are in the JUnit and matching log, not inferred from code presence.

For a fresh disposable fixture reproduction, choose a NEW directory; create-only tools refuse overwriting these records:

```bash
cd {ROOT}
PYTHONPATH=src:. .venv/bin/python -m tools.expanded_v9.fixtures /tmp/isonoise-new-synthetic-fixture
PYTHONPATH=src:. MPLCONFIGDIR=/tmp/isonoise-mpl /home/thilina-jayaranga/anaconda3/bin/python3 -m tools.expanded_v9.analysis --index /tmp/isonoise-new-synthetic-fixture/index.json --output /tmp/isonoise-new-synthetic-figures --synthetic
```

Single genuine-results command AFTER an explicitly approved, completed final campaign exists:

```bash
PYTHONPATH=src:. MPLCONFIGDIR=/tmp/isonoise-mpl /home/thilina-jayaranga/anaconda3/bin/python3 -m tools.expanded_v9.regenerate --campaign /ABSOLUTE/APPROVED/campaign.json --output /ABSOLUTE/NEW/reporting-output
```

The final command is documentation only and was NOT run on scientific results. Analysis-only Python need not equal the learner interpreter: the campaign's recorded learner environment is independently checked using its pinned executable; matplotlib never changes the learning environment. Current .venv has no matplotlib; the existing Anaconda runtime supplies it. No dependency was installed or silently changed.
''')
    print('Created review documents; pending approvals remain pending')


if __name__=='__main__':main()

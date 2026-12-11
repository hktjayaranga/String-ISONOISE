"""Render decision-ready preparation documents; no scientific execution."""
import json,hashlib
from pathlib import Path
H=Path(__file__).resolve().parent
read=lambda p:json.loads(Path(p).read_text())
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
m=read(H/'ORDERED_CAMPAIGN_MANIFEST.json');c=read(H/'OFFICIAL_CAMPAIGN_PENDING.json')
def put(n,s):(H/n).write_text(s.strip()+'\n')
put('CURRENT_STATUS_AND_ENVIRONMENT_DECISION.md',r'''
# Current status and prospective environment decision — v1, 2026-11-23

The starting [completed audit](../rq2-rq4-resumption-audit-v1-20261123/FINAL_VERIFICATION.json) remains authoritative: native RQ1 is complete with 832 terminal attempts; fixed-evidence RQ2–RQ4 has 13 completed verified units, no failed/incomplete units and no unconsumed execution authority. This preparation checks freshness of the fixed campaign journal and frozen inputs without repeating RQ1 or recalculating the earlier scientific review. See [readiness receipt](READINESS_RECEIPT.json).

The current `.venv/bin/python` snapshot differs from the historical environment only in platform: `Linux-7.0.0-42-generic-x86_64-with-glibc2.43` becomes `Linux-7.0.0-43-generic-x86_64-with-glibc2.43`. Python/executable, recorded scientific package versions, compiler binary and GNU timeout binary fingerprints match. All 278 inherited implementation fingerprints and the scientific source digest match their frozen bindings. The current one-pass check also verifies all accepted source/suite/split/mirror/clean-reference gates and 9,187 package artifact hashes; it reconstructs no learning trajectory or new scientific outcome.

**Decision proposed:** accept a distinct exact current environment prospectively, conditional on approved stage0 synthetic OS qualification. Do not declare unconditional kernel equivalence. The [amendment](ENVIRONMENT_AMENDMENT_PENDING.json) binds both old and new files and states that scientific equivalence is not proved. Historical environment/approval files are preserved. The unchanged official `static_check` passes with [ENVIRONMENT_CURRENT.json](ENVIRONMENT_CURRENT.json); authorization remains rejected because the new record is pending. No check is disabled or relaxed.

Stage0 is explicitly included in the requested finite authorization: [qualify_runtime.py](qualify_runtime.py) runs only standard-library synthetic processes under the existing supervisor. It checks successful and nonzero process exit, wall timeout, wait4 resource receipt, per-process address-space/process/file limits, and descendant process-group cleanup. Its wrapper timeout is 30 seconds. It executes no subject, compiler, Grammar2Fix, detector fitting or label query. It has **not** been run during preparation. If any check fails, the campaign stops before its first scientific unit. Passing establishes that the approved process/resource mechanisms work on this kernel; it does not prove bitwise equivalence on every possible workload.

The recorded environment does not establish historical hashes of every installed package binary; no stronger claim is made from matching version strings. The prospective amendment, unchanged source/bound implementation checks, exact runtime fingerprint and targeted OS qualification are the reviewable basis for continuing under the current environment. Any new difference at execution fails closed. No automatic environment repair, package install, algorithm adjustment or historic approval patch is authorized.

The new campaign preserves all completed units and uses only absent frozen grid IDs. It is a configuration census within an archive-derived accepted population, not a power-calculated sample or a claim about arbitrary programs. The separate independent-validation proposal addresses new input support and is excluded from the requested main execution authority. RQ1 stays closed.
''')
put('CANDIDATE_SCOPE_AND_FINGERPRINTS.md',r'''
# Candidate scope and immutable fingerprints

[CANDIDATE_CONFIGURATION_MANIFEST.json](CANDIDATE_CONFIGURATION_MANIFEST.json) selects one representative of every accepted exact configuration: 90 configurations from the accepted 95 subjects. Within each configuration, take the lexical minimum `(family, subject_identifier)`. Family counts are 75 Codeflaws, 7 Syllables, 4 Checksum and 4 QuixBugs. The other accepted subject identities remain in the unchanged official 95-subject cohort/dataset; they are not silently removed from the historical selection. They simply supply no additional independent configuration to this finite design.

This is a census of available configuration identities, not a sample-size/power calculation. Choosing all configurations removes a further outcome-dependent configuration-subselection decision. Three base seeds are the exact original matched schedule, using 101/202/303 at every rate. They provide finite stochastic repeats without expanding to all 30 original seeds. They do not create new independent programs. No observed detection, correction, recovery or runtime is used to rank representatives.

The [original matched proposal](../post-12-scientific-decision-v1-20261106/MATCHED_36_PROPOSAL_v1.json) remains unchanged and appears in its exact order as the first campaign stage. Its four representatives are included in the census and marked `ORIGINAL_MATCHED_36`. The remaining representatives are `CONFIGURATION_CENSUS_COMPLEMENT`. The selected LCS program was used in native RQ1; the fixed-evidence units are different interventions/identities, and no RQ1 run or result is reused as an OD experiment.

The [exact ordered manifest](ORDERED_CAMPAIGN_MANIFEST.json) records all new unit IDs, rates/seeds, original grid coordinates, output paths, source/reference/package/split/validation fingerprints, pre-execution noise-evidence fingerprint, derived noise seed, mutable count and planned flip count. These fields come from frozen metadata/noise replay records, not newly observed outcomes. The complete [810-cell panel](BALANCED_PANEL_810.json) tags the 13 already consumed cells; they are never scheduled for execution. The [batch](FINITE_BATCH_PENDING.json) contains only the 797 new IDs.

[HISTORICAL_INPUT_FINGERPRINTS.json](HISTORICAL_INPUT_FINGERPRINTS.json) binds all accepted package artifacts, source/reference files, inherited implementation, old protocol/splits/parameters/environment/approvals, completed unit artifacts and initial campaign journal. [IMPLEMENTATION_FINGERPRINTS.json](IMPLEMENTATION_FINGERPRINTS.json) adds only the finite orchestration adapter, synthetic qualification, saved-record verification wrapper and post-execution table producer. No file under scientific `src/` is edited. Readiness also checks the frozen aggregate scientific digest.

The existing campaign journal is intentionally append-only during authorized execution. Its original bytes/length/hash are recorded as `historical_checkpoint_prefix` in [READINESS_RECEIPT.json](READINESS_RECEIPT.json); final verification must require that exact prefix, not incorrectly require its old whole-file hash after legitimate appends. Every original unit artifact and historical approval otherwise retains its exact fingerprint.

The candidate manifest and all campaign inputs remain proposals. File names such as `APPROVED_PRODUCTION_TRAIN_ONLY` in inherited schemas describe the accepted evidence contract, not new execution permission. The new [researcher record](RESEARCHER_APPROVAL_PENDING.json) has all decisions/bindings PENDING and execution authorization false.
''')
put('FINITE_CONTINUATION_DESIGN.md',r'''
# One finite continuation campaign

**Proposed new execution: 797 paired units, 90 configuration representatives, three rates × three seeds.** The full analytical panel has 810 cells; all 13 completed cells match its metadata-selected representatives and are reused only as labelled historical evidence. No rerun is scheduled. The original 8,550-cell grid stays unchanged and is not broadly authorized.

| Precommitted stage | New units | Transition |
|---|---:|---|
| 0: synthetic current-kernel qualification | 0 scientific units | All approved OS/resource checks pass; otherwise stop |
| 1: ORIGINAL_MATCHED_36 | 36 | Original exact dated proposal, order and fingerprints preserved |
| 2: CONFIGURATION_BREADTH_101 | 253 | Remaining representative/rate seed-101 cells, excluding completed and matched cells |
| 3: REPEATED_NOISE_202_303 | 508 | Remaining seed-202/303 cells, excluding completed and matched cells |

All coordinates/order are in [ORDERED_CAMPAIGN_MANIFEST.json](ORDERED_CAMPAIGN_MANIFEST.json); [EXACT_UNIT_IDS.txt](EXACT_UNIT_IDS.txt) is its full execution-ID list. A single explicit researcher authorization can cover the entire exact bounded sequence, including stage0 and its conditional transitions. No additional stage permission is required if that authorization is given and every integrity/resource/verification condition passes. Scientific result favorability is never a transition criterion.

Rates remain 5%, 10%, 20%, with frozen deterministic noise generation, N=30 and D=22. Each unit preserves NC/RND/SISON/FULL on identical training/held-out identities. SISON remains uncapped in relabelling effort; RND receives actual completed distinct SISON queries, not a nominal budget. Same base seed across rates does not make rate-specific corruption subsets nested. Report rounding, directions, count aliases and selected-input overlap.

Selection rationale: all accepted configurations provide substantially more program/configuration coverage than the four-configuration exploratory slice, with only the first three existing seeds. It is not a statistical argument that 797 is sufficient for every claim. The descriptive primary target is this accepted configuration corpus under the frozen corruption/learner mechanism. Configurations cluster within benchmark families, some held-outs are shared, and the corpus is purposively/archive selected. This design cannot establish a general advantage across all string programs or deployment input distributions.

The prospective-only results are primary and keep the original matched stratum distinct from the complement. The augmented 810-cell analysis is secondary, explicitly identifying FIRST, historical12 and new observations and their environment epochs; do not present it as 810 prospectively collected observations. Historical selection/known outcomes and kernel epochs require prospective-only sensitivity, even though the current census uses metadata alone. A negative or inconclusive pattern is a completed scientific observation.

Use the unchanged GC_ONLY resource policy. Unit deadlines sum to 717,300 s (199.25 h); this is a worst-case deadline sum, not a duration prediction. The proposed overall external live-process cap is 216 h (nine days), plus at most a 10 s forced cleanup grace, including stage0 and per-unit verification. Stop before starting a unit without remaining unit+verification budget, on free-disk/output thresholds, any changed fingerprint, any terminal incomplete/failure/interruption, or any failed independent verification. There are no automatic retries, substitutions, unapproved resumptions or extensions. Report planned/claimed/terminal/verified/failed/unstarted denominators on stop; campaign authorization does not guarantee all units finish.

The original hard-bound unit output root is retained. Every new ID directory must be absent at launch and is created once. A separate admin directory records this campaign's claim/stages/qualification/verifiers/terminal without modifying old unit records. An interrupted admin claim cannot be restarted automatically; any remaining-scope decision must address consumed IDs explicitly.
''')
put('RQ2_RQ3_ANALYSIS_SPECIFICATION.md',r'''
# Frozen prospective detection and efficiency analysis

[ANALYSIS_CONTRACT.json](ANALYSIS_CONTRACT.json) is the machine-readable specification bound by the campaign manifest and approval. It is frozen before new outcomes; this document explains it. No new inferential test, confidence interval, bootstrap, power claim or favorable-result threshold is introduced.

## Numbering and endpoints

Operational RQ2 = detection, RQ3 = relabelling efficiency, RQ4 = fixed-OD recovery. The original proposal's RQ2 asks about available machine-learning approaches, original RQ3 concerns adaptation to strings, and original RQ4 asks query count/prioritization versus random. Preserve this crosswalk, documented in [scientific scope reconciliation](../scientific-scope-closure-v8-20261104/scientific_scope_reconciliation.md). Empirical tables do not replace the original methods-review/adaptation narrative. The currently frozen methodology makes complete OG recovery optional, not a required interpretation of operational recovery.

## Detection

For each eligible fixed training universe, use known actual corruption identities as positive truth and SISON's union-suspicious identities as predictions. Reconstruct TP/FP/FN, support and predicted-positive count, precision TP/(TP+FP), recall TP/(TP+FN) and F1 2TP/(2TP+FP+FN). Precision is null with zero predictions; recall/F1 are null with zero positive truth support. Retain requested and realized noise separately.

Report all measures by exact configuration, subject, family, rate, seed, selection stratum and epoch. PASS→FAIL and FAIL→PASS use clean-label-defined eligible universes, including their own false-positive opportunities; never assign a flip direction to a false alarm without its clean truth. Direction supports and defined-value n accompany averages. Report detected flips and corrected flips separately: being suspicious need not lead to a trusted query.

## Equal-actual-query efficiency

Reconcile STARTED/RETURNED/ERROR events, unique cache-miss input identities, returned trusted labels, condition training-table changes and reported query counts. Completed pairs require actual SISON Q = actual RND Q, including zero. Cache reuse adds zero. Failed/incomplete calls do not supply a complete paired comparison. FULL is an offline clean-label reference, not an equal-cost intervention.

For each pair report SISON/RND actual calls, confirmed/corrected flips, corrected/Q, corrected-count difference and yield difference. Query yield is null at Q=0, not zero. Aggregate paired differences only after per-unit reconciliation. Preserve worker wall time, algorithm profile phases and condition runtime separately: condition runtime includes its evaluation build/prediction work; phase timing measures different work. Explain the query-efficiency/computational-cost tradeoff rather than calling query savings wall-time speedup. Include subject/configuration tables and label the single frozen RND random stream per cell.

## Configuration-aware summaries and missingness

Primary analyses use new independently verified complete pairs, matched and complement strata identifiable. First average defined seed values within configuration/rate, reporting planned seeds, attempted seeds, complete pairs and defined metric n. Within each family, weight configurations equally. Overall equal-configuration summaries reflect the corpus's unequal family counts; an equal-family descriptive sensitivity must be labelled separately. Report mean/sample SD when defined, min/max and all paired differences. Repeated seeds and shared held-out predictions are never independent programs or pooled independent tests.

Secondary augmented-panel summaries may reuse the original 13 cells only with FIRST/historical12/prospective labels and prospective-only sensitivity. Missing or failed metrics remain null; no imputation or completed-case denominator substituted for the attempted denominator. Include all resource stops, verification failures, partial completed query counts and unstarted cells by stage/family/configuration/rate. A first failure stops execution; it is not a signal to drop/replace that program.

The analysis pipeline uses saved evidence only. [produce_results.py](produce_results.py) emits attempt denominators, unit detection/correction/paired yields, direction strata, all-condition recovery and configuration/rate/family tables. Independent raw-record verification precedes inclusion. Final production must also tabulate selected-input overlap/aliases, profile phases and complete/defined denominators using the bound raw records and contract; these presentation tasks cannot alter the scientific estimand. See the [production plan](DISSERTATION_RESULTS_PRODUCTION_PLAN.md).
''')
put('RQ4_RECOVERY_AND_INDEPENDENT_VALIDATION.md',r'''
# Fixed-OD recovery and separate independent-validation study

## Main campaign recovery analysis

For every complete pair, evaluate the frozen OD under NC/RND/SISON/FULL on identical historical validation identities. Retain held-out size and PASS/FAIL support, accuracy, FAIL and PASS confusion/precision/recall/F1, and SISON−NC, SISON−RND and FULL−NC paired changes. Count improvements/ties/regressions using exact correctness counts or exact saved rational class metrics, not an invented significance threshold. Undefined precision/recall/F1 remain null. FULL is the clean-training reference and can be worse on an observed set; do not divide by FULL−NC or assume it is a performance ceiling.

Report the equal-QR SISON/RND contrast as a label-correction comparison; a corrected label does not guarantee a predictive improvement. Configuration summaries retain all complete/defined/planned denominators, failures and partial costs. Historical tiny held-outs remain explicitly limited. More seeds cannot increase their independent input support. No main-campaign finding alone establishes broad unseen-input recovery.

The latest binding methodology, [STRING_ISONOISE_UNCAPPED.tex, optional end-to-end section](../../docs/methodology/STRING_ISONOISE_UNCAPPED.tex), treats OG evidence-replay recovery as optional. The finite fixed-evidence authorizations and current requested OD endpoint do not require OG restoration. Therefore **OG restoration is excluded** from this campaign. Native RQ1 measures clean/online-noisy OG behavior, not correction-conditioned replay. If later commissioned, OG recovery requires a distinct reviewed cache `E_c=T_c`, unseen-input trusted queries `QG` separate from correction `QR`, native graph/RNG semantics, validation collision guards, qualification and finite authorization. This is additional research and no reason to repeat RQ1.

## Independent OD validation — proposed distinct study, not authorized here

The following protocol is prepared alongside the main campaign. It requires separately reviewed implementation and execution approval; neither data collection nor OD fitting/evaluation is run now. It preserves all historical validation sets and forbids RQ1 panel reuse.

**Target:** the same metadata-selected 90 configuration representatives, with per-configuration source-safe independent inputs. Its claim concerns explicitly declared generation frames, not all possible strings or a natural deployment prevalence. A configuration with inadequate source-safe/class support is reported as insufficient; it is not replaced because of model performance.

**Generation and safety before collection:** implement a finite, versioned per-configuration input generator using declared serialization/arity and source-defined supported domains. Derive its seed from SHA-256 of `(protocol version, configuration identity, "validation")`, independent of noise/model outcomes. Freeze a source-reviewed generator/domain certificate and its finite ordered candidate identities before executing labels. Read source code and reuse validated driver/domain guards, but do not assume the generic `source_defined` fallback returning True proves arbitrary new inputs safe. Verify C buffer/token bounds, initialized reads, arithmetic/domain constraints and transport semantics for each selected source/reference; validate QuixBugs arity/type/alphabet/length/recursion constraints. No generic mutation of historical inputs is accepted as a safety proof. Static certificates and exact generated input manifests require separate implementation review before label collection. If a source-safe independent domain cannot be justified, mark the configuration ineligible for this separate validation endpoint with a documented reason and no main-study reselection.

**Independence and freeze boundary:** exclude identities in all designated clean/generated/noisy/queried/protected/development sets, original fixed held-outs and separate RQ1 panels. Check source-specific query histories and serialization collisions. Do not copy the RQ1 validation panels or merely relabel them as new. Freeze candidate identities/hashes and reserve the labelled panel before any new OD fitting/evaluation. Main SISON only queries its fixed training identities, so this validation exclusion can be enforced without changing its algorithm. Existing pilot outcomes are already known; describe this as prospective new-input validation conditional on known pilot evidence. Keep labels outside detector correction/tuning.

**Finite support rule:** propose a maximum of 4,096 distinct pre-frozen candidate inputs per eligible configuration. Retain the ordered valid labelled stream. Require at least 64 distinct PASS and 64 distinct FAIL identities for the balanced recovery panel; choose the first 64 of each class in the pre-frozen order, independently of any model predictions. Those 128 cases are shared by every condition and every relevant seed/rate of that configuration. The class-support floor gives per-class recall increments of 1/64 and balanced accuracy increments of 1/128. This is an explicit resolution/resource choice, **not** a power calculation or proof that generalization uncertainty is small. Precision depends on predictions and cannot be guaranteed by class balance. If support is unmet at the fixed candidate/time boundary, report insufficiency and observed counts; do not generate more inputs until a favorable result appears.

The balanced panel estimates its deliberately balanced case mix. Report the entire valid labelled candidate stream separately as a generator-frame descriptive endpoint if evaluated; do not apply balanced accuracy/precision as deployment accuracy or invent prevalence weights. No confidence intervals or significance claims are authorized by the main analysis contract. A stronger desired uncertainty target would need its own justified prospective analysis, rather than an invented sample-size guarantee.

**Trusted label provenance:** use unchanged bounded buggy/reference comparison semantics and approved source-safe transport. For every candidate retain configuration/source/reference/input hashes, domain certificate, exact arguments, raw process outputs, exit/resource/timeout records and the label derivation. Crashes, undefined behavior, invalid conversions, out-of-domain inputs and timeouts yield unlabelled outcomes, never semantic FAIL. Do not silently filter execution failures into a clean success denominator. A semantic-integrity discrepancy stops collection. Cache duplicate physical calls and record logical versus physical cost; no label comes from OD predictions.

**Resources and stopping:** proposed label collection is sequential, per-process address space 1536 MiB and inherited applicable process/call bounds. Each candidate has an 8-second outer pair bound accommodating two bounded C calls and grace; bounded QuixBugs calls must fit the same candidate envelope. Each configuration has at most 1,800 seconds or 4,096 candidate attempts, whichever comes first, and the whole collection has at most 48 hours plus a documented cleanup grace. The 90 per-configuration time allowances sum to 45 hours before overhead; the global limit remains authoritative. These are feasibility ceilings, not an assumption that support will be achieved. Freeze order in family/configuration order; report truncation/insufficiency and every unsuccessful attempt. No automatic subject substitution, source repair or retry is permitted.

**Prediction availability and new fitting:** current raw artifacts save predictions only for historical held-outs, not arbitrary new validation identities. They cannot answer this new-input endpoint directly. They do save condition training tables/context. Rebuild the **unchanged frozen OD** from those tables, verify its predictions reproduce saved historical predictions before accepting its new-panel predictions, then evaluate all four conditions on the same new panel. No rerun of SISON/RND or original correction units is necessary. New OD rebuilding/evaluation is new separately approved scientific work, not a read-only audit and not OG learning. A historical-prediction mismatch fails closed without changing old evidence.

A proposed evaluation allowance is 60 seconds per complete panel cell for all four OD rebuilds/predictions, one process at a time, with a 16-hour whole-evaluation cap and the same memory discipline. At most 810 panel cells imply 13.5 hours of per-cell limits before overhead. Missing validation support, incomplete original pairs or rebuild mismatch produce explicit unavailable endpoints, not imputed scores. No original failed/incomplete unit is retried for this validation study.

**Independent validation audit:** bind the candidate/domain manifests, raw label receipts, frozen shared panel hashes, original condition-table/completion hashes, exact OD implementation/environment, all predictions and new confusion tables. Reconstruct accuracy and class metrics independently and preserve configuration/rate/seed dependence. Version results under a separate namespace and never overwrite historical metrics. The main continuation request excludes implementation qualification, source execution and OD rebuilding for this study; they require their own concrete implementation approval and exact collection/evaluation manifest after the source-domain certificates exist.
''')
put('CONTROLLER_READINESS_AND_RESOURCES.md',r'''
# Controller readiness and resource verification

## Exact official inputs and minimal adapter

[OFFICIAL_CAMPAIGN_PENDING.json](OFFICIAL_CAMPAIGN_PENDING.json) reuses the unchanged official 95-subject cohort, dataset, splits, original full unit grid, protocol and parameters. It binds the new exact current environment, new implementation inventory and new pending researcher record. [FINITE_BATCH_PENDING.json](FINITE_BATCH_PENDING.json) is the official exact finite batch; it contains only new IDs, not the full grid.

The existing `tools.final_95.authorization.static_check` accepts a new exact environment file; no old fingerprint check needs patching. The official authorizer still requires genuine human evidence and exact campaign/data/source/implementation/resource bindings. It correctly rejects the pending record now. No official module or scientific source file is edited.

The original official CLI can run a finite batch, but does not put the independent trusted-call/artifact verifier between every unit or enforce the new staged/global operational envelope. The minimal additive [continuation_controller.py](continuation_controller.py) supplies those orchestration duties. It calls unchanged `tools.final_95.controller.perform`, which invokes the unchanged official final worker and existing GC_ONLY supervision chain. The adapter adds exact bound manifest/amendment/analysis/operational checks, stage0, between-unit resource gates, create-only campaign claim, a separate bounded saved-record verifier process after every completion, and stop-on-any-failure. It does not replace SISON, RND, NC, FULL, feature/learner/RNG/noise behavior or trusted-call semantics.

Four synthetic in-memory control-flow scenarios pass: normal finite stages, terminal-failure stop, verifier-failure stop and resource-gate stop before execution. These tests do not invoke official `perform`, workers, subjects or fits. Syntax parsing and exact input integrity checks also pass; see [READINESS_RECEIPT.json](READINESS_RECEIPT.json). The separate actual OS process qualification is **pending researcher authorization**, not claimed as tested. Scientific execution is also pending.

The inherited official gate is deliberately retained at execution and per-unit dispatch; the adapter never manufactures an APPROVED record. Once explicit approval arrives, transcribe that exact human statement into a new attestation artifact and populate only the new pending approval record with its hash and approved bindings/D1–D7 choices. Do not edit the old environment or approvals, campaign manifest, batch, algorithms or data to fit an authorization.

## Frozen policy and additional finite envelope

The inherited resource policy SHA-256 is `e4fe2a57b6660c9f37374bb545076cc7103af2b021a92649adb4403b5ae7acab`: GC_ONLY collection interval 100 fits, 900-second shared unit deadline, C oracle 2 seconds plus 2-second grace, Levenshtein direct bound 2 seconds, other QuixBugs limited by remaining unit deadline, 1536 MiB address-space limit per process, process limit 4096, sequential execution and no automatic retry. The policy is unchanged, including its historical per-process rather than aggregate-memory meaning. wait4 RSS is a per-child/descendant maximum, not an aggregate process-tree cap. No total-memory guarantee is invented.

[CAMPAIGN_OPERATIONAL_LIMITS.json](CAMPAIGN_OPERATIONAL_LIMITS.json) adds stage0 at 30 seconds, independent saved-record verification at 120 seconds per unit, and a 216-hour external whole-command cap plus 10-second forced cleanup grace. Per-unit scientific supervision remains 900 seconds. Before each unit, remaining time must cover its deadline and verification. Stop if filesystem free space is below 10 GiB or observed newly created campaign output reaches 10 GiB. These are between-unit thresholds, not a hard filesystem quota; a running unit may cross the output threshold before the next check. No aggregate memory or byte-cap mechanism is silently substituted for the approved per-process limits. Current free space is recorded in readiness, not forecast.

The whole-command GNU timeout is essential for a hard live-process ceiling, including authorization/verification overhead; use the exact prepared command below. Its parent-death/supervision cleanup remains fail-closed, and a partial/consumed campaign is not resumed automatically. A terminal failure, qualification failure, verifier timeout/failure, changed fingerprint, resource stop or interruption ends the sequence and preserves partial evidence. No favorable-result condition or automatic next batch exists.

## Prepared commands (not authorized now)

Set `PYTHONDONTWRITEBYTECODE=1` and `PYTHONPATH=src:.` while running from the repository root. Static inspection is permitted now and has been performed by the readiness checker:

```bash
.venv/bin/python assessments/rq2-rq4-finite-continuation-preparation-v1-20261123/continuation_controller.py inspect assessments/rq2-rq4-finite-continuation-preparation-v1-20261123/OFFICIAL_CAMPAIGN_PENDING.json
```

After the new attestation and approvals are recorded, the same adapter's `check` command must pass before `run`. Official authorization remains necessary in both commands. The exact execution command, **only after authorization**, is:

```bash
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:. /usr/bin/gnutimeout --signal=TERM --kill-after=10s 777600s .venv/bin/python assessments/rq2-rq4-finite-continuation-preparation-v1-20261123/continuation_controller.py run assessments/rq2-rq4-finite-continuation-preparation-v1-20261123/OFFICIAL_CAMPAIGN_PENDING.json
```

No scientific output or admin claim is created during preparation. Unit directories remain under the original hard-bound root; admin receipts go to the exact new path in the manifest. The adapter refuses any existing admin claim or selected unit directory at launch. If a process stops after consuming some units, report them and seek an explicit remaining-scope decision rather than reissuing the command.
''')
put('DISSERTATION_RESULTS_PRODUCTION_PLAN.md',r'''
# Final results production after exact authorization

This plan is ready alongside the finite campaign; it does not require another exploratory design cycle. No future measurement is supplied in this preparation.

1. Stage0 qualifies only the approved current runtime primitives. Each scientific unit then uses the unchanged official worker. Preserve request/claim/completion, condition tables/predictions, raw noise and training evidence, SISON trace, trusted-call logs, phases, fit metadata, profile/resource records and shared append-only journal. A separate saved-record verifier process must succeed before the next unit; its receipt binds the completion hash. Any failure stops and remains in the denominator.
2. At termination, reconcile the exact finite manifest against existing unit directories, journal and admin receipt sequence. Verify every new completion artifact hash and saved verifier receipt, no duplicate/unauthorized IDs, actual SISON/RND query equality and condition bindings. Require all original unit/approval/source/data hashes unchanged and the original shared checkpoint bytes retained as an exact prefix. Record new final checkpoint hash separately. Do not rerun learning or source programs during final audit.
3. Run the bound [produce_results.py](produce_results.py) once into a create-only results version. It reads saved records only. It emits all planned/attempted/terminal/verified/unstarted denominators, unit detection/correction/query measures, direction-stratified detection, condition recovery, paired differences and configuration/rate/family summaries. Historical cells are marked and prospective-only summaries separate. Extend final presentation only with arithmetic explicitly specified in [ANALYSIS_CONTRACT.json](ANALYSIS_CONTRACT.json): direction support, alias/input overlap, phase timings, gain/tie/regression counts, defined-value counts and equal-configuration/equal-family sensitivities. No inference or tuning is added.
4. Produce subject/configuration tables using the one-to-one representative mapping, with all exact IDs available in machine tables. Show zero-query/zero-support nulls and failures explicitly. No prediction pooling across seeds/programs as if independent. Preserve the original FIRST and historical12 observations as identifiable prior evidence; report the augmented panel as secondary. No source-selection revision based on measured outcomes.
5. Create dissertation figures from measured tables using standard plotting tools in a reporting runtime that does not alter the pinned experimental environment: configuration/rate detection distributions with defined n; paired corrected-label and query-yield differences; query-versus-runtime tradeoff; OD accuracy/FAIL-F1 changes against NC/RND; completion/attrition and validation support. Label original matched/complement/historical strata and small validation sizes. Do not draw missing points as zero or use a favorable subset. Render/export PDF/SVG/PNG and visually inspect them. Figures and tables are transformations of measured data, not new experiments.
6. Reconcile tables/figures to raw counts with a separate arithmetic pass, then seal a versioned report, CSV/JSON tables, figures, evidence references, executable reproduction commands and SHA-256 receipts. Report the actual terminal stopping reason and every unsuccessful attempt. Analysis/reporting has a proposed one-hour supervised allowance in the operational limits; exhaustion retains raw evidence and partial reporting, never triggers learning retries.

The final scientific text must answer scoped detection and actual-query efficiency questions even if the result is negative, mixed or inconclusive. It must distinguish detected from corrected labels and query cost from computation. It must describe fixed-split OD gains/ties/regressions while withholding broader recovery claims for tiny held-outs. The independently prepared validation study remains separate and cannot retroactively amend old metrics. OG restoration is neither measured nor implied. Retain archive/configuration selection, finite rounded synthetic noise, repeated seeds, family imbalance, historical epoch/selection differences, shared-deadline attrition and curated validation limits.

Completion requires an audited finite-scope accounting and conclusions consistent with that evidence, not favorable performance or completion of all original grid cells. If first-failure policy leaves substantial coverage missing, report the limitation honestly; no report can deem unsupported broad effectiveness established. RQ1 remains the independently finalized native study and is not re-executed or merged into this campaign's denominators.
''')
# Complete exact IDs plus stages, without requiring the researcher to hand-copy hundreds of IDs.
(H/'EXACT_UNIT_IDS.txt').write_text('\n'.join(u['unit_id'] for u in m['units'])+'\n')
put('RESEARCHER_AUTHORIZATION_REQUEST.md',f'''
# One exact researcher authorization request — pending

**No experimental or synthetic OS qualification execution is authorized yet.** All available non-executing checks pass; [READINESS_RECEIPT.json](READINESS_RECEIPT.json) records the exact checks and rejection of the pending approval. The preparation reuses completed audit evidence and does not repeat RQ1.

Please approve or reject this single bounded package:

| Binding | Exact artifact | SHA-256 |
|---|---|---|
| Prospective environment amendment | [ENVIRONMENT_AMENDMENT_PENDING.json](ENVIRONMENT_AMENDMENT_PENDING.json) | `{sha(H/'ENVIRONMENT_AMENDMENT_PENDING.json')}` |
| Exact current runtime | [ENVIRONMENT_CURRENT.json](ENVIRONMENT_CURRENT.json) | `{sha(H/'ENVIRONMENT_CURRENT.json')}` |
| Ordered scientific manifest | [ORDERED_CAMPAIGN_MANIFEST.json](ORDERED_CAMPAIGN_MANIFEST.json) | `{sha(H/'ORDERED_CAMPAIGN_MANIFEST.json')}` |
| Official campaign inputs | [OFFICIAL_CAMPAIGN_PENDING.json](OFFICIAL_CAMPAIGN_PENDING.json) | `{sha(H/'OFFICIAL_CAMPAIGN_PENDING.json')}` |
| Official exact finite batch | [FINITE_BATCH_PENDING.json](FINITE_BATCH_PENDING.json) | `{sha(H/'FINITE_BATCH_PENDING.json')}` |
| Original unchanged GC_ONLY policy | inherited runtime policy | `{sha(c['runtime_policy'])}` |
| Bound implementation | [IMPLEMENTATION_FINGERPRINTS.json](IMPLEMENTATION_FINGERPRINTS.json) | `{sha(H/'IMPLEMENTATION_FINGERPRINTS.json')}` |
| Prospective analysis | [ANALYSIS_CONTRACT.json](ANALYSIS_CONTRACT.json) | `{sha(H/'ANALYSIS_CONTRACT.json')}` |
| Operational limits | [CAMPAIGN_OPERATIONAL_LIMITS.json](CAMPAIGN_OPERATIONAL_LIMITS.json) | `{sha(H/'CAMPAIGN_OPERATIONAL_LIMITS.json')}` |

**Exact scope:** the 797 unit IDs in [EXACT_UNIT_IDS.txt](EXACT_UNIT_IDS.txt), identical in order to the bound batch/manifest: 36 original matched units, 253 seed-101 coverage units and 508 seed-202/303 units across all 90 accepted configurations. Reuse the 13 completed cells as tagged evidence only; no rerun. Retain unchanged inherited D1–D7 scientific decisions, accepted 95-subject dataset, source/split/parameter bindings and all four algorithms. No remaining full-grid authority is requested.

**Environment and qualification:** approve the exact prospective current-kernel binding (7.0.0-43 in place of historical 7.0.0-42), conditional on stage0 passing. Approve running only the five synthetic OS qualification checks in the bound `qualify_runtime.py`: success/nonzero exit, wall timeout, resource limits and process-group descendant cleanup; all have a 30 s outer limit and execute no subjects or fits. Qualification failure stops before any scientific unit. This is acceptance of a bounded qualified current runtime, not an unsupported assertion of universal kernel equivalence.

**Resources/stops:** unchanged GC_ONLY and per-unit/oracle/memory/process bounds; sequential execution; 900 s shared unit cap; 120 s independent verifier cap; external 216 h whole-command cap with 10 s forced cleanup grace; recorded disk thresholds. Stop on the first terminal failure/incomplete/interruption, verification failure/timeout, any integrity mismatch or resource gate. Preserve partial evidence and null unavailable metrics. No retry, substitution, automatic resume or scope extension. Precommitted stages proceed without further approval only when all integrity/qualification/resource gates pass, regardless of scientific favorability.

**Outputs:** independently verified raw receipts; detection/direction/correction/query/runtime tables; paired fixed-OD accuracy and FAIL/PASS recovery; subject/configuration/family and attrition tables; measured-data dissertation graphs; final scoped findings/limitations and sealed evidence assessment. Broad new-input OD validation collection/evaluation and complete OG restoration are excluded and need their own separately reviewed implementation/execution scope. The concurrent [validation plan](RQ4_RECOVERY_AND_INDEPENDENT_VALIDATION.md) is ready for that separate work.

## Exact approval action

If you agree, reply with the following statement and your researcher name:

> I approve the prospective environment amendment SHA-256 `{sha(H/'ENVIRONMENT_AMENDMENT_PENDING.json')}`, conditional on the specified synthetic stage0 qualification passing, and authorize that qualification followed by the exact 797 new units in ordered manifest SHA-256 `{sha(H/'ORDERED_CAMPAIGN_MANIFEST.json')}` and official campaign SHA-256 `{sha(H/'OFFICIAL_CAMPAIGN_PENDING.json')}`. I approve all exact bindings in this request and the new pending record, preserve D1–D7 and the unchanged GC_ONLY policy, and authorize automatic integrity-gated progression through the three precommitted stages, with the stated global limits, first-failure stop and no retries/substitutions. I authorize saved-evidence verification, analysis and dissertation-results production for these outcomes. I do not authorize independent-validation collection/evaluation, OG recovery, RQ1 repetition or other grid units.

No new attestation or APPROVED field is manufactured during preparation. After that explicit approval, record its exact human text/hash in the new approval file only, pass the exact official checks, and execute the prepared command. If you reject any binding, do not launch the package.
''')
print('Eight preparation documents and exact ID list written.')

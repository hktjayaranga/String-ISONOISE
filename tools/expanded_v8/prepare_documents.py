"""Create-only V8 scope/approval documents, derived from verified local artifacts."""
import copy
import json

from tools.expanded_v7.common import read, sha, create_json
from .audit_run import ROOT, OUT

V7=ROOT/'assessments/expanded-experiment-preparation-v7-20261104'
V4=ROOT/'assessments/grammar2fix-final-cohort-readiness-v4-20261103'
V5=ROOT/'assessments/grammar2fix-methodological-closure-v5-20261104'
PROPOSAL=ROOT.parent/'research/Research Proposal (4).pdf'

QUESTIONS={
 'RQ1':'How does the introduction of mislabelled test cases during GRAMMAR2FIX-style human-in-the-loop oracle learning affect the quality of the learned grammar oracle?',
 'RQ2':'What existing machine learning-based approaches can be used to identify mislabelled test cases in human-in-the-loop oracle learning for string-input programs?',
 'RQ3':'How can existing mislabelled test case detection techniques be adapted to string-based human-in-the-loop oracle learning?',
 'RQ4':'How many relabelling queries does string-ISONOISE require to identify mislabelled tests cases, and does it prioritise mislabelled tests more effectively than random relabelling baseline?'}


def write(name, text):
    with (OUT/name).open('x') as stream:
        stream.write(text.strip()+'\n')


def main():
    baseline=read(OUT/'v7_implementation_verification.json')
    assert baseline['status']=='PASS' and baseline['cohort']==200 and baseline['configurations']==132
    assert sha(PROPOSAL)=='720c574c78c3a863bde15e177aba1c7ae6c67122562c5aae9aacb31a1993293e'
    assert read(OUT/'full_grammar2fix_integration_test_report.json')['status']=='PASS'
    assert read(OUT/'query_budget_integration_test_report.json')['status']=='PASS'
    sources=[PROPOSAL, ROOT/'docs/methodology/STRING_ISONOISE_UNCAPPED.tex',ROOT/'docs/METHOD_TRACEABILITY.md',
        ROOT/'docs/NGRAM_DECISION_TREE_DEVELOPMENT_PROTOCOL.md',ROOT/'docs/DECISION_TREE_INTEGRATION.md',
        ROOT/'src/string_isonoise/experiment/rq1.py',ROOT/'src/string_isonoise/grammar2fix/baseline_worker.py',
        ROOT/'src/string_isonoise/grammar2fix/c_baseline_worker.py',ROOT/'src/string_isonoise/grammar2fix/query_recorder.py',
        ROOT/'src/string_isonoise/grammar2fix/complete_oracle.py',ROOT/'src/string_isonoise/core/algorithm.py',
        ROOT/'src/string_isonoise/core/disagreement.py',ROOT/'src/string_isonoise/experiment/random_relabelling.py',
        ROOT/'external/grammar2fix/QuixBugs_GE.py',V7/'exact_cohort_manifest_PROPOSED.json',
        V7/'implementation_manifest.json',V4/'validated_training_heldout_split_plan_200.json',
        V5/'researcher_approval_matrix_D1_D7.json']
    create_json(OUT/'scientific_source_bindings.json',dict(proposal_page=3, original_research_questions=QUESTIONS,
        files=[dict(path=str(p),sha256=sha(p)) for p in sources], interpretation_status='PROPOSED_PENDING_RESEARCHER_APPROVAL'))

    write('scientific_scope_reconciliation.md',f'''
# Scientific scope reconciliation — V8

Status: approval draft; no scientific execution authorized. This review continues V7, without repeating feasibility selection.

## Authoritative research questions

The exact original proposal was located at `{PROPOSAL}`, SHA-256 `{sha(PROPOSAL)}`. Page 3 was extracted with pdftotext and visually checked. The suggested repository location was absent. The other local copy, `{ROOT.parent/'Research Proposal.pdf'}`, has the same SHA-256. No wording was inferred from later handovers.

'''+ '\n\n'.join(f'**{k}:** {v}' for k,v in QUESTIONS.items())+f'''

The later V7 protocol's RQ2=detection, RQ3=queries, RQ4=recovery numbering is inconsistent with that proposal. V8 retains the original numbering. Detection effectiveness supports RQ2/RQ3; the equal-query comparison directly addresses original RQ4. Detection-oracle recovery is an additional endpoint, not the original RQ4 question.

## Five distinct objects

| Object | What it does | What the evidence can establish |
|---|---|---|
| A: full interactive Grammar2Fix | Learns the complete grammar/DFA oracle OG; answers affect subsequent queries | Original RQ1 needs clean versus online-noisy OG learning |
| B: frozen lightweight learner | Character 1–2 gram counts and length features with the frozen Decision Tree; produces OD | Fixed-evidence effects on OD only |
| C: String-ISONOISE | Ranks stored labels by neighbour disagreement and explicitly requests trusted relabels | Detection, adaptation and relabelling efficiency |
| D: fixed-evidence recovery | Rebuilds OD on the same input identities under NC/RND/SISON/FULL | Recovery of OD, not restoration of OG |
| E: optional full recovery | Reruns OG with condition-specific evidence replay and additional trusted queries | Complete-grammar restoration, only if separately implemented and approved |

The approved methodology `{ROOT/'docs/methodology/STRING_ISONOISE_UNCAPPED.tex'}` explicitly separates full RQ1, fixed-T detection recovery, and optional full OG recovery (sections beginning at lines 435, 441 and 482). Original RQ4 asks query efficiency, so E is not necessary to answer it. Recommendation: include separate full RQ1; retain D as a clearly named additional endpoint; omit E from the base experiment and avoid claims of complete grammar restoration. If such claims are required by the dissertation, E becomes a separate approved experiment and engineering task.

## What was verified

V7's 22 implementation/test fingerprints, 400 buggy/reference source fingerprints, 200 train-only source mirrors, and actual independent readiness inspection were rechecked. Counts are 200 archive identities: 81 Codeflaws, 80 Syllables, 35 Checksum, four QuixBugs; 132 exact source/reference/suite configurations. These are not the exact paper's 329 subjects. The existing 64 new and 61 regression tests were actually rerun successfully; see the new V8 JUnit files.

One designated development subject, lcs_length, was used for bounded complete OG learning: clean/noisy and same-seed repeats completed; exported full graphs match live upstream predictions; noise replay, protected f and held-out separation passed. A forced whole-run timeout and a forbidden-validation-query fixture produced unlabelled incomplete outcomes. Actual frozen N=30/D=22 SISON/RND calls also matched. These facts establish integration on a development subject only. No estimate of final effectiveness is reported, and no all-200 completion claim follows.

## Existing path limitations

`{ROOT/'src/string_isonoise/experiment/rq1.py'}` already implements full clean/noisy OG learning, but constructs held-outs by removing clean/noisy queried inputs after learning. Its QuixBugs export also does not forward a direct-oracle bound into learning. Its legacy scoring has undefinedness limitations. These files remain unchanged. The V8 disposable bridge uses the pinned baseline worker with process-local strict oracle instrumentation and a guard that stops before supplying a held-out label. A production RQ1 entry point must adopt the approved validation, bounded-oracle and reporting policies; the historical entry point cannot simply be launched unchanged.

No fixed-evidence score can substitute for original RQ1. No full recovery result has been obtained. Original RQ2 includes a research review/candidate-method component; existing development documents contain PTA/RPNI, SVM, logistic-regression and Decision Tree investigations, but V8 does not claim a new exhaustive literature review or a final comparison of all these learners.
''')

    write('RQ1_full_grammar2fix_protocol_DRAFT.md',f'''
# Original RQ1: complete Grammar2Fix noise impact — PROTOCOL DRAFT

All choices below require explicit D2/D4/D6 approval. No final run is authorized. The 18,000 fixed-evidence units do not answer this RQ.

## Target and sampling

Compare complete OG under clean answers versus controlled online-noisy answers, starting from exactly the same independently confirmed failing input f and the same pinned implementation, training-only source package and learner seed. Retain all grammar branches in the exported DFA; evaluate the complete oracle rather than an initial branch or the lightweight detector.

The 200 archive-derived identities are a candidate pool, not a verified RQ1 execution cohort. Bind a separate exact RQ1 manifest K and class-supported held-out split before execution. Existing source availability justifies proposing broad coverage; one successful Python pilot does not certify C or the other 199 identities. Eligibility must depend on interpretable inputs/reference/split/execution support, never observed model quality. Any failure or cohort amendment must be explicit and prospective, without outcome-driven replacement.

For approval, recommend the same three probabilities 0.05/0.10/0.20 and 30 base seeds 101*i, i=1..30, as a separately accepted schedule to aid comparison. This is a recommendation, not an inherited approval or a verified full-RQ1 grid. One clean run per subject/seed may be reused as the paired reference across probabilities; account for this shared reference in uncertainty estimates. Do not conflate its outputs with the single fixed-T baseline artifact used in the detection experiment.

For K subjects, S learner seeds, L probabilities: K*S clean runs, K*S*L noisy runs, and K*S*L paired contrasts. Total full learning runs K*S*(1+L). K, S, L and their fingerprints must be explicitly bound; they need not equal the fixed-evidence choices. Do not add these runs to the 18,000 grid or call them reserved-final fixed-evidence units.

## Online intervention and provenance

Use the existing QueryRecorder Bernoulli-first-unique-active-learning-input policy. Draw once for a previously unseen mutable input; if selected, flip Pass/Fail and cache the returned label for future repetitions of that input. Protect supplied f and all predeclared trusted seed identities. Do not corrupt pre-scan reference observations or evaluation labels. No silent reuse of clean trajectory queries is allowed: corrupt answers may change minimization, generalisation, extension, termination and future input identities.

Use the repository's derive_seed(seed, 'rq1-online', subject, rate), save the concrete integer, and pin Python RNG/library/upstream/build identities. Save every ordered query, true label, recorded label, whether newly injected, whether cached, learning phase and program execution status. Retain actual zero-corruption realizations. The fixed-T max(1, round(rate*M)) rule is a different intervention and must not be substituted here.

Primary causal contrast is the assigned requested probability, paired by subject/seed on a common held-out set. Realized flips/eligible unique queries is descriptive and a secondary sensitivity variable: it is affected by the adaptive path, so conditioning the primary effect on it would change the estimand. Do not claim an exact 5%, 10% or 20% realized fraction.

## Immutable evaluation boundary

Freeze distinct validation identities, reference labels and provenance before either condition's learning. Both classes must be independently verified; never invent support. Supply no validation labels or expected outputs to pre-scan, training, noise, mutation evidence or detector selection. Audit all generated queried identities. V8's tested conservative guard aborts before any oracle call on a forbidden held-out identity; record BLOCKED_VALIDATION_COLLISION and null metrics. Do not remove held-outs after seeing learned-oracle predictions or regenerate the split to improve results. This guard/failure policy is an explicit prospective D2/D6 choice.

Independently evaluate completed complete graphs on the identical validation identities. Verify export/round-trip agreement with live upstream predictions. Retain raw predictions, expected labels, input/source/build hashes, complete graphs and events. Report FAIL-positive precision, recall, Fail-F1 and PASS metrics with support and distinct test counts using the corrected reporting adapter. Curated tiny held-outs estimate performance on these fixed sets, not on the original test distribution.

## Resource and query accounting

Proposed full-run bound: 600 seconds, with finite two-second direct buggy and golden calls, C two-second termination grace and process-group cleanup. This is a new RQ1 parameter choice requiring approval and cross-family integration verification; V8 exercised 60-second supervised Python development runs, not 600-second production runs. Proposed two-second non-Levenshtein Python bounds here are distinct from V7's remaining-whole-unit bound policy; approve them explicitly if adopted. A production implementation must audit worker cleanup, exceptions, spawn/import failures and partial exports.

Record separately: logical ask_human invocations; uncached successfully labelled requests; supplied-seed rechecks; novel nonseed labelled inputs; initialization/pre-scan cost; physical buggy/golden executions and auxiliary buggy-only grammar-extension probes; and independent evaluation cost. A single trusted semantic answer ordinarily executes two programs, but extra buggy-only extension probes are not human-label requests. Cache reuse adds no actual trusted call. Count attempted unlabelled queries and status separately. Real human cost is simulated, not observed participants; report this accurately. No requirement forces clean/noisy query counts equal, because their adaptive paths may differ.

Preserve crash, exception, timeout, import/serialization error and validation collision as explicit unlabelled outcomes. Do not emit semantic FAIL or partial grammar metrics as if complete. Every planned pair remains in completion/failure denominators. Report completed-pair contrasts with attrition and possible selection bias; never quietly replace a failed subject/seed. Natural stopping and equal resource ceilings apply; there is no new truncation by query cap.

## Analysis and readiness

Average paired contrasts within subject, report every benchmark family, and use exact configuration clusters for uncertainty and a configuration-weighted sensitivity. Keep repeated seeds, reused clean references and duplicate configurations together. No repeated prediction is an independent program or new validation observation. Report undefined metrics and completion counts separately. Exact bootstrap/statistical settings require D6 approval.

Development evidence: `{OUT/'full_grammar2fix_integration_test_report.json'}` and `{OUT/'validation_collision_guard_test.json'}`. Production RQ1 packaging/orchestration, C full clean/noisy instrumentation, exact cohort/limits bindings and full readiness-gate coverage remain pending. The draft is scientifically specified; execution readiness is PARTIAL. Full RQ1 scientific execution must wait for its own approved manifest, protocol and authorization.
''')

    write('RQ1_to_RQ4_experiment_coverage_matrix.md',f'''
# Research-question coverage, preserving original numbering

Original wording and its source fingerprint are in scientific_source_bindings.json and scientific_scope_reconciliation.md.

| Question | Exact experiment / oracle | Variables and baseline | Metrics / required evidence | Verified coverage / blocker |
|---|---|---|---|---|
| RQ1: impact on learned grammar | Separate full interactive OG clean versus online-noisy runs | Assigned Bernoulli probability; paired same f, seed and source; future paths may differ | Complete graphs, independent common held-outs, precision/recall/Fail-F1, actual learning calls, failure counts | Full development integration PASS on lcs_length with deterministic repeats. Draft ready for scientific review; production policy/cohort bindings and C/full-cohort integration pending |
| RQ2: existing techniques | Research review and development-method comparison; fixed-T detection evaluates the selected approach, not every possible learner | Development PTA/RPNI, SVM, logistic regression, frozen character n-gram/length DT; no new final tuning | Existing development rationale and literature, independent corruption identities, detection P/R/F1 for selected method | PARTIAL: documents located and implementation verified; this focused review is not an exhaustive audit of literature or all historical candidate comparisons |
| RQ3: adapting to strings | Frozen String-ISONOISE on fixed G2F-derived T | Tuple serialization, valid string mutations, N=30, D=22; unchanged algorithm | Corrected detection P/R/F1, protected f/fmin, mutation/query trace, runtime outcomes | COMPLETE design/implementation coverage, including real default-algorithm development integration; production evidence and all-subject gate not yet approved |
| RQ4: relabelling efficiency | Fixed-T SISON versus RND with equal actual completed trusted relabelling calls | Same corrupted evidence per unit; RND budget equals actual SISON QR, including zero | Actual query logs/cache accounting; confirmed corrupt labels per query, query yield; detection and held-out endpoints as complementary measures | Development integration PASS: 13 calls each; cache hits add no calls. Zero and incomplete cases also checked. No final efficacy results exist |
| Additional endpoint: detection-oracle recovery | NC/RND/SISON/FULL rebuild the same frozen OD on fixed input identities | Changed labels only; FULL has complete clean truth and is not query matched | Fixed-set held-out FAIL-positive F1 and support; raw condition predictions | COMPLETE implementation/fixture coverage, production orchestration not yet verified. This does not establish OG restoration |
| Optional complete grammar restoration | Separate OG evidence-replay runs after correction | Condition-specific T_c cache, HR only on new inputs, cache new answers; separate QG | Complete OG predictions plus QR, QG and total cost | NOT_INCLUDED in recommended base scope. Replay bridge absent; only required for explicit complete-grammar-restoration claims |

## Numbering crosswalk

The V7 handover called detection RQ2, efficiency RQ3 and recovery RQ4. Those are operational endpoint labels, not the proposal's exact numbered questions. Original RQ4 concerns efficiency; it does not require OG recovery. The requested machine fields RQ4_DETECTION_ORACLE_RECOVERY_COVERAGE and RQ4_FULL_GRAMMAR2FIX_RECOVERY_COVERAGE are retained as endpoint labels in the final handover, with this explicit qualification.

## Evidence locations

- Original proposal: `{PROPOSAL}` (page 3).
- Approved distinctions and replay semantics: `{ROOT/'docs/methodology/STRING_ISONOISE_UNCAPPED.tex'}`.
- Candidate learner development: `{ROOT/'docs/NGRAM_DECISION_TREE_DEVELOPMENT_PROTOCOL.md'}` and `{ROOT/'docs/DECISION_TREE_INTEGRATION.md'}`.
- Actual default SISON/RND integration: `{OUT/'query_budget_integration_test_report.json'}`.
- Metric and paired reporting: `{ROOT/'tools/expanded_v7/metrics.py'}`; new V8 rerun JUnit evidence.

COMPLETE in this table means technical design coverage, not completed final scientific findings or approved production readiness.
''')

    record=copy.deepcopy(read(V7/'researcher_approval_record_DRAFT.json'))
    record.update(schema_version=8,status='DRAFT_UNSIGNED_PENDING_RESEARCHER_APPROVAL',
        researcher_identity=None,signature=None,approval_timestamp=None,final_execution_authorized=False)
    for d in record['decisions']:
        d.update(researcher_approval_status='PENDING_RESEARCHER_APPROVAL',chosen_option=None,human_authorization_evidence=None)
        for artifact in d['supporting_artifacts']:
            assert sha(artifact['path'])==artifact['sha256'], artifact['path']
    d6=next(d for d in record['decisions'] if d['id']=='D6')
    d6['scientific_question']='Approve corrected metrics, actual query equality, dependence-aware analysis, and the distinct original-proposal RQ1 and optional full-recovery scopes.'
    d6['recommended_option']='Retain the fixed-evidence grid; add separately approved full OG RQ1; omit optional full OG recovery unless complete-grammar-restoration claims are required.'
    d6['additional_pending_choices']['RQ1_scope']='Preserve original full-grammar RQ1. Review RQ1_full_grammar2fix_protocol_DRAFT.md; bind a separate cohort, seed/rate schedule, bounds and execution gate. Do not narrow RQ1 to OD.'
    d6['additional_pending_choices']['original_RQ4']='Relabelling efficiency; optional full OG recovery is not required by the original RQ4 wording.'
    d6['additional_pending_choices']['full_OG_recovery']='NOT_INCLUDED recommended; separate approval/implementation if stronger restoration claims are desired.'
    d6['required_implementation']='V7 corrected reporting and V8 actual development query integration verified; production execution/runtime bindings and full RQ1 production orchestration remain to be verified.'
    d6['verified_evidence']+=' V8 located the original proposal, verified full OG development learning and actual equal-query integration. See V8 reports, not final results.'
    d6['supporting_artifacts'].append(dict(path=str(PROPOSAL),sha256=sha(PROPOSAL)))
    d5=next(d for d in record['decisions'] if d['id']=='D5')
    d5['reasoning']+=' This realized-dose primary policy applies to fixed-T only; full adaptive RQ1 uses assigned probability for its primary intervention contrast.'
    for name in ('protocol','implementation'):
        record['bindings'][name]={'path':None,'sha256':None,'approval_status':'PENDING_RESEARCHER_APPROVAL','reason':'V8 artifacts must be bound after package verification; V7 approval is not inferred.'}
    create_json(OUT/'researcher_approval_record_DRAFT.json',record)

    write('researcher_D1_D7_approval_package.md',f'''
# Researcher D1–D7 approval package — all PENDING

No signature, approval date or execution authorization exists in this package. The machine template researcher_approval_record_DRAFT.json retains the options, evidence paths/hashes and explicit pending states. V8 supersedes the proposed scope wording only; historical V5/V7 decisions remain untouched.

| ID | Problem and options | Recommended choice and evidence | Effect, changes and remaining risk |
|---|---|---|---|
| D1 | Keep 200 archive identities, defer until exact paper membership, or justify another cohort | Retain all 200 and disclose 132 configurations. V8 rehashed 400 sources and recomputed family/configuration counts | No exclusions or new feasibility selection. Protocol must say archive-derived; identity-level primary and configuration-aware sensitivity. Duplicates do not add independent program diversity |
| D2 | Accept exact amended split and fresh evidence, or prospectively redesign it | Accept V4's exact identity-based split; generate fresh train-only production evidence after approval. V7 independent checker was rerun; 200 mirrors remain unchanged | Data generation and bindings required; disposable evidence cannot be promoted. Keep validation immutable; guard/abort dynamic collisions before supplying any label. Curated validation is not the original distribution |
| D3 | Accept exact parenthesization augmentation or defer it | Accept independently labelled V4 cases with explicit generated provenance, supported by V7 original-program rechecks and passing strict-oracle regression tests | Exact case identities remain held-out, with both classes. Protocol amendment, not program rewrite; small fixed sets limit inference |
| D4 | Accept exact Levenshtein split/two-second direct policy or defer | Accept subject-specific finite policy. Strict worker/cleanup and exception/timeout tests were rerun; slow-case records remain preserved | Approve new execution identity before production. A timeout remains unlabelled and may cause incomplete units; it is never semantic FAIL |
| D5 | Keep aliases with correct dose analysis or explicitly approve another population | Keep all identities; retain frozen fixed-T noise algorithm; record requested rate, flips and realized fraction. Verify every actual evidence/seed | No algorithm change. Recompute aliases after fresh evidence; do not freeze the historical 14/186 partition as a production fact. Online full RQ1 uses assigned probability primary, not this fixed-T realized-dose rule |
| D6 | Accept corrected metrics/query/analysis and separate full RQ1, or revise prospectively | Corrected reporting and actual equal QR are verified. Preserve original RQ1 via a separate OG experiment; keep OD recovery named accurately. Recommend optional OG replay recovery NOT_INCLUDED | Approve exact parameter/split/code/data hashes and original RQ numbering; production orchestration and full-RQ1 cross-family integration remain. If complete OG restoration is a required claim, implement/approve replay separately |
| D7 | Keep old campaign blocked under conservative source-level mixed input, accept an explicitly justified effective-input interpretation, or defer | Keep blocked; document active integer scanf in disputed 118-A subject. It is absent from the 200 proposal. Source and historical conflict records are unchanged | No historical relabelling or retroactive exclusions. Old 44-subject/12-unit/3,940-unit continuation remains blocked; seven outputs remain historical evidence |

## Exact choices inside D6 requiring an explicit response

1. Approve fixed-T N=30 neighbour trials, D=22 (strictly greater), union_suspicious, uncapped correction; three nominal rates, 30 seeds 101*i; one fresh clean artifact per subject, seed 17.
2. Approve proposed fixed-T generation/unit/oracle limits and reporting/analysis parameters in `{V7/'protocol_parameters_PROPOSED.json'}`. V8 has not changed them. Adopt strict unlabelled exception/timeout handling, no F1 eligibility gate, and equal actual completed relabelling calls.
3. Preserve full OG RQ1 and original question numbering. Review the separate draft and explicitly choose its exact subject manifest K, seed/probability schedule and bounds. Its recommended pool is broad; it is not certified by the fixed-T count or one pilot test.
4. Confirm optional complete OG recovery is excluded from the base claims. If included, approve the replay design and engineering phase first; do not call OD recovery OG restoration.
5. Approve the fixed-set, family-stratified, configuration-cluster uncertainty policy, missing-data rules and validation-collision stop policy. No model-performance-based split selection.

Seven top-level decisions remain open; the D6 subchoices are explicit requirements within that decision, not implied approvals. Choosing policies can authorize fresh candidate preparation only. Final dataset verification, protocol freeze and final execution require later separate approvals.
''')

    write('revised_final_protocol_APPROVAL_DRAFT.md',f'''
# Revised final protocol — V8 APPROVAL DRAFT

No D1–D7 choice is approved; no cohort is frozen and no final experiment is authorized. Preserve original proposal numbering and all historical evidence.

## Study A: fixed-evidence String-ISONOISE

Exact candidate manifest: `{V7/'exact_cohort_manifest_PROPOSED.json'}`, SHA-256 `{sha(V7/'exact_cohort_manifest_PROPOSED.json')}`. Retain 200 archive identities (81 Codeflaws, 80 Syllables, 35 Checksum, four QuixBugs), with 132 exact source/reference/test configurations and 68 additional identities. No claim of exact reproduction of the paper's 329. Family strata and configuration groups remain explicit; no subject is removed for low learner performance.

Use exact V4 split `{V4/'validated_training_heldout_split_plan_200.json'}`, SHA-256 `{sha(V4/'validated_training_heldout_split_plan_200.json')}`. D2 covers 137 collision removals in 50 Codeflaws cases and documented amendments; D3/D4 cover QuixBugs cases and bounded execution. Validation identities and labels stay outside all training/mutation evidence and selection. Pre/post generation leakage guards fail closed; a collision triggers a documented prospective amendment, never outcome-based deletion. Frozen class-supported held-outs remain small curated evaluation sets, not random samples of the original distribution.

After explicit approval, generate fresh train-only clean G2F evidence with approved source/build/split identities, known protected f and fmin, seed and resource limits. Disposable V4/V7/V8 artifacts cannot become production evidence. Record mutable population M, all labels, query provenance and hashes. N=30 means neighbour-generation/disagreement trials per stored test; it is not a minimum evidence count. D=22 is strict suspicion >22; preserve the frozen uncapped algorithm.

Proposed unit: subject × requested noise rate × indexed base seed, with four paired conditions NC/RND/SISON/FULL sharing clean evidence and the exact corruption manifest. Three rates (0.05,0.10,0.20), 30 base seeds 101*i imply 18,000 units conditionally, with four conditions per unit. These are not 18,000 unique programs or 18,000 complete OG runs. Use the existing derive_seed streams for noise, sison and random. FULL restores all clean labels as an informational upper bound. It is not query matched.

Retain frozen fixed-T noise max(1, round(rate*M)), protected context and rounding semantics. Record requested rate, actual flips, mutable population and fractions over mutable/all inputs. Replay every production manifest for all 30 seeds. Collapse identical realized doses within subject/seed for the fixed-T primary dose analysis; keep nominal-rate reporting and distinct-dose sensitivity separate. Aliased nominal levels may flip different identities but must not be called different noise amounts. Recompute the alias partition from actual production evidence.

Trusted relabelling cost is actual completed distinct HR calls, with source execution receipts; cached lookups add zero. RND must receive the same actual SISON budget, including zero. Preserve attempts/timeouts separately. An interrupted SISON run does not supply a valid paired RND budget or measured paired metrics. Query counts and correction counts are different. V8's successful pilot accounting does not certify production units.

Retain V7 proposed generation seed 17/bound 600 seconds, fixed-unit bound 900 seconds, two-second direct C and Levenshtein bounds and C two-second grace; remaining-whole-unit Python policy for other QuixBugs stays separately pending. Capture process/exception failures as unlabelled; do not reinterpret them as FAIL. The final execution/reporting implementation and runtime receipts must be bound to the new approved protocol, not the historical 44-subject launcher.

This study supports original RQ3 adaptation and RQ4 efficiency, provides detection evidence relevant to RQ2, and adds fixed-evidence OD recovery. It does not alone answer full-grammar RQ1 or demonstrate complete grammar restoration.

## Study B: full Grammar2Fix RQ1

Use `{OUT/'RQ1_full_grammar2fix_protocol_DRAFT.md'}`. Separate cohort/seed/rate/limit bindings and run counts are required. Same f and initial source package do not imply the same adaptive query sequence. Cached first-unique Bernoulli noise is distinct from fixed-T corruption. Primary assigned-probability analysis preserves the adaptive intervention; realized dose is descriptive. Common frozen held-outs, strict bounded oracle calls, complete graphs and actual learning query accounting are mandatory. V8 tested one Python pilot and negative execution fixtures, not a production cohort. The legacy RQ1 launcher requires a new audited production bridge for these prospective policies; frozen sources remain unchanged.

## Study C: optional full OG recovery

Recommended NOT_INCLUDED. It is optional in the approved methodology and is not original RQ4. Include only through a separate prospective amendment if the dissertation requires complete-grammar-restoration claims. Implement condition-specific E_c=T_c replay, trusted labels only for unseen inputs, cached reuse, QG separate from correction QR, and no extra-label feedback into the detector. Equal QR does not imply equal QR+QG. No replay implementation or restoration result is claimed here.

## Metrics and inference

Use `{ROOT/'tools/expanded_v7/metrics.py'}` for new saved-evidence reconstruction. For positive-class counts, P=TP/(TP+FP) if denominator>0; R=TP/(TP+FN) if truth support>0; study F1=2TP/(2TP+FP+FN) when truth support and denominator>0. Positive truth with no predictions yields P=null, R=0, F1=0. No truth positives yields R/F1=null; precision can still be defined as 0 when there are false alarms. Query count 0 is measured; yield is null. Missing labels, duplicate observations, inconsistent counts and incomplete units cannot fabricate scores; retain reason codes and execution statuses. Do not rewrite legacy metrics or conflate false alarms with missing support.

Use actual corruption identities for detection; FAIL-positive held-out confusion counts for OD and OG separately. Report support, predicted positives, query counts and missingness per subject/condition/rate. Average paired unit contrasts over seeds within subject; report families and equal-family overall summary. Exact source/reference/suite clusters determine dependence and the configuration-weighted sensitivity. Proposed configuration-cluster bootstrap: 10,000 resamples, seed 20261104, retaining duplicates and repeated measures together. Small QuixBugs cluster counts and tiny held-outs require explicit uncertainty limitations. Estimates are conditional on fixed curated validation inputs and chosen seed schedules. No prediction or seed is an independent program. Report completion/failure denominators and completed-pair attrition; never map missing/undefined values to zero.

## Gate and authority

Obtain explicit D1–D7 decisions plus exact cohort/split/protocol/parameter/implementation fingerprints before fresh candidate preparation. Independently audit candidate evidence, labels, leakage, all-seed noise replay and actual runtime recording; bind the resulting dataset separately. Extend readiness bindings for Study B before any full RQ1 production run. Keep optional Study C disabled. A later explicit final protocol freeze and execution authorization is required. The old mixed-input campaign stays blocked, and its seven results remain unchanged.
''')

    write('implementation_and_regression_verification.md',f'''
# Implementation and regression verification

## Scope of code changes

Only new V8 tooling and `tests/integration/test_expanded_v8.py` were authored. No existing frozen algorithm, benchmark source or historical result was edited. The pre-existing dirty Git state is not attributed to V8; preservation uses content fingerprints captured before this work.

- `tools/expanded_v8/audit_run.py`: captures actual command, exit status and complete log in the V8 namespace.
- `verify_v7.py`: rehashes implementation and sources, checks mirrors, parses earlier JUnit and invokes independent readiness checks without writing V7.
- `full_worker.py` and `full_learning.py`: disposable full-G2F bridge using pinned baseline worker and process-local audited strict Python oracle; finite process-group supervision, no final launcher.
- `integration.py`: predeclared pilot clean/noisy/repeat/timeout checks and independently labelled held-outs. `reaudit_full.py` and `verify_integration.py` independently audit the saved raw output; no learning is repeated to improve a score.
- `collision_fixture.py`: deliberate negative held-out query guard test; not new scientific validation data.
- `query_integration.py`: actual default frozen SISON/RND with recorded HR calls, plus separately labelled scripted cache/zero/incomplete accounting seams.
- `prepare_documents.py` and `final_verify.py`: create review artifacts and verify consistency/preservation.

## Real executed checks

V7 rerun: 64 new tests passed. Existing relevant regression rerun: 61 passed. V8 integration evidence audits are recorded in v8_integration_audit_tests.xml. Unit/fixture tests are distinct from actual bounded learning integrations. Exact commands, statuses and logs: commands_executed.jsonl. None is a final scientific launcher.

Actual full clean and noisy development learning each completed twice, with identical same-seed graph/evidence/event hashes. Complete graph prediction round trips matched live upstream; independently labelled common held-outs retained both classes. Whole-run timeout and validation-collision guard produced null metrics. All Python source/reference executions use bounded strict adapters; this does not verify production C/full-cohort online integration.

Actual N=30/D=22 SISON/RND development integration used the same corrupt evidence and recorded 13 completed trusted calls each, 26 physical executions each, with nine SISON cached decisions adding no calls. Scripted scoring seams separately tested cache reuse, zero budget and an unlabelled interrupted execution. No final comparative performance scores are reported.

## Transparent initial audit failure

The first full-learning command exited 1 because the new auditor incorrectly equated every buggy program execution with a paired human-label request. The actual pinned QuixBugs_GE.py line 268 includes extra buggy-only extension probes. Completed raw learning outputs were retained. The auditor was corrected to count paired golden executions as label requests and list auxiliary buggy probes separately. A subsequent report-count field was also corrected from buggy count to golden count; preceding V8 report revisions are preserved. Final re-audit independently checked raw hashes and passed: clean 63 actual learning label requests plus five auxiliary probes; noisy 123 plus three. These are integration accounting facts, not final benchmark outcomes.

Preserved diagnostics: full_grammar_initial_audit_failure.json and full_grammar_query_count_report_revision1.json. Final required report contains correction provenance. No historical result was rewritten.

## Limits of verification

V7 positive/negative fixture gates, metric edges, timeout/exception/process cleanup and clean packaging tests were rerun. Actual newly exercised full-OG integration is Python lcs_length only; source-hash/split checks cover 200, not 200 learning executions. Production clean packages, production conditions and full-RQ1 runtime gates remain NOT_TESTED. The fixed-evidence readiness checker correctly remains BLOCKED_PENDING_APPROVAL. Final preservation evidence is in independent_consistency_and_preservation.json.
''')

    write('remaining_blockers.md',f'''
# Exact remaining blockers

1. **Seven researcher decisions are pending.** No explicit approvals/signatures are available for the expanded population or amended policies. V8 does not narrow original RQ1; D6 must accept the separate full OG design and original numbering.
2. **No approved production train-only dataset exists.** Fresh candidate generation depends on approved D1–D7 and exact cohort, split, parameters, protocol and code fingerprints. Disposable V4/V7/V8 evidence cannot be promoted. Fresh leakage and all-seed noise checks may reveal failures; these require explicit amendments rather than replacement by model accuracy.
3. **Fixed-evidence production runtime is not independently verified.** Actual query integration passed on a designated development subject, but an expanded production runner with per-unit HR call logs, common conditions, whole-unit limits, corrected prediction reconstruction and runtime bindings has not been exercised for all 200. The old 44-subject approved launcher cannot supply the new approval identity. Bind and test the new runtime/gate after policy approval, before final authorization.
4. **Full RQ1 is separately specified but not production ready.** Choose its exact cohort manifest, rate/seed schedule and limits. Extend the disposable strict-oracle/frozen-heldout approach to an audited production path including C and full runtime/gate receipts. Verify cross-family bounded integration. The unchanged legacy RQ1 path's post-run held-out filtering and learning-time Python timeout forwarding do not meet the new draft.
5. **RQ2 review completeness is not established by implementation tests.** Existing-method/candidate-development documents were located, but no new exhaustive literature or all-candidate historical-results audit was performed. This is a dissertation evidence limitation, not benchmark ineligibility. Detection results cannot substitute for the original existing-techniques question.
6. **Complete OG recovery is absent by recommended scope.** This is not a blocker to original RQ4 efficiency or fixed OD recovery. If stronger complete-grammar-restoration claims are chosen, implement the separate evidence-replay cache and QG accounting, approve its cohort/budgets and test it before execution.
7. **Historical continuation remains blocked independently.** D7's active integer-scan ambiguity has no new approval. The seven prior units remain evidence, with no retrospective relabelling.

No metric-adapter, V7 bounded-Python adapter or actual development-query-accounting test remains failing. Production checks are explicitly NOT_TESTED, not inferred from fixture flags. The initial V8 auditor defect was fixed and its failed report retained.
''')

    write('next_researcher_action.md',f'''
# Next researcher action

Review researcher_D1_D7_approval_package.md and record explicit choices in the unsigned researcher_approval_record_DRAFT.json. Do not set a broad approval without the exact attached cohort, split, protocol, parameter and implementation fingerprints. All seven remain PENDING_RESEARCHER_APPROVAL.

Recommended scope: retain the 200 archive-derived fixed-evidence identities and configuration-aware analysis; accept the exact split and QuixBugs policies; retain frozen noise with correct dose reporting; accept corrected metrics and equal actual QR; keep the old campaign blocked. Preserve original RQ1 through a separately approved complete-OG study, using the RQ1 draft to choose its cohort/seeds/rates/bounds explicitly. Exclude optional OG replay recovery unless complete-grammar-restoration claims are intended. Original RQ4 is query efficiency.

After that input/policy approval, the next safe action is a newly authorized preparation phase: bind the new execution/reporting code, generate fresh candidate train-only clean evidence in a new namespace, independently verify every outcome and split, replay all actual noise manifests, validate actual runtime accounting and bind the exact resulting dataset. Final-protocol freeze and any final execution require separate explicit authorization after those gates pass. Full RQ1 also needs its production bridge and cross-family readiness checks. No final experiment may begin from this review package alone.

Approval checklist: [ ] D1 population/configuration analysis; [ ] D2 split/fresh generation and collision policy; [ ] D3 exact parenthesization cases; [ ] D4 Levenshtein split/two-second unlabelled-timeout policy; [ ] D5 fixed-T noise/dose policy; [ ] D6 corrected metrics, actual QR, inference settings and separate full-RQ1 scope/parameters; [ ] D7 historical block/interpretation. No box is marked complete.
''')

    write('README.md',f'''
# V8 scientific scope closure and approval preparation

Review scientific_scope_reconciliation.md first: the original proposal was located and the original RQ numbering is restored. The fixed-evidence 200-identity grid is conditional on approval and is separate from full Grammar2Fix RQ1. Full OG recovery is optional and recommended outside the base scope.

Required deliverables are the scope reconciliation, separate RQ1 protocol, coverage matrix, full-grammar and actual-query integration JSON reports, D1–D7 package, revised protocol draft, implementation verification, blockers and next action. Supporting source hashes, raw development runs, command logs and preservation checks remain in this directory. No historical assessment or scientific result is superseded in place.

All D1–D7 remain pending. No production dataset is approved and no final execution is authorized. Safe next actions are review and read-only verification. Follow next_researcher_action.md for the approval/preparation boundary. Existing create-only development scripts must not be blindly rerun into this evidence directory; audit the saved evidence or use an explicitly new disposable destination in a separate working copy.
''')
    print('Created V8 scope, protocol, coverage, approval and handover drafts; approvals remain pending')


if __name__=='__main__':main()

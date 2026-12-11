"""Additive source-only assessment assembly. No host operations or subject execution."""
from __future__ import annotations
import ast,csv,json,sys,platform
from pathlib import Path
from collections import Counter
from tools.full_rq1_campaign_v1.common import *
from tools.full_rq1_campaign_v1.compatibility import build_matrix
from tools.full_rq1_campaign_v1.dependencies import pinned_dependencies,UPSTREAM
from tools.full_rq1_campaign_v1.cli import main as controller_cli

HERE=Path(__file__).resolve().parent

def doc(name,text):
    with (HERE/name).open('x',encoding='utf-8') as f:f.write(text.strip()+'\n')

matrix=build_matrix()
new_json(HERE/'RQ1_COMPATIBILITY_MATRIX_v1.json',matrix)
fields=['canonical_identity','benchmark_family','rank_in_family','buggy_sha256','golden_sha256','original_test_suite_sha256',
        'input_types','output_contract','query_support','validation','eligibility','blockers','new_frontier_source_review']
with (HERE/'RQ1_COMPATIBILITY_MATRIX_v1.csv').open('x',newline='') as f:
    writer=csv.DictWriter(f,fieldnames=fields);writer.writeheader()
    for r in matrix['rows']:writer.writerow({k:json.dumps(r.get(k),ensure_ascii=True) if isinstance(r.get(k),(dict,list)) else r.get(k) for k in fields})
frontier=[r for r in matrix['rows'] if r['in_current_detailed_frontier']]
new_json(HERE/'RQ1_DETAILED_RANK_FRONTIER_23_v1.json',{'final_cohort':False,'candidates':frontier})
rows=['# Full-frame source compatibility matrix','',
      'All 348 canonical identities were read; every buggy/reference and canonical original-suite hash matched. These are source-only checks, not a claim of defined execution. No final 12-subject cohort is frozen. No warning is an automatic exclusion. Detailed prior source reviews cover 20 ranked candidates; three leading Codeflaws source pairs were also inspected. All 23 are explicitly identified below; all 348 have their full scan in the JSON/CSV.','',
      '| Family | Rank | Identity | Domain/query compatibility | Validation | Required review |','|---|---:|---|---|---|---|']
for r in frontier:
    note=r.get('new_frontier_source_review') or (r.get('prior_detailed_review') or {}).get('static_finding') or '; '.join(r['blockers'])
    rows.append('| '+r['benchmark_family']+' | '+str(r['rank_in_family'])+' | `'+r['canonical_identity']+'` | '+r['query_support']['status']+' | '+('64 accepted; 52 PASS/12 FAIL; source domain conflict remains' if r['validation'] else 'RQ1 acceptance pending')+' | '+str(note).replace('|','/').replace('\n',' ')+' |')
rows += ['','## Remaining ranked candidates','', 'The remaining 325 identities retain their exact family ranks and source scans in `RQ1_COMPATIBILITY_MATRIX_v1.json`. They are PENDING_EVIDENCE_OR_RESEARCHER_DECISION. Lower ranks cannot replace unresolved higher ranks without a prospective, signed rank-frontier disposition. The detailed 23 are a review frontier, not a new selection pool.','',
         'Input contracts: C has one stdin string; IVP one Python string and strict Boolean outputs; the other three QuixBugs subjects have two string components and require their exact typed/equivalence contract. C full stdout retains CRLF/CR-to-LF normalization from the strict adapter; no prompt trimming or output rewriting is introduced. Regex array/return/gets/scanf findings are triage evidence, not an undefined-behaviour proof. Ordinary successful exit is not such a proof either.']
doc('RQ1_COMPATIBILITY_MATRIX_v1.md','\n'.join(rows))

policy={
 'schema':'full-rq1-campaign-resources-v1','status':'PENDING_RESEARCHER_APPROVAL',
 'learning_wall_seconds_per_run':900,'evaluation_wall_seconds_per_run':120,'verification_wall_seconds_per_run':120,
 'run_wall_seconds':4500,'service_seconds_per_job':4500,'source_call_wall_seconds':2,'compiler_wall_seconds':120,
 'aggregate_fixture_memory_bytes':2147483648,'aggregate_fixture_swap_bytes':0,'aggregate_fixture_max_pids':32,
 'per_process_address_space_bytes':1610612736,'worker_cpu_soft_seconds':900,'worker_cpu_hard_seconds':901,
 'evaluation_cpu_soft_seconds':120,'evaluation_cpu_hard_seconds':121,'verification_cpu_soft_seconds':120,'verification_cpu_hard_seconds':121,
 'source_call_cpu_soft_seconds':3,'source_call_cpu_hard_seconds':4,'compiler_cpu_soft_seconds':120,'compiler_cpu_hard_seconds':121,
 'cleanup_grace_seconds':2,'output_cap_bytes':4194304,'file_cap_bytes':67108864,'concurrency':1,
 'minimum_free_disk_bytes':4294967296,'maximum_run_evidence_bytes':1073741824,'readiness_max_age_seconds':3600,
 'shared_failure_subject_threshold':2,'c_sanitizer_resource_contract':'PENDING_DISPOSABLE_CALIBRATION_AND_RESEARCHER_DECISION',
 'c_diagnostic_address_space_bytes':None,'c_calibration_receipt':None,
 'limits_are_not_approved_for_this_campaign':True,
 'memory_claim':'C2 established 64 MiB leaf OOM and 2 GiB parent readback, not demonstrated 2 GiB parent OOM enforcement',
 'thread_environment':{'OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','MKL_NUM_THREADS':'1','NUMEXPR_NUM_THREADS':'1'}}
new_json(HERE/'RQ1_RESOURCE_POLICY_PENDING_v1.json',policy)
deps=pinned_dependencies();new_json(HERE/'RQ1_DEPENDENCIES_v1.json',deps)
impl=implementation();new_json(HERE/'RQ1_IMPLEMENTATION_SHA256_v1.json',{'version':'full-rq1-campaign-1.0.0',
 'implementation_list_sha256':digest(impl),'source_sha256':impl,
 'test_files':{str(p.relative_to(ROOT)):sha(p) for p in [ROOT/'tests/unit/test_full_rq1_campaign_v1.py',ROOT/'tests/unit/test_full_rq1_stage_c3_synthetic.py',ROOT/'tests/unit/test_full_rq1_collision_v2.py']},
 'dependency_files':len(deps),'dependency_inventory_sha256':sha(HERE/'RQ1_DEPENDENCIES_v1.json')})
root=ROOT/'data/full-rq1-campaign-v1-20261110'
require(not root.exists(),'Proposed create-only campaign namespace already exists')
cohort={'schema':'full-rq1-cohort-binding-input-v1','status':'PENDING_INDEPENDENT_ELIGIBILITY_AND_RESEARCHER_DECISIONS','subjects':[],
        'target_family_counts':{f:3 for f in FAMILIES},'canonical_identities':[],
        'warning':'No exact 12 subjects are frozen. Fill only with independently verified bindings; use new versions when bindings change.'}
new_json(HERE/'RQ1_COHORT_BINDINGS_PENDING_v1.json',cohort)
proposal={'schema':'complete-rq1-campaign-v1','status':'BLOCKED_COHORT_PENDING',
 'candidate_frame_sha256':UNIVERSE_SHA,'ranked_metadata_sha256':RANKED_SHA,'subjects':[],
 'target_subjects':12,'target_learning_runs':1440,'target_clean_runs':360,'target_noisy_runs':1080,'target_comparisons':1080,
 'planned_learning_runs':0,'planned_comparisons':0,'family_target_counts':{f:3 for f in FAMILIES},
 'plan':{'preflight':[],'learning':[],'pilot_job_ids':[]},'output_root':str(root),
 'resource_policy':{'path':str(HERE/'RQ1_RESOURCE_POLICY_PENDING_v1.json'),'sha256':sha(HERE/'RQ1_RESOURCE_POLICY_PENDING_v1.json')},
 'implementation_sha256':impl,'implementation_list_sha256':digest(impl),'dependencies_inventory_sha256':sha(HERE/'RQ1_DEPENDENCIES_v1.json'),
 'execution_authorized':False,'no_automatic_retry':True,'all_subjects_require_verified_rank_and_source_contracts':True}
new_json(HERE/'RQ1_CAMPAIGN_DESIGN_MANIFEST_PENDING_v1.json',proposal)
for phase,count in [('PREFLIGHT',12),('PILOT',16),('FULL',1440)]:
    new_json(HERE/(phase+'_AUTHORIZATION_PENDING_v1.json'),{'status':'PENDING','phase':phase,
     'manifest_sha256':None,'implementation_list_sha256':digest(impl),'resource_policy_sha256':sha(HERE/'RQ1_RESOURCE_POLICY_PENDING_v1.json'),
     'output_root':str(root),'worker_contracts_sha256':{},'permitted_job_ids':[],
     'session_id':'session-'+phase.lower()+'-001','session_job_limit':count,'session_wall_seconds':count*4500,
     'host_setup_authorized':False,'researcher_name':None,'review_date':None,'confirmation':None,
     'required_confirmation_template':'I authorize only the exact '+phase+' jobs and resource policy bound to campaign manifest <EXACT_EXECUTABLE_MANIFEST_SHA256>; no automatic retry or scientific changes.',
     'note':'Non-executable request scaffold. Exact manifest, worker-contract hashes and job IDs must be generated and reviewed after eligibility and resource decisions. This is not an approval.'})

# Static, fail-closed check only; even host-only preparation is not invoked.
exit_code=controller_cli(['check','--manifest',str(HERE/'RQ1_CAMPAIGN_DESIGN_MANIFEST_PENDING_v1.json'),
                         '--authorization',str(HERE/'FULL_AUTHORIZATION_PENDING_v1.json'),'--phase','FULL'])
require(exit_code==2,'Pending design unexpectedly authorized')

workflow=f'''# Complete pinned Grammar2Fix workflow audit — v1

Source revision: `84d7d8690d13f8126c94f95cb4bf0139ea45f329`. Full runtime pin: `RQ1_DEPENDENCIES_v1.json` ({len(deps)} files). The three GE scripts, three drivers, DeltaMinimize, HSCFuzzer, CharacterFuzz, DFA, DFAparser and State are pinned. The two C GE source bytes additionally matched the pinned Git objects in this audit. No upstream file was edited or executed.

| Route | Existing behavior / risk | General campaign treatment |
|---|---|---|
| Original suite and pre-scan | QuixBugs original loader obtains reference outputs; C loaders find family-specific files. IntroClass's repeated pre-scan uses caches and is not proof of non-flakiness. | Static training snapshots retain all original inputs, original QuixBugs three-case order and sorted C filenames. Semantic truth always comes from strict source pairs. Freeze the order as configuration. Guard identities before the upstream loader and every role/cache call. |
| Seed choice | Native NumPy choice among training failures consumes one RNG draw. Earlier fixed-f harnesses skipped this draw. | Preflight freezes the source truth and per-seed protected choice; the new worker consumes the original NumPy choice and checks it agrees. Python/NumPy seeds and noise RNG are separate. This is integration alignment, not a changed GE mutation algorithm; old failed attempts retain their original RNG provenance. |
| Delta debugging | Deletes order-preserving subsequences, with upstream multi-input underscore splitting/padding. Secondary minimization depends on adaptive failures. | Reuse the approved initial-seed query-envelope algorithm; possible protected seeds include every training input so no outcome-driven seed-envelope selection occurs. It does not cover every adaptive secondary seed. Retain fail-closed collisions and preserve the full held-out denominator. |
| HSCFuzzer | Default prefix/suffix alphabet is 62 alphanumerics; normal learning can query outside a parentheses-only or lowercase-only domain. | Static missing-alphabet/first-character check before authorization. No alphabet narrowing, input repair or skipped queries. Broadening a semantic domain or adjudicating ineligibility requires researcher review. |
| CharacterFuzz | Default alphabet is 93 characters (alphanumerics plus punctuation excluding `_`), 20 substitutions and state-dependent special classes. A setter exists but GE does not use it. | Pinned default unchanged. No call to the setter; no silent domain expansion. Report unsupported queries unlabelled, with exact raw query and phase. No finite alphabet check proves adaptive length closure. |
| Grammar extension | Three native mutation operators, stacks, five GE iterations and secondary DFA/parser branches. Empty/single-character mutation corner cases and finite-domain overflow remain possible. | No algorithm repairs, loop-count changes or query substitution. Supervised timeout/invalid-query evidence is attrition. Full graph export preserves all branches. |
| C execution | Native drivers suppress errors into empty stdout. `%s` requires a consumed token plus NUL space; `gets` and array indices need source-specific bounds. Diagnostic ASan virtual-space reservations conflict with a 1.5 GiB limit. | Strict normal/ASan+UBSan executions with independent full-stdout reconstruction; no invalid semantic labels. Source-specific guards and exact compiler flags. Separate diagnostic virtual-space field has no default and requires a verified calibration receipt and approval; physical cgroup ceiling remains separate. |
| Python execution | Native exception tuples are not semantic outputs. Boolean and integer equality can alias in Python. LCS output-equivalence is unresolved. | Isolated typed bool/int/str records and exact tagged equality; IVP is strictly Boolean. Exceptions/crashes/timeouts remain unlabelled. No LCS equivalence rule is invented. |
| Final oracle | Complete DFA/parser ensemble, not the temporary character-ngram detector. | Source instrumentation changes only the three verified anchors and driver/audit hooks. Post-learning evaluator and separate bounded verifier reconstruct all held-out predictions and confusion counts; live-upstream training predictions must round-trip through the exported graph. |

## Disposable 003 finding

`data/full-rq1-ivp-disposable-v3-20261110/ivp-grammar2fix-disposable-003/summary.json` is INCOMPLETE, not a scientific result; metrics are null, worker exit 1, no timeout. `clean-101/worker_output/integration_failure.json` records `UnlabelledExecution: INVALID_INPUT` from HSCFuzzer.prefix_fuzz. The approved domain remains `()` at lengths 0–20, while native prefixes add alphanumerics. This is a confirmed integration/domain conflict, not evidence that labels should be forced to PASS or FAIL. The rejected query's historical audit has an identity hash rather than its complete raw value; this audit does not invent the exact string. The new worker records raw attempted queries and the first failed query. Attempt 001's policy-key failure and attempt 002's validation collision remain preserved.

## Scientific interpretation boundary

IVP's source docstring explicitly restricts inputs to parentheses. Both implementations return Boolean on broader strings by inspection, but executing such strings would evaluate source/reference agreement outside the documented benchmark domain. Choosing that estimand is a methodological amendment, not an engineering inference of authorization. Keeping the original domain instead leaves IVP incompatible with unrestricted native HSC queries. Rank 1 cannot be bypassed automatically.

The two leading Codeflaws `gets` subjects are not declared safe by ordinary exit. Rank 1 (137-A) needs a nonempty token <=99 bytes. Rank 2 (393-A) needs a bounded <=999-byte line plus char-counter/compiler review. Rank 3 (420-A) reads `nm[-1]` for empty input and needs a nonempty bounded line. These are static constraints, not newly executed findings.

The query-envelope policy was adopted after disposable attempt 002; this audit does not describe it as prospective before that failure. The accepted old and new 64-input datasets remain unchanged. No post-learning validation filtering, label-dependent retention or automatic collision retry is introduced.
'''
doc('RQ1_WORKFLOW_AUDIT_v1.md',workflow)

doc('RQ1_CONFIGURATION_AND_OPERATION_v1.md',f'''# General configuration and operation

## Implementation

`tools/full_rq1_campaign_v1/` is version `full-rq1-campaign-1.0.0`. It has no default executable subjects and no synthetic bypass CLI. `cli.py` exposes `audit`, `dependencies`, `prepare-training`, `generate`, `check`, `host-check`, `run`, `resume`, `report`, and `verify`. Use `--help` on a command for its actual parser. None of the commands below has been used to execute a real subject in this task.

### Per-subject configuration, no per-subject commands

Each entry in the generator input `subjects` carries:

- The exact ranked metadata row plus `benchmark_family`; configuration identity is SHA-256 of canonical JSON `[buggy_sha256,golden_sha256,original_test_suite_sha256]`.
- Bound file references `training`, `validation`, `validation_acceptance`, `domain_approval`, `envelope_config`, each with absolute `path` and `sha256`.
- Exact Stage B `domain` (component alphabet, first alphabet, length bounds and transport), `allowed_characters`, `output_contract`, and `source_guards`. For `%s`, `scanf_s_requires_token` and `scanf_s_buffer_bytes` apply to the consumed token, including NUL space.
- Python: `python_function`, `python_return_type` in bool/int/str, `python_execution` with interpreter path and SHA-256. C: `c_execution` with compiler path/SHA-256, normal flags and mandatory ASan+UBSan diagnostic flags. No diagnostic disabling is allowed.
- Finite `maximum_prescan_inputs`, which must cover the complete frozen original suite; this is not permission to truncate it. Original expected outputs are not interpreted as semantic labels.
- `validation_kind`: existing `IVP_ENVELOPE_ACCEPTED` uses the original independent source and host verifiers. `CAMPAIGN_RAW_PAIRS_V1` is the new cross-family read-only contract in `validation.py` for future separately authorized raw packages; it does not collect anything. The legacy V4 verifier route remains available only within its actual supported tranche/domain. It must not be presented as a Codeflaws collector.
- Signed `rank_frontier_decisions` for every skipped higher-ranked identity, with bound `APPROVED_PROSPECTIVE_INELIGIBILITY` records. Missing evidence/warnings cannot create such records automatically.

`domain_approval` must be a personal `APPROVED_RQ1_SOURCE_CONTRACT` decision binding canonical identity, exact domain, output contract, source SHA pair, training SHA, envelope-config SHA, researcher and confirmation. It is separate from prior validation acceptance. Broadening IVP's source domain is not inferred from its accepted 64 cases.

Training snapshots can be made for an entire reviewed identity list in one static command. `training.prepare()` reads original suite bytes only, preserves the original three-case QuixBugs suite, sorts C input filenames deterministically, and labels expected outputs explicitly as nonsemantic metadata. It does not call a source program or pre-scan. This new deterministic order must be included in the approved configuration.

The envelope config must cover all original inputs, the complete training-only pre-scan and every possible protected seed. The shared complete dataset is fixed before any learning. Workers receive opaque held-out identity hashes, never held-out values or labels. The upstream loader and role calls are guarded before access. Cache hits are guarded too. This is an audited software information-flow rule, not a claim of a hostile-code filesystem sandbox for arbitrary same-UID malware.

### Cross-family raw validation contract

`validation.verify_raw_bundle()` independently replays 500 deterministic proposals, removes duplicates and approved envelope exclusions, takes the first at most 64 eligible identities class-blindly, checks the exact raw pair order, source hashes, typed/full-stdout labels, inventory and privately bound host cleanup. FrozenSplit enforces 20 distinct / five PASS / five FAIL in every executable subject. No class-selective refill exists. A future collection package must explicitly adopt this versioned raw schema (`full-rq1-campaign-validation-source-v1`) and its own executable-collection authorization; this task has not granted it or produced such a real package.

### Campaign construction (static only; currently blocked)

```bash
cd {ROOT}
.venv/bin/python -B -m tools.full_rq1_campaign_v1.cli generate --cohort {HERE}/RQ1_COHORT_BINDINGS_PENDING_v1.json --policy {HERE}/RQ1_RESOURCE_POLICY_PENDING_v1.json --dependencies {HERE}/RQ1_DEPENDENCIES_v1.json --upstream-root {UPSTREAM} --output-root {root} --output {HERE}/RQ1_CAMPAIGN_EXECUTABLE_PENDING_v1.json
```

The current empty cohort is deliberately rejected. The generator will only emit an executable-form manifest after all 12 independent bundles, 3/3/3/3, source contracts, accepted validation, envelope and higher-rank dispositions verify. It then generates all deterministic job IDs, the 12 bounded source preflights, 1,440 learning runs and a 16-run pilot. Do not invent job IDs or fill empty identities to make it pass.

### Runtime authorization

`authorize()` revalidates the entire cohort, regenerated schedule, implementation, all runtime/source dependencies, resource policy, output scope, exact phase jobs and finite session bounds before reaching host code. The worker independently checks the same phase approval against a label-free contract and an in-flight durable START. It never loads the campaign's held-out dataset to perform authorization. The independent verifier reconstructs raw labels and predictions separately.

A phase record must have status `APPROVED_CAMPAIGN_PHASE`, exact manifest/implementation/policy hashes, `worker_contracts_sha256`, output root, phase, ordered permitted IDs, session ID, finite job/wall caps, personal researcher/date and the required exact confirmation. Only researcher-supplied fields can be recorded as approved. No existing disposable or fixed-evidence authorization covers these jobs.

### Ubuntu host commands — templates for administrator review, NOT AUTHORIZED

All executable filenames and CLI options below are implemented. The final manifest and personal phase authorization do not exist yet. These commands cannot pass with the current pending design. Replace no fingerprint silently; regenerate additive reviewed bindings first.

1. Official static authorization check:

```bash
{ROOT}/.venv/bin/python -B -m tools.full_rq1_campaign_v1.cli check --manifest {HERE}/RQ1_CAMPAIGN_EXECUTABLE_PENDING_v1.json --authorization {HERE}/PILOT_AUTHORIZATION_PENDING_v1.json --phase PILOT
```

2. After separate host-setup/phase authorization, an administrator outside Codex starts a fresh dedicated system service, running Python directly as MainPID. Example for the finite 16-run pilot host-only readiness (no learner):

```bash
sudo systemd-run --unit=string-isonoise-rq1-campaign-v1.service --collect --wait --pipe --property=User=thilina-jayaranga --property='Delegate=cpu memory pids' --property=DelegateSubgroup=controller --property=KillMode=control-group --property=TimeoutStopSec=2s --property=RuntimeMaxSec=120s --property=WorkingDirectory={ROOT} {ROOT}/.venv/bin/python -B -m tools.full_rq1_campaign_v1.cli host-check --manifest {HERE}/RQ1_CAMPAIGN_EXECUTABLE_PENDING_v1.json --authorization {HERE}/PILOT_AUTHORIZATION_PENDING_v1.json --phase PILOT
```

3. Use a new instance of the same dedicated unit only after the readiness instance has exited. Do not stop an active or unrelated unit. Its freshly observed identity/ownership/controller/fixture checks repeat. A historical receipt never substitutes for live checks:

```bash
sudo systemd-run --unit=string-isonoise-rq1-campaign-v1.service --collect --wait --pipe --property=User=thilina-jayaranga --property='Delegate=cpu memory pids' --property=DelegateSubgroup=controller --property=KillMode=control-group --property=TimeoutStopSec=2s --property=RuntimeMaxSec=72000s --property=WorkingDirectory={ROOT} {ROOT}/.venv/bin/python -B -m tools.full_rq1_campaign_v1.cli run --manifest {HERE}/RQ1_CAMPAIGN_EXECUTABLE_PENDING_v1.json --authorization {HERE}/PILOT_AUTHORIZATION_PENDING_v1.json --phase PILOT --readiness {root}-readiness/session-pilot-001.json
```

Run the 12-source PREFLIGHT phase first under its own exact approval, using the same commands with PREFLIGHT paths/phase, `session-preflight-001.json` and a 54,000-second finite service ceiling. No phase starts or retries a job that has a START record. Since the campaign root then exists, the pilot requires a signed checkpoint-bound resume record and the `resume` command rather than `run`; add `--resume-authorization` pointing to that exact approved record. One phase is an entire cohort operation, not a manual command per subject. Resume does not repeat failed preflights. Missing preflight truth blocks its learning jobs explicitly.

4. Read-only independent reconciliation, after a session has stopped:

```bash
{ROOT}/.venv/bin/python -B -m tools.full_rq1_campaign_v1.cli verify --manifest {HERE}/RQ1_CAMPAIGN_EXECUTABLE_PENDING_v1.json --output {HERE}/PILOT_INDEPENDENT_VERIFICATION_v1.json
```

`report` uses the same manifest/output options for descriptive reporting. Both outputs are create-only. Later reports use new names. No host service, cgroup, privileged command or benchmark was run while preparing this package.

The administrator must verify the designated service is absent/inactive before creating it. `--collect` handles only this transient unit; never stop the older Stage C2 service or a Chromium application scope as part of this campaign. If the environment lacks delegation or a writable private subtree, execution fails closed. No global remount, swap change or shared slice modification is permitted.
''')

resource=f'''# Laptop resource and execution feasibility

All values in `RQ1_RESOURCE_POLICY_PENDING_v1.json` are PENDING for this campaign. Per-attempt disposable approvals do not automatically approve a 12-subject study.

| Component | Proposed bound | Basis / limitation |
|---|---:|---|
| Learning per CLEAN/NOISY run | 900 s wall; 900/901 s CPU per worker process | Existing provisional/disposable policy, not measured completed full-learning evidence. Equal separate allowance per arm; no shared four-arm deadline. |
| Held-out evaluation | 120 s, CPU 120/121 | Existing proposed evaluation allowance, same frozen denominator. |
| Independent reconstruction | 120 s, CPU 120/121 | New bounded post-learning engineering phase; PENDING approval. Runs in the empty evaluation leaf after evaluation exits. |
| Source role call | 2 s wall, CPU 3/4 | Reused strict source contract. Invalid/timeout remains unlabelled. |
| One compilation | 120 s wall, CPU 120/121 | Prospective compiler bound, four normal/diagnostic builds per C run, with durable failure records. |
| Run / service budget | 4500 s per authorized job | Reused finite disposable service scale as a proposal, not expected runtime. Session loop does not start a job without a full run allowance remaining; systemd independently bounds the service. |
| Aggregate private fixture | 2 GiB physical memory, zero private swap, 32 tasks | One active attempt on an 8 GiB laptop. Does not reserve 6 GiB for other applications or prove parent OOM enforcement. Parent/leaf readbacks and peaks/events are retained. |
| Ordinary process AS | 1.5 GiB | Existing bound. Incompatible with ASan's much larger virtual-address reservation; no diagnostic default is assumed. |
| C diagnostic AS | PENDING (no default) | Need one separately authorized synthetic C sanitizer calibration in the private service, independent receipt and exact finite value. A larger virtual reservation would NOT increase the 2 GiB physical aggregate ceiling. No real C preflight starts without this decision. |
| Streams/files | 4 MiB stream threshold, 64 MiB file ceiling requested | Reused helper applies RLIMIT_FSIZE=min(stream,file), so its **effective per-file bound is 4 MiB**, including graph artifacts. This stricter implementation is disclosed, not silently called a 64 MiB graph allowance. Large artifacts fail explicitly. Changing this needs a reviewed correction. |
| Disk / evidence | 4 GiB free reserve, 1 GiB per-run evidence | New conservative laptop proposals, PENDING. Shared disk/cap failures stop the campaign, not a reason to discard scientific observations. Successful evidence can still require substantial disk space; reserve checks do not guarantee capacity for all 1,440. |
| Concurrency / threads | One run, single BLAS/OpenMP worker threads | Avoid accidental parallel memory pressure; exact worker environment is pinned. CPU controller availability is verified; no aggregate CPU quota is claimed. |
| Cleanup / readiness | 2 s grace; readiness expiry 3600 s | Proposed, plus live rechecks in every fresh service and every attempt. No unrelated group can be a cleanup target. |

For 12 eligible subjects: 360 unique CLEAN runs + 360 NOISY at each rate = 1,440 learning runs, 1,080 paired comparisons. Learning wall ceilings sum to 360 h; evaluation ceilings 48 h; independent reconstruction 48 h: **456 h (19 days)** before compilers/preflights/cleanup. With nine C subjects and four up-to-120 s compilations per C run, compile ceilings add **144 h**, yielding **600 h (25 days)** as a sum of phase maxima before preflights and overhead. A whole-service envelope of 4500 s ×1440 is 1,800 h (75 days). These are deliberately conservative permitted-time calculations, **not predictions of measured runtime**. Fast invalid disposable failures provide no credible completion estimate.

The 16-run representative pilot has 12 C and four Python learning runs: learning/evaluation/verification ceilings total about 5.07 h, compilation ceilings another 1.6 h, before the separately bounded source preflight. Do not reduce 30 seeds or increase memory/time merely to improve completion without prospective approval.

C2's verified claim remains 64 MiB leaf OOM containment and 2 GiB parent-limit readback. This framework does not claim a demonstrated 2 GiB parent OOM test, fresh host delegation or completed real four-family integration. Host isolation is for research programs under a dedicated service; it is not a general security sandbox for malicious programs sharing the researcher's UID.
'''
doc('RQ1_RESOURCE_AND_FEASIBILITY_v1.md',resource)

doc('RQ1_CAMPAIGN_PREFLIGHT_PILOT_AUTHORIZATION_PLAN_v1.md',f'''# One campaign-level preflight and representative-pilot decision

**PENDING. No executable authorization is requested for unknown subjects or unresolved resource values.** This replaces manual per-subject setup with one configuration-driven campaign, but does not assert that the final 12 are already eligible.

## Decisions to resolve together

1. **Learning-domain contract:** keep native HSC/CharacterFuzz/GE semantics. IVP's documented `()` domain conflicts with native alphanumeric prefixes. Decide prospectively whether broader source/reference agreement is an acceptable RQ1 estimand, or retain the original domain and adjudicate the rank-1 compatibility problem. Do not silently expand the domain, set a fuzzer alphabet, turn an invalid query into FAIL, or bypass rank 1. Make analogous domain/serialization decisions for every selected candidate.
2. **Rank/frontier and validation:** review the 23-row frontier and all-348 matrix in one pass. Confirm signed dispositions for intrinsic source risks and unresolved output equivalence. No warning is automatically an exclusion. Obtain and personally accept independent validation outside all original-suite/pre-scan inputs, at least 20 distinct / five PASS / five FAIL per candidate. The accepted IVP 64 are preserved; the 3–4-case historical non-Codeflaws sets do not meet this gate. No final three-per-family identities are certified now.
3. **C diagnostics:** approve a separately bounded synthetic calibration contract for sanitizer virtual-address space, then bind an independently verified calibration receipt and finite diagnostic allowance. No 1.5 GiB-AS ASan execution is falsely promised. No such calibration ran here. Do not disable diagnostics or raise physical memory.
4. **Resources/continuation:** separately approve the exact finalized policy, phase deadlines, disk reserve/evidence cap, single-thread environment, no-retry continuation and repeated cross-subject infrastructure-stop rule. Existing per-disposable approvals do not cover this campaign. The added 120-second independent reconstruction phase is explicit and pending.

## Finite real preflight, once these decisions and source/data bindings are ready

One manifest contains exactly 12 provisional subject bindings, 3 per family, chosen by the approved rank rule independent of favorable learning outcomes. Before any learning, run one source-only preflight job per subject: frozen training-only inputs, strict raw source/reference comparisons, at least one defined FAIL, correct canonical serialization, deterministic protected input for all 30 seeds, exact compiler/interpreter and private resource readbacks. Max input count is the frozen full suite's bound; no individual query is skipped. Invalid execution terminates that subject's preflight and preserves all raw files. All 12 preflights must independently verify before the controller permits any learning phase. An eligibility shortage returns for one consolidated researcher decision; no lower-ranked replacement is automatic.

## Representative pilot: 16 full-learning runs, not disposable subject roulette

From the already frozen accepted cohort, deterministically choose its earliest ranked subject in each family, base seed 101, and all four arms (CLEAN, NOISY_05, NOISY_10, NOISY_20). Thus four representatives × four arms =16 runs. The selection uses rank/metadata only. The pilot is a subset of the 1,440 grid and, if authorized as scientific, can contribute only after independent verification. A successful pilot does not prove every future seed/query is safe. Pilot failures do not cause subject substitution or automatic reruns.

The manifest generator computes exact IDs using `job_id(subject,seed,arm)`. No fake unit IDs are listed in this package, since the eligible cohort remains unverified. The current `PILOT_AUTHORIZATION_PENDING_v1.json` has an empty ID list and cannot pass. The exact generated list, executable manifest SHA, worker contract digests, implementation-list SHA `{digest(impl)}` and final policy SHA must be presented together before signing.

One consolidated review can decide the PREFLIGHT and conditional PILOT scopes in advance; the controller still checks the appropriate separate phase record, exact jobs, host-setup permission and checkpoint-bound transition. Ordinary isolated failures within an authorized phase do not prompt again. A campaign-wide failure, changed code/data/resources, or retry requires separate review.

## Required personal attestation, only when all bindings are populated

The actual schema requires researcher name, review date, approved status and this exact phase-specific sentence:

> I authorize only the exact PREFLIGHT jobs and resource policy bound to campaign manifest <EXACT_EXECUTABLE_MANIFEST_SHA256>; no automatic retry or scientific changes.

For the pilot replace PREFLIGHT with PILOT. The approval record also binds its ordered permitted IDs, output root, worker-contract digest map, resource/implementation hashes, session ID/job/wall caps and explicit `host_setup_authorized=true`. No name/date/approval was filled on the researcher's behalf.

## What the representative phase must report

All planned/attempted/verified/failed/timed-out/unattempted jobs, raw source outcomes, query costs (logical, new unique, repeated/cache and physical calls), requested and realized online noise and direction, per-stage and whole-run runtime, cgroup counters, full grammar/DFA structure, exact common-validation predictions and class metrics. No accuracy threshold determines continuation. Technical integrity, containment and evidence reconciliation are gates; unfavorable valid scientific results are retained. Researcher review follows the finite phase before FULL authorization.
''')

doc('RQ1_FULL_CAMPAIGN_AUTHORIZATION_PLAN_v1.md',f'''# Full campaign plan and approval boundary

**PENDING. No full campaign is authorized.** The original 95 fixed-evidence packages, 13 completed fixed-evidence scientific units and prepared 36-unit design are unaffected.

## Exact prospective scope

After final eligibility and phase-level review: 12 canonical identities, three per family; 30 base seeds 101…3030; one CLEAN plus NOISY 5%, 10%, 20% per subject/seed. **360 unique CLEAN + 1,080 NOISY =1,440 full learning runs; 1,080 assigned-rate paired comparisons.** Reuse a verified CLEAN reference only within its exact subject/seed/source/validation binding. Do not rerun the 16 already attempted pilot jobs when FULL is authorized; they are existing grid members, not extra runs.

`RQ1_CAMPAIGN_DESIGN_MANIFEST_PENDING_v1.json` honestly lists zero actual executable subjects/jobs, with target counts separate. It is not a frozen cohort manifest. The generator refuses to manufacture the missing 12. Once independent bundles are ready, it emits the actual finite plan and immutable hashes for personal approval. Any changed source/domain/implementation/resource binding requires additive reviewed versions.

## Runtime behavior

- Sequential, private systemd service; fresh checks and empty owner-only worker/call/evaluation subgroups for each attempt. Concurrency one. Never fall back to sandbox or uncontained execution.
- Each job gets a deterministic identity and a create-only run directory. A durable hash-chained START is fsynced before execution. Immutable source copies, raw streams, pair executions, query/noise ledger, graphs, predictions, runtime/resources, terminal and full file inventory follow.
- Isolated compilation, guard/domain, source execution, learning, evaluation, timeout or independent-package rejection yields a failed/incomplete run with null measured predictive metrics; subsequent independent jobs may continue under the exact approved scope. No unsafe query is skipped inside a run.
- Shared source/fingerprint/auth/resource/containment/disk/controller failure stops the campaign. A repeated same integration error type/stage across two distinct subjects also stops it for review. A genuine semantic FAIL label is not an infrastructure error.
- Unforeseen validation collision fails closed. Never reduce validation, change labels, substitute subjects, alter alphabets or retry automatically. An uncompleted CLEAN reference means its NOISY-minus-CLEAN contrasts remain missing, even if a NOISY run independently completes.
- SIGINT/SIGTERM attempts cleanup; external service/host termination may prevent finalization. A START with no terminal is INTERRUPTED_UNVERIFIED and is never retried. Missing cleanup remains unverified. Existing attempt evidence is preserved.
- Resumption requires a new personally approved phase/session record plus `APPROVED_CAMPAIGN_RESUME` for the exact ledger SHA and ordered remaining unstarted IDs. Its exact confirmation is `I authorize resume session <SESSION_ID> from exact checkpoint <LEDGER_SHA256>, without retrying any started or terminal job.` Do not put the researcher's name or this statement in a record without their explicit decision. Failed jobs cannot be added to this list. This boundary does not require commands/approvals for ordinary isolated subject failures.

## Measurement and analysis

Primary: NOISY-minus-CLEAN intact held-out accuracy at assigned rate, for independently complete pairs on the same frozen validation set. Secondary: confusion counts and PASS/FAIL support/precision/recall/F1, requested probability, realized flips / first-unique eligible active queries, direction, logical/physical costs, grammar sizes and runtime/resource observations. Zero-flip observations remain in their assigned-rate stratum. Zero eligible-query denominators are explicitly undefined (`null`), not fabricated zero observed noise. Class F1 retains the existing undefined convention when its denominators or precision-plus-recall are zero.

The controller does not supply evaluation labels/values to the learner and does not force CLEAN and NOISY trajectories to agree. It pins and consumes the upstream initial seed RNG draw. One complete oracle means all exported parser/DFA branches, not the fixed character-ngram detector.

Aggregate seed contrasts within subject/rate first; report subjects, configurations and families separately. The three rates share a CLEAN reference; repeated seeds and validation cases are dependent, not new subjects. No inferential test, confidence interval, power claim or population-level generalization is added. Failed/incomplete/unattempted observations remain explicit; no imputation or favorable-case denominator is used.

## Authorization and host execution

The same actual CLI documented in `RQ1_CONFIGURATION_AND_OPERATION_v1.md` uses phase FULL, `FULL_AUTHORIZATION_PENDING_v1.json`, a new session/readiness receipt and a checkpoint-bound `resume` from the finite pilot. A 1,440-job session may be bounded by 6,480,000 seconds (75 days maximum service envelope); this is not a runtime forecast. A smaller explicitly bound session is possible without changing the 30-seed scientific grid. All future sessions remain create-only with no retry.

Before signing, require: accepted exact 12-subject/cohort and validation/source contracts; C calibration/resource resolution; all 12 source preflights independently verified; finite pilot evidence reconciled and reviewed; exact implementation/dependency/interpreter/policy/manifest/job bindings; administrator review of the private host commands. Existing discretionary disposable authorization cannot serve as FULL approval.

Exact required future sentence:

> I authorize only the exact FULL jobs and resource policy bound to campaign manifest <EXACT_EXECUTABLE_MANIFEST_SHA256>; no automatic retry or scientific changes.

The other required record fields and scope must also match. This package records no such approval.
''')

# Recheck protected existing evidence without executing any verifier or learner workload.
history=load(HERE/'HISTORICAL_BINDING_SNAPSHOT_v1.json')['files']
changed=[path for path,value in history.items() if not Path(path).is_file() or sha(path)!=value]
require(not changed,'Historical evidence changed')
new_json(HERE/'HISTORICAL_PRESERVATION_VERIFICATION_v1.json',{'result':'PASS','files_rehashed':len(history),
 'changed_files':changed,'snapshot_sha256':sha(HERE/'HISTORICAL_BINDING_SNAPSHOT_v1.json'),
 'scope_limitation':'This is a named-file preservation check, not a new execution or acceptance of every historical production package.'})

# Saved final suite must bind these exact implementation bytes.
tests=load(HERE/'SYNTHETIC_EXECUTION_FINAL_v2.json')
require(tests['exit_code']==0 and tests['source_sha256']==impl and tests['test_sha256']==sha(ROOT/'tests/unit/test_full_rq1_campaign_v1.py'), 'Final synthetic receipt/source binding mismatch')
new_json(HERE/'SYNTHETIC_DEVELOPMENT_HISTORY_v1.json',{
 'initial_gate':{'passed':33,'failed':1,'cause':'Regression assertion expected spaces in active = False; pinned source uses active=False. Assertion corrected to inspect AST. No upstream source changed.'},
 'intermediate_gates':['87 passed','93 passed','96 passed','99 passed'],
 'note':'Final evidence is SYNTHETIC_EXECUTION_FINAL_v2.json; intermediate receipts remain additive where saved. Synthetic development iterations are not benchmark retries.'})

report=f'''# Full Grammar2Fix RQ1 automated campaign readiness — v1

**Framework implemented and synthetically validated. Full real campaign remains BLOCKED; no eligible 12-subject cohort or new execution approval is invented.**

## Delivered

- General package `tools/full_rq1_campaign_v1/`, version **full-rq1-campaign-1.0.0**, {len(impl)} implementation files, source-list SHA-256 **`{digest(impl)}`**.
- Complete source-only compatibility matrix for **348/348 canonical identities**, family counts **156 Codeflaws /136 Syllables /52 Checksum /4 QuixBugs**, exact source/reference/suite fingerprints, native fuzzer support, prior source findings and explicit pending status. Detailed current rank frontier: **23**, not an invented frozen 12.
- Configurable strict C/Python adapters, consumed-token buffer guard, typed Boolean/int/string comparison, mandatory normal/sanitized C checks and separately bindable diagnostic virtual space. No invalid execution becomes semantic PASS/FAIL.
- One manifest generator; 12 whole-suite source preflights; deterministic 16-run four-family representative pilot; complete 1,440-run schedule. Workers check the same phase authorization using a label-free source/training/split contract. No historical authorization or IVP-only resource key schema is reused incorrectly.
- Frozen query-envelope/held-out firewall, seeded online Bernoulli noise and repeat caching, protected failure, original initial NumPy draw, complete adaptive GE/DFA export, separate held-out evaluator and bounded independent reconstruction.
- Sequential private host execution; durable append-only ledger and create-only per-run evidence; isolated failures continue, shared failures stop; no automatic retries. Explicit checkpoint-bound resume excludes every previously started job. Progress is saved after each attempt; final verifier rehashes raw records and rebuilds predictions. Reports retain all planned/incomplete/missing pair denominators.

## Verification

Final captured synthetic command and exact sources: `SYNTHETIC_EXECUTION_FINAL_v2.json`, JUnit, stdout and stderr. **100 passed, zero failed** in the final gate (see receipt for runtime). The tests use synthetic outputs, injected fake executors/processes, disposable temporary files, existing read-only source evidence and complete synthetic DFA reconstruction. No real source, compiler, GE learner or cgroup was run. Earlier 33-pass/one-failed development assertion and intermediate gates are disclosed, not hidden.

The pending design static authorization check correctly returns **FAIL_CLOSED / exit 2** before host access. This is an expected rejection, not an authorized execution PASS. No sign-off field was filled.

Existing source/assessment/RQ1 evidence and the 13-unit result namespace: **{len(history)} named files rehashed, zero changed**. Accepted IVP validation is independently reconciled by its existing source/host verifier through the matrix audit: 64 retained, 52 PASS/12 FAIL, dataset SHA `ee8cb4c02c3836a9cfc6aa93acf4e363dacb60cf6b394255d60d1190cb02a0f4`, acceptance retained. This does not broaden its learning domain or declare pilot eligibility.

## Predictable blockers, resolved together rather than by another blind disposable attempt

1. **IVP domain mismatch:** attempt 003 reached native HSC prefix fuzzing and correctly stopped at INVALID_INPUT. Its strict parentheses-only contract cannot answer native alphanumeric queries. Complete proof is in `RQ1_WORKFLOW_AUDIT_v1.md`. Broader string execution would be a new source/reference-agreement estimand outside the docstring's parentheses precondition. Decide this prospectively or adjudicate incompatibility; do not narrow the learner or bypass the rank.
2. **C diagnostics versus address space:** the existing 1.5 GiB process limit is not a credible ASan virtual-space allowance. The general adapter supports an explicitly bound diagnostic allowance, but its value and a disposable calibration receipt are PENDING. No diagnostic is disabled, no 2 GiB physical cap increased, and no C subject is attempted before resolution.
3. **Unfrozen 12 and validation shortage:** no 3/3/3/3 cohort has independently complete RQ1 eligibility. The only accepted prospective RQ1 validation binding currently used is IVP's. Other datasets/contracts and rank dispositions remain pending; historical 3–4-input sets do not meet 20/5/5. A single collective source-domain/validation review is needed. The generic raw-validation verifier is implemented and synthetically exercised; future collections must adopt its exact versioned provenance interface under separate approval. It is not evidence that those collections exist.
4. **Pending campaign resource/method decisions:** the 900/120 limits are reused proposals, not automatic campaign approvals. Independent verification time, disk protection, thread settings, cross-subject stop threshold and isolated-run continuation are explicit new bindings. The private systemd service must be prepared outside Codex with fresh evidence; no live capability claim is made here.
5. **Real compatibility still untested:** source/fixture success is not a promise that all native adaptive lengths, mutation corner cases or later validation collisions are safe. All-12 source preflight plus a fixed 16-run representative pilot is the next bounded engineering/scientific gate after approvals. There is no automatic subject replacement, dataset shrinkage or favorable-result eligibility condition.

## Scope and cost

Target **12 ×30 ×4 =1,440 learning runs**, 360 unique CLEAN and 1,080 NOISY, giving 1,080 paired comparisons. The 16-run pilot is part of that grid. Current executable cohort **0**, current real runs in this task **0**. Single-run equal resources remove a shared four-arm deadline, but informative attrition remains and is reported. Conservative phase ceilings can sum to 600 h including worst-case C builds; actual completed runtime is unknown. The 8 GiB laptop is protected by one active attempt and 2 GiB aggregate fixture cap, not by a claim that the full study is quick.

## Next single review

Review `RQ1_CAMPAIGN_PREFLIGHT_PILOT_AUTHORIZATION_PLAN_v1.md` together with the matrix and resource decision. Resolve source domains, rank dispositions, validation collection/acceptance and C diagnostic calibration in one coordinated packet. Then generate one exact cohort manifest and authorize the bounded cohort preflight/representative phase. After its independent report, review `RQ1_FULL_CAMPAIGN_AUTHORIZATION_PLAN_v1.md` for the remaining grid. There is no need to write or launch a new per-subject worker command.

No Stage D approval, new validation collection, host operation, benchmark execution, RQ1 learning or fixed-evidence unit occurred. The 95 accepted fixed-evidence packages, 13 completed scientific units, original 98 selection, prepared 36-unit batch and all old disposable evidence remain unchanged.
'''
doc('RQ1_CAMPAIGN_READINESS_REPORT_v1.md',report)

approval=load(ROOT/'assessments/full-rq1-stage-a-v2-approval-20261107/FULL_RQ1_STAGE_A_V2_RESEARCHER_APPROVAL.json')
require(approval['decision_status']=='APPROVED_STAGE_A_ONLY','Stage A approval boundary changed')
for binding in approval['approved_document_bindings']:
    require(sha(ROOT/binding['path'])==binding['sha256'],'Approved Stage A source document changed')
c2=ROOT/'data/full-rq1-validation-c2-disposable-v3-20261108/attempt-c2-003'
require(sha(c2/'file_inventory.json')=='ec2deb2f8b7fd9a456e78e624f01af32350232bd1a7e8e7a41b1e4453d3b3404','C2 evidence inventory changed')
require(load(c2/'summary.json')['cases']==11,'C2 case count changed')
for name,value in load(c2/'file_inventory.json').items():require(sha(c2/name)==value,'C2 raw evidence changed')
accepted95=ROOT/'assessments/final-production-review-20261106/PROPOSED_ACCEPTED_DATASET_MANIFEST.json'
require(sha(accepted95)=='1fec49acbb0da089d71a59ea11c6af8786a0c71076bcc886ede1566232b1f45b','Fixed-evidence accepted manifest changed')
new_json(HERE/'PACKAGE_INDEPENDENT_STATIC_VERIFICATION_v1.json',{
 'result':'PASS_WITH_EXPLICIT_REAL_EXECUTION_BLOCKERS', 'ast_parsed_implementation_files':len(impl),
 'implementation_list_sha256':digest(impl),'current_sources_match_final_synthetic_receipt':True,
 'final_synthetic_exit_code':tests['exit_code'],'final_synthetic_receipt_sha256':sha(HERE/'SYNTHETIC_EXECUTION_FINAL_v2.json'),
 'canonical_subjects':348,'source_and_suite_hash_mismatches':0,
 'four_stage_a_document_hashes_match':True,'stage_a_approval':'APPROVED_STAGE_A_ONLY',
 'accepted_95_manifest_sha256':sha(accepted95),
 'ivp_accepted_validation_sha256':'ee8cb4c02c3836a9cfc6aa93acf4e363dacb60cf6b394255d60d1190cb02a0f4',
 'c2_inventory_sha256':sha(c2/'file_inventory.json'),'c2_raw_files_rehashed':len(load(c2/'file_inventory.json')),
 'c2_claim_limitation':'Historical 11-case source evidence rehashed, no live cgroup/host verification or rerun',
 'historical_files_rehashed_unchanged':len(history),'proposed_output_root_absent':not root.exists(),
 'pending_static_authorization_exit':exit_code,'pending_static_authorization_safely_rejected':True,
 'real_subjects_executed':0,'real_grammar2fix_runs':0,'host_services_or_cgroups_modified':0,
 'researcher_approval_fields_modified':0,
 'limitations':['No verified final 12-subject cohort','IVP documented domain conflicts with native fuzz alphabet',
               'C sanitizer virtual-space calibration and approval missing','Other subjects lack accepted full-RQ1 validation bindings',
               'New private host context and phase approvals absent','No real cross-family full learner was tested']})
# Include this assembly script and every report/test receipt; inventory itself is excluded by construction.
new_json(HERE/'PACKAGE_FILES_SHA256_v1.json',inventory(HERE))
print(json.dumps({'report':str(HERE/'RQ1_CAMPAIGN_READINESS_REPORT_v1.md'),
 'implementation_list_sha256':digest(impl),'compatibility_matrix_sha256':sha(HERE/'RQ1_COMPATIBILITY_MATRIX_v1.json'),
 'package_inventory_sha256':sha(HERE/'PACKAGE_FILES_SHA256_v1.json'),'historical_preservation':'PASS',
 'real_execution_authorized':False},indent=2))

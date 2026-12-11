from pathlib import Path
from tools.full_rq1_campaign_v2.common import *
OUT=Path(__file__).resolve().parent
review=load(OUT/'INDEPENDENT_READINESS_VERIFICATION_v2.json');board=load(OUT/'COHORT_EVIDENCE_AND_RANK_FRONTIER.json')
cal=load(OUT/'CALIBRATION_MANIFEST_PENDING.json');auth=load(OUT/'CALIBRATION_AUTHORIZATION_PENDING.json');policy=load(OUT/'PREPARATION_RESOURCE_POLICY_PENDING.json')
impl=digest(implementation());manifest_sha=sha(OUT/'CALIBRATION_MANIFEST_PENDING.json');policy_sha=cal['resource_policy']['sha256']
subjects=load(OUT/'COHORT_BINDINGS_CONDITIONAL_NOT_FROZEN.json')['subjects'];grid=load(OUT/'CONDITIONAL_CAMPAIGN_GRID_NOT_EXECUTABLE.json')
rows='\n'.join(f"| {s['benchmark_family']} | {s['rank_in_family']} | `{s['canonical_identity']}` | {'Accepted 64 (52 PASS / 12 FAIL); broader learning-domain approval and source preflight pending' if s.get('validation') else 'No accepted RQ1 set; source/rank approvals, collection, 20/5/5 verification and acceptance pending'} |" for s in subjects)
report=f'''# Full Grammar2Fix RQ1 campaign readiness — V2

Status: **synthetic/static engineering verification PASS; real campaign BLOCKED by prospective decisions and real evidence gates.**
No approval was recorded. No benchmark, compiler, validation collection, pre-scan, real learner, cgroup operation or host service was executed. Synthetic tests include harmless Ubuntu `echo` serialization checks.

## Verified result

| Check | Result |
|---|---|
| Independently reproduce the reported suite | 100 passed (8.98 seconds), exit 0 |
| Final combined regression suite | **177 passed**, 0 failed / skipped / errored, 9.93 seconds, exit 0 |
| New V2 tests within that total | 77 |
| Current V2 implementation | 29 Python files; implementation-list fingerprint `{impl}` |
| All candidate source/reference/suite fingerprints | 348 canonical identities reconciled; immutable frame `{UNIVERSE_SHA}` |
| Detailed original-suite/source frontier | 25 ranked candidates; no formal exclusions recorded |
| Finally verified eligible RQ1 subjects | **0** (12 are conditional review targets, not a frozen cohort) |
| Accepted prospective validation sets available | 1: IVP 64 distinct / 52 PASS / 12 FAIL, unchanged |
| Missing validation sets for the conditional list | 11 |
| Historical preservation | 1,876 baseline files unchanged; 95 accepted package manifests and **8,997** listed artifacts rehashed; 13 scientific results unchanged |
| Current new real attempt namespaces | Absent; no execution or host-readiness receipt created |

Receipts: `FINAL_SYNTHETIC_EXECUTION_v3.json`, `FINAL_SYNTHETIC_TESTS_v3.xml`, `INDEPENDENT_READINESS_VERIFICATION_v2.json`. The 177 total includes the original 100; it is not 177 plus 100. Earlier development results and draft-binding snapshots remain available. No passing test is presented as a real cross-family learning run.

## Concrete implementation corrections

The additive code is `tools/full_rq1_campaign_v2/`. V1 and all reused scientific code remain byte-identical.

1. Authorization regeneration binds the actual output namespace, readiness namespace and worker contract; it no longer substitutes a checking path for existing campaigns.
2. Source input guards and full call-resource dictionaries reach the real worker authorization gate. Duplicate/unknown/out-of-order ledger events and modified raw evidence are rejected.
3. Disk/evidence-cap failures stop the campaign in worker, evaluation and verification phases. Nested programming/integration errors cannot masquerade as ordinary invalid source inputs. Failed measurements remain null.
4. Batch validation now has a producer matching its independent verifier. V4 deterministic generation and strict execution are reused; independent generator replay, raw labels, envelopes, original exclusions, 20/5/5 adequacy and host cleanup are reconstructed. There is no outcome-selective refill.
5. C sanitizer calibration has actual bounded synthetic C recipes and a raw verifier, rather than accepting a standalone PASS/digest assertion. The normal and diagnostic compiler/flags must match the calibrated toolchain. Dependency pinning supports the observed GCC-13 `libexec` layout without executing compiler discovery commands.
6. **Hard-limit inheritance defect:** an ASan grandchild cannot raise the hard 1.5 GiB limit inherited from the learner. Diagnostic requests are dispatched by the private controller, validated against exact binaries/stdin/source domain and held-out identities. The learner and normal program calls retain soft=hard 1.5 GiB. Only diagnostic children receive the separately pending virtual-space allowance. Request/response publication is atomic and create-only; raw RPC evidence is independently reconciled.
7. **Systemd MainPID defect:** readiness and execution run in one Python `host_session` MainPID. A persistent shell plus Python child would fail the existing service-identity check. Controller thread environment and address-space readbacks are checked; its soft ceiling is 1.5 GiB while its inherited hard ceiling must permit diagnostic children.
8. Original test-case order and duplicates remain intact for pre-scan and seeded failure selection. Exclusion inventories contain distinct identities in first-occurrence order, as required by the existing envelope validator. For example, Codeflaws rank 2 has 77 cases but 58 distinct inputs.
9. Native minimizer first-query serialization is checked prospectively for every per-seed protected input. A single-string underscore or empty protected serialization is recorded as a source-preflight incompatibility. The code does not rewrite, truncate, remove or resample that seed.
10. Every started job is terminal within its attempt or explicitly stranded after interruption. Checkpoint-bound resume never reruns it. A later normally completed phase needs a separately approved next-phase record bound to the prior checkpoint, without a subject-by-subject command. Progress snapshots store counts/checkpoints; detailed outcomes remain append-only.

### Test scope and limits

The lifecycle test schedules 12 preflights and 16 pilot runs, exercises exact phase authority, an isolated failure, external interruption and explicitly authorized resume, independently rehashes terminal evidence, and leaves the other 1,424 learning jobs unattempted. A second integration test uses the actual executor, source adapters, query/noise accounting, graph evaluator and completed-run verifier for four arms, replacing physical programs/host calls and the learner with synthetic raw evidence and a known graph. C dispatch, typed outputs, invalid states, calibration, collisions, create-only behavior and malformed authority have separate tests.

These tests **do not** demonstrate native C/Python benchmark completion, real cgroup enforcement on this host, complete learned-grammar quality or real sanitizer calibration. The representative real pilot remains necessary. ASan success never proves undefined behavior absent; confirmed uninitialized-read concerns remain unresolved source gates.

## Cohort and rank integrity

`COMPATIBILITY_ALL_348.json` accounts for the full frame. `COHORT_EVIDENCE_AND_RANK_FRONTIER.json` contains exact source/reference/suite hashes, all 25 reviewed entries, original case counts and exact missing evidence. `COHORT_BINDINGS_CONDITIONAL_NOT_FROZEN.json` is a configuration draft; its name and status are deliberate.

The following is **conditional**, assuming independently justified source contracts and approved dispositions of all higher-ranked unsuitable candidates. It is not selection, eligibility certification or an authorization:

| Family | Rank | Exact identity | Remaining evidence |
|---|---:|---|---|
{rows}

The deterministic Stage A ranking is unchanged. Eleven higher-rank dispositions remain pending in `RANK_FRONTIER_DECISIONS_PENDING.json`. In particular:

- **Codeflaws rank 1, 137-A:** four required original 100-byte tokens need 101 bytes in `s[100]` because of the terminator. Exact files/hashes are in the board. They are not truncated, dropped or executed. Rank 4's `tag[10]` indexing is unsafe for native letters outside A..J. Neither has been silently excluded.
- **Syllables:** ranks 2/3/6 have prior confirmed uninitialized-read findings; rank 4's full-stdout prefix conflict prevents claiming PASS support. These require explicit prospective dispositions; rank 8 is a reviewed backup, not an automatic replacement.
- **Checksum:** ranks 1/2/6 have uninitialized-read findings; rank 5 has the pointer-type concern. Rank 3's proposed two-digit domain both fails to cover the original suite/native learner and has no demonstrated FAIL support. It remains pending. Broadening solely to manufacture FAIL is forbidden. A consistent broader compiler/source-reference contract is a scientific decision, not an automatic exclusion or clearance.
- **QuixBugs:** the first three are prospective candidates. Exact reference-string agreement for `longest_common_subsequence` is not equivalence of every valid LCS output. If that interpretation is declined, rank 3 must receive an explicit disposition before considering `levenshtein`. Its recursion/timeouts and the original long suite remain unverified.

All proposed C inputs must satisfy consumed-token buffer checks and source-defined length/conversion rules; a 21-byte line is not automatically a 21-byte `%s` token. Required source preflights must establish trusted original-suite labels, a genuine training failure and the unchanged per-seed protected choice. Known input-domain warnings are not converted into automatic exclusions. No CLEAN/NOISY accuracy, noise sensitivity or favorable learning runtime was used to choose the conditional list.

## One consistent native-fuzzer policy — scientific approval pending

`NATIVE_QUERY_POLICY_DECISION_PENDING.json` and `SOURCE_CONTRACTS_PENDING.json` propose: **retain the pinned native fuzzers and adaptive trajectories, use exact defined buggy/reference agreement on explicitly reviewed learning domains, keep the original narrower held-out populations, and fail closed on every unsupported required query.**

The native 62-character HSC alphabet, 93-character CharacterFuzz alphabet, mutations, delta minimization and five extension iterations are not filtered, repaired or replaced. Blanket alphabet coverage is not used as a new eligibility criterion. Alphabet coverage alone cannot prove length/domain closure.

The existing IVP parenthesis-only contract does not cover native alphanumerics. Its implementations statically return Boolean values on broader strings, but adopting that broader source-reference interpretation exceeds its documented precondition and requires approval. The same declared interpretation must apply across families; exact LCS reference agreement and GNU-echo literal-equivalence restrictions are explicit. Option-only `-e`/`-n` operands are rejected rather than silently changed. Original validation domains, labels and acceptance remain unchanged.

The envelope is still constructed without validation labels from original/training/planned-pre-scan/all-possible-protected-seed identities and pinned minimizer behavior. It is not a proof that every later adaptive query is disjoint. An unforeseen overlap leaves the run incomplete; the held-out denominator is never reduced. Configuration-only isolation receipts are independently reconstructed and explicitly assert **no actual pre-scan**.

## Missing validation: one bounded, independently verified batch

`VALIDATION_BATCH_MANIFEST_PENDING.json` binds **11** prospective collection jobs, all canonical source/suite hashes, training snapshots, envelopes, source contracts and private paths. IVP is reused and is not recollected. Current authorization is PENDING; the source/rank decisions and calibrated-resource receipt are also pending, so this manifest is **not executable today**. Its exact bindings must be regenerated after those prospective decisions and resource acceptance; no signed hashes may be patched to force PASS.

Each job fixes all 500 deterministic proposals before execution, selects the first at most 64 distinct eligible non-overlapping identities class-blindly, and executes only those. Invalid/crashed/timed-out/undefined/inconclusive required execution terminates that subject's attempt, preserving evidence; it never becomes a label or triggers refill. Insufficient 20/5/5 support is `FAILED_VALIDATION_ADEQUACY`. Isolated failures are recorded and later authorized jobs continue; shared configuration, containment, dependency, evidence or implementation failures stop the batch. No automatic retry or subject replacement occurs. Every successful candidate dataset still needs researcher acceptance.

The independent verifier reconstructs all 500 proposals, exact execution order, typed Python/full C stdout comparison, protected/original exclusions, file hashes and host cleanup. Generation and verifier use separate existing generator implementations. Newly generated labels enter only candidate validation artifacts, never a learner.

## Sanitizer resource calibration — ready to request, not executed

- Manifest SHA-256: `{manifest_sha}`.
- Preparation policy SHA-256: `{policy_sha}`.
- Implementation-list fingerprint: `{impl}`.
- Three finite synthetic C builds/runs: valid normal, valid ASan/UBSan, intentional heap OOB under diagnostics. Valid compilation also checks the signed-char ABI. The verifier requires exact normal output/clean diagnostics and a genuine ASan heap-buffer-overflow diagnostic with nonzero exit; timeout/OOM alone cannot pass.
- Proposed diagnostic virtual address space: **32 TiB**, a calibration candidate for ASan shadow mapping, not 32 TiB of RAM. Normal source/learner: **1.5 GiB**; private aggregate: **2 GiB**, swap 0, pids 32. Source wall/CPU: 2 seconds / 3–4 seconds; compiler wall/CPU: 120 / 120–121 seconds; cleanup: 2 seconds. The calibration may reject these candidates. No production limit is thereby approved.
- Preparation whole-attempt ceiling: 3,600 seconds; emergency service allowance: 4,500 seconds/job. Concurrency 1. Streams cap 4 MiB and nominal file cap 64 MiB; the reused executor actually applies the **minimum**, so child files are capped at 4 MiB. This is disclosed, not silently described as a 64 MiB effective cap.
- Learning proposal remains 900 learning + 120 evaluation + 120 independent verification, with a separate 4,500-second per-run allowance. These are pending campaign limits, not inherited authorization from fixed-evidence GC_ONLY or earlier disposable checks.
- C2's claim remains **64 MiB leaf OOM demonstration and 2 GiB parent readback**. Neither this preparation nor an ASan diagnostic proves 2 GiB parent OOM enforcement or absence of source UB.

The same ordinary/diagnostic compiler, flags, runtime-file fingerprints and source-call resource vector must match calibration before any C source phase is authorized. Calibration receipt reconstruction deliberately excludes unrelated learning/evaluation/session ceilings; a 3,600-second collection and 4,500-second learning run do not claim to be the same resource test.

## Batch-level gates and shortest safe path

| Gate | Approval / execution still required | Automated scope |
|---|---|---|
| 1 | Review/approve native-domain, exact-output and higher-rank source decisions collectively | 12 conditional contracts and 11 unresolved rank dispositions; no learning outcomes used |
| 2 | Separately approve and execute bound C calibration; review raw verification and accept the resulting source resource vector | One synthetic C calibration batch; no benchmark |
| 3 | Rebind the calibrated resource receipt and accepted source/rank decisions; approve collection manifest | One missing-validation batch, up to 11 subjects; no learning |
| 4 | Independently verify and explicitly accept adequate datasets; adjudicate first-three eligible ranks and freeze exact final cohort | One dataset/cohort decision; no automatic substitutions |
| 5 | Approve source-preflight phase and live private service | One runner command for all 12 original suites, all 30 protected choices and source adapters |
| 6 | Review source-preflight results, approve representative pilot | One 16-run batch: lowest eligible rank per family, seed 101, CLEAN/5%/10%/20% |
| 7 | Review reconciled pilot outcomes, approve final grid/resources/finite sessions | Same runner schedules all 1,440 jobs; successful pilot jobs are part of that grid and never rerun |

No per-subject disposable CLEAN attempt is part of this path. Each phase has one explicit batch approval. FULL requires the exact reviewed pilot-outcome fingerprint. Session limits permit finite laptop work (for example at most 16 jobs and 8 hours, subject to approval). A checkpoint-bound resume processes only remaining never-started jobs. Started failures/interrupted runs are never retried. Fresh session approvals do not overwrite old outcomes or grant future phases.

For 12 independently eligible subjects: 360 unique CLEAN + 1,080 NOISY = **1,440** learning runs and **1,080** paired comparisons. Learning allowance alone is at most 360 hours; learning + evaluation + verification allowances total 456 hours (19 days), excluding compilation/other setup. The 4,500-second whole-run ceiling gives an absolute 1,800 hours (75 days) envelope for 1,440 jobs; it is **not expected runtime**. The 16-run pilot has a 20-hour whole-run maximum. Actual complete cross-family learning runtime is unknown. Session stopping/incompleteness and paired missingness must be reported, not hidden.

Primary outcomes remain paired NOISY-minus-CLEAN held-out accuracy, summarized within subject/rate across seeds. Shared CLEAN references, repeated seeds, related configurations and only three subjects/family are dependent/exploratory evidence. No new inferential tests, success thresholds or population claims are approved here.

## Exact next researcher request

The earliest separately executable step is the single finite calibration batch. Its existing pending JSON supplies this exact confirmation:

> {auth['required_confirmation']}

Researcher name and review date are required, as is explicit host-setup permission and approval of the pending numerical policy. No fields have been filled on the researcher's behalf. The source-domain/rank collective decisions can be reviewed in parallel. Source collection cannot run until its additional gates pass.

Exact host/static/verification commands are in `UBUNTU_BATCH_COMMANDS_PENDING.md`. They are proposals for administrator review, **not executed commands**. The actual final cohort and full scientific execution hashes cannot be signed until the missing evidence exists.
'''
(OUT/'CONSOLIDATED_READINESS_CHECKLIST.md').write_text(report)
commands=f'''# Pending Ubuntu batch commands — no command here has been executed

Run only after the exact phase authorization is personally recorded and static verification passes. The current JSONs are PENDING and reject execution. No existing service is stopped/reset automatically. Administrator must inspect any existing same-named unit and refuse reuse of an active/unknown service.

## First step: synthetic C calibration only

Static precheck (no host modification or workload):

```bash
{ROOT}/.venv/bin/python -B -m tools.full_rq1_campaign_v2.preparation check --manifest {OUT}/CALIBRATION_MANIFEST_PENDING.json --authorization {OUT}/CALIBRATION_AUTHORIZATION_PENDING.json
```

After approval and PASS, an authorized administrator can run **one fresh transient service**. This invokes readiness and the one authorized calibration job in the same Python MainPID; it does not use a shell as service controller. The ordinary learner cap is not installed as the service's hard LimitAS, because diagnostic children need their separately approved virtual-space allowance. The Python controller enforces its own ordinary soft cap; child hard limits are set explicitly. Do not add `--property=LimitAS=1536M`.

```bash
sudo /usr/bin/systemd-run --unit=string-isonoise-rq1-preparation-v2.service --wait --collect --pipe \\
  --uid=thilina-jayaranga --gid=thilina-jayaranga \\
  --property='Delegate=cpu memory pids' --property=DelegateSubgroup=controller \\
  --property=KillMode=control-group --property=TimeoutStopSec=2s --property=RuntimeMaxSec=4500s \\
  --setenv=PYTHONHASHSEED=0 --setenv=PYTHONDONTWRITEBYTECODE=1 --setenv=LC_ALL=C \\
  --setenv=OMP_NUM_THREADS=1 --setenv=OPENBLAS_NUM_THREADS=1 --setenv=MKL_NUM_THREADS=1 --setenv=NUMEXPR_NUM_THREADS=1 \\
  --working-directory={ROOT} \\
  {ROOT}/.venv/bin/python -B -m tools.full_rq1_campaign_v2.host_session \\
  --kind preparation --mode check-and-run \\
  --manifest {OUT}/CALIBRATION_MANIFEST_PENDING.json \\
  --authorization {OUT}/CALIBRATION_AUTHORIZATION_PENDING.json
```

This is an administrator-review proposal outside Codex. It requires actual delegated writable cgroup v2 with cpu/memory/pids, a dedicated empty fixture, verified service UID/MainPID, controller outside fixture, exact limits, and private cleanup. Any failure stops. The service creates only its dedicated fixture and removes verified empty private groups. It never remounts cgroups, changes shared slices or disables containment. A historical C2/readiness receipt is not proof of a current service. If the unit or output exists unexpectedly, stop for review.

Create-only root: `{cal['output_root']}`. Readiness receipt: `{cal['host_readiness_root']}/{auth['session_id']}.json`. Both are currently absent. The finite manifest contains one calibration job, three synthetic builds and three synthetic executable calls; no benchmark or learner.

Independent read-only reconciliation after the authorized attempt:

```bash
{ROOT}/.venv/bin/python -B -m tools.full_rq1_campaign_v2.preparation verify --manifest {OUT}/CALIBRATION_MANIFEST_PENDING.json --authorization {OUT}/CALIBRATION_AUTHORIZATION_PENDING.json
```

After a successful independent result, `tools.full_rq1_campaign_v2.calibration.receipt(manifest_path, authorization_path, new_output_path)` creates a bound receipt. It deliberately leaves production resource approval PENDING; do not relabel it as researcher approval.

## Subsequent automated phases

`VALIDATION_BATCH_MANIFEST_PENDING.json` already contains the 11 exact missing-validation targets and rank context. Its present static check is expected to fail on missing personal approval, source/rank decisions and calibration. Do not execute it as-is. Once the accepted decisions/calibration receipt are bound in a new reviewed manifest, use the same `preparation check`, single-service `host_session --kind preparation --mode check-and-run`, and `preparation verify` interfaces for the entire batch. Set the service cap to the approved bound `service_seconds_per_job × session_job_limit`, never an unreviewed timeout.

`tools.full_rq1_campaign_v2.builder --spec SPEC --output-dir NEW_DIR` is the implemented static batch-manifest/template generator. This package includes exact `CALIBRATION_SPEC_PENDING.json` and `VALIDATION_BATCH_SPEC_PENDING.json`; generation does not grant approval. `tools.full_rq1_campaign_v2.cli generate` is the existing final-cohort manifest generator. It requires the actual 12 complete accepted bindings and rejects the conditional design as eligibility proof.

After real dataset acceptance/final bindings, the same campaign CLI uses `check --phase PREFLIGHT`, `check --phase PILOT`, and `check --phase FULL`. Its actual service entry is `host_session --kind campaign --phase PHASE --mode check-and-run` with the finalized manifest/phase-authorization paths. There is one source-preflight batch, one 16-run pilot and one full-grid plan; no command per subject.

For an externally interrupted session, the implemented mode is `check-and-resume --resume-authorization PATH`. It additionally requires the exact approved checkpoint and permitted never-started jobs. A completed prior phase can advance under the new phase's checkpoint-bound approval record. There is no automatic retry or implicit authorization. Host-only mode does not execute jobs, but its receipt cannot be reused as proof of a later fresh instance; `check-and-run` repeats readiness live and refuses to overwrite a receipt.

The final scientific manifest/hashes and exact scientific run command remain pending actual eligibility, resource acceptance and researcher authorization. The 1,440-job design file is deliberately not executable.
'''
(OUT/'UBUNTU_BATCH_COMMANDS_PENDING.md').write_text(commands)
checklist={'result':'PREPARATION_COMPLETE_WHERE_EVIDENCE_PERMITS_REAL_EXECUTION_BLOCKED','tests_passed':177,
 'implementation_list_sha256':impl,'canonical_candidates':348,'final_eligible_subjects_verified':0,
 'conditional_subjects_not_frozen':12,'accepted_RQ1_validation_sets':1,'missing_conditional_validation_sets':11,
 'higher_rank_dispositions_pending':11,'source_preflight_target':12,'representative_pilot_target':16,'full_learning_target':1440,
 'calibration_manifest_sha256':manifest_sha,'preparation_resource_policy_sha256':policy_sha,
 'validation_manifest_draft_sha256':sha(OUT/'VALIDATION_BATCH_MANIFEST_PENDING.json'),
 'source_domain_policy_status':'PENDING_RESEARCHER_DECISION','sanitizer_real_calibration':'NOT_EXECUTED_NOT_AUTHORIZED',
 'source_or_learning_or_collection_execution_performed':False,'researcher_approvals_recorded':0,
 'history':{k:review[k] for k in ('historical_baseline_files_unchanged','accepted_packages_preserved','accepted_package_artifacts_rehashed','completed_scientific_units_unchanged')},
 'remaining_gates':['Collective native-domain/output/source and rank decisions','One synthetic C calibration authorization/execution/independent acceptance',
                    'Bind accepted source calibration and approve one missing-validation batch','Independent raw validation verification and researcher dataset/cohort acceptance',
                    'One authorized 12-subject source preflight','One separately authorized 16-run pilot','Pilot review and separate full-grid finite-session authorization'],
 'ready_for_real_campaign':False}
new_json(OUT/'READINESS_CHECKLIST.json',checklist)
print({'report':str(OUT/'CONSOLIDATED_READINESS_CHECKLIST.md'),'calibration_sha256':manifest_sha,'implementation_list_sha256':impl})

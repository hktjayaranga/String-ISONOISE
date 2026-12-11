"""Assemble documentation from the recovered evidence; no experiment execution."""
import json
from pathlib import Path
from tools.expanded_v18.common import OUT, ROOT, REVIEW, OUTPUT, VERSION, strict_read, sha, create


def write(name, text):
    with (OUT/name).open('x') as f:
        f.write(text)


def main():
    verified=strict_read(OUT/'recovery_independent_verification.json')
    review=strict_read(REVIEW)
    amendments=strict_read(OUT/'thirteen_retention_verification.json')['subjects']
    b=review['configuration']
    fingerprints='\n'.join(f"| {group}/{name} | `{Path(v['path']).name}` | `{v['sha256']}` |"
        for group in ('scientific_bindings','generation_bindings') for name,v in b[group].items())
    retentions='\n'.join(f"| `{r['subject'][1]}` | {len(r['removed_validation'])} | {r['retained_class_counts']['PASS']} | {r['retained_class_counts']['FAIL']} |"
        for r in amendments)
    source_changes='\n'.join(f"| `{p.relative_to(ROOT)}` | `{sha(p)}` |" for p in sorted((ROOT/'tools/expanded_v18').glob('*.py')))
    decisions='\n\n'.join(f"### {d['id']} — PENDING\n\n{d['choice']}" for d in review['decisions'])
    precheck=strict_read(OUT/'pending_authorization_check.json')
    command=f'.venv/bin/python -m tools.expanded_v18.continue_generation --authorization "{REVIEW}" --check'
    report=f'''# V18 consolidated cohort assessment and interruption recovery

Completed on 2026-11-05. **Prospective recommendation, not an approved cohort or a production-readiness certificate.**

## 1. Decision and exact population

Recommend **83 archive-derived subject identities**, **78 distinct buggy/reference/original-suite SHA-256 configurations**,
and **7,470 conditional subject/rate/seed units**. There are four paired conditions within a future unit, not four additional units.
The family distribution is **63 Codeflaws, nine IntroClass Syllables, seven IntroClass Checksum and four QuixBugs**.
Exact membership in the original Grammar2Fix paper's 329-subject population remains unreconstructed.

This is a conditional candidate-generation population. **43 retained identities still have unresolved potential risks**.
Only nine existing production candidate packages have been verified; **74 retained subjects have no fresh production package**.
Do not describe all 83 as production-ready. Do not silently substitute, retry or remove a future failure.

The exact 83 identities, source paths and source/reference hashes are in
`exact_cohort_PROPOSED.json` and `exact_retained_identity_inventory.csv` / `.json`.
Every one of the 117 deferrals relative to the earlier 200-identity proposal has a row in
`exact_exclusion_evidence_inventory.csv` / `.json`: identity, fingerprints, evidence, affected input class,
scientific problem, necessity under the unchanged protocol, and confidence. Five are preserved earlier decisions;
112 are newly proposed V18 deferrals. Raw original test-suite hashes are recorded from the source manifests;
they are not represented as a fresh historical-suite reconstruction.

## 2. Reconciliation of 195 → 83

| Disjoint decision group | Identities | Evidence and interpretation |
|---|---:|---|
| Failed 124C | 1 | Actual production query, source index -49 and saved UBSan trace; no semantic label |
| Original 24 flags: unsafe generated-query cases | 11 | Saved frozen queries plus source bounds/index proof; diagnostic limits retained |
| Original 24 flags: buffer-only retentions | 13 retained | Only source-unsafe validation boundaries removed prospectively; see below |
| Initialization failures on protected inputs | 29 | Individually matched protected input and source; MemorySanitizer diagnostics |
| Failed string conversion on whitespace queries | 71 | Individually matched saved query and source; MemorySanitizer diagnostics |

**195 − 1 − 11 − 29 − 71 = 83.** Equivalently, V17's preliminary 170 + 13 retained buffer cases − 29 − 71 = 83.
The earlier 154-identity V18 draft was superseded after the 71 whitespace-query cases were established; it was never approved.
The proposed 83 identities have 78 configurations, not the earlier 102 or 127 configurations.

### Input domain versus actual undefined behaviour

124C is `Codeflaws:124-C-bug-5745829-5746012`, not either 118A identity. Both sources calculate `s[i]-97` and use it as
an index in `int[26]`. The recorded `0pTzXSLnjxxxyxxx` HSCFuzzer query is outside the lowercase problem domain and
actually produces an invalid negative index. Changing only the held-out split cannot repair that learning query.

For the 11 other unsafe-query cases, nine involve unchecked alphabet-derived indexing and two saved query lengths
overflow fixed buffers. `unsafe_query_diagnostics.json` contains 22 role executions: **16 emitted a bounds/UBSan error**.
The remaining silent diagnostics are not safety evidence: library/heap writes can escape this instrumentation.
The conclusion relies on matched source and concrete input, not a fabricated runtime failure or a mere contest-precondition warning.
Exact source statements and witnesses are preserved in the exclusion inventory and `24_subject_adjudication.json`.

The 29 protected-input cases cover 15 distinct buggy source implementations: eight Checksum, six Syllables and one
Codeflaws (147-A-bug-12915557-12915622), across 29 archive identities. Source inspection confirms loop predicates
reading uninitialized variables, uninitialized counters, reads beyond the initialized portion of fixed arrays, or
unterminated intermediate strings. Compiler warnings were a lead, not the exclusion criterion. Each identity's own
protected input has a matching saved MemorySanitizer diagnostic. Source-equivalent binaries were reused with source
hash matching; those identities are not claimed to be independent program diversity.

The 71 whitespace cases are one Codeflaws, 12 Checksum and 58 Syllables identities, covering 22 buggy source implementations.
An actual saved frozen-generation query `[' ']` makes an unguarded `%s` conversion fail; later code reads the uninitialized
local array. This is different from a defined whitespace-processing functional bug. All 71 saved diagnostic executions
report uninitialized-value use and keep `label: null`. Properly initialized character readers are not excluded for
having whitespace inputs. A split-only amendment cannot remove a required generated query. Guarding it would safely
abort that generation, not complete the same learning run. Repairing original C sources or skipping queries would
change the benchmark/workflow and is not proposed.

These are **deferrals under the present frozen seed/query protocol**, not assertions that the programs could never
be studied under a different independently justified protocol. No detector accuracy or comparative outcome was used.
Original source, labels, diagnostic output and failed production attempts remain unchanged.

### Thirteen conditional buffer-only retentions

Their source arrays have 100 bytes, including the terminating NUL. Existing 100-character held-out strings do not fit;
many are legal original contest inputs, so these are not all out-of-specification benchmark cases.
The prospective source-defined domain is one nonempty component, **1–99 bytes, ASCII 33–126**, with the existing echo-option
rejection retained. This loses the original 100-character boundary. Where this alphabet exceeds the original contest
alphabet, the claim is program-reference output agreement on an explicitly extended source-defined domain, not correctness
on the original contest distribution. This extrapolation needs D2 approval.

| Codeflaws subject identifier | Removed validation identities | Retained PASS | Retained FAIL |
|---|---:|---:|---:|
{retentions}

Exactly **53 subject-specific validation identities** are removed, without changing their original files/labels or
moving them to training. This count is not a claim of 53 independent program behaviours. Retained original training
rows and protected seeds are byte/value-identical to V16; all other retained splits are unchanged.
The exact removed rows, input fingerprints, old/new split hashes and class counts are in
`thirteen_retention_verification.json` and the approval-bound `split_amendments_PROPOSED.json`.

Saved checks cover **1,272 distinct input identities summed within subjects**: training, retained validation and previously
recorded generated queries. There are **5,088 raw role calls**, each with one normal and one UBSan execution, hence
**10,176 program invocations**. Each input's buggy/reference normalised outputs were repeated twice; retained labels
were reconstructed from those outputs and matched the recorded labels. This is finite observed evidence, not a proof
of all-input C safety. No held-out labels were used to train or choose by model performance.
Future violations must abort unlabelled; do not skip, truncate, replace or assign a label to the query.

## 3. Remaining uncertainty

The original 144 potential-risk identities reconcile to 29 protected-input failures + 71 whitespace-query failures +
one cleared source-data-flow false positive + **43 unresolved risks**. `exact_unresolved_risks_43.csv` / `.json` names all
43 (39 Codeflaws, three Syllables, one QuixBugs), with sources, findings and saved query fingerprints. They remain
included because an unbounded reader, internal index warning, EOF issue or declared-precondition extrapolation alone
does not demonstrate a failure on the required input path. Existing finite observations do not guarantee future safety.
The cleared initialization warning reads its character through `scan_data` before the tested predicate.
The 17 V17 observed-safe cases plus that clearance are observed evidence only, not a universal safety proof.

The new boundary policy records guards for **61 C identities**. It checks the 13 exact buffer domains and other
recorded string-read capacities/conversion token requirements. It does not fix arbitrary internal indexing, prove the
reference correct on all strings, or imply all 43 risks are resolved. A new unexpected/unsafe query remains a terminal,
unlabelled generation issue requiring researcher review.

## 4. What completed before the interruption

| Saved operation | Verified recovery status |
|---|---|
| 24-subject adjudication, 29 protected-input checks, 71 whitespace checks | Completed; raw/source/query links rechecked, not rerun |
| Initial targeted test suite | 45 passed, one failed (`str` passed to a helper requiring `Path`) |
| Preliminary correction suite | 46 passed, superseded 16.0 draft |
| Current release suite | **48 passed in 21.97 s**; combined V18/metric/noise/query tests |
| Existing controller/equivalence selection | **16 passed, 67 deselected in 3.48 s** |
| Current four-family disposable generation/verification | Four completed; 90 replay checks each; two read-only resumes each |
| Current four-condition integration | Two completed; raw evidence independently reconstructed; actual SISON/RND queries **9/9 and 11/11** |
| Independent nine-package preservation audit | Completed; all nine source/split/raw/noise bindings valid |
| Final consolidated V18 report/checklist | Missing at interruption; completed by this recovery |

`release_disposable_integration_report.json` and the referenced worker/raw files confirm completion; empty stdout alone
was not treated as success. Current representative subjects cover Code131, initialized Checksum1b31/000,
Syllables38eb/002 and Python parenthesization. The four-condition tests use the first two only; this does not test all
83 production paths or all four Python subjects afresh. The disposable evidence is never promoted to production.
The controller tests use 120-second disposable limits and `GC_ONLY` mode; they do not certify the later final resource
policy or a real final campaign. Resource samples are per-child/descendant maximum RSS, not aggregate peak memory.

`recovered_test_case_inventory.json` gives exact JUnit identities, timings, failure text and report hashes.
The initial path-type defect was fixed additively in the V18 adapter; no original metric, learner or noise code changed.
No existing completed diagnostic was re-executed during recovery. Recovery ran only source/hash/split/raw-record
reconciliation and a read-only pending authorization check.

### Superseded evidence requiring explicit qualification

The earlier `disposable_integration_report.json` used a Checksum implementation that succeeds on its nonempty protected
seed but reads uninitialized state on a saved whitespace query. **Its source-defined compatibility PASS is withdrawn.**
The earlier raw records remain preserved; mechanical condition execution does not establish valid semantic labels.
`memory_sanitizer_safe_controls.json` is restricted to its tested inputs and does not clear that source universally.
The saved preliminary deterministic-generation check is for 16.0, not a new 16.1 deterministic rerun. No additional
determinism run was launched during recovery. Current frozen-noise replay and completed read-only resume checks are
separate from clean-generation rerun determinism.

MemorySanitizer diagnostics used isolated 30-second compiler / two-second execution / 4 MiB output limits with cleanup.
They require a large virtual shadow mapping and **did not use the production 1536 MiB virtual-address cap**.
That diagnostic policy is disclosed and is not an approved generation-resource increase. Instrumented programs were
never used as semantic production oracles. UBSan and repeated ordinary outputs alone cannot detect every C UB class;
the whitespace findings demonstrate that limitation directly.

## 5. Implementation and preservation

Generator version **{VERSION}**. Existing V13–V16 implementations are reused without rewriting their files.
New V18 code adds exact cohort/split derivation, the fail-closed source-domain boundary, mixed-producer inspection,
create-only continuation/checkpoints, external verification and pending-review bindings. A rejected domain input
records its identity, `label: null`, `program_executed: false`, and latches failure; it never silently filters learning.
Failed or incomplete campaigns are terminal. Explicit resume revalidates completed packages only; it does not retry
an incomplete subject. The V18 CLI reads `--authorization`; no V16 approval authorizes this new proposal.

| Additive implementation file | Current SHA-256 |
|---|---|
{source_changes}

`tests/unit/test_expanded_v18.py` SHA-256: `{sha(ROOT/'tests/unit/test_expanded_v18.py')}`.
Assessment-only scripts include saved adjudication/integration runners, `recover_and_verify.py` and `finish_report.py`.
Git contains pre-existing changes; no claim is made that every working-tree difference was introduced by V18 or that
comparison to HEAD establishes preservation. Bound source/upstream manifests and preserved file snapshots were used.

All **nine prior candidate packages** retain exact file membership/hashes, original producer and approval provenance,
protected seeds, raw labels, zero validation overlap and **810 replayed noise assignments**. Both incomplete attempts
(118-A-bug-18282023-18282195 and 124-C-bug-5745829-5746012) and their diagnostics retain exact membership/hashes.
Nine candidate packages are distinct from the seven published historical final units: **all 98 bound files in those
seven final units match**. All 2,876 files in the V18 preservation snapshot, including 63 source files and earlier
approval/assessment records, match their saved hashes. Dependency/upstream checks also match their exact bindings.
This explicitly records preservation-check coverage, rather than claiming a fresh hash audit of every unrelated
historical file in the repository. Recovery only added assessment documentation; no historical result was edited.
No new real production namespace exists and no reserved-final unit was run.

## 6. Scientific validity and limitations

Selection responds to concrete input-validity or indeterminate-state evidence, not model accuracy, speed or observed
comparative outcomes. Nevertheless it strongly changes the sampled programs: the proposed population falls from
195 to 83 and the final Checksum/Syllables populations are small. Results cannot be generalised to all archived
Grammar2Fix programs, the original 329, or arbitrary C string programs without qualification. Exclusion favours
implementations with broader defined behaviour under this fuzzer and changes the defect distribution.

Retain archive identities but report configuration counts and configuration-aware sensitivity; identical programs are
not independent diversity. Fixed amended/augmented validation sets estimate performance on those exact sets, not the
unmodified original benchmark distribution. Small held-out sets and class proportions limit precision. Repetitions
are not new programs or independent validation examples. The inherited family-balanced estimand, per-subject
summaries, configuration-cluster uncertainty, undefined-metric policy and no-outcome-dependent replacement remain;
only exact populations/configuration denominators change. The full Grammar2Fix RQ1 experiment remains outside scope.

Retained splits were independently checked for distinct train/validation identities, serialization, both validation
classes and a protected FAIL. All original retained training rows and seed labels are unchanged. Fresh mutation
evidence can still collide with held-out inputs: the generator/verifier must detect it and abort, not silently delete
evaluation cases. The nine existing packages and four disposable release packages pass the saved/raw evidence checks;
the remaining 74 have not been generated or verified in production.

N=30 remains the mutation-trial count, not a minimum training cardinality; D=22 and the frozen learner are unchanged.
There are three requested rates (.05/.10/.20) and 30 predetermined seeds (101 through 3030 in steps of 101).
All 7,470 unit IDs are unique and are the exact V16 plan filtered by retained identity, with NC/RND/SISON/FULL unchanged.
The frozen count rule is `max(1, round(rate * mutable_count))`; protected f and identities serializing to fmin are
excluded. Requested rates, realized flips/fractions, aliases, repeated selections and infeasible assignments must be
reported for each actual package. A planned grid is not 7,470 verified production assignments. Realised noise for the
74 fresh packages cannot be asserted before generation; infeasibility remains an unlabelled terminal failure.

## 7. Exact pending approvals and next step

{decisions}

D3/D4/D5/D7 are inherited scientific choices with their original limitations, including parenthesization provenance,
two-second Levenshtein unlabelled timeouts, frozen noise, and the blocked old 44-subject continuation. Do not reopen
the historical 118-A-bug-18103516-18103560 mixed-integer/string interpretation through this new cohort.
V18 D1/D2/D6 and generator/resources/output approval are all **PENDING**. Researcher name/date remain blank.
The read-only command returned exit **{precheck['exit_code']}**, reason **D1 amendment is pending**, and created no output.
Engineering PASS does not approve a scientific decision.

The narrowest next step is researcher review of the exact 83 identities, 112 new deferrals, 53 validation removals,
43 unresolved risks, source-domain reference extrapolation and unlabelled-abort policy, then explicit approval of
the bound D1/D2/D6 amendments and generator 16.1.0/resources/output. If accepted, run the authorization precheck,
then generate **only 74** remaining candidate packages and externally audit the complete mixed-producer 83-subject
dataset. Dataset acceptance, protocol freezing, final controller binding/readiness and first-batch authorization
remain separate later actions. Approval does not guarantee uninterrupted generation. No automatic retries.

Complete configuration SHA-256: `{review['configuration_sha256']}`.

| Binding | Exact artifact | SHA-256 |
|---|---|---|
{fingerprints}

See `RESEARCHER_APPROVAL_CHECKLIST.md` and `verification_commands.md` for the exact pending record and commands.
**Stop condition met: assessment/report completed; no production continuation or final experiment executed.**
'''
    write('V18_CONSOLIDATED_REPORT.md',report)
    write('README.md','''# V18 recovered assessment

Start with [V18_CONSOLIDATED_REPORT.md](V18_CONSOLIDATED_REPORT.md).

83 proposed identities / 78 configurations / 7,470 conditional future units. All new approvals remain pending.
Nine existing candidate packages and both incomplete attempts are preserved; 74 fresh packages remain ungenerated.
The report supersedes the preliminary 154-subject draft and qualifies the earlier Checksum compatibility PASS.

Exact identities/evidence: `exact_retained_identity_inventory.csv`, `exact_exclusion_evidence_inventory.csv`,
`exact_unresolved_risks_43.csv`, and their JSON counterparts. The original approval-bound manifests are unchanged.
Independent recovery checks: `recovery_independent_verification.json`; saved test identities: `recovered_test_case_inventory.json`.
No approval, production generation, final protocol freeze or reserved-final execution was performed in recovery.
''')
    write('RESEARCHER_APPROVAL_CHECKLIST.md',f'''# V18 researcher review — all amendments PENDING

Review the consolidated report and complete identity/evidence inventories before accepting any choice.
This is an archive-derived population, not a reconstructed exact original-paper cohort.

{decisions}

## Generator/output authorization — PENDING

Approve generator {VERSION}, its exact implementation/dependencies, unchanged generation resources and new output:
`{OUTPUT}`.
Reuse only nine immutable old candidate packages; generate 74 fresh candidates, never retry either failed attempt.
Unchanged generation limits: 1,500 s whole subject; prepare/build/learn/verify 60/180/600/600 s inside remaining time;
two seconds per direct/diagnostic oracle; compiler 30 s; 1,536 MiB per-process address space; one concurrent subject;
generation seed 17; existing file/process limits and no automatic retry. These are not final-unit limits.

Exact pending JSON: `{REVIEW}`.
Configuration SHA-256: `{review['configuration_sha256']}`.
Generator implementation-manifest SHA-256: `{b['generation_bindings']['implementation']['sha256']}`.
Dependencies SHA-256: `{b['generation_bindings']['dependencies']['sha256']}`.
Resources SHA-256: `{b['generation_bindings']['resources']['sha256']}`.

Every scientific/generation binding is enumerated with its SHA-256 in the JSON and consolidated report.
No researcher name, date, status or confirmation was changed by recovery. If the researcher explicitly accepts
all these exact choices, the required statement is:

> I approve the V18 83-subject amendment and candidate continuation only.

Do not interpret this displayed statement as approval. After real explicit review, record the actual name/date
and relevant APPROVED statuses using the existing JSON structure. Then perform the read-only precheck.
This authorizes candidate preparation only; it does not approve a dataset, freeze a protocol or authorize final units.
''')
    write('verification_commands.md',f'''# V18 commands and evidence

## Recovery commands actually executed on 2026-11-05

1. Read saved sources, JSON, JSONL, JUnit and logs; no original program was re-executed.
2. An initial `.venv/bin/python -m runpy <script-path>.py` invocation failed (exit 1): runpy CLI treated the path as a module.
   It did not run the audit or write scientific output.
3. `PYTHONPATH=. .venv/bin/python assessments/cohort-decision-continuation-v18-20261105/recover_and_verify.py`
   first stopped (exit 1) on the report script's incorrect assumption that the V17 inventory contained `saved_query_sha256`.
   The recovery script was corrected to use the existing V18 hash-bound risk record. No scientific file or generator changed.
   The corrected invocation exited 0: subjects83, exclusions117, unresolved43, removedvalidation53,
   rawrolecalls5088, normal-plus-diagnosticprograminvocations10176, preserved9, remaining74.
   This reads saved evidence and reconstructs metrics/noise; it does not rerun diagnostics or generate training.
4. `{command}`
   Captured in `pending_authorization_check.json`: exit2, `D1 amendment is pending`, no output created.
5. `PYTHONPATH=. .venv/bin/python assessments/cohort-decision-continuation-v18-20261105/finish_report.py`
   Assembles this report from recovered evidence; no scientific execution.

## Previously completed evidence reviewed, not rerun

`targeted_tests.xml`:45pass/1fail; `final_targeted_tests.xml`:46pass for preliminary correction;
`release_targeted_tests.xml`:48pass; `controller_and_equivalence_tests.xml`:16pass/67deselected.
Exact testcase identities/failure text/report hashes: `recovered_test_case_inventory.json`.
The saved XML/stdout do not preserve the complete original pytest argv; no exact historic invocation is invented here.
Recovering testcase identities is not a new test run.
Existing diagnostic compile/execution argv, inputs and stderr are preserved in the adjudication/initialization/blank
query records and per-subject disposable folders. No original diagnostic is automatically rerun.

## Commands ONLY after explicit V18 approval (NOT executed)

From `{ROOT}`:

```bash
{command}
```

Only after that passes, candidate continuation:

```bash
.venv/bin/python -m tools.expanded_v18.continue_generation --authorization "{REVIEW}"
```

This is a new create-only namespace. Do not use an old resume/retry command for either incomplete attempt.
After successful complete generation, independently audit all 83 candidates:

```bash
.venv/bin/python -m tools.expanded_v18.verify "{OUTPUT}/dataset_candidates_83_NOT_APPROVED.json" --authorization "{REVIEW}" --output "{OUT}/independent_candidate_audits/complete-audit-001"
```

An independent audit is not dataset approval or final protocol freezing. No command for final scientific execution
is authorized by this assessment. On failure, preserve evidence and stop; do not alter limits, inputs or population.
''')
    print('V18 consolidated report, checklist, README and command handoff created; approvals remain pending.')


if __name__=='__main__':main()

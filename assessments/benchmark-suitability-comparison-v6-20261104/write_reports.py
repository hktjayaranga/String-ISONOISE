#!/usr/bin/env python3
"""Render the narrative reports from build_comparison.py's checked ledgers."""
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
rows = json.loads((HERE / "subject_by_subject_suitability.json").read_text())
check = json.loads((HERE / "independent_consistency_verification.json").read_text())
old = {r["subject_key"]: r for r in rows if r["cohort"] == "original_44"}
new = {r["subject_key"]: r for r in rows if r["cohort"] == "proposed_200"}
summary = check["summary"]
crosswalk = list(csv.DictReader((HERE / "cohort_identity_crosswalk.csv").open()))
groups = defaultdict(list)
for row in crosswalk:
    groups[row["content_configuration_sha256"]].append(row["subject_key"])
dev = set(json.loads((ROOT / "results/stage5/g2f600/pilot-proposal.json").read_text())["development_subjects"])
dev.add("quixbugs:is_valid_parenthesization")
excluded = sorted(dev & set(new))
recommended = sorted(set(new) - set(excluded))
assert len(excluded) == 12 and len(recommended) == 188
v1_rows = json.loads((ROOT / "assessments/grammar2fix-feasibility-v1-20261103/candidate_identity_inventory.json").read_text())
def key(row):
    fam = row["benchmark_family"]
    prefix = "codeflaws" if fam == "Codeflaws" else "quixbugs" if fam == "QuixBugs" else "introclass"
    return prefix + ":" + row["subject_identifier"]
v1 = {key(row): row for row in v1_rows}
dev_pairs = {(v1[s]["buggy_sha256"], v1[s]["golden_sha256"]) for s in dev}
assert not [s for s in recommended if (new[s]["buggy_sha256"], new[s]["golden_sha256"]) in dev_pairs]
rec_config = len({new[s]["content_configuration_sha256"] for s in recommended})
assert rec_config == 123
(HERE / "recommended_final_cohort_ids.json").write_text(json.dumps(recommended, indent=2) + "\n")

def n(cohort, field):
    return summary[cohort][field]

main = f"""# Independent benchmark suitability comparison — 2026-11-04

**Scope.** This assessment compares the exact frozen 44-subject allocation in `config/subjects_stage5_g2f600_pilot.yaml` with the V5 exact proposed 200-subject manifest. It uses source files, clean evidence, saved bounded oracle/validation checks, the frozen 44-subject noise plan and deterministic new noise calculations. It does not use NC/RND/SISON/FULL outcomes to select subjects. It ran no final unit and did not alter any scientific source, cohort manifest or historical output.

**Evidence inventory.** V1 supplies the 348-identity source/suite inventory; V2 supplies input-type and feasibility judgments; V3 supplies the independently probed original suites, historical 44 crosswalk and mixed-input diagnosis; V4 supplies the exact 200 disposable clean artifacts, frozen validation splits and repeated-label records; V5 supplies the same exact 200 manifest and its methodological decisions. This audit rehashed the underlying program and suite files, reloaded the evidence and checked the records rather than adopting any prior readiness label as a conclusion. The V5 manifest's recorded V4 SHA-256 matches the current V4 manifest byte-for-byte.

## Decision

The 44 are **not intrinsically more suitable** for controlled noisy-label research. They are a narrower, historically clean-F1-screened and already prepared cohort. Their existing held-out suites are generally larger than the V4 curated suites, but this is partly an **assessment-design difference on the same 42 identities**: 40 shared identities have more old held-out inputs, two are equal, and all 42 have byte-identical buggy, golden and original-suite hashes. The broader proposed population has much greater source-configuration diversity and many more subjects with separated corruption doses and bidirectional flips. Its final clean evidence, timeout exceptions, metric reporting adapter and execution gate remain unapproved and unbuilt.

The recommendation is a **conditional 188-identity V5-derived proposal**: the exact V5 200 minus the 12 identities used in Stage 5 or earlier classifier development. The exact set is in [recommended_final_cohort.md](recommended_final_cohort.md) and [JSON](recommended_final_cohort_ids.json). It contains {rec_config} distinct source/reference/suite configurations, 80 Codeflaws, 30 Checksum, 77 Syllables and one QuixBugs subject. This last family count is a material representativeness limitation; a future prospectively sourced Python expansion would require a separate audit and approval. The old campaign remains blocked.

## Cohort reconciliation

| Identity relationship | Count |
|---|---:|
| Frozen original | 44 |
| V5 proposal | 200 |
| Exact subject-key intersection | 42 |
| Original-only | 2 |
| V5-only | 158 |
| Union identities | 202 |
| Original distinct source/reference/suite triples | 42 |
| V5 distinct triples | 132 |
| Union distinct triples | 134 |

The two original-only IDs are `codeflaws:118-A-bug-18073097-18080639` and `codeflaws:118-A-bug-18103516-18103560`. The former is the subject of the seven preserved historical final units; the latter has the unresolved mixed-input interpretation. No shared identity changes source, reference or original suite bytes. The [exact crosswalk](cohort_identity_crosswalk.csv) records every ID and all three hashes.

## Side-by-side evidence

| Criterion | Original 44 | Proposed 200 |
|---|---:|---:|
| Total subject identities | 44 | 200 |
| Distinct program configurations | 42 | 132 |
| Fully suitable at subject level under current evidence | 35 | 0 |
| Conditionally suitable | 8 | 200 |
| Unsuitable under its present fixed evidence/seed schedule | 1 | 0 |
| Unverified for basic technical feasibility | 0 | 0 |
| Three distinct realized noise doses | {n('original_44','distinct_noise_doses')} | {n('proposed_200','distinct_noise_doses')} |
| Feasible PASS → FAIL noise | 44 | 200 |
| Feasible FAIL → PASS noise | 44 | 200 |
| Bidirectional corruption possible and observed in 30 projected seeds | {n('original_44','bidirectional_observed')} | {n('proposed_200','bidirectional_observed')} |
| Valid disjoint, class-supported validation | {n('original_44','validation_ready')} | {n('proposed_200','validation_ready')} |
| Both validation classes supported | 44 | 200 |
| ≥10 held-out inputs and ≥2 per class, descriptive threshold | {n('original_44','validation_10_and_2_each')} | {n('proposed_200','validation_10_and_2_each')} |
| Grammar2Fix clean evidence loaded | 44 historical | 200 disposable preflight |
| Trusted-label checks recorded as stable | 44 historical repeat checks | 200 provenance checks; 410 representative cases ×2 |
| Equal actual SISON/RND query budget supported in code | 44 | 200 |
| Subject-specific approval or interpretation needed | {n('original_44','policy_decision_subjects')} | {n('proposed_200','policy_decision_subjects')} |

The ≥10/≥2 threshold is a **descriptive comparison**, not a suitability gate or a claim of statistical power. Old held-out sizes range 9–70 (median 32); V4 sizes range 3–337 (median 4), and 119 V4 subjects have only 3–4 inputs. All have both classes, so completed-unit detection F1 and held-out FAIL F1 are mathematically defined when actual flips occur. Precision can be undefined when no positive is predicted; zero-query yield is undefined. The current result helper encodes some such cases as `0.0`, so a corrected N/A reporting adapter is needed before new final inference. A timeout, crash, exception or invalid output remains an incomplete/unlabelled outcome, never semantic FAIL or a zero metric.

The old clean sets contain 6–977 inputs per subject (3,323 summed across identities), versus 7–1,054 in the V4 disposable sets (9,014 summed). Old validation has 1,276 within-subject inputs, 851 PASS and 425 FAIL; V4 has 4,625, 3,452 PASS and 1,173 FAIL. These sums include repeated content configurations and are not counts of independent programs or globally unique inputs. All 44 old contexts are one-component string inputs; V4 has 197 one-component and three two-component contexts. Larger total V4 input coverage coexists with many weaker per-subject held-out sets.

## Noise calculation and direction

The actual implementation protects the initial failing input and any training input serializing to `fmin`. The frozen 44 each protect two inputs; V4 disposable evidence protects one input for nine subjects and two for 191. It samples from remaining general inputs, with `k=max(1, round(rate × mutable_count))` and Python round-to-even. For each subject, each requested rate and the one-to-one 30 base seeds `101,202,…,3030`, this audit derived the named SHA-256 noise stream, constructed the manifest with the repository planner and reapplied it with the repository verifier. [Per-rate results](noise_rate_feasibility_comparison.csv), [per-direction results](noise_direction_feasibility.csv) and the full 30-assignment ledger in [subject JSON](subject_by_subject_suitability.json) give exact counts and selected input identities. Derived seed numbers were unique within each subject's 90 settings, yet many selected identity sets repeat: 31/44 old and 164/200 V4 subjects have fewer than 30 distinct assignments for at least one requested rate. Distinct seeds are therefore not counted as independent corruptions.

Seven old and 14 V4 subjects have aliased flip counts across 5%, 10%, 20%; one `codeflaws:133-C-bug-927836-927839` has one flip at all three rates under both evidence versions. Aliased subjects remain candidates for level-appropriate or sensitivity analysis; they cannot identify three dose levels. Both mutable classes exist for every subject, but one-flip units cannot be bidirectional. Under the fixed 30-seed projection, 37/44 old and 199/200 V4 subjects have at least one valid assignment flipping both directions. Direction is not a blanket admission gate.

The old `codeflaws:393-A-bug-13915086-13915488` has 13/90 infeasible fixed-seed assignments: 4 at 5%, 2 at 10%, seven at 20%. They select an empty PASS input whose flip to FAIL is unsupported. The saved frozen plan agrees exactly. Its V4 disposable evidence has a different training set (977 old versus 1,054 V4 inputs) and all 90 proposed assignments apply. That difference is evidence-dependent, not a changed buggy/reference program. A new final clean artifact may change mutable counts, rate aliasing, direction frequencies and assignment validity; all must be recalculated before final freeze.

## Grammar2Fix, oracle and parameter consistency

All 202 union identities have matching current buggy, reference and original-suite hashes. The V5 200 have bounded clean preflight evidence, protected known FAILs and saved disjoint splits. The old 44 have historical clean evidence and two-run trusted held-out checks. V4's 200 split records independently verify original validation provenance and 410 representative PASS/FAIL cases, each run twice; this audit checked their recorded outcomes and labels. This is strong *artifact consistency* evidence, not a fresh execution of every oracle on every generated training input. The C and Python adapters differ: 2-second direct C execution plus 2-second kill grace is a proposed common rule; QuixBugs needs supervised finite whole-unit execution, and Levenshtein requires a separate direct timeout decision. Compiler compatibility, output equivalence, exceptions, and slow-case policy remain distinct issues.

The frozen algorithm defines `N=30` as neighbour mutations **per target input**, and `D=22` as a strict `score > 22` threshold. Thus the 66 V4 clean sets with fewer than 30 inputs are not invalid on size alone. SISON has no fixed trusted-query cap; RND draws exactly its actual distinct query count, including zero. NC keeps noisy labels and FULL is the clean reference, not query-matched. The proposed 900-second whole-unit bound and 30 indexed seeds inherit historical precedent but need new-population approval. The old 44 gate binds historical hashes and cannot authorize V5. No final execution or equal-query result is inferred from an implementation check alone.

The inspected approval records authorize the **development parameter freeze**, **reserved-final protocol preparation**, **final preparation**, **one identified pilot final unit**, and **the first six additional final units** only. Their scopes are recorded in `docs/protocol-records/stage5-revised-development-parameter-freeze-approval.json`, `stage5-revised-reserved-final-protocol-approval.json`, `stage5-revised-final-preparation-approval.json`, `stage5-revised-final-execution-approval.json`, and `stage5-revised-final-first-six-execution-approval.json`. V5's D1–D7 researcher decisions remain open; no old approval authorizes the proposed 200 or the 188-identity subset.

## Suitability rule and evidence limits

`FULLY_SUITABLE` is a **subject-level technical** classification: current clean evidence, source/oracle support, disjoint both-class validation, all fixed-seed noise assignments and three distinct realized doses pass without a subject-specific exception. Thirty-five old subjects meet it. This label does **not** authorize the blocked old campaign; approval and metric-reporting gates are separate cohort-level conditions. `CONDITIONALLY_SUITABLE` covers seven old rate-alias subjects, one old mixed-input case, and all 200 V5 subjects because their clean evidence is disposable and their new final protocol is pending. V5's small validation sets, aliases and subject-specific policies add reasons in the ledger. `UNSUITABLE` is reserved for a demonstrated essential failure under the present fixed evidence and seed schedule: the old empty-input case. `UNVERIFIED` would mean insufficient evidence even for a feasibility judgment; no union subject meets that description in the inspected records. These labels describe current evidence/protocol state, not intrinsic program merit or observed model performance.

The 44 were admitted through a clean held-out per-class F1 ≥0.5 screen, whereas V5 intentionally does not use that performance screen. This selection can favor easier-to-learn bugs and narrow external validity. See [selection bias analysis](selection_bias_analysis.md). V5 gains coverage but contains 20 repeated exact configurations spanning 88 identities (68 redundant identities); use configuration-cluster uncertainty and a configuration-weighted sensitivity analysis. See [duplicate analysis](duplicate_configuration_analysis.md).

## Answers to the research questions

1. **Are the 44 more suitable?** No intrinsic superiority is established. They are more prepared under their historical protocol and have larger existing held-out sets.
2. **Merely easier or more favourable?** The clean-F1 gate creates a real performance-selection risk; its effect size cannot be estimated without an outcome-independent comparison.
3. **Original all-essential count?** Thirty-five meet the subject-level full criteria; 43/44 support all 90 noise assignments and both validation classes. The cohort remains blocked.
4. **Proposed all-essential count?** Zero yet have final production evidence and approval. All 200 pass the disposable-evidence noise and validation feasibility checks and are conditionally suitable.
5. **Distinct intensities?** 37 old and 186 V4 have three distinct flip counts. Exact IDs and counts are in the noise CSV.
6. **Both directions?** Every subject has mutable PASS and FAIL labels; at least one fixed-seed assignment flips both for 37 old and 199 V4 subjects.
7. **Are the 44 more reliable for evaluation?** Their historical validation sets are larger, but the 42 shared sources show this is mainly a split/design difference, not intrinsic superiority. V4's small fixed sets yield valid but often imprecise Fail-F1.
8. **Manageable larger-population limits?** Mostly yes with prospective policy, final evidence, small-set reporting and duplicate-aware analysis. QuixBugs remains thin after independence exclusions.
9. **RQ1–RQ4 evidence strength?** A properly approved, independent expanded population offers broader semantic and source-configuration coverage; the present V5 proposal alone is not execution-ready. The 44 provide a narrower, easier operational continuation but weaker generalizability and clean-F1 selection risk.
10. **Which cohort?** Pursue the conditional 188-identity V5-derived pool, preserve the 44 and seven units as historical evidence, and seek separate approval and execution infrastructure. Do not restart the blocked 44 campaign or execute a new final unit from this assessment.

**Recommendation evidence strength: MODERATE.** Source, split and deterministic noise feasibility evidence is broad and independently recomputed, but the proposed pool has no final production evidence or approved protocol, some validation sets are small, and original-paper membership is only partially verified. The [Grammar2Fix paper](https://researchmgt.monash.edu/ws/portalfiles/portal/461276886/401362047_oa.pdf) motivates string-input, semantic-bug and correct-reference eligibility; the [ISONOISE paper](https://arxiv.org/abs/2506.13273) motivates repeated noisy-label comparisons. Neither paper makes these two local cohorts exchangeable.

## Assessment files

- [Subject suitability CSV](subject_by_subject_suitability.csv) and [full JSON with 30-seed assignments](subject_by_subject_suitability.json)
- [Cohort identity crosswalk](cohort_identity_crosswalk.csv)
- [Noise-rate feasibility](noise_rate_feasibility_comparison.csv) and [noise direction feasibility](noise_direction_feasibility.csv)
- [Oracle and validation comparison](oracle_and_validation_comparison.csv)
- [Duplicate-configuration analysis](duplicate_configuration_analysis.md)
- [Selection-bias analysis](selection_bias_analysis.md)
- [Recommended final cohort](recommended_final_cohort.md)
- [Independent consistency verification](independent_consistency_verification.json)
"""
(HERE / "benchmark_suitability_comparison_report.md").write_text(main)

repeated = sorted((ids for ids in groups.values() if len(ids) > 1), key=lambda ids: (ids[0], len(ids)))
dup = ["# Exact duplicate program configurations", "", "A configuration is the byte-hash triple `(buggy source, golden source, original test suite)`. The 44 have 42 distinct triples; V5 has 132; their identity union has 134. The 20 repeated groups below contain 88 archive identities, or 68 identities beyond one per configuration. Different IDs in a group remain separate archive identities but are not independent program content. Shared cohort identities have the same source/reference/suite hashes under both records.", "", "All 202 union buggy, golden and suite fingerprints were independently recomputed from current files. The full triple and each subject's cohort membership are in [the crosswalk](cohort_identity_crosswalk.csv). V4 repeated groups also share the disposable clean evidence hash; final production evidence remains to be generated. Repeated identities should stay in the proposed manifest until a researcher decides otherwise; analyze identity-weighted results alongside configuration-weighted sensitivity and resample at configuration level.", "", "## Repeated groups", ""]
for i, ids in enumerate(repeated, 1):
    dup.append(f"### Group {i} — {len(ids)} identities")
    dup.append("")
    dup.append("- Configuration SHA-256: `" + next(row["content_configuration_sha256"] for row in crosswalk if row["subject_key"] == ids[0]) + "`")
    dup.append("")
    for sid in ids:
        dup.append(f"- `{sid}`" + (" (in original 44)" if sid in old else ""))
    dup.append("")
(HERE / "duplicate_configuration_analysis.md").write_text("\n".join(dup) + "\n")

bias = """# Selection bias and transportability

The frozen 44 were selected after Stage 4 clean screening with a **per-class held-out F1 minimum of 0.5** (`results/stage5/g2f600/reserved-final-screening/manifest.json`). This is a performance-based admission rule. It favors subjects on which the chosen clean detection learner already predicts both classes reasonably well. Consequently the 44 cannot be treated as a random or representative sample of all Grammar2Fix-style semantic bugs. The screen can also exclude hard cases where noisy-label isolation or recovery behaves differently. This assessment did not use those observed F1 values to decide suitability.

The V5 proposed 200 were assembled through source, original-suite, clean-evidence, noise and split feasibility checks. They were **not** screened on clean learner F1. That reduces this specific selection bias, but introduces other limits: an archive-derived rather than exact original-paper population (39 verified and 161 possible original-paper memberships), bounded-preflight survivorship, policy-dependent split amendments, tiny curated validation sets, and repeated byte-identical configurations. The 200 therefore cannot be called unbiased or automatically representative of all string bugs.

The two cohorts used different evidence-generation and validation designs. The 42 shared IDs have identical source/reference/suite bytes, yet every old versus V4 clean evidence file hash differs. Forty of these shared subjects have larger old held-out sets; two have equal sizes. This is a direct warning against interpreting a larger historical validation set as an intrinsic property of the subject. Recompute noise and endpoint support after the actual final clean artifact and split are frozen.

For RQ1–RQ4, report subject-level and family-level paired effects, requested and realized dose, source-configuration counts, and missing/incomplete units. A V5-derived study should show both identity-weighted and configuration-weighted views. Thirty stochastic repetitions are repeated trials on fixed programs and validation cases, not 30 independent subjects or held-out test sets. No cohort should be rewarded because its NC/RND/SISON/FULL outcomes are more favorable.

The old 44 campaign has a separate D7 source-eligibility conflict. `118-A-bug-18103516-18103560` calls integer `scanf` before string `scanf`; the integer result is unused and none of its 57 original inputs begins with a digit. This audit reread both C sources and the input files. Source-level mixed-input exclusion and effective original-suite behavior lead to different interpretations. It remains unresolved and does not become approved by appearing in the old 44. Its seven-unit neighbor `118-A-bug-18073097-18080639` is also absent from V5; its seven historical final units remain preserved.
"""
(HERE / "selection_bias_analysis.md").write_text(bias)

recommendation = ["# Conditional recommended final cohort", "", "**Status: proposal for explicit researcher approval, not a manifest rewrite or execution authorization.** The recommended set is the exact V5 200 minus all 12 V5 identities used in the frozen Stage 5 development allocation or earlier classifier development. The absent twelfth Stage 5 subject, `codeflaws:281-A-bug-18132658-18132720`, is not counted as a V5 exclusion. No other V5 ID has a buggy/reference hash pair identical to a development subject under a different ID. This independently preserves the final/development boundary.", "", f"**Size:** {len(recommended)} identities; **distinct source/reference/suite configurations:** {rec_config}. Within the proposal, 179 support three distinct realized flip counts, 187 have a bidirectional assignment in the 30-seed projection, and 188 have disjoint, both-class validation. These are feasibility properties of disposable V4 evidence. There are 108 three/four-input validation sets. Family counts are 80 Codeflaws, 30 Checksum, 77 Syllables and one QuixBugs, so Python-family representation needs particular caution.", "", "## Exact V5 IDs proposed for exclusion", ""]
recommendation += [f"- `{sid}`" for sid in excluded]
recommendation += ["", "## Exact recommended identity set", "", "The following IDs are the complete set; the same sorted array is in [recommended_final_cohort_ids.json](recommended_final_cohort_ids.json).", ""]
recommendation += [f"- `{sid}`" for sid in recommended]
recommendation += ["", "## Conditions before any final study", "", "1. Resolve V5 D1–D7 explicitly, including the old mixed-input conflict without unblocking its historical campaign by implication.", "2. Freeze new train-only clean Grammar2Fix evidence and its protected FAIL for every recommended subject; recompute mutable counts, the full 30-seed noise manifests, aliases and direction support from those exact artifacts.", "3. Approve the subject-specific Levenshtein validation and bounded timeout policy or prospectively revise the proposed set. Keep timeouts, crashes and invalid outputs unlabelled.", "4. Approve a new source-hash-bound execution scaffold, query-equality gate, corrected N/A reporting adapter, and small-validation/duplicate-aware analysis plan. Preserve all previous 44-subject and seven-unit artifacts.", "", "The old 44 are not recommended as the sole primary population. This 188-identity proposal has **MODERATE** evidence for benchmark suitability but is not yet an approved or ready final experiment.", ""]
(HERE / "recommended_final_cohort.md").write_text("\n".join(recommendation))
print("reports written", len(recommended), "recommended identities", len(repeated), "repeated groups")

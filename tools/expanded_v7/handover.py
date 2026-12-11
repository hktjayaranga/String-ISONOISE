"""Create-only approval documents from actually executed V7 checks."""
from collections import Counter
from pathlib import Path
import json
import xml.etree.ElementTree as ET

from .common import create_json, read, sha
from .prepare import ROOT, OUT, V4, V5


def text_file(name, text):
    with (OUT / name).open('x') as stream:
        stream.write(text.strip() + '\n')


def main():
    baseline = read(OUT / 'baseline_verification.json')
    source = read(OUT / 'source_recheck_200.json')
    old = read(V5 / 'exact_proposed_cohort_manifest_200.json')
    cohort = {**old, 'status': 'PROPOSED_PENDING_RESEARCHER_APPROVAL', 'provenance': 'ARCHIVE_DERIVED',
              'production_clean_evidence_ready': False,
              'preflight_field_scope': 'Inherited subject clean_evidence_* fields refer only to V4 disposable evidence'}
    create_json(OUT / 'exact_cohort_manifest_PROPOSED.json', cohort)
    params = dict(status='PROPOSED_PENDING_RESEARCHER_APPROVAL', N=30, D=22,
        predicted_set='union_suspicious', noise_rates=[.05, .10, .20], repetitions=30,
        seeds=[101 * i for i in range(1, 31)], whole_unit_timeout_seconds=900,
        c_direct_oracle_timeout_seconds=2, c_kill_grace_seconds=2,
        levenshtein_direct_oracle_timeout_seconds=2, other_quixbugs='supervised remaining whole-unit deadline',
        clean_generation_seed=17, clean_generation_timeout_seconds=600, clean_direct_oracle_timeout_seconds=2,
        analysis_bootstrap_seed=20261104, analysis_resamples=10000,
        clean_performance_exclusion=False, production_approved=False)
    create_json(OUT / 'protocol_parameters_PROPOSED.json', params)

    matrix = read(V5 / 'researcher_approval_matrix_D1_D7.json')
    evidence = {
        'D1': [V5/'exact_proposed_cohort_manifest_200.json', V5/'duplicate_content_groups_20.json', OUT/'baseline_verification.json'],
        'D2': [V4/'validated_training_heldout_split_plan_200.json', V4/'collision_identity_ledger_50.json',
               V4/'prospective_identity_amendments_before_rerun.json', OUT/'source_recheck_200.json'],
        'D3': [V4/'quix_v4_candidate_generation_freeze.json', V4/'quix_v4_candidate_label_verification.json', OUT/'quixbugs_actual_validation_recheck.json'],
        'D4': [V4/'quixbugs_resolution_report.md', OUT/'levenshtein_slow_original_cases.json', OUT/'disposable_clean_generation_checks.json'],
        'D5': [V5/'noise_alias_subjects_14.json', OUT/'disposable_30_seed_noise_verification.json'],
        'D6': [V5/'metric_edge_case_audit.json', ROOT/'docs/methodology/STRING_ISONOISE_UNCAPPED.tex', OUT/'all_new_tests_completed.xml'],
        'D7': [V4/'historical_mixed_input_independent_recheck.json', V4/'historical_protocol_conflict_report.md'],
    }
    options = {
        'D1': ['Retain 200 archive identities with content-aware sensitivity analysis', 'Defer for exact paper membership', 'Approve a separately justified smaller population'],
        'D2': ['Accept exact prospective V4 split and regenerate fresh evidence', 'Prospectively redesign and reverify the split'],
        'D3': ['Accept exact independently verified augmented IVP cases', 'Defer IVP pending different independently verified data'],
        'D4': ['Accept exact Levenshtein split and bounded two-second direct policy', 'Defer Levenshtein pending another approved policy'],
        'D5': ['Include all 14 aliases with realized-dose primary analysis', 'Restrict distinct-dose sensitivity to 186 and approve a smaller primary cohort'],
        'D6': ['Accept corrected N/A reporting, equal actual queries, no performance screening and clustered analysis', 'Revise the analysis prospectively before execution'],
        'D7': ['Keep old campaign blocked and adopt conservative source-level mixed-input interpretation for new replication claims',
               'Accept effective-original-suite interpretation with explicit historical justification', 'Defer historical eligibility and acknowledge continued block'],
    }
    decisions = []
    for item in matrix:
        decision = {
            'id': item['id'], 'scientific_question': item['exact_choice'],
            'verified_evidence': item['evidence'], 'available_options': options[item['id']],
            'recommended_option': options[item['id']][0], 'reasoning': item['recommendation'],
            'risks': item['remaining_risk'], 'required_implementation': {
                'D1': 'Cohort and configuration accounting (implemented)',
                'D2': 'Train-only mirror builder and generated-evidence leakage check (implemented)',
                'D3': 'Exact case provenance and bounded reference rechecks (executed)',
                'D4': 'Strict process-group Python oracle and clean-generation bridge (implemented and tested)',
                'D5': 'Actual mutable population, all-seed manifest replay and alias recording (implemented)',
                'D6': 'Corrected reporting, query-call recorder and content-aware summaries (implemented); production recording integration remains untested',
                'D7': 'Keep historical continuation disabled; no old record rewrite',
            }[item['id']],
            'required_data_changes': 'Fresh approved train-only clean evidence is still required; no V4 evidence is promoted.',
            'researcher_approval_status': 'PENDING_RESEARCHER_APPROVAL',
            'chosen_option': None, 'human_authorization_evidence': None,
            'blocking_conditions': ['Explicit researcher choice and exact input/protocol fingerprint approval'],
            'supporting_artifacts': [{'path': str(p), 'sha256': sha(p)} for p in evidence[item['id']]],
        }
        decisions.append(decision)
    decisions[5]['additional_pending_choices'] = {
        'parameters': params,
        'RQ1_scope': 'The 18000-unit grid measures effects on the frozen detection learner trained on G2F-derived evidence. '
                     'Full noisy interactive Grammar2Fix learning requires a separately approved online RQ1 design and is not included in this grid.',
        'exceptions': 'Strict new oracle and clean-generation bridge abort on program exceptions rather than generating FAIL labels.',
    }

    protocol = '''# Revised scientific protocol — APPROVAL DRAFT, V7

All D1–D7 choices, the cohort, data amendments, limits and analysis rules remain pending. This document authorizes no reserved-final execution and freezes nothing.

## Population and protected history

Propose the exact 200 identities in exact_cohort_manifest_PROPOSED.json: 81 Codeflaws, 80 Syllables, 35 Checksum and four QuixBugs. This is archive-derived. Of these, 39 have verified and 161 possible original-paper membership. Do not claim the paper's exact 329. There are 132 exact source/reference/suite configurations, 20 repeated groups containing 88 identities, and 68 identities beyond one per configuration. Retain all archive identities; model performance is never an eligibility gate. Keep the old 44-subject study and seven published units separate; the old continuation stays blocked under D7.

## Split and fresh evidence

D2 approves the exact V4 validated_training_heldout_split_plan_200.json, currently SHA-256 7d2c843802b4fd8308f9b3821dbacacdcd09ca35ec593d18dd667e5066bf5383. It includes the 137 identity-only removals across 50 Codeflaws subjects, seven IntroClass amendments, original-data augmentation and LCS seed substitution. D3 covers the exact parenthesization generated cases. D4 covers the train-only Levenshtein exclusions and disjoint held-out case 2 plus generated PASS. Validate raw inputs, typed string components, reference expectations and round-trip serialization. Every held-out case stays absent from training, mutations and learner selection. If fresh generated evidence collides, stop preparation and seek a prospective amendment; do not filter held-outs after performance inspection.

Generate one fresh clean artifact per subject only after the exact D1–D7 choices and input bindings are approved. Proposed clean seed is 17, whole clean-generation bound 600 seconds, and direct-oracle bound two seconds. These are separately pending choices, not an inference from the 60-second disposable checks. No minimum training size of 30 applies: N counts neighbour mutation trials per target. Record training labels, mutable counts, trusted f/fmin protection, learning-stage provenance, query counts, source/build identities, generation limits and completed receipt. Record clean learner quality diagnostically without screening subjects. Disposable evidence is never promoted.

## Parameters and paired unit

Propose N=30, D=22, suspicion strictly >22, union_suspicious prediction set, unchanged mutation semantics and uncapped correction. One unit is one subject, requested rate and indexed seed, with NC/RND/SISON/FULL paired within that unit. There are three requests 0.05, 0.10, 0.20 and 30 base seeds 101*i for i=1..30, not a seed-by-repetition Cartesian product. Conditional count: 200*3*30=18000. One fixed clean evidence artifact per subject is shared across the 30 noise/algorithm repetitions.

Use existing derive_seed streams for noise, sison and random. Save each exact corruption manifest. Corrupt max(1, round(rate*mutable_count)) inputs with existing round-to-even semantics; protect trusted seeds and record actual flips, actual mutable population and realized fractions over mutable/all training inputs. All four conditions start from the same corrupted data. FULL restores clean labels as an upper bound. RND makes exactly the actual completed distinct trusted queries made by SISON, including zero; independent call logs must match counters. No fixed correction query cap is introduced.

## Execution outcomes

Propose 900 seconds for the entire supervised unit, two seconds per direct C execution and two seconds kill grace. For Levenshtein propose two seconds per direct Python implementation; other QuixBugs calls may use the finite remaining supervised unit deadline. The new strict adapter supports both and retains exceptions, crashes, transport errors and timeouts as unlabelled outcomes. Never convert them into semantic FAIL. This is a prospective oracle policy requiring D4/D6 approval. Any fresh clean run failing this policy stops with evidence; the proposed 200 is not an assertion that every future run will complete.

## Reporting and scientific claims

Use tools/expanded_v7/metrics.py on saved actual predictions, corruption identities and distinct reference-labelled held-outs. Compute precision TP/(TP+FP) when its denominator is positive; recall TP/(TP+FN) when truth support exists; and F1 2TP/(2TP+FP+FN) when positive truth support exists. With positive truth but no positive predictions, precision is N/A, recall=0 and F1=0. With no truth support, recall and study F1 are N/A. Encode N/A as null plus a reason, preserve confusion counts and never map incomplete units to measured zero. Zero query count is measured 0, while query yield is N/A. Preserve raw historical metrics unchanged.

RQ1: this fixed-evidence grid can quantify noisy-label effects on the detection learner using Grammar2Fix-derived evidence. It does not by itself evaluate the complete interactive Grammar2Fix oracle. A full online RQ1 experiment needs a separate approved design and grid; the existing experiment/rq1.py path is not invoked here. RQ2 uses noisy-label detection precision/recall/F1 against actual flips. RQ3 compares RND and SISON at equal actual trusted-query budgets and reports zero-query yield as N/A. RQ4 compares held-out recovery Fail-F1 across all four conditions using the frozen detection learner. FULL has an information advantage and is not query matched.

Primary dose reporting uses actual_flips/mutable_count. Within subject and repetition, collapse nominal settings with identical realized intensity before averaging distinct doses; report requested-rate and distinct-dose sensitivity analyses. Recompute aliases on the actual production evidence and all 30 seeds. Fourteen v4 aliases and the 186-subject sensitivity count are preflight facts only.

Average repetitions within subject; report each family and an equal-family overall summary, with denominators and failure counts. Report a separate 132-configuration-aware sensitivity, recomputing the exact grouping from actual approved sources. Use paired differences from the same unit. Cluster bootstrap configurations within family, retaining every repeated unit and duplicate identity together, 10000 resamples with proposed analysis seed 20261104. This interval is conditional on fixed validation inputs and the chosen seed schedule. QuixBugs has only four clusters; mark intervals unstable. Report descriptive within-subject seed variation. No individual prediction or repeated seed is an independent program. The 119 validation sets with three/four inputs estimate performance only on those fixed curated cases, not the original unmodified distribution. Report N/A and incomplete outcomes explicitly; completed-pair estimates must disclose attrition and possible failure-related bias.

## Approval and future gate

Use researcher_approval_record_DRAFT.json as an unsigned pending template. Explicit human authorization evidence and exact cohort, split, protocol and parameter fingerprints are required before production candidate building. Newly generated candidate evidence needs a separate content audit and dataset binding before protocol freeze. The independent readiness checker must remain blocked while production provenance, approved fingerprints, execution recording and runtime test bindings are absent. A later separate final execution authorization is required. Nothing in this package can resume the historical blocked campaign.
'''
    text_file('revised_scientific_protocol_APPROVAL_DRAFT.md', protocol)
    bindings = {}
    for name, path in [('cohort', OUT/'exact_cohort_manifest_PROPOSED.json'),
                       ('split', V4/'validated_training_heldout_split_plan_200.json'),
                       ('protocol', OUT/'revised_scientific_protocol_APPROVAL_DRAFT.md'),
                       ('parameters', OUT/'protocol_parameters_PROPOSED.json')]:
        bindings[name] = {'path': str(path), 'sha256': sha(path), 'approval_status': 'PENDING_RESEARCHER_APPROVAL'}
    approvals = {'schema_version': 7, 'status': 'DRAFT_UNSIGNED_PENDING_RESEARCHER_APPROVAL',
                 'researcher_identity': None, 'approval_timestamp': None, 'signature': None,
                 'decisions': decisions, 'bindings': bindings, 'final_execution_authorized': False}
    create_json(OUT/'researcher_approval_record_DRAFT.json', approvals)
    text_file('researcher_decisions_D1_D7_PENDING.md', '# D1–D7 — all pending\n\n' + '\n\n'.join(
        f"## {d['id']}\n\nQuestion: {d['scientific_question']}\n\nVerified evidence: {d['verified_evidence']}\n\n"
        f"Options: {'; '.join(d['available_options'])}.\n\nRecommended: {d['recommended_option']}. {d['reasoning']}\n\n"
        f"Risk: {d['risks']}\n\nImplementation: {d['required_implementation']}.\n\n"
        'Approval would authorize prospective preparation under the chosen policy; it would not authorize final units. '
        'Exact supporting paths and hashes are in researcher_approval_record_DRAFT.json.' for d in decisions)
        + '\n\nD6 also requires explicit approval of the narrowed RQ1 wording or a separate online RQ1 study, '
          '600-second clean-generation bound, strict unlabelled-exception policy, and the exact parameter fingerprint.')

    xml = ET.parse(OUT/'all_new_tests_completed.xml')
    cases = xml.findall('.//testcase')
    if not cases or any(x.find('failure') is not None or x.find('error') is not None for x in cases):
        raise ValueError('New test results do not establish a passing run')
    metric_cases = [x.attrib['name'] for x in cases if any(k in x.attrib['name'] for k in
        ('metric', 'counts', 'query', 'recovery', 'incomplete', 'observation'))]
    create_json(OUT/'metric_adapter_test_report.json', {
        'status': 'PASS', 'scope': 'DETERMINISTIC_DISPOSABLE_FIXTURES',
        'junit_path': str(OUT/'all_new_tests_completed.xml'), 'junit_sha256': sha(OUT/'all_new_tests_completed.xml'),
        'all_new_tests_passed': len(cases), 'metric_related_cases': metric_cases,
        'legacy_metric_files_modified': False})
    quix = read(OUT/'quixbugs_actual_validation_recheck.json')
    slow = read(OUT/'levenshtein_slow_original_cases.json')
    create_json(OUT/'quixbugs_timeout_test_report.json', {
        'status': 'PASS' if quix['status'] == 'PASS' else 'FAIL',
        'actual_seed_validation_cases': len(quix['cases']), 'repetitions_per_case': 2,
        'actual_probe_report': str(OUT/'quixbugs_actual_validation_recheck.json'),
        'slow_case_outcomes': [{'index': x['original_index'], 'statuses': [r['status'] for r in x['runs']]}
                               for x in slow['cases']],
        'timeout_never_labelled': all(r['label'] is None for x in slow['cases'] for r in x['runs'] if r['status'] != 'LABELLED'),
        'synthetic_coverage': ['normal', 'slow', 'timeout', 'exception', 'crash', 'descendant cleanup', 'repeated labels', 'multi-string tuple', 'shared deadline'],
        'junit_sha256': sha(OUT/'all_new_tests_completed.xml'), 'policy_approved': False})

    inspected = [ROOT/'src/string_isonoise'/p for p in [
        'cli.py', 'core/algorithm.py', 'core/disagreement.py', 'core/detection_oracle.py',
        'oracle/trusted_oracle.py', 'oracle/c_trusted_oracle.py', 'grammar2fix/baseline.py',
        'grammar2fix/baseline_worker.py', 'grammar2fix/evidence_loader.py', 'grammar2fix/query_recorder.py',
        'grammar2fix/serialization.py', 'experiment/runner.py', 'experiment/rq1.py',
        'experiment/noise_injection.py', 'experiment/random_relabelling.py',
        'evaluation/detection_metrics.py', 'evaluation/recovery_metrics.py', 'evaluation/query_metrics.py']]
    inspected += [ROOT/'docs/methodology/STRING_ISONOISE_UNCAPPED.tex',
        Path('/home/thilina-jayaranga/Documents/ISONOISE/Experiments/ISONOISE.py'),
        Path('/home/thilina-jayaranga/Documents/ISONOISE/README.md'),
        Path('/home/thilina-jayaranga/Documents/grammar2fix/README.md'),
        V5/'metric_definitions_and_undefinedness.md', V5/'metric_edge_case_audit.json',
        V5/'researcher_approval_matrix_D1_D7.json', V5/'revised_final_scientific_protocol_DRAFT.md']
    create_json(OUT/'source_provenance.json', [{'path': str(p), 'sha256': sha(p)} for p in inspected])
    text_file('source_verification_report.md', f'''# Verified starting evidence

The new directory uses V7 because assessments/benchmark-suitability-comparison-v6-20261104 already existed. Read-only checks preceded implementation; baseline_verification.json records the result and protected_before.json fingerprints {baseline['protected_files']} existing files.

Independently verified: 200 unique V5 identities; family counts 81/80/35/4; 132 exact triples; 20 repeated groups with 88 identities and 68 excess; 400 source/reference files; all original suites; all 200 V4 evidence files and source/split identities. Each proposed validation set has both classes and no duplicated within-subject input. There is no overlap with actual V4 clean training, including generated inputs. The 50-case collision ledger has exactly 137 removals. Split-generation source uses input identities/class support rather than model scores. This code/provenance review cannot authenticate the original creation time of every past record; no model-outcome-based selector was found in the inspected split-generation path.

V1/V2 reports were read as historical feasibility evidence; V3 splits and preservation records supply lineage; no earlier eligibility decision was reused as a new screen. Exact original-paper membership is still only 39 verified/161 possible among these 200. The original project proposal was not independently located under a verified filename; the inspected local method source is docs/methodology/STRING_ISONOISE_UNCAPPED.tex, an authorized methodology revision. Original local ISONOISE and Grammar2Fix READMEs and ISONOISE.py were inspected; hashes are in source_provenance.json.

Actual entry points: src/string_isonoise/cli.py dispatches evidence export, _unit, and RQ1; experiment/runner.py execute_unit computes the four conditions. New V7 tools do not call execute_unit or launch reserved-final workers. Grammar2Fix export_evidence and evidence_loader are the actual clean workflow. N=30 is per-target mutation trials; D=22 means score strictly greater than 22. The old runner has a clean-F1 gate and historical final gates bind the old 44 identities, so it cannot be used unchanged for this new cohort.

Contradictions resolved in new components: legacy metric helpers map some undefined values to 0.0; the legacy Python oracle maps program exceptions to FAIL. V7 reporting and strict Python execution preserve N/A and unlabelled execution outcomes without editing those files. The four-condition recovery path trains the frozen detection learner, not the complete interactive Grammar2Fix oracle. A full RQ1 claim therefore needs a separate online design or explicitly narrower wording under D6.

Historical protected namespaces include results/stage5/g2f600/revised-reserved-final* and every V1–V5 assessment directory. Seven original unit inventories and 98 files match expected hashes. The disputed mixed-input subject stays outside the proposed 200 and the old campaign remains blocked. See protected_after_verification.json for the final byte-level preservation check.

Actual inspected paths/hashes: source_provenance.json. Probe details: source_recheck_200.json, quixbugs_actual_validation_recheck.json, levenshtein_slow_original_cases.json. No new comparative scientific outcomes were inspected.
''')
    text_file('production_evidence_preparation_report.md', '''# Production evidence preparation

Tooling: tools/expanded_v7/packaging.py prepares create-only train-only mirrors and verifies original source/raw input identities, indexed Python cases, labels, protected FAIL, no overlap, two validation classes and invertible tuple serialization. verify_mirror inspects actual supplied files and hashes rather than accepting a success flag. validate_generated_evidence reloads Grammar2Fix provenance and fingerprints and checks all generated inputs against held-outs. It never gates on clean prediction F1.

All 200 source mirrors were built and verified under disposable_train_only_mirrors; provisional_package_manifests_200.json is explicitly disposable and not approved. Fresh non-final generation completed for Codeflaws 113-A-bug-683826-683913 (57 training / 56 mutable) and QuixBugs is_valid_parenthesization (30 / 28), with seed 17, whole bound 60 seconds and direct bound two seconds. These checks test the workflow; their measurements are not final results. Read disposable_clean_generation_checks.json.

The Python bridge clean_worker.py injects the strict oracle inside an isolated worker process running the unchanged baseline_worker instrumentation. Parent/child process supervision and source receipts are recorded. Exceptions abort as unlabelled, so new production evidence may differ from legacy evidence or fail; no success is presumed for the remaining 198 fresh runs. C compilation and execution reuse the existing historical flags and bounded adapter without source rewriting.

production.prepare_candidates and generate_candidates require all seven explicit approvals and exact cohort/split/protocol bindings before creating output. Fresh clean generation also requires the exact approved parameter fingerprint. The functions construct candidates only; they cannot approve or freeze data. Production generation was not attempted. After approved generation, independently verify all 200 evidence artifacts, reference labels, actual mutable counts, 30-seed noise feasibility and candidate dataset fingerprints before protocol freeze. Any failure stops or remains an explicit failed candidate; no subject replacement or silent population reduction is allowed.
''')
    text_file('analysis_specification.md', '''# Prospective analysis specification — pending D6

One experimental unit is subject × requested rate × indexed seed; four conditions share its clean evidence, corruption and validation inputs. Repetitions quantify stochastic variation on fixed data; they are not independent programs or new validation samples. Report completion/failure counts per condition and reason, defined/N/A support, per-subject paired contrasts, family summaries and an equal-family aggregate. Missing outcomes produce no score; completed-pair analyses disclose attrition and possible bias. No performance-based population replacement is allowed.

Primary dose reporting groups by actual flips divided by actual mutable count. Same-intensity nominal settings within a subject/seed are averaged before per-dose and per-subject summaries. Requested-rate summaries and the current 186-subject distinct-dose set are sensitivity views, recalculated for fresh production evidence. Never infer three doses from three request labels.

Primary archive-identity weighting retains 200 subjects with duplicate content explicitly disclosed. Sensitivity first averages within exact buggy/golden/suite hash configurations and weights configurations equally within family. Cluster uncertainty resamples configurations within family, carrying all identities, doses and seeds together; use 10000 resamples and proposed seed 20261104. This is conditional on the observed seed schedule and curated fixed validation sets. Report seed variation descriptively. QuixBugs has only four clusters and 119 proposed subjects have only three/four validation inputs; no population-wide test-distribution inference follows from them.

Confirmatory endpoints after approval: detection against actual flipped identities (RQ2), query-matched SISON/RND and explicit query yield (RQ3), fixed detection-learner held-out recovery Fail-F1 (RQ4), plus descriptive noisy-versus-clean surrogate degradation. Full noisy interactive Grammar2Fix learning (RQ1 as originally worded) is outside this 18000-unit grid and needs a separately approved design. Do not present surrogate recovery as complete Grammar2Fix recovery. Exploratory extensions must be labelled and cannot drive validation or subject selection.

Implemented functions: tools/expanded_v7/analysis.py; tested on synthetic paired outcomes only. No bootstrap interval or comparative score was computed from real final units.
''')
    newfiles = sorted((ROOT/'tools/expanded_v7').glob('*.py')) + [ROOT/'tests/unit/test_expanded_v7.py']
    create_json(OUT/'implementation_manifest.json', [{'path': str(p), 'sha256': sha(p)} for p in newfiles])
    text_file('implementation_changes.md', '# Implementation changes\n\nOnly new versioned tools, one new test file and this V7 output directory were written. Existing src/, algorithms, V1–V5 and historical final records were not edited. Pre-existing git modifications were preserved.\n\n' + '\n'.join(
        '- ' + str(p.relative_to(ROOT)) for p in newfiles) + '''

metrics.py reconstructs metrics and paired-condition invariants; bounded_quix.py and quix_worker.py contain Python calls and process-group cleanup; clean_export.py/clean_worker.py provide an isolated strict clean-learning bridge; packaging.py verifies train-only mirrors and generated evidence; noise.py replays existing manifests; query_recording.py independently counts actual calls; analysis.py summarizes repeated/configuration-dependent outcomes; approval.py and production.py gate candidate preparation; readiness.py independently inspects source/data inputs and blocks absent governance/production records. prepare.py contains non-final verification commands, not final experiment commands.

The compatibility boundary is opt-in: legacy entry points and their exception/metric semantics remain byte-identical. Strict exception handling is a prospective policy awaiting D4/D6. Production runtime recording integration has not been exercised on real final units and remains NOT_TESTED. Full production coverage was not generated. No commit or push was made.

Relevant existing regressions: 61 passed. New deterministic metric, bounded execution, packaging, query, noise, analysis and gate tests are recorded in all_new_tests_completed.xml. Early/new intermediate runs remain in command_logs. Optional Ruff lint was NOT_TESTED because .venv/bin/ruff is absent. An initial read-only schema inspection used .keys() on a list and exited 1; the schema was then read correctly. Neither diagnostic changed evidence.
''')
    text_file('README.md', '''# Expanded experiment preparation V7

Status: technically prepared for researcher review; BLOCKED_PENDING_APPROVAL for production/final use. All seven decisions remain pending. The exact 200-subject archive-derived proposal and conditional 18000-unit grid are retained; no final experiment has run.

Start with researcher_decisions_D1_D7_PENDING.md, researcher_approval_record_DRAFT.json and revised_scientific_protocol_APPROVAL_DRAFT.md. Evidence and tests are in source_verification_report.md, metric_adapter_test_report.json, quixbugs_timeout_test_report.json, production_evidence_preparation_report.md and expanded_execution_readiness_report.json. Exact commands and logs are in verification_commands.md and commands_executed.jsonl.

Safe next actions now: inspect pending documents, rerun fixture tests and read-only checks. Do not rerun create-only mirror/probe commands into existing directories. Approve exact policies and fingerprints before candidate production generation; audit new candidate data before freezing anything. A separate explicit authorization is required for final unit execution. No tool here resumes the historical blocked campaign.
''')
    text_file('final_researcher_action_required.md', '''# Exact researcher action required

Record an explicit choice for each D1–D7 using the pending record and supporting hashes. Recommended: retain the archive-derived 200 and configuration sensitivity; accept the exact prospective split; accept the independently checked parenthesization cases; accept the exact Levenshtein split and two-second direct limit; retain aliases with realized-dose reporting; accept corrected N/A reporting, actual query matching and clustered fixed-set analysis; keep the old mixed-input campaign blocked and state its historical interpretation separately.

D6 also needs explicit choices for N=30/D=22, union_suspicious, base seeds 101..3030, one clean artifact per subject, clean seed 17 and proposed clean bound 600 seconds, unit bound 900 seconds, C two-second limit/grace, Python exception policy, bootstrap settings, and narrowed RQ1 wording or a separately designed online RQ1 study. These remain pending in protocol_parameters_PROPOSED.json and the approval record. No signature/timestamp has been fabricated.

After explicit input/policy approval, the next safe action is fresh candidate production clean generation using the gated production tooling, followed by independent verification of all 200 outcomes, reference-label provenance, no leakage, actual mutable counts, all-seed noise manifests and dataset hashes. A failure requires an explicit prospective amendment, not outcome-driven replacement. Bind the resulting package and execution/reporting code to an approved protocol before a separate final execution request.

Current blockers: seven approvals; no approved production clean dataset; production runtime recording/end-to-end gate evidence is untested; no approved candidate dataset fingerprints; no final protocol approval or execution authorization; full online RQ1 is not covered by the current grid. Python/C disposable bridges and metric/reporting tests passed, but that does not certify all 200 future production generations. The old 44-subject continuation remains blocked independently, with its seven units preserved.
''')
    commands = [json.loads(x) for x in (OUT/'commands_executed.jsonl').read_text().splitlines()]
    text_file('verification_commands.md', '# Commands actually executed\n\nAll commands below ran from ' + str(ROOT) + '. Each wrapper sets PYTHONDONTWRITEBYTECODE=1 and records full output.\n\n' + '\n\n'.join(
        f"`{' '.join(c['argv'])}`\n\nExit {c['exit_status']}; log: {c['log']}" for c in commands)
        + '''

Initial read-only discovery inspected AGENTS.md candidates, pyproject.toml, actual V1–V5 records, implementation sources, tests, original local repositories and git status. The preimplementation hash snapshot was created by an inline Python command and is recorded as protected_before.json plus baseline_verification.json. That inline command exited 0. An initial list-versus-dict schema read exited 1; it was corrected without writes. Optional command `test -x .venv/bin/ruff && .venv/bin/ruff check tools/expanded_v7 tests/unit/test_expanded_v7.py` exited 1 at the missing-executable check; Ruff was not run.

Reproduction: the pytest commands are safe to repeat with a fresh XML/log name. Create-only mirror, noise, probe and handover commands reject existing output files; choose a new versioned namespace for a complete rerun. No command invokes a reserved-final unit. Future candidate production functions require real pending decisions to be resolved and exact approval bindings. Do not fabricate approvals to make a checker pass.
''')
    print('Created pending approval/protocol documents and test reports; no approvals or final execution.')


if __name__ == '__main__':
    main()

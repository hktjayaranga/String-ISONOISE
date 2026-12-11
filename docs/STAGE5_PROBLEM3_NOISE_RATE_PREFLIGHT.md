# Stage 5 Problem 3 — Noise-rate preflight

## 1. Investigation summary

The frozen development plan contains 12 subjects and 12 distinct evidence runs. 5 subjects have requested rates that plan the same number of flips. These are planning and saved-manifest facts, not results from a revised pilot.

## 2. Existing implementation

`load_training` verifies the bound clean Grammar2Fix evidence without querying validation labels (`runner.py:128–168`; `evidence_loader.py:17–54`). `general_inputs` removes the trusted initial failing input and every input serializing to `fmin` (`trusted_set.py:7–20`). `plan_noise` requests `max(1, round(rate × eligible_count))` flips, using Python's ties-to-even `round`, then samples distinct eligible inputs with the derived noise seed (`noise_injection.py:8–20`). An empty eligible pool raises `InfeasibleNoise`. The official noise denominator is the eligible pool; full-training-set fractions below are supplementary. The runner derives the seed from experiment seed, the `noise` stream name, evidence digest and requested rate, and uses a manifest identity without N or D (`runner.py:228–250`; `randomness.py:7–9`). Saved manifests were validated read-only against those identities, hashes, label changes and seeded selections.

## 3. Development subject inventory

| ID | Subject | Benchmark | Evidence run | Training size | Eligible | Excluded |
|---|---|---|---|---:|---:|---:|
| S01 | `codeflaws:281-A-bug-18132658-18132720` | Codeflaws | stage4-seed-17 | 28 | 26 | 2 |
| S02 | `codeflaws:41-C-bug-10643130-10643148` | Codeflaws | stage4-seed-17 | 191 | 189 | 2 |
| S03 | `introclass:checksum/08c7ea4ac39aa6a5ab206393bb4412de9d2c365ecdda9c1b391be963c1811014ed23d2722d7433b8e8a95305eee314d39da4950f31e01f9147f90af91a5c433a/010` | IntroClass | stage4-seed-17 | 6 | 4 | 2 |
| S04 | `introclass:checksum/08c7ea4ac39aa6a5ab206393bb4412de9d2c365ecdda9c1b391be963c1811014ed23d2722d7433b8e8a95305eee314d39da4950f31e01f9147f90af91a5c433a/011` | IntroClass | stage4-seed-17 | 6 | 4 | 2 |
| S05 | `introclass:checksum/08c7ea4ac39aa6a5ab206393bb4412de9d2c365ecdda9c1b391be963c1811014ed23d2722d7433b8e8a95305eee314d39da4950f31e01f9147f90af91a5c433a/013` | IntroClass | stage4-seed-17 | 6 | 4 | 2 |
| S06 | `introclass:checksum/d5cc7acaad4f01271abd8e5e7aecd52ad0fd82b2ea0c14dec8df934c2339b522dd2ed9549605a6405048bcbd89256e7ec818001899fecaa1ec147265783608f9/001` | IntroClass | stage4-seed-17 | 6 | 4 | 2 |
| S07 | `introclass:checksum/d5cc7acaad4f01271abd8e5e7aecd52ad0fd82b2ea0c14dec8df934c2339b522dd2ed9549605a6405048bcbd89256e7ec818001899fecaa1ec147265783608f9/002` | IntroClass | stage4-seed-17 | 6 | 4 | 2 |
| S08 | `introclass:syllables/0cea42f9680f35f5a84c724c396d4d588b65c303453f9585562f2e2af8db74f5096a83a70b17c5126538222b111a0795a34e9fb6db95d62d771d01592abe3ff6/000` | IntroClass | stage4-seed-17 | 25 | 23 | 2 |
| S09 | `introclass:syllables/0cea42f9680f35f5a84c724c396d4d588b65c303453f9585562f2e2af8db74f5096a83a70b17c5126538222b111a0795a34e9fb6db95d62d771d01592abe3ff6/001` | IntroClass | stage4-seed-17 | 25 | 23 | 2 |
| S10 | `introclass:syllables/0cea42f9680f35f5a84c724c396d4d588b65c303453f9585562f2e2af8db74f5096a83a70b17c5126538222b111a0795a34e9fb6db95d62d771d01592abe3ff6/002` | IntroClass | stage4-seed-17 | 25 | 23 | 2 |
| S11 | `quixbugs:lcs_length` | QuixBugs | stage4-seed-17 | 167 | 165 | 2 |
| S12 | `quixbugs:longest_common_subsequence` | QuixBugs | stage4-seed-17 | 104 | 102 | 2 |

Each exclusion count is decomposed in the JSON report into the initial failing input and other inputs serializing to `fmin`. Evidence paths and SHA-256 fingerprints are also in JSON.

## 4. Detailed noise-rate calculations

| Subject | Run | Requested | Eligible | Ideal flips | Planned flips | Projected realized | Observed flips | Observed rate | Full-set projected |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| S01 | stage4-seed-17 | 5.00% | 26 | 1.30 | 1 | 3.85% | 1 (3/3 saved manifests) | 3.85% | 3.57% |
| S01 | stage4-seed-17 | 10.00% | 26 | 2.60 | 3 | 11.54% | 3 (3/3 saved manifests) | 11.54% | 10.71% |
| S01 | stage4-seed-17 | 20.00% | 26 | 5.20 | 5 | 19.23% | 5 (3/3 saved manifests) | 19.23% | 17.86% |
| S02 | stage4-seed-17 | 5.00% | 189 | 9.45 | 9 | 4.76% | 9 (3/3 saved manifests) | 4.76% | 4.71% |
| S02 | stage4-seed-17 | 10.00% | 189 | 18.90 | 19 | 10.05% | 19 (3/3 saved manifests) | 10.05% | 9.95% |
| S02 | stage4-seed-17 | 20.00% | 189 | 37.80 | 38 | 20.11% | 38 (3/3 saved manifests) | 20.11% | 19.90% |
| S03 | stage4-seed-17 | 5.00% | 4 | 0.20 | 1 | 25.00% | 1 (3/3 saved manifests) | 25.00% | 16.67% |
| S03 | stage4-seed-17 | 10.00% | 4 | 0.40 | 1 | 25.00% | 1 (3/3 saved manifests) | 25.00% | 16.67% |
| S03 | stage4-seed-17 | 20.00% | 4 | 0.80 | 1 | 25.00% | 1 (3/3 saved manifests) | 25.00% | 16.67% |
| S04 | stage4-seed-17 | 5.00% | 4 | 0.20 | 1 | 25.00% | 1 (3/3 saved manifests) | 25.00% | 16.67% |
| S04 | stage4-seed-17 | 10.00% | 4 | 0.40 | 1 | 25.00% | 1 (3/3 saved manifests) | 25.00% | 16.67% |
| S04 | stage4-seed-17 | 20.00% | 4 | 0.80 | 1 | 25.00% | 1 (3/3 saved manifests) | 25.00% | 16.67% |
| S05 | stage4-seed-17 | 5.00% | 4 | 0.20 | 1 | 25.00% | 1 (3/3 saved manifests) | 25.00% | 16.67% |
| S05 | stage4-seed-17 | 10.00% | 4 | 0.40 | 1 | 25.00% | 1 (3/3 saved manifests) | 25.00% | 16.67% |
| S05 | stage4-seed-17 | 20.00% | 4 | 0.80 | 1 | 25.00% | 1 (3/3 saved manifests) | 25.00% | 16.67% |
| S06 | stage4-seed-17 | 5.00% | 4 | 0.20 | 1 | 25.00% | 1 (3/3 saved manifests) | 25.00% | 16.67% |
| S06 | stage4-seed-17 | 10.00% | 4 | 0.40 | 1 | 25.00% | 1 (3/3 saved manifests) | 25.00% | 16.67% |
| S06 | stage4-seed-17 | 20.00% | 4 | 0.80 | 1 | 25.00% | 1 (3/3 saved manifests) | 25.00% | 16.67% |
| S07 | stage4-seed-17 | 5.00% | 4 | 0.20 | 1 | 25.00% | 1 (3/3 saved manifests) | 25.00% | 16.67% |
| S07 | stage4-seed-17 | 10.00% | 4 | 0.40 | 1 | 25.00% | 1 (3/3 saved manifests) | 25.00% | 16.67% |
| S07 | stage4-seed-17 | 20.00% | 4 | 0.80 | 1 | 25.00% | 1 (3/3 saved manifests) | 25.00% | 16.67% |
| S08 | stage4-seed-17 | 5.00% | 23 | 1.15 | 1 | 4.35% | 1 (3/3 saved manifests) | 4.35% | 4.00% |
| S08 | stage4-seed-17 | 10.00% | 23 | 2.30 | 2 | 8.70% | 2 (3/3 saved manifests) | 8.70% | 8.00% |
| S08 | stage4-seed-17 | 20.00% | 23 | 4.60 | 5 | 21.74% | 5 (3/3 saved manifests) | 21.74% | 20.00% |
| S09 | stage4-seed-17 | 5.00% | 23 | 1.15 | 1 | 4.35% | 1 (3/3 saved manifests) | 4.35% | 4.00% |
| S09 | stage4-seed-17 | 10.00% | 23 | 2.30 | 2 | 8.70% | 2 (3/3 saved manifests) | 8.70% | 8.00% |
| S09 | stage4-seed-17 | 20.00% | 23 | 4.60 | 5 | 21.74% | 5 (3/3 saved manifests) | 21.74% | 20.00% |
| S10 | stage4-seed-17 | 5.00% | 23 | 1.15 | 1 | 4.35% | 1 (3/3 saved manifests) | 4.35% | 4.00% |
| S10 | stage4-seed-17 | 10.00% | 23 | 2.30 | 2 | 8.70% | 2 (3/3 saved manifests) | 8.70% | 8.00% |
| S10 | stage4-seed-17 | 20.00% | 23 | 4.60 | 5 | 21.74% | 5 (3/3 saved manifests) | 21.74% | 20.00% |
| S11 | stage4-seed-17 | 5.00% | 165 | 8.25 | 8 | 4.85% | 8 (3/3 saved manifests) | 4.85% | 4.79% |
| S11 | stage4-seed-17 | 10.00% | 165 | 16.50 | 16 | 9.70% | 16 (3/3 saved manifests) | 9.70% | 9.58% |
| S11 | stage4-seed-17 | 20.00% | 165 | 33.00 | 33 | 20.00% | 33 (3/3 saved manifests) | 20.00% | 19.76% |
| S12 | stage4-seed-17 | 5.00% | 102 | 5.10 | 5 | 4.90% | 5 (3/3 saved manifests) | 4.90% | 4.81% |
| S12 | stage4-seed-17 | 10.00% | 102 | 10.20 | 10 | 9.80% | 10 (3/3 saved manifests) | 9.80% | 9.62% |
| S12 | stage4-seed-17 | 20.00% | 102 | 20.40 | 20 | 19.61% | 20 (3/3 saved manifests) | 19.61% | 19.23% |

Observed columns describe only verified saved historical preparation manifests. They do not claim a revised experimental unit completed.

## 5. Noise-rate collisions

5 subjects and 5 distinct evidence runs have collisions; there are 15 pairwise rate collisions.

| Subject | Requested rates | Planned flips | Same selected inputs across seeds 101/202/303? |
|---|---|---:|---|
| S03 | 5.00% and 10.00% | 1 | 101: no, 202: yes, 303: no |
| S03 | 5.00% and 20.00% | 1 | 101: yes, 202: yes, 303: no |
| S03 | 10.00% and 20.00% | 1 | 101: no, 202: yes, 303: no |
| S04 | 5.00% and 10.00% | 1 | 101: no, 202: yes, 303: no |
| S04 | 5.00% and 20.00% | 1 | 101: yes, 202: yes, 303: no |
| S04 | 10.00% and 20.00% | 1 | 101: no, 202: yes, 303: no |
| S05 | 5.00% and 10.00% | 1 | 101: no, 202: yes, 303: no |
| S05 | 5.00% and 20.00% | 1 | 101: yes, 202: yes, 303: no |
| S05 | 10.00% and 20.00% | 1 | 101: no, 202: yes, 303: no |
| S06 | 5.00% and 10.00% | 1 | 101: no, 202: yes, 303: no |
| S06 | 5.00% and 20.00% | 1 | 101: yes, 202: yes, 303: no |
| S06 | 10.00% and 20.00% | 1 | 101: no, 202: yes, 303: no |
| S07 | 5.00% and 10.00% | 1 | 101: no, 202: yes, 303: no |
| S07 | 5.00% and 20.00% | 1 | 101: yes, 202: yes, 303: no |
| S07 | 10.00% and 20.00% | 1 | 101: no, 202: yes, 303: no |

Equal flip counts imply equal eligible-pool percentages for the same evidence run. Across verified rate-pair/seed comparisons, 20 selected input sets match and 25 differ. Equal counts do not imply identical flipped inputs or identical experimental conditions.

## 6. Difference between requested and realized noise

| Subject | Requested | Projected realized | Absolute difference (percentage points) |
|---|---:|---:|---:|
| S01 | 5.00% | 3.85% | 1.15 |
| S01 | 10.00% | 11.54% | 1.54 |
| S01 | 20.00% | 19.23% | 0.77 |
| S02 | 5.00% | 4.76% | 0.24 |
| S02 | 10.00% | 10.05% | 0.05 |
| S02 | 20.00% | 20.11% | 0.11 |
| S03 | 5.00% | 25.00% | 20.00 |
| S03 | 10.00% | 25.00% | 15.00 |
| S03 | 20.00% | 25.00% | 5.00 |
| S04 | 5.00% | 25.00% | 20.00 |
| S04 | 10.00% | 25.00% | 15.00 |
| S04 | 20.00% | 25.00% | 5.00 |
| S05 | 5.00% | 25.00% | 20.00 |
| S05 | 10.00% | 25.00% | 15.00 |
| S05 | 20.00% | 25.00% | 5.00 |
| S06 | 5.00% | 25.00% | 20.00 |
| S06 | 10.00% | 25.00% | 15.00 |
| S06 | 20.00% | 25.00% | 5.00 |
| S07 | 5.00% | 25.00% | 20.00 |
| S07 | 10.00% | 25.00% | 15.00 |
| S07 | 20.00% | 25.00% | 5.00 |
| S08 | 5.00% | 4.35% | 0.65 |
| S08 | 10.00% | 8.70% | 1.30 |
| S08 | 20.00% | 21.74% | 1.74 |
| S09 | 5.00% | 4.35% | 0.65 |
| S09 | 10.00% | 8.70% | 1.30 |
| S09 | 20.00% | 21.74% | 1.74 |
| S10 | 5.00% | 4.35% | 0.65 |
| S10 | 10.00% | 8.70% | 1.30 |
| S10 | 20.00% | 21.74% | 1.74 |
| S11 | 5.00% | 4.85% | 0.15 |
| S11 | 10.00% | 9.70% | 0.30 |
| S11 | 20.00% | 20.00% | 0.00 |
| S12 | 5.00% | 4.90% | 0.10 |
| S12 | 10.00% | 9.80% | 0.20 |
| S12 | 20.00% | 19.61% | 0.39 |

Largest discrepancy: 20.00 percentage points, at S03 (5.00% requested), S04 (5.00% requested), S05 (5.00% requested), S06 (5.00% requested), S07 (5.00% requested). No acceptable-error threshold is assumed.

## 7. Seed and evidence-run consistency

All three experiment seeds use the same frozen eligible pool and planned flip count within a subject/run/rate. Derived noise seeds are distinct in 36 of 36 subject/run/rate groups; selected input identities are recorded per saved manifest in JSON. The frozen plan binds one distinct Stage 4 evidence run to each of the 12 subjects, so within-subject run variation cannot be assessed from this plan. Each subject/rate/seed manifest is shared by all 25 N/D settings, so the 2,700 units represent 108 unique noise instances, not 2,700 independent corruptions.

## 8. Scientific implications

RQ1 comparisons can attribute differences to requested-rate groups whose actual corruption fractions coincide. RQ2 detection metrics and RQ3 trusted-query comparisons may then reflect different selected inputs rather than different noise intensity. RQ4 recovery comparisons have the same interpretation limit. These are design implications; no revised performance result is inferred.

## 9. Possible policy directions

**Option A — Retain the 12 development subjects.** Report both requested and realized rates and limit interpretation where rates collide. This preserves the frozen allocation but weakens a dose-response interpretation for the affected runs.

**Option B — Require larger eligible pools.** A researcher could set an explicit fidelity or eligibility requirement and revisit development subjects or clean evidence. This could improve rate separation but would change the design and require new approval. No threshold or replacement is chosen here.

## 10. Preservation and verification

The tool read the frozen config, subject bindings, accepted allocation, approved allocation, Stage 4 handoff, historical plan and receipt, 12 development evidence runs and the 108 saved noise-preflight entries. This task added `tools/stage5/preflight_noise_rates.py`, `tests/unit/test_stage5_problem3_noise_preflight.py`, this Markdown report and its JSON companion. It did not read reserved-final evidence, run benchmarks, generate manifests or change configuration.

Protected Stage 5, Stage 4 and historical results: 52213 files; sorted path-and-SHA-256 inventory `3e82a264da045b08e8d737c41f133afd9a854b84b4cf29080aa065217f7ee47d`. This matches the pre-edit inventory recorded in the JSON report.

Focused tests: 15 passed, 0 failed, 0 skipped. Verified saved manifests: 108; unavailable: 0. Validation warnings: 0.

Limitations: these historical preparation manifests record selected label flips, not completed revised experimental units. Only one evidence run is bound per subject. Local hashes verify integrity against the frozen references, not who created the evidence. The historical plan's source identity is retained separately from the current source identity in JSON.

Reproduce with `PYTHONPATH=. PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m tools.stage5.preflight_noise_rates --write-reports --test-summary '15 passed, 0 failed, 0 skipped'`.

## 11. Decision required from researcher

NOISE_RATE_POLICY_PENDING_RESEARCHER_APPROVAL

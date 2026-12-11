# External research artifacts — not yet publicly deposited

These are proposed archives, not created archives or deposited artifacts. There are no archive URLs or DOI identifiers. Sizes are uncompressed Phase 1B measurements; future generation must re-enumerate, hash and compare before accepting them.

| Proposed archive | Existing workspace seed paths | Files | Bytes | Purpose |
|---|---|---:|---:|---|
| string-isonoise-fixed-grid-evidence-v1.tar.gz | results/expanded-fixed-v9/v11/ | 327833 | 1944675505 | Raw paired units, failures, trusted calls, completion/audit records, ledgers and sessions |
| string-isonoise-production-packages-v1.tar.gz | data/expanded-production-candidates-v11/ | 9753 | 123946167 | Exact source mirrors, clean training and held-out packages |
| string-isonoise-pilot-and-clean-evidence-v1.tar.gz | results/stage5/g2f600/ and results/stage4/ | 53925 | 462895708 | Clean admission, development selection, noise, receipts and historical supporting evidence |
| string-isonoise-rq1-evidence-v1.tar.gz | Three RQ1 raw namespaces and both sealed reporting directories listed below | 544000 | 1284126822 | Native RQ1 runs, failures, original/continuation provenance and sealed reporting |
| string-isonoise-analysis-evidence-v1.tar.gz | analysis/final-dissertation/ except runtime/packaging | 147 | 219048101 | Detailed data/tables/figure inputs, source-hash index and validation evidence |
| string-isonoise-bound-provenance-v1.tar.gz | Saved-source-index and control-reference closure | 3485 | 325531917 | Selected qualification, immutable manifests, source/runtime bindings and approvals |
| Total disjoint workspace partitions | | 939143 | 4360224220 | |

RQ1 raw namespaces:
- data/full-rq1-seven-subject-failure-aware-campaign-v1-001/
- data/full-rq1-campaign-ivp256-case-study-v1-001/
- data/full-rq1-campaign-ivp256-continuation-v2-002/

RQ1 sealed namespaces:
- results/rq1-seven-subject-final-v1-20261122/
- results/rq1-ivp256-final-v1-20261119/

## Deterministic enumeration and dependencies

Enumerate ordinary files without following symlinks. Prune .git, .venv, runtime and __pycache__; exclude ZIP/bytecode and filenames ending .lock. Partition overlaps in table order. Retain workspace/<original-relative-path> as archive member names.

For bound provenance, seed with existing workspace files from analysis/final-dissertation/provenance/source_sha256.json outside prior partitions, excluding environments/caches/Git. Seed control traversal with its assessment JSON references, revised-pilot top-level JSON and the actual final CONSENT_CAMPAIGN.json. Follow existing absolute-file strings in JSON keys/values, not arbitrary directory expansions. Recurse through control JSON except final-grid unit JSON and /runs/ or /raw/ paths already covered by seed trees. Record unresolved references instead of inventing files.

Keep original absolute-root mappings and historical hashes. Portable manifests are separate derivatives, never replacements for original identities. Create per-member sizes/SHA-256, archive hashes, schema/version descriptions and cross-archive dependency records. Preserve unsuccessful and interrupted attempts.

## Selected sibling inputs: redistribution review required

A further proposed selected-benchmark-inputs archive enumerates only files reached by the control closure/saved source index:
- ISONOISE: 5 files / 2931307 bytes
- IntroClass: 460 / 2509737
- QuixBugs: 12 / 7093
- codeflaws: 20223 / 1290171
- grammar2fix: 12 / 75650
Total: 20712 files / 6813958 bytes.

Use siblings/<repository>/<relative-path>, subject to licensing/privacy approval. Do not copy entire benchmark repositories. System/runtime file hashes are environment provenance, not permission to redistribute installed environments or system binaries.

No archive creation, copying of this external closure or upload is part of Phase 2A.

## Preparation evidence is separate

Private verification-recovery inventories are stored outside this candidate, in string-isonoise-publication-preparation/phase2a/. They are not any of the proposed scientific evidence archives above. Partition counts and sizes above are recorded Phase 1B measurements, not newly re-enumerated measurements in this completion step. No archive has been created or deposited.

## Phase 4 relocation and restoration

The complete 2,069-file Phase 3 candidate is preserved in a verified private recovery baseline. Omitted compact tables/figures/raw-validation receipts, RQ1 derived graphics, BG/EDSM review material, historical approval records and independent dissertation-review scripts remain recoverable there. The 76 public compact fingerprints preserve reference identities without shipping all derived products. Private preservation does not provide public access.

`reproduction/restoration.json` maps 17 duplicate RQ1 CSV paths to canonical compressed data. `results/pilots/index.json` records every member of the four published lossless valid-pilot collections. `reproduction/restore_evidence.py` restores those public files into a fresh generated workspace only. Other scientific/approval inputs must be restored separately with original relative paths and hashes; do not rewrite historical manifests or bypass guards. No archive URLs or DOIs are available. Full scientific reproduction is blocked for a third-party checkout until the required external evidence, permissions and historical environment are supplied.

## Required versus optional evidence and limited release scope

The counts above are the earlier measured envelope, not a fresh final archive inventory. Before making archives, freeze disjoint member lists and original-bound SHA-256 identities, resolve missing references and verify restoration. No large archive or deposit was created during final preparation.

Required for full scientific reproduction: final fixed-evidence raw units and dispositions/trusted calls; production clean/held-out packages and source mirrors; original native RQ1 attempts/checkpoints/continuation bindings; qualification, noise, source and environment/authority provenance reached by the actual workers. Required pilot selection evidence includes revised 900-second receipts/plan/freeze/audit and their referenced clean/admission/noise files. The broad Stage 4/Stage 5 envelope also contains optional exploratory/development material; it must be split before deposit, retaining valid negative evidence rather than filtering by outcome.

Original detailed tables, figure inputs and rendered reference outputs are comparison/provenance evidence, not inputs to Mode A. The complete independent private recovery baselines preserve omitted publication products. Optional private administrative and unreferenced historical material should not be deposited merely because it exists.

The original complete SVM bundle and four excluded text documents remain private; its public-v1 derivative preserves 456 included pilot members across all four collections, plus 17 restorable RQ1 aliases. The excluded documents are also historical LR/DT artifact-index gate dependencies; original integrity verification requires the original full bundle. No public redistribution permission for the originals is inferred. Do not rewrite historical manifests to disguise that boundary.

Selected sibling benchmark files must be limited to actual referenced subjects/inputs and packaged with applicable notices and original source identities. Unresolved submission/data permissions and personal-root/approval provenance may require restricted access or private-only retention, not automatic public deposition. See THIRD_PARTY_NOTICES.md and RELEASE_REVIEW.md.

A lightweight source-and-saved-results release may support Levels 1–2 independently of pending external deposition once its own legal/privacy/author approvals are cleared. It must state that Level 3 full scientific reproduction remains unverified and external artifacts are unavailable publicly. Add only actually deposited, verified archive URLs/hashes or DOIs later.

Historical-reference availability qualification: 53 retained audit/report links are absent from the lightweight checkout. Direct scoped checks locate 14 occurrences in original/recovery material but do not locate 39 occurrences (28 distinct targets) at their linked original/recovery paths. Freeze the external member inventory only after resolving or explicitly marking those references unavailable. These prior audit/diagnostic products are not Mode A inputs; no substitute or regenerated result was fabricated. See LIMITATIONS.md.

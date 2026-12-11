# Stage 4 implementation audit

Initial working tree: branch main, HEAD c49b850. The C-integration changes were
already uncommitted. They were preserved; no Git history, branch or environment
was replaced. No Stage 4 campaign code existed initially.

Before source edits: inspected README, pyproject, current configuration, all three
execution adapters, full GE exporters, query recorder, evidence loader, complete
oracle serialization, pinned GE/DeltaMinimize implementations and existing tests.
The current baseline passed 406 tests, upstream integrity, and all three saved
production parity comparisons. Logs are under results/stage4/audit.

Implementation plan derived from those interfaces:

1. Reuse candidate parsing and C resolution; support the actual all-script
   metadata layout, reject conflicting duplicates, and freeze archive/source hashes.
2. Layer strict independent evidence admission over load_evidence and the existing
   trusted adapters. Keep it separate from verify_c_subject's noisy smoke path.
3. Reuse export_evidence for complete clean learning, plus a second seeded run;
   keep complete OG separate and verify its exported predictions.
4. Add sequential bounded worker phases, immutable configuration/cohort fingerprints,
   numbered attempts, atomic journals, completion hashes, resume and explicit retries.
5. Test synthetic failures/interruption and four real development subjects before
   starting the complete available GI cohort. Account for every outcome.
6. Rerun full regression, integrity and production parity; stop before Stage 5.

New modules: stage4/{common,inventory,verification,worker,campaign}.py and package
initializer; grammar2fix/candidate_inventory.py (extracted existing helper); thin
campaign CLI; dedicated YAML and development subject selection; Stage 4 tests and
documentation. The original inventory CLI remains compatible. The only changes
to existing execution/configuration behavior are unambiguous Codeflaws metadata
resolution and its use in configuration/inventory. Algorithms 1/2, detection
features/model, mutations, upstream sources and program source datasets are unchanged.

The Stage 4 verifier intentionally has stricter admission than historical QuixBugs
exception-as-Fail semantics: an exception cannot independently establish comparable
reference behavior. It rejects the evidence instead of changing the existing
oracle or learning algorithm. C test ordering and stdout semantics are those of
the previously integrated adapter. No paper-result parity is inferred from a
successful structural or replay check.

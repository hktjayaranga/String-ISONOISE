# Stage 4 rerun protocol — 14 October 2026

New campaign: `full-gi-seed17-g2f600`. This is a fresh complete campaign over the
348 archived GI identities (4 QuixBugs, 52 Checksum, 136 Syllables, 156 Codeflaws),
not the paper's selected 329 subjects. No historical or smoke attempt is reused.

The locally supplied ISSTA 2022 paper, *Human-in-the-Loop Oracle Learning for
Semantic Bugs in String Processing Programs*, section 4.3, states 10 minutes
maximum grammar-oracle generation and 30 experimental repetitions. Its local PDF
is under `~/Documents/research/papers/`; the extracted timeout passage is saved
in `results/stage4/rerun-g2f600-preparation/paper-timeout-excerpt.txt`.
The pinned `quixbugs_experiments.sh`, `introclass_experiments.sh` and
`codeflaws_experiments.sh` invoke `timeout 15m python ...`: a separate 900-second
outer boundary. Pinned C drivers use `timeout -k 2s 2s`.

The rerun retains seed 17, two trusted raw executions, two complete seeded learning
runs, GCC 15.2.0, original compilation flags, compile limit 120 seconds, preflight
180 seconds, and verification 180 seconds. The latter are custom engineering
bounds, not paper settings. Learning changes from 180 to 600 seconds. The worker
limit covers its complete instrumented invocation, including setup, benchmark
pre-scan and final saved prediction generation. It is therefore conservative
relative to a timer measuring only grammar construction. Each learning/repeat
phase supervisor allows 610 seconds plus 2-second termination grace, with a
615-second parent wait safeguard. No 900-second compatibility mode is introduced;
the historical released-script invocation includes different work and is not this
phase boundary. Compile supervision remains 490 seconds for up to four bounded
compiler commands; execution/verification each remain 180 seconds.

An explicit `c_kill_grace_seconds: 2` travels through Stage 4 compile identity,
learning settings, C execution, verification and the independent handoff. GNU
timeout sends SIGTERM at 2 seconds, then SIGKILL after at most 2 more seconds.
Even termination with code zero after SIGTERM remains a timeout, never a label.
The parent watchdog allows grace plus 0.15 seconds of exit handling. Process-group
cleanup, parent-independent GNU timeout, output limits, disabled core dumps and
isolated working directories remain. Non-Stage-4 callers retain default grace
0.1 seconds. Stage 5 must explicitly consume the new handoff policy when separately
re-established; it has not been run or globally changed by this task.

Signal timing, timeout classification and default behavior are tested with synthetic
C programs. The parent-death watchdog test covers both default and 2-second grace.
Real smoke identities are the pre-existing four entries in `config/stage4_pilot.json`,
chosen before observing rerun outcomes, with a separate smoke campaign.

Historical evidence is archived in
`results/historical/stage4-before-g2f600-20261014T070624Z/historical-evidence.tar.gz`.
SHA256: `c0fab5f10f8dc63234bff09e3068aa6c42b1b706fed1c518420656ae458c2fb7`.
The archive covers 13,959 files, including all old Stage 4 and Stage 5 results,
saved builds, logs, manifests, source, configuration, tests and original audit
documents. Every member was read and SHA256-compared to the original; a second
source check preceded deletion. File paths, hashes, sizes, modes, original Git
state, package list and verification receipt accompany the archive. Existing
campaign/screening locks were checked; the host process inspection showed no
active research workers. No symlinks were found in these output trees.

Only these generated directories were deleted after verification:
`results/stage4/campaigns/full-gi-seed17`, `results/stage4/campaigns/pilot`,
`results/stage4/audit`, and `results/stage4/final-audit-20261013`.
Both inventory locations remain. Independently regenerating the inventory in
memory matched the frozen inventory exactly, including sources, tests, archive
provenance and fingerprint. The dry run accounted for all 348 candidates.

Historical Stage 5 artifacts remain unchanged except for an added dependency
notice. Their old 54/191 allocation, 12/44 clean acceptance and handoff hashes do
not apply automatically. The approved Pass and Fail F1 >= 0.50 rule, two-class
held-out validation and collapse rejection remain historical research decisions;
no threshold is relaxed. A replacement cohort requires new allocation, clean
screening, reproducibility checks and subsequently authorized pilot decisions.

This task establishes clean Grammar2Fix evidence and complete-oracle replay.
It does not reproduce all paper metrics, 30-run evaluation, original hardware,
original software environment, or original scripts exactly. Existing adapter
choices (sorted test order, stricter execution-error rejection, isolated builds,
resource safeguards) remain. No original learner, detector, benchmark, noise
algorithm or feature representation changes. No Stage 5 screening, parameter
selection or final noisy-label experiment is part of this task.

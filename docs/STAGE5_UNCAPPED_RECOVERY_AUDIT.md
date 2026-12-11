# Stage 5 uncapped pilot: original audit and one-retry sensitivity

**ORIGINAL_AUDIT_COMPLETE_RETRIES_PENDING**. Generated 2026-10-18T10:40:41.462141+00:00.

## Evidence and audit repair

All original 2,700 settings/receipt identities and artifact hashes were verified before any modification. The original tree, plan, noise manifests, logs and progress remain preserved. preservation.json records their SHA-256 inventory. The auditor reused `expected` for both an integer count and NoiseManifest; final JSON serialization failed. Distinct `expected_units` and `expected_manifest` names fix this without changing scientific execution. A regression test exercises the complete 2,700-row final serialization path with a non-serializable mock manifest. Original and corrected auditor identities are recorded; all new analysis is under uncapped-recovery.

Original independent audit: **PASS**, 2,700 terminal outcomes, `{"OracleExecutionTimeout": 81, "completed": 2571, "timeout": 48}`. This is artifact/trace reconstruction and fresh fixed-tree recovery evaluation, not a claim to rerun every benchmark executable. Source `9defea127a02c87e62fac8b9f300d620ce7ddcf8a6e36d12130ae9ff50982176`; original protocol `38e06690ce87231c9405e2b2eb6db2001e578f47ee5d584766754211af37c607`.

## Analysis A — unchanged original primary results

| N | D | Complete | Eligible | Precision | Recall | F1 | QR | SISON−RND accuracy |
|---|---|---|---|---|---|---|---|---|
|10|0|108/108|True|0.43112|0.94839|0.55591|8.52778|0.04877|
|10|2|104/108|False|0.49248|0.94188|0.60361|7.84615|0.04688|
|10|5|103/108|False|0.46908|0.79013|0.55270|7.09709|-0.01416|
|10|7|105/108|False|0.57514|0.73768|0.62751|6.19048|0.03870|
|10|9|106/108|False|0.41690|0.47977|0.42939|5.32075|0.02087|
|15|0|105/108|False|0.44204|0.94666|0.56148|7.79048|0.04300|
|15|3|104/108|False|0.48864|0.94188|0.59763|7.50962|0.04462|
|15|7|104/108|False|0.51054|0.93605|0.61837|7.10577|0.04961|
|15|11|105/108|False|0.56883|0.68851|0.60658|5.74286|0.03871|
|15|14|106/108|False|0.44275|0.46072|0.43134|5.17925|0.02599|
|20|0|102/108|False|0.42194|0.94535|0.54771|7.15686|0.04196|
|20|5|102/108|False|0.49898|0.93852|0.60585|6.65686|0.04403|
|20|10|103/108|False|0.52109|0.93399|0.62785|6.60194|0.03387|
|20|15|104/108|False|0.59092|0.70125|0.62485|5.44231|0.02863|
|20|19|106/108|False|0.38757|0.41803|0.38642|4.93396|0.01471|
|25|0|99/108|False|0.44668|0.94529|0.56359|5.58586|0.04737|
|25|6|101/108|False|0.50107|0.93679|0.60757|5.75248|0.04284|
|25|12|101/108|False|0.51476|0.93339|0.62052|5.75248|0.03820|
|25|18|102/108|False|0.51308|0.73503|0.57783|4.98039|0.03870|
|25|24|107/108|False|0.36110|0.39942|0.36485|4.70093|0.01278|
|30|0|98/108|False|0.45209|0.94473|0.56680|5.55102|0.04335|
|30|7|98/108|False|0.50535|0.93878|0.61102|5.10204|0.04207|
|30|15|98/108|False|0.51900|0.93674|0.62401|4.87755|0.03566|
|30|22|98/108|False|0.60579|0.71193|0.63650|3.85714|0.03319|
|30|29|102/108|False|0.30854|0.32597|0.30333|3.42157|0.00180|

Original selection: `{"best_mean_f1": 0.5559063416358718, "eligible": [{"D": 0, "N": 10}], "minimum_near_tie_queries": 8.527777777777779, "near_ties": [{"D": 0, "N": 10}], "selected": [{"D": 0, "N": 10}], "status": "unique_winner"}`. Available-case means for incomplete configurations are descriptive and do not qualify for selection. Across all 25 configurations, 92/108 subject/rate/seed keys succeeded everywhere; analysis-A-original.json includes their matched results and pairwise matched differences against N10/D0.

The frozen rule requires 108/108 successes, mean per-unit F1, an absolute 0.01 near-tie band, then fewer mean actual SISON queries. D=0 is valid under score>D and is neither removed nor penalized. Original numeric ISONOISE N20/D15 is a reference point, not a prescribed optimum for strings.

## Timeout diagnosis

Distribution: `[{"count": 28, "outcome": "timeout", "subject": "codeflaws:41-C-bug-10643130-10643148"}, {"count": 5, "outcome": "OracleExecutionTimeout", "subject": "quixbugs:lcs_length"}, {"count": 19, "outcome": "timeout", "subject": "quixbugs:lcs_length"}, {"count": 76, "outcome": "OracleExecutionTimeout", "subject": "quixbugs:longest_common_subsequence"}, {"count": 1, "outcome": "timeout", "subject": "quixbugs:longest_common_subsequence"}]`.

All 48 whole-unit records show the original 600-second watchdog and SIGKILL termination. Empty logs cannot identify the exact active operation. Saved validation/method-artifact boundaries narrow the phase where possible; attributing failures to disagreement, correction count or system load remains a hypothesis without phase telemetry. Python oracle watchdogs include spawned-child startup, so tiny finite-input timeouts do not establish infinite execution. Recursive LCS has expensive branching behavior; the diagnostic report retains every input, role, membership, elapsed time and bounded one-call probe. Probe outcomes are not substituted into experimental results.

Direct diagnostic probe outcomes: `{'returned': 12}`.

## Analysis B — post-hoc one-retry sensitivity

The current researcher instruction authorizes one separately identified retry of every originally unsuccessful unit. Original successes are never retried. Only unit_output changes; scientific settings, source, noise streams, validation data and 600/2/2 safeguards remain identical. Verified retry successes may replace failed observations only in this explicitly post-hoc sensitivity analysis. Failed retries remain failures.

Retries are pending or active; no recovery counts or sensitivity winner are inferred.

## Metrics, fairness and interpretation

configuration-comparison.json/CSV contains all 25 configurations, explicit success denominators, original timeout counts, recovered units, remaining failures, precision/recall/F1, SISON/RND QR, corrections and corrections per query, NC/RND/SISON/FULL recovery accuracy and SISON-minus-RND recovery. Per-class recovery F1 is included in the JSON. Means are per-unit, not pooled confusion F1; separately labelled pooled confusion is never the selector. Query-matched Random uses exactly observed SISON QR, so mean query counts must agree. Better correction prioritization need not improve held-out oracle accuracy. FULL is the ideal clean reference, not zero human effort.

Subject/rate/benchmark/group tables and equal-weight group sensitivity are in each analysis JSON. Common-key comparisons avoid differing success subsets, but remain conditioned on success and exclude difficult cases; they do not replace the balanced primary design. Pairwise comparisons retain exact subject/rate/seed pairing. No p-values or inferential independence claims are made for the 12 subjects in seven related groups. Five four-input eligible pools realize one flip (25%) at every requested rate.

## Selection and scope

The protocol-compliant original winner, if unique, can be justified as the result of the declared completion/F1/query rule. It is not proof of a globally optimal threshold. Adopting retry-inclusive results as the primary selection, relaxing eligibility or changing tie rules requires a separate explicit researcher decision. selection-decision.json records both results without silently changing policy. A final freeze is deferred until all retries, audit and regression are complete.

Stage 4, clean screening, the 12-development/44-reserved-final allocation, original repositories and core algorithms remain unchanged. No reserved-final noisy experiment, Stage 6 or RQ1 is run. Final seeds/repetitions and Stage 6 execution authorization remain later decisions.

## Reproduction

```bash
.venv/bin/python tools/stage5/recover_uncapped_pilot.py run
```

Run only when no retry supervisor is active. Locks prevent duplicate supervision. Verified terminal retry receipts are reused; unreceipted partial attempts stop for explicit recovery and are not silently repeated. The original workflow is not a retry command and must not be used here.

## Original: measured interpretation

Finding: highest available-case mean F1 is N=30, D=22, F1=0.636498, based on 98/108 successful units. This is not automatically eligible. On the common 92-key subset, the highest F1 is N=30, D=22, F1=0.641480.

Finding: fewest available-case mean queries is N=30, D=29: 3.421569, on 102 successful units. Query reduction alone is not the selection objective.

Literature reference N20/D15: 104/108, precision 0.590921, recall 0.701252, F1 0.624854, mean QR 5.442308; recovery NC/RND/SISON/FULL={'NC': 0.7660529652217631, 'RND': 0.7998284040483529, 'SISON': 0.8284607460598509, 'FULL': 0.9181042609351433}. Eligibility=False.

Interpretation: threshold comparisons should use matched rows because available-case populations differ. Changing D also changes correction trajectories and subsequent suspicion; monotonic improvement is not guaranteed. Higher N increases disagreement work but the data do not establish a universal N effect. Future investigation of timing variability or a revised eligibility rule requires a separate declared protocol.

Protocol-rule candidate {'N': 10, 'D': 0}: precision 0.431121, recall 0.948386, F1 0.555906; SISON and RND mean queries 8.527778/8.527778; mean corrections 5.370370/1.314815; mean per-unit corrections/query 0.594337/0.189812; recovery {'NC': 0.757651584520013, 'RND': 0.8284761032700788, 'SISON': 0.8772503499521118, 'FULL': 0.9067946623093682}; paired SISON−RND accuracy 0.048774. These are descriptive development results, not final-subject performance or a significance test.

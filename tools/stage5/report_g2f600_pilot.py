#!/usr/bin/env python3
"""Report only observed uncapped pilot results and independently accepted selection."""
from pathlib import Path
from collections import Counter
import json,re
from string_isonoise.io import read_json
from string_isonoise.stage4.common import atomic,digest,now
ROOT=Path(__file__).resolve().parents[2];BASE=ROOT/'results/stage5/g2f600';OUT=BASE/'uncapped-pilot-experiment';PRE=BASE/'uncapped-pilot-preparation'

def main():
    receipt=read_json(PRE/'protocol-receipt.json');plan=read_json(PRE/'experiment-plan.json')['units']
    actual=[read_json(Path(u['unit_output'])/'result.json') for u in plan if (Path(u['unit_output'])/'receipt.json').exists()]
    counts=dict(Counter(r['outcome'] for r in actual))
    load=lambda name:read_json(OUT/name) if (OUT/name).exists() else None
    analysis=load('parameter-analysis.json');audit=load('independent-audit.json');freeze=load('accepted-parameter-freeze.json')
    tested=OUT/'full-regression.log';testtext=tested.read_text() if tested.exists() else ''
    tests_pass=bool(re.search(r'\d+ passed',testtext)) and 'failed' not in testtext and 'skipped' not in testtext
    resolved=bool(len(actual)==2700 and audit and audit['verdict']=='PASS' and analysis and analysis['status']=='unique_winner' and freeze and tests_pass and (OUT/'input-integrity-after.json').exists())
    status='STAGE 5 DEVELOPMENT PILOT COMPLETE' if resolved else 'STAGE 5 DEVELOPMENT PILOT PARTIALLY COMPLETE'
    state=dict(status=status,generated=now(),planned=2700,terminal=len(actual),unfinished=2700-len(actual),outcomes=counts,selection=analysis['status'] if analysis else 'NOT_EVALUATED',independent_audit=audit['verdict'] if audit else 'PENDING',protocol_sha256=digest(PRE/'protocol-receipt.json'),source_sha256=receipt['source_sha256'],stage6_executed=False,rq1_executed=False)
    OUT.mkdir(parents=True,exist_ok=True);atomic(OUT/'status-report.json',state)
    readiness=dict(checked=now(),technical_readiness='READY_FOR_FINAL_PROTOCOL_DECLARATION' if resolved else 'NOT_READY',development_subjects=12,reserved_final_subjects=44,missing_final_decisions=['Final seeds and repetitions','Complete final protocol and explicit Stage 6 execution authorization'],pilot_seeds_are_not_final_seeds=True,stage6_executed=False,rq1_executed=False)
    atomic(OUT/'stage6-readonly-preflight.json',readiness)
    lines=['# Uncapped Stage 5 development pilot audit','',f'**{status}**','',f'Generated {state["generated"]}.','',
    '## Methodology revision','',
    'The current researcher authorization removes the superseded String-ISONOISE maximum relabelling budget B. Original ISONOISE Section IV-C distinguishes its initial LEARN2FIX learning limit of 20 labels from uncapped additional ISONOISE relabelling. The original correction-loop source corroborates this distinction. See https://arxiv.org/pdf/2506.13273 and uncapped-revision/research-source-audit.json. The earlier project proposal and capped pilot are superseded by this explicit methodological decision; they are not retrospectively described as uncapped.','',
    'The algorithm keeps strict disagreement > D, ranking, protected initial/structural inputs, cache, frozen Decision Tree and mutations. It restarts after a confirmed correction and stops after a pass without corrections. Each correction fixes one member of a finite input set; cached labels prevent repeated new trusted queries. There is no query or iteration ceiling. QR counts actual new trusted calls. RND samples exactly observed SISON QR distinct eligible inputs without replacement using its seeded stream; zero matches zero. NC preserves noisy labels; FULL uses saved clean labels as an idealized reference, not a zero-cost human method.','',
    '## Inputs and protocol','',
    'Stage 4 remains 348 terminal candidates, 245 independently verified and 103 unsuccessful. Stage 5 clean screening remains 56 accepted: 12 development subjects in seven related groups and 44 reserved-final subjects excluded from tuning. The approved class-wise F1 gate of 0.50 is unchanged. No Stage 4 or complete clean-screening rerun is performed.','',
    f'Git HEAD `{receipt["git_head"]}`; source SHA256 `{receipt["source_sha256"]}`; protocol SHA256 `{state["protocol_sha256"]}`. Environment: `{json.dumps(receipt["environment"],sort_keys=True)}`.','',
    f'Handoff SHA256 `{receipt["handoff_sha256"]}`; accepted manifest SHA256 `{receipt["accepted_manifest_sha256"]}`.','',
    'N/D pairs: 10:[0,2,5,7,9]; 15:[0,3,7,11,14]; 20:[0,5,10,15,19]; 25:[0,6,12,18,24]; 30:[0,7,15,22,29]. Seeds 101,202,303; requested rates 0.05,0.10,0.20. The researcher explicitly clarified 2,700 units: 25 pairs × 12 subjects × 3 rates × 3 seeds, 108 per pair. B is absent from new settings and identities.','',
    'Primary set union_suspicious; arithmetic mean detection F1 across all 108 required units. A candidate with any failed, timed-out or infeasible unit is ineligible. Among candidates within absolute 0.01 of the highest eligible mean F1, choose minimum mean actual SISON queries. Remaining ties require researcher resolution. Equal-weight related-group means are descriptive only. Whole-unit timeout 600 seconds, individual execution 2 seconds, C termination grace 2 seconds.','',
    '## Preservation and cleanup','',
    'The enumerated cleanup removed 36,196 superseded pilot files, including old raw results, smoke results, noise manifests, preparation/protocol receipts and pilot reports. The exact paths and checks are in uncapped-revision/cleanup.json. Reusable development pool facts were retained. Stage 4, clean screening, allocation, policy, accepted corpus and unrelated Stage 4 historical archives were preserved; pre/post hashes are recorded. No old capped measurement is admissible in this campaign.','',
    '## Execution and verification','',
    f'Terminal records **{len(actual)}/2700**, unfinished **{2700-len(actual)}**. Outcomes `{json.dumps(counts,sort_keys=True)}`. Independent audit **{state["independent_audit"]}**; selection **{state["selection"]}**.','',
    'The established sequential workflow uses locks, source-bound atomic receipts, artifact hashes, durable logs and validated resume. Invocation timestamps and execution logs are in uncapped-pilot-experiment; progress.json records current work. Separate technical smoke outputs are never promoted into the main dataset. The independent auditor reconstructs noise, trace union/ranking, cache/corrections, exact Random query matching, fixed inputs and fresh Decision Tree recovery metrics. It compares trusted corrections with previously independently verified clean labels; it does not claim to rerun every oracle process.','']
    if analysis:
        lines+=['## All parameter comparisons','', '| N | D | Eligible | Completed | Precision | Recall | F1 | Actual queries | Runtime s | Group F1 |','|---|---|---|---|---|---|---|---|---|---|']
        for r in analysis['candidates']:
            val=lambda k:f'{r[k]:.6f}' if r.get(k) is not None else '—'
            lines.append(f'| {r["N"]} | {r["D"]} | {r["eligible"]} | {r["completed"]}/108 | {val("precision")} | {val("recall")} | {val("f1")} | {val("queries")} | {val("runtime_seconds")} | {val("group_mean_f1")} |')
        lines+=['','Partial means for ineligible candidates are descriptive only. parameter-analysis.json includes SISON/RND actual queries, confirmed labels, corrections per query and NC/RND/SISON/FULL recovery accuracy. supplementary-analysis.json groups results by requested rate, benchmark, subject and related group. failure-report.json retains every failed unit.', '',f'Selection: `{analysis["status"]}`; remaining candidates `{[(r["N"],r["D"]) for r in analysis["tied"]]}`.']
        if freeze:lines+=['',f'Independently accepted frozen N/D artifact hash `{freeze["frozen_sha256"]}`. Provenance: accepted-parameter-freeze.json.']
    else:lines+=['No main-pilot measurements or parameter winner are asserted before execution and independent analysis.']
    testpath=tested if tested.exists() else PRE/'full-regression-with-benchmarks.log'
    text=testpath.read_text() if testpath.exists() else 'PENDING'
    lines+=['','## Tests and limitations','',f'Regression log `{testpath.relative_to(ROOT)}`: `{text.strip().splitlines()[-1] if text.strip() else "RUNNING"}`. Parity and source checks are recorded in preparation; final input integrity is required before completion.','',
    'There are only 12 development subjects and seven related groups, not 12 independent problem families. Five subjects have four eligible inputs: all three requested rates produce one flip (25% realized eligible corruption). Seeded streams remain distinct even when flip counts coincide. Some held-out classes have small support. This finite grid cannot establish global optimality. Suspicious-set F1 differs from confirmed-correction performance. Trusted program-call counts simulate relabelling effort and are not observed human effort. Recovery concerns the fixed-T Decision Tree, not the complete Grammar2Fix grammar oracle. No statistical significance or superiority is inferred without measurements.','',
    f'Stage 6 status: **{readiness["technical_readiness"]}**. Final seeds, repetitions and full protocol require a later declaration. No Stage 6 or RQ1 execution is authorized here.','',
    '## Reproduction / safe continuation','', '```bash','.venv/bin/python tools/stage5/run_g2f600_pilot_workflow.py','```','',
    'The wrapper validates the frozen inputs, smoke audit and regression log, locks the workflow, invokes the existing select_parameters CLI, reuses only matching receipted units, then audits, analyses, checks integrity and reruns regression. It refuses incomplete unreceipted work. Preserve failures; never change the grid, source or timeout mid-campaign.']
    (ROOT/'docs/STAGE5_G2F600_PILOT_FINAL_AUDIT.md').write_text('\n'.join(lines)+'\n');print(status,len(actual),counts)
if __name__=='__main__':main()

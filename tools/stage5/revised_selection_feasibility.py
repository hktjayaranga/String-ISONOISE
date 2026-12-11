#!/usr/bin/env python3
"""Read-only historical feasibility diagnostic; does not select/freeze N or D.

The old 600-second outcomes are intentionally labelled a methodological test,
not evidence for choosing parameters in a future 900-second experiment.
"""
import json
from pathlib import Path

from string_isonoise.configuration import load_config
from string_isonoise.stage4.common import digest
from tools.stage5.revised_selection import load_policy, select, validated_rows
from tools.stage5.audit_revised_selection import audit_selection

ROOT=Path(__file__).resolve().parents[2]
BASE=ROOT/'results/stage5/g2f600'


def assess():
    plan_path=BASE/'uncapped-pilot-preparation/experiment-plan.json'
    audit_path=BASE/'uncapped-recovery/original-independent-audit.json'
    noise_path=BASE/'uncapped-pilot-preparation/noise-preflight.json'
    allocation_path=BASE/'corpus-report/clean-accepted-subjects.json'
    plan=json.loads(plan_path.read_text())
    audit=json.loads(audit_path.read_text())
    noise=json.loads(noise_path.read_text())
    allocation=json.loads(allocation_path.read_text())
    if audit['verdict']!='PASS' or audit['checked']!=len(plan['units']) or noise['verdict']!='PASS':
        raise ValueError('Historical audit or preflight is incomplete')
    development={r['benchmark']+':'+r['subject_id'] for r in allocation['subjects'] if r['allocation']=='development'}
    hashes={(r['subject'],r['rate'],r['seed']):r['sha256'] for r in noise['rows']}
    historical_config=load_config(ROOT/'config/pilot.yaml')
    candidates=historical_config['ND_candidates']
    policy=load_policy()
    rows=validated_rows(plan['units'],audit['rows'],timeout=600,noise_hashes=hashes,
                         candidates=candidates,development_subjects=development,
                         expected_rates=historical_config['noise_rates'],expected_seeds=historical_config['seeds'])
    provenance=dict(mode='historical_600_second_feasibility_only',
        plan_sha256=digest(plan_path),scientific_audit_sha256=digest(audit_path),
        noise_preflight_sha256=digest(noise_path),allocation_sha256=digest(allocation_path),
        historical_config_sha256=digest(ROOT/'config/pilot.yaml'),
        revised_timeout_policy_sha256=digest(ROOT/'config/stage5_revised_timeout_900.yaml'),
        source_sha256=audit['source_sha256'],outcome_counts=audit['outcomes'])
    report=select(plan['units'],rows,policy,candidates=candidates,
                  development_subjects=development,expected_rates=historical_config['noise_rates'],
                  expected_seeds=historical_config['seeds'],provenance=provenance,
                  historical_diagnostic_only=True)
    report['independent_selection_audit']=audit_selection(plan['units'],rows,report,policy,
        development_subjects=development,expected_rates=historical_config['noise_rates'],
        expected_seeds=historical_config['seeds'],candidates=candidates)
    # Suppress candidate identity in the historical feasibility artifact: the
    # old timeout population must not become a de facto future N/D freeze.
    report['historical_only_not_a_parameter_decision']=True
    return report


if __name__=='__main__':
    print(json.dumps(assess(),sort_keys=True,indent=2))

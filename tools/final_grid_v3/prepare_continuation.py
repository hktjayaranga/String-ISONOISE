"""Create a new V3 candidate package; never records approval or executes work."""
import argparse
import json
from pathlib import Path

from tools.final_grid_v2.common import read, sha, utc
from tools.final_grid_v2.evidence_store import create


def write(path, value):
    create(path, value)


def main():
    parser = argparse.ArgumentParser(); parser.add_argument('--prior-campaign', required=True); parser.add_argument('--reconciliation', required=True); parser.add_argument('--acceptance', required=True); parser.add_argument('--output', required=True)
    args = parser.parse_args(); prior = read(args.prior_campaign); recon = Path(args.reconciliation).resolve(); out = Path(args.output).resolve()
    if out.exists(): raise SystemExit('Candidate output exists')
    out.mkdir(parents=True)
    implementation_paths = {r['path'] for r in read(prior['implementation'])}
    implementation_paths.update(str(p.resolve()) for p in Path('tools/final_grid_v3').glob('*.py'))
    implementation_paths.update(str(p.resolve()) for p in Path('tools/final_grid_v3').glob('*.sh'))
    implementation_paths.add(str(Path('tests/unit/test_final_grid_v3_verification.py').resolve()))
    implementation_paths.add(str(Path('tests/unit/test_final_grid_v3_pipeline.py').resolve()))
    implementation = [dict(path=p, sha256=sha(p)) for p in sorted(implementation_paths)]
    write(out/'IMPLEMENTATION_FINGERPRINTS.json', implementation)
    history = recon/'CURRENT_8550_RECONCILIATION.json'
    remaining = recon/'PROPOSED_REMAINING_8485.json'
    stages = recon/'PROPOSED_STAGES_8485.json'
    c = dict(prior, implementation=str((out/'IMPLEMENTATION_FINGERPRINTS.json').resolve()),
             history_inventory=str(history), remaining_manifest=str(remaining), stage_manifest=str(stages),
             epoch_root=str((Path('results/expanded-fixed-v9/v11/full-grid-8485-v3-20261126')).resolve()),
             researcher_consent=str((out/'RESEARCHER_CONSENT_V3_REQUIRED.json').resolve()),
             consent_terms=str((out/'CONSENT_TERMS_V3.json').resolve()),
             consent_request=str((out/'RESEARCHER_AUTHORIZATION_REQUEST_V3.md').resolve()),
             approval_template=str((out/'RUNTIME_APPROVAL_TEMPLATE_V3.json').resolve()),
             runtime_bindings_root=str((out/'runtime-bindings').resolve()),
             acceptance_receipt=str(Path(args.acceptance).resolve()),
             verifier_module='tools.final_grid_v3.verification',
             recovery_candidate=str((recon.parent/'RECOVERY_CANDIDATE_DIRECT_AUDIT.json').resolve()))
    write(out/'CONSENT_CAMPAIGN_V3.json', c)
    terms = dict(model='scientific-consent-runtime-binding-v3', campaign=c,
                 bindings={k:dict(path=v,sha256=sha(v)) for k,v in c.items() if isinstance(v,str) and Path(v).is_file() and k not in {'consent_terms','consent_request','researcher_consent','approval','host_qualification'}},
                 invariants=dict(decisions='D1-D7',memory_management='GC_ONLY',retries=False,substitutions=False),
                 reason='V3 serialized evidence verifier and exact 8485-unit unattempted remainder',
                 recovery_status='TECHNICALLY_AUDITABLE_PENDING_SEPARATE_RECOVERY_AUTHORIZATION')
    write(out/'CONSENT_TERMS_V3.json', terms)
    template = read(prior['approval_template'])
    template['bindings']['campaign'] = dict(path=str((out/'CONSENT_CAMPAIGN_V3.json').resolve()), sha256=sha(out/'CONSENT_CAMPAIGN_V3.json'), approval_status='PENDING')
    write(out/'RUNTIME_APPROVAL_TEMPLATE_V3.json', template)
    summary = dict(status='PENDING_EXPLICIT_RESEARCHER_AUTHORIZATION', generated_utc=utc(),
                   unit_count=8485, remaining_sha256=sha(remaining), stages_sha256=sha(stages),
                   implementation_sha256=sha(out/'IMPLEMENTATION_FINGERPRINTS.json'), recovery_authorization_required=True,
                   final_units_executed=0, learner_fits=0)
    write(out/'PREPARATION_SUMMARY.json', summary)
    print(json.dumps(summary, sort_keys=True))


if __name__ == '__main__':
    main()

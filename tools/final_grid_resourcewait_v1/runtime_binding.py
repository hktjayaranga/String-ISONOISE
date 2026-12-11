"""Create-only V3 current-host binding; consent never bypasses live readiness."""
import argparse
from pathlib import Path
from tools.final_grid_v2.common import read, sha, require, utc, identity
from tools.final_grid_v2.evidence_store import create
from tools.final_grid_v2.resources import validate_qualification, host_snapshot, check_health
from .consent import validate_consent


def live_checks(c):
    from .deadlines import check_start
    check_start(c)
    from .qualification import validate
    validate(c)
    from .transport import snapshot
    check_health(snapshot(c), read(c['execution_controls']), initial=True)


def bind(base_path, qualification, output):
    from .authorization import inspect, preflight_absence
    base = read(base_path)
    require(base.get('verifier_module') == 'tools.final_grid_resourcewait_v1.verification', 'Wrong V3 campaign')
    consent = validate_consent(base)
    out = Path(output).resolve()
    require(out.parent == Path(base['runtime_bindings_root']).resolve(), 'Wrong runtime-binding namespace')
    require(not out.exists(), 'Runtime binding already exists; never overwrite')
    c = dict(base, consent_campaign=str(Path(base_path).resolve()), host_qualification=str(Path(qualification).resolve()), approval=str(out/'EXECUTION_APPROVAL.json'))
    inspect(c); live_checks(c); preflight_absence(c)
    acceptance = read(c['acceptance_receipt'])
    require(acceptance['status'] == 'PASS' and acceptance['implementation_sha256'] == sha(c['implementation']), 'Independent acceptance pending/stale')
    template = read(base['approval_template']); campaign_path = out/'RUNTIME_CAMPAIGN.json'
    out.mkdir(parents=True, exist_ok=False); create(campaign_path, c)
    for name, binding in template['bindings'].items():
        path = str(campaign_path) if name == 'campaign' else c.get(name, binding['path'])
        binding.update(path=path, sha256=sha(path), approval_status='APPROVED')
    evidence = consent['evidence']
    for decision in template['decisions']: decision.update(researcher_approval_status='APPROVED', human_authorization_evidence=evidence)
    for batch in template.get('batches', []): batch['approval_status'] = 'APPROVED'
    template.update(execution_amendments_authorized=True, final_execution_authorized=True,
                    final_execution_authorization=evidence,
                    signature=dict(format='external-human-attestation-v1', researcher=consent['researcher'], evidence_path=evidence['path'], sha256=evidence['sha256']),
                    runtime_binding=dict(model='scientific-consent-runtime-binding-v3', consent_sha256=sha(base['researcher_consent']), qualification_sha256=sha(c['host_qualification']), boot_id=identity()['boot_id'], recorded_utc=utc()))
    create(c['approval'], template)
    return str(campaign_path)


def main():
    parser = argparse.ArgumentParser()
    for name in ('campaign', 'qualification', 'output'): parser.add_argument('--' + name, required=True)
    args = parser.parse_args(); print(bind(args.campaign, args.qualification, args.output))


if __name__ == '__main__':
    main()

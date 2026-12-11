"""Create-only release preparation for the additive launcher correction."""
import argparse
from pathlib import Path

from tools.final_grid_v2.common import ROOT, read, require, sha
from tools.final_grid_v2.evidence_store import create


OUT = ROOT / 'assessments/rq2-rq4-v3-launcher-validation-amendment-v1-20261126'
PRIOR = ROOT / 'assessments/rq2-rq4-v3-routing-correction-v1-20261126/release-final'
PRIOR_ACCEPTANCE = ROOT / 'assessments/rq2-rq4-v3-routing-correction-v1-20261126/ACCEPTANCE_RECEIPT_FINAL.json'


def freeze():
    out = OUT / 'release-final'
    out.mkdir(parents=True, exist_ok=True)
    prior = read(PRIOR / 'CONSENT_CAMPAIGN.json')
    paths = {row['path'] for row in read(prior['implementation'])}
    paths.update(str(path.resolve()) for path in Path(__file__).parent.iterdir() if path.suffix in {'.py', '.sh'})
    create(out / 'IMPLEMENTATION_FINGERPRINTS.json', [dict(path=path, sha256=sha(path)) for path in sorted(paths)])


def finish():
    out = OUT / 'release-final'
    implementation = out / 'IMPLEMENTATION_FINGERPRINTS.json'
    acceptance = OUT / 'LAUNCHER_ACCEPTANCE_RECEIPT.json'
    require(read(acceptance)['status'] == 'PASS' and read(acceptance)['implementation_sha256'] == sha(implementation),
            'Launcher acceptance pending or stale')
    prior = read(PRIOR / 'CONSENT_CAMPAIGN.json')
    c = dict(prior,
             implementation=str(implementation),
             acceptance_receipt=str(acceptance),
             researcher_consent=str(out / 'RESEARCHER_CONSENT.json'),
             consent_terms=str(out / 'CONSENT_TERMS.json'),
             consent_request=str(out / 'RESEARCHER_AUTHORIZATION_REQUEST.md'),
             approval_template=str(out / 'RUNTIME_APPROVAL_TEMPLATE.json'),
             runtime_bindings_root=str(out / 'runtime-bindings'),
             epoch_root=str(ROOT / 'results/expanded-fixed-v9/v11/full-grid-8485-v3-launcherfix-v1-20261126'))
    create(out / 'CONSENT_CAMPAIGN.json', c)
    template = read(prior['approval_template'])
    template['bindings']['campaign'] = dict(path=str(out / 'CONSENT_CAMPAIGN.json'),
                                             sha256=sha(out / 'CONSENT_CAMPAIGN.json'), approval_status='PENDING')
    create(c['approval_template'], template)
    bindings = {key: dict(path=value, sha256=sha(value)) for key, value in c.items()
                if isinstance(value, str) and Path(value).is_file() and
                key not in {'consent_terms', 'consent_request', 'researcher_consent', 'approval', 'host_qualification'}}
    terms = dict(model='scientific-consent-runtime-binding-v3', campaign=c, bindings=bindings,
                 invariants=dict(decisions='D1-D7', memory_management='GC_ONLY', retries=False, substitutions=False),
                 amendment='Additive standalone launcher validation: immutable consent and runtime projection are checked by distinct fail-closed routes; no scientific or resource change.')
    create(c['consent_terms'], terms)
    request = '''# V3 standalone launcher consent/runtime validation amendment

CONSENT_TERMS_SHA256: TERMS

This additive release corrects only the standalone launch boundary: immutable
consent is validated before qualification, while a runtime campaign is validated
as an exact projection before the existing CLI execution gate.  The controller,
worker, frozen algorithms, datasets, resource limits, D1-D7, GC_ONLY policy,
unit ordering, failure policy, analysis contract, historical evidence, recovery
record, and exact 8,485 unattempted identities remain unchanged.

The prior V3 consent, runtime binding, qualification receipts, failed launch log,
and sealed implementation remain preserved.  This amendment requires a fresh
current-boot qualification and fresh runtime binding after consent; it does not
authorize execution by consent alone.

Disposable evidence runs the actual corrected shell launcher through an inert
service-submission substitute and four synthetic units only.  No final identity
or learner fit was consumed.

Place the following exact wording in a separate researcher-owned file, replacing
REQUEST_SHA256 with this request's SHA-256:

I approve scientific consent and authorization-model amendment SHA-256 REQUEST_SHA256, for exactly 8485 listed unattempted identities and all bound implementation, scientific, continuation, resource, stage and analysis terms; retain D1-D7 and GC_ONLY; no retries or substitutions. I delegate only fresh runtime binding under the specified v3 gates; consent alone does not permit execution.
Researcher: H.K.T.Jayaranga
'''
    request = request.replace('SHA256: TERMS', 'SHA256: ' + sha(c['consent_terms']))
    with Path(c['consent_request']).open('x') as target:
        target.write(request)
    print('Request SHA-256:', sha(c['consent_request']))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('phase', choices=['freeze', 'finish'])
    args = parser.parse_args()
    freeze() if args.phase == 'freeze' else finish()

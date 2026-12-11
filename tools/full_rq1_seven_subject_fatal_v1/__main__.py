"""Every executable phase requires a separate exact approval; no default launch."""
import argparse
import json


def main():
    p = argparse.ArgumentParser()
    p.add_argument('command', choices=['inspect', 'regression-inspect', 'regression-static-check',
        'regression-workflow', 'regression-session', 'regression-child', 'regression-verify',
        'static-check', 'workflow', 'session', 'verify'])
    p.add_argument('--manifest'); p.add_argument('--authorization'); p.add_argument('--resume-authorization')
    p.add_argument('--phase', choices=['FULL'], default='FULL')
    a = p.parse_args()
    from . import controller as c
    from tools.full_rq1_campaign_v3.common import require
    try:
        if a.command == 'inspect': result = c.inspect()
        elif a.command == 'regression-inspect':
            c.regression_inspect(); result = {'status': 'STATIC_REGRESSION_BINDINGS_PASS', 'cases': 16}
        elif a.command == 'regression-static-check':
            c.regression_authorize(); result = {'status': 'STATIC_AUTHORIZATION_PASS', 'cases': 16}
        elif a.command == 'regression-workflow': result = c.regression_workflow()
        elif a.command == 'regression-session': return 0 if c.regression_session() else 2
        elif a.command == 'regression-child': return c.regression_child()
        elif a.command == 'regression-verify': result = c.regression_verify()
        else:
            require(a.manifest, 'Original manifest required')
            if a.command == 'verify':
                from .verification import reconcile
                result = reconcile(a.manifest)
            else:
                require(a.authorization and a.resume_authorization, 'Fresh classifier/resume authorities required')
                if a.command == 'static-check':
                    from tools.full_rq1_campaign_v3.runner import validate_resume
                    from tools.full_rq1_campaign_v3.common import load, sha
                    m, auth, policy = c.authorize(a.manifest, a.authorization, 'FULL')
                    require(auth.get('classifier_resume') and sha(a.resume_authorization) == auth['classifier_resume']['sha256'], 'Resume binding mismatch')
                    validate_resume(dict(m, _manifest_sha256=sha(a.manifest)), auth, load(a.resume_authorization))
                    result = {'status': 'STATIC_AUTHORIZATION_PASS', 'learning_jobs': 114, 'metadata_imports': 0}
                elif a.command == 'workflow': result = c.workflow(a.manifest, a.authorization, 'FULL', a.resume_authorization)
                else: result = c.session(a.manifest, a.authorization, 'FULL', a.resume_authorization)
        print(json.dumps(result, sort_keys=True))
        return 2 if result.get('all_passed') is False or result.get('status') == 'STOPPED_FATAL' else 0
    except Exception as exc:
        print(json.dumps({'status': 'FAIL_CLOSED', 'reason': str(exc), 'type': type(exc).__name__}))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())

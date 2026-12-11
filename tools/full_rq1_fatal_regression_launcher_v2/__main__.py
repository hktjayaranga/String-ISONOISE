"""Explicit regression commands only, each execution requires separate approval."""
import argparse
import json


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('command',choices=['inspect','static-check','child','session','workflow','verify'])
    args = parser.parse_args()
    try:
        from . import controller as c
        if args.command == 'inspect':
            c.inspect(); result = {'status':'STATIC_V2_LAUNCHER_BINDINGS_PASS','classifier_cases':16,'launcher_cases':8}
        elif args.command == 'static-check':
            c.authorize(); result = {'status':'STATIC_AUTHORIZATION_PASS','classifier_cases':16,'launcher_cases':8}
        elif args.command == 'child': return c.child()
        elif args.command == 'session': result = c.session()
        elif args.command == 'workflow': result = c.workflow()
        else:
            from .verification import reconcile
            result = reconcile(*c.authorize(existing=True))
        print(json.dumps(result,sort_keys=True)); return 0
    except Exception as exc:
        print(json.dumps({'status':'FAIL_CLOSED','type':type(exc).__name__,'reason':str(exc)})); return 2


if __name__ == '__main__':
    raise SystemExit(main())

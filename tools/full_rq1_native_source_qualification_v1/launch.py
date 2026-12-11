"""Interactive operator workflow: one separately approved source service, then verifier."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from tools.full_rq1_campaign_v3_native_qualification_v1.core import require,new_json,sha
from .contract import authorize


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest',required=True);parser.add_argument('--authorization',required=True)
    a=parser.parse_args()
    try:
        m,p,plan,subjects,approval=authorize(a.manifest,a.authorization)
        require(sys.stdin.isatty() and Path.cwd()==Path(m['repository_root']), 'Interactive Ubuntu terminal at repository root required')
        root=Path(m['output_root']);receipt=Path(m['verification_receipt']);logs=root.with_name(root.name+'-host-session')
        require(not root.exists() and not root.is_symlink() and not receipt.exists() and
                not receipt.is_symlink() and not logs.exists() and not logs.is_symlink(),'Existing attempt/receipt/session: no retry')
        parent=root.parent
        if not parent.exists():parent.mkdir(mode=0o700)
        require(parent.is_dir() and not parent.is_symlink() and parent.stat().st_uid==os.getuid() and
                not parent.stat().st_mode & 0o077,'Unsafe evidence parent')
        state=subprocess.check_output(['/usr/bin/systemctl','show','--property=LoadState','--value',m['service_unit']],text=True).strip()
        require(state=='not-found','Dedicated service already exists; never stop or reuse it')
        logs.mkdir(mode=0o700,exist_ok=False)
        new_json(logs/'authorized_commands.json',{'manifest_sha256':sha(a.manifest),'authorization_sha256':sha(a.authorization),
                   'service':m['host_command'],'verifier':m['verify_command']})
        print('Starting exact96-call source-only service; raw launch logs: '+str(logs),flush=True)
        with (logs/'stdout.bin').open('xb') as out,(logs/'stderr.bin').open('xb') as err:
            result=subprocess.run(m['host_command'],cwd=m['repository_root'],stdout=out,stderr=err,check=False)
        new_json(logs/'service_exit.json',{'exit_code':result.returncode,'automatic_retry':False})
        # A failed service may still have reconcilable incomplete evidence. Never retry it.
        verified=subprocess.run(m['verify_command'],cwd=m['repository_root'],capture_output=True,text=True,check=False)
        new_json(logs/'independent_verifier.json',{'exit_code':verified.returncode,'stdout':verified.stdout,'stderr':verified.stderr})
        print(verified.stdout,end='',flush=True)
        return 0 if result.returncode==verified.returncode==0 else 2
    except Exception as exc:print(json.dumps({'status':'FAIL_CLOSED','reason':str(exc)}));return 2

if __name__=='__main__':raise SystemExit(main())
